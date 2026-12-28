#!/usr/bin/env python3
"""Fail a commit that would ship a secret or a session log.

The scan has one job: no tracked text file may hold a secret, and no session log
(``*.jsonl`` in any letter case, also compressed, such as ``*.jsonl.zstd``) may be
committed unless ``ALLOWED_JSONL`` names it; a listed one is scanned like every
other file.  With no PATH, a file in the index that a ``.gitignore`` of the repository
ignores (``.env``, a key file, ``runs/``) is a finding whatever it holds, in any letter
case.  This reads ``.gitignore`` as it is in the work tree; CI's clean checkout covers a
local, uncommitted edit of it.  A file holds a secret
when ``find_secrets`` of ``tools/scrub.py`` finds one in it (a token, a private
key, a long random key/value value) or when the strict scrub leaves a residual.  A made-up test value is allowed only by its
fingerprint, listed for its file in ``tools/secret_allowance.json``; with no
PATH, a listed fingerprint that its file no longer holds is a finding too, so
the list stays exact.

Usage::

    python tools/precommit_scan.py [PATH ...]

A PATH is a folder (walked recursively, hidden files and folders included,
``.git`` and ``__pycache__`` skipped) or a file.  With no PATH the script scans
the repository root that contains ``tools/``: when that root is a git work tree
it scans exactly the files in the index (``git ls-files --cached``), each as it is
staged (what the next commit holds) and, where it differs, as it is in the work
tree; otherwise it walks the root.  A file holding a NUL byte or invalid UTF-8 is
binary and is skipped.

Every finding is one line on stderr that starts with the path relative to the
scanned root and never holds a secret value; a secret's line gives its kind and
fingerprint (16 hex digits of a slow, salted hash of the value).  Exit status: 0
clean, 1 at least one finding, 2 a PATH that does not exist, a scrubber that
cannot be loaded, or an allowance file that cannot be read.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from typing import Callable, Iterable

TOOLS_DIRECTORY = os.path.dirname(os.path.abspath(__file__))
REPOSITORY_ROOT = os.path.dirname(TOOLS_DIRECTORY)
# Session logs a project commits on purpose (a test fixture), by path. None in the template.
ALLOWED_JSONL: tuple[str, ...] = ()
SCRUBBER = os.path.join(TOOLS_DIRECTORY, "scrub.py")
ALLOWANCE_RELATIVE = "tools/secret_allowance.json"
FINGERPRINT = re.compile(r"[a-z_]+:[0-9a-f]{16}")
FINGERPRINT_SALT = b"precommit_scan allowance"
FINGERPRINT_ROUNDS = 200_000
SESSION_LOG = re.compile(r"\.jsonl(?:\.[A-Za-z0-9]+)?$", re.IGNORECASE)
SKIPPED_DIRECTORIES = frozenset({".git", "__pycache__"})
GIT_TIMEOUT = 60

Scrub = Callable[[str], int | None]
Find = Callable[[str], list]


def _emit(message: str) -> None:
    """Write one finding line to stderr without failing on odd path bytes."""
    stream = sys.stderr
    buffer = getattr(stream, "buffer", None)
    if buffer is not None:
        buffer.write((message + "\n").encode("utf-8", "backslashreplace"))
        buffer.flush()
    else:
        stream.write(message + "\n")
        stream.flush()


def _posix(path: str) -> str:
    """Return ``path`` with forward slashes, whatever the platform separator is."""
    return path.replace(os.sep, "/")


def _relative_to_root(path: str) -> str | None:
    """Return the path relative to the repository root, or None when outside it."""
    try:
        # Both sides resolved: a repository reached through a symlink (``/tmp`` is
        # one on macOS) must give the same paths as its real folder.
        relative = os.path.relpath(os.path.realpath(path), os.path.realpath(REPOSITORY_ROOT))
    except ValueError:
        return None
    if relative == os.pardir or relative.startswith(os.pardir + os.sep):
        return None
    if relative == os.curdir:
        return ""
    return _posix(relative)


def _walk(folder: str) -> Iterable[str]:
    """Yield every regular file below ``folder``, skipping the two noise folders."""
    for directory, subdirectories, filenames in os.walk(folder):
        subdirectories[:] = sorted(
            name for name in subdirectories if name not in SKIPPED_DIRECTORIES
        )
        for name in sorted(filenames):
            path = os.path.join(directory, name)
            if os.path.isfile(path):
                yield path


def _git_tracked(root: str) -> dict[str, bytes | None] | None:
    """Return ``{path: staged content}`` for the index when ``root`` is the top of a git
    work tree, else None.  A submodule's entry has no content (None)."""
    executable = shutil.which("git")
    if executable is None:
        return None
    try:
        top = subprocess.run(
            [executable, "-C", root, "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
            timeout=GIT_TIMEOUT,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if top.returncode != 0:
        return None
    top_level = top.stdout.strip()
    if not top_level or os.path.realpath(top_level) != os.path.realpath(root):
        return None
    try:
        listed = subprocess.run(
            [executable, "-C", root, "ls-files", "--cached", "--stage", "-z"],
            capture_output=True,
            timeout=GIT_TIMEOUT,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if listed.returncode != 0:
        return None
    entries: dict[str, str | None] = {}
    for entry in listed.stdout.split(b"\x00"):
        if not entry:
            continue
        info, _, name = entry.partition(b"\t")
        mode, sha = info.split()[:2]
        entries[os.fsdecode(name)] = None if mode == b"160000" else sha.decode("ascii")
    shas = sorted({sha for sha in entries.values() if sha})
    try:
        blobs = subprocess.run(
            [executable, "-C", root, "cat-file", "--batch"],
            input="".join(sha + "\n" for sha in shas).encode("ascii"),
            capture_output=True,
            timeout=GIT_TIMEOUT,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if blobs.returncode != 0:
        return None
    contents: dict[str, bytes] = {}
    output, position = blobs.stdout, 0
    for _ in shas:
        end = output.index(b"\n", position)
        sha, kind, size = output[position:end].decode("ascii").split()
        position = end + 1
        contents[sha] = output[position:position + int(size)]
        position += int(size) + 1
    return {path: contents.get(sha) if sha else None for path, sha in entries.items()}


def _git_ignored(root: str) -> list[str] | None:
    """Return the files in the index that a ``.gitignore`` in the tree ignores; None when git fails.

    Only the ``.gitignore`` files in the tree count, and letter case never does, so a Mac and
    CI agree.
    """
    try:
        listed = subprocess.run(
            ["git", "-c", "core.ignorecase=true", "-C", root, "ls-files", "--cached", "--ignored",
             "--exclude-per-directory=.gitignore", "-z"],
            capture_output=True,
            timeout=GIT_TIMEOUT,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if listed.returncode != 0:
        return None
    return sorted(os.fsdecode(name) for name in listed.stdout.split(b"\x00") if name)


Candidate = tuple[str, str, bool, "bytes | None"]


def _candidates(arguments: list[str]) -> list[Candidate]:
    """Return ``(display_path, absolute_path, inside, staged)`` in a stable order.

    ``inside`` tells whether the file lies in the repository, so its display path is
    the path the allowance names; a file outside never matches the allowance.
    ``staged`` is the file's content in the git index, or None when it is not scanned
    from the index.
    """
    found: list[Candidate] = []
    if not arguments:
        tracked = _git_tracked(REPOSITORY_ROOT)
        if tracked is not None:
            for relative, staged in tracked.items():
                absolute = os.path.join(REPOSITORY_ROOT, relative)
                # A path that is no file here (a submodule, a folder) has no work-tree text.
                if staged is None and not os.path.isfile(absolute):
                    continue
                display = _relative_to_root(absolute)
                found.append((display or _posix(relative), absolute, display is not None, staged))
        else:
            for absolute in _walk(REPOSITORY_ROOT):
                display = _relative_to_root(absolute)
                found.append(
                    (display or _posix(os.path.basename(absolute)), absolute, display is not None, None)
                )
    else:
        for argument in arguments:
            if os.path.isdir(argument):
                for absolute in _walk(argument):
                    display = _relative_to_root(absolute)
                    if display is None:
                        found.append((_posix(os.path.relpath(absolute, argument)), absolute, False, None))
                    else:
                        found.append((display, absolute, True, None))
            elif os.path.isfile(argument):
                display = _relative_to_root(argument)
                if display is None:
                    found.append((_posix(os.path.basename(argument)), argument, False, None))
                else:
                    found.append((display, argument, True, None))

    unique: list[Candidate] = []
    seen: set[str] = set()
    for candidate in sorted(found, key=lambda entry: entry[0]):
        key = os.path.realpath(candidate[1])
        if key in seen:
            continue
        seen.add(key)
        unique.append(candidate)
    return unique


def _texts(absolute: str, staged: bytes | None) -> list[str]:
    """The texts to scan for one file: the staged one, then the work tree's if it differs."""
    texts = []
    for data in (staged, _read_bytes(absolute) if os.path.isfile(absolute) else None):
        text = _decode(data)
        if text is not None and text not in texts:
            texts.append(text)
    return texts


def _read_bytes(path: str) -> bytes | None:
    try:
        with open(path, "rb") as handle:
            return handle.read()
    except OSError:
        return None


def _read_text(path: str) -> str | None:
    """Return the file's UTF-8 text, or None when it is binary or unreadable."""
    return _decode(_read_bytes(path))


def _decode(data: bytes | None) -> str | None:
    """Return ``data`` as UTF-8 text, or None when it is absent or binary."""
    if data is None:
        return None
    if b"\x00" in data:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


def _load_scrubber() -> tuple[Scrub, Find] | None:
    """Load ``tools/scrub.py`` by its path: a residual counter and the finder.

    Loaded from the file, not by module name, so a project module that happens to be
    called ``scrub`` cannot stand in for it.
    """
    try:
        spec = importlib.util.spec_from_file_location("_precommit_scrub", SCRUBBER)
        if spec is None or spec.loader is None:
            return None
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        find_secrets, scrub_text = module.find_secrets, module.scrub_text
    except Exception:
        sys.modules.pop("_precommit_scrub", None)
        return None

    def scrub(text: str) -> int | None:
        try:
            _scrubbed, report = scrub_text(
                text, {"strict": True, "identifiers": False}
            )
        except Exception:
            return None
        try:
            return int(report.get("residual", 0))
        except (TypeError, ValueError):
            return None

    return scrub, find_secrets


def fingerprint(kind: str, value: str) -> str:
    """Return ``kind:`` and 16 hex digits of a slow hash of the value.

    PBKDF2 with ``FINGERPRINT_ROUNDS`` rounds, so a fingerprint printed in a CI log
    cannot be used to test guesses of a short secret quickly.
    """
    digest = hashlib.pbkdf2_hmac(
        "sha256", value.encode("utf-8"), FINGERPRINT_SALT, FINGERPRINT_ROUNDS
    )
    return "%s:%s" % (kind, digest.hex()[:16])


def _load_allowance() -> dict[str, set[str]] | None:
    """Return the allowed fingerprints per path; an absent file allows nothing.

    None means the file exists but is not ``{"files": {path: [fingerprint, ...]}}``.
    """
    path = os.path.join(REPOSITORY_ROOT, *ALLOWANCE_RELATIVE.split("/"))
    if not os.path.exists(path):
        return {}
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return None
    files = data.get("files") if isinstance(data, dict) else None
    if not isinstance(files, dict):
        return None
    allowance: dict[str, set[str]] = {}
    for relative, prints in files.items():
        if not isinstance(relative, str) or not isinstance(prints, list) or not prints:
            return None
        if not all(isinstance(item, str) and FINGERPRINT.fullmatch(item) for item in prints):
            return None
        if len(set(prints)) != len(prints):
            return None
        allowance[relative] = set(prints)
    return allowance


def main(argv: list[str] | None = None) -> int:
    """Scan the requested paths and return the process exit code."""
    arguments = list(sys.argv[1:] if argv is None else argv)

    for argument in arguments:
        if not os.path.exists(argument):
            _emit("precommit_scan: no such path: %s" % argument)
            return 2

    # A scan must not leave bytecode caches behind in the tree it is checking.
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        loaded = _load_scrubber()
    finally:
        sys.dont_write_bytecode = previous
    if loaded is None:
        _emit("precommit_scan: cannot load the strict scrubber from tools/scrub.py")
        return 2
    scrub, find = loaded
    allowance = _load_allowance()
    if allowance is None:
        _emit(
            "precommit_scan: %s is not {\"files\": {path: [kind:fingerprint, ...]}}"
            " with a non-empty list of distinct fingerprints per path" % ALLOWANCE_RELATIVE
        )
        return 2

    if not arguments and os.path.lexists(os.path.join(REPOSITORY_ROOT, ".git")) \
            and _git_tracked(REPOSITORY_ROOT) is None:
        _emit("precommit_scan: this is a git repository, but git could not list its files")
        return 2

    findings = 0
    used: set[tuple[str, str]] = set()
    for display, absolute, inside, staged in _candidates(arguments):
        if SESSION_LOG.search(display) and not (inside and display in ALLOWED_JSONL):
            _emit(
                "%s: a session log (*.jsonl) may be committed only when"
                " ALLOWED_JSONL in tools/precommit_scan.py names it" % display
            )
            findings += 1
        reported: set[str] = set()
        for text in _texts(absolute, staged):
            problems = []
            residual = scrub(text)
            if residual is None:
                problems.append("%s: the strict scrub could not decide the file" % display)
            elif residual > 0:
                problems.append("%s: residual secret after the strict scrub" % display)
            try:
                secrets = find(text)
            except Exception:
                problems.append("%s: the secret finder could not decide the file" % display)
                secrets = []
            allowed = allowance.get(display, set()) if inside else set()
            for secret in secrets:
                mark = fingerprint(secret.kind, secret.value)
                if mark in allowed:
                    used.add((display, mark))
                    continue
                problems.append(
                    "%s:%d: a secret (%s); remove it, or, if it is a made-up test value,"
                    " list it for this file in %s" % (display, secret.line, mark, ALLOWANCE_RELATIVE)
                )
            for problem in problems:
                if problem not in reported:
                    reported.add(problem)
                    _emit(problem)
                    findings += 1

    if not arguments and _git_tracked(REPOSITORY_ROOT) is not None:
        ignored = _git_ignored(REPOSITORY_ROOT)
        if ignored is None:
            _emit("precommit_scan: git could not list the tracked files that .gitignore ignores")
            return 2
        for relative in ignored:
            if relative not in ALLOWED_JSONL:
                _emit("%s: .gitignore names this file, so it may not be committed" % _posix(relative))
                findings += 1

    if not arguments:
        for relative in sorted(allowance):
            for mark in sorted(allowance[relative]):
                if (relative, mark) not in used:
                    _emit(
                        "%s: lists %s for %s, which that file no longer holds"
                        % (ALLOWANCE_RELATIVE, mark, relative)
                    )
                    findings += 1

    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
