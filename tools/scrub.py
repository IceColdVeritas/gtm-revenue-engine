"""Find and redact secrets in text: the engine of tools/precommit_scan.py.

A copy of docs-agent's ``core/scrub.py`` (IceColdVeritas/doc-ai) without its command line, with
more token detectors (GitLab, Hugging Face, Stripe, Slack webhooks) and two credential forms (a
password in a URL, a ``.netrc`` line).
:func:`find_secrets` lists every secret it recognizes (a token, a private key, a long random
key/value value); :func:`scrub_text` redacts them and, with ``strict``, counts what a rescan still
finds (the residual).  Detectors are compiled once and run in linear time on each line.  A
key/value token stops at 4096 characters and a line longer than 256 KB is scanned in windows with
a 64 KB overlap, so a match always fits inside the overlap and a long line is never skipped or
truncated.  No result ever carries a matched value except :class:`Secret`, which the scan only
fingerprints.

Identifiers (e-mail addresses, ``org-`` ids, bracketed ``ak-`` ids, home directories and 64-hex
values inside a URL) are redacted unless ``identifiers`` is false.
"""

from __future__ import annotations

import hashlib
import io
import json
import math
import re
from collections import Counter
from collections.abc import Iterable, Iterator
from typing import NamedTuple


WINDOW = 256 * 1024
OVERLAP = 64 * 1024
MAX_VALUE = 4096
ENTROPY_MIN_LENGTH = 24
ENTROPY_MIN_BITS = 3.5

_KEY_WORDS = r"(?:token|secret|password|passwd|api[_-]?key|private[_-]?key)"

_KEY_VALUE = re.compile(
    rf"{_KEY_WORDS}(env)?(?:\\?\")?\s*[:=]\s*(?:\\?\")?([A-Za-z0-9_\-.]{{8,{MAX_VALUE}}})",
    re.IGNORECASE,
)
_ENV_NAME = re.compile(r"[A-Z][A-Z0-9_]{2,}")

_PEM_BEGIN = re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")
_PEM_END = re.compile(r"-----END [A-Z0-9 ]*PRIVATE KEY-----")

_BASIC = re.compile(r"(?i)\bAuthorization:\s*Basic\s+([A-Za-z0-9+/=]{8,})")
_BEARER = re.compile(r"(?i)\bBearer\s+([A-Za-z0-9._\-]{20,})")
# A password between "user:" and "@" in a URL (postgres://admin:...@db), and a .netrc line.
_URL_PASSWORD = re.compile(r"\b[A-Za-z][A-Za-z0-9+.\-]*://[^\s/:@\"'<>]+:([^\s/@\"'<>]{8,})@")
_NETRC = re.compile(r"(?i)\bmachine\s+\S+.*?\bpassword\s+(\S{8,})")

_TOKEN_DETECTORS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("github_pat", re.compile(r"github_pat_[A-Za-z0-9_]{20,}")),
    ("github", re.compile(r"ghp_[A-Za-z0-9]{20,}")),
    ("github", re.compile(r"gho_[A-Za-z0-9]{20,}")),
    ("slack", re.compile(r"xox[baprs]-[A-Za-z0-9-]{8,}")),
    ("aws", re.compile(r"AKIA[A-Z0-9]{16}\b")),
    ("google", re.compile(r"AIza[A-Za-z0-9_-]{35}\b")),
    ("jwt", re.compile(r"eyJ[A-Za-z0-9_-]*\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+")),
    ("openai", re.compile(r"sk-[A-Za-z0-9_-]{8,}")),
    ("gitlab", re.compile(r"glpat-[A-Za-z0-9_-]{20,}")),
    ("huggingface", re.compile(r"\bhf_[A-Za-z0-9]{30,}")),
    ("stripe", re.compile(r"\b[rs]k_(?:live|test)_[A-Za-z0-9]{16,}")),
    ("slack_webhook", re.compile(r"https://hooks\.slack\.com/services/[A-Za-z0-9_/\-]{20,}")),
)

_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_ORG_ID = re.compile(r"\borg-[0-9a-fA-F]{20,}\b")
_ACCESS_KEY = re.compile(r"<ak-[A-Za-z0-9._\-]+>")
_HOME = re.compile(r"/(?:Users|home)/([^/\s]+)")
_URL = re.compile(r"https?://[^\s\"'<>]+")
_HEX64 = re.compile(r"(?<![0-9a-fA-F])[0-9a-fA-F]{64}(?![0-9a-fA-F])")

_ENTROPY = re.compile(
    rf"{_KEY_WORDS}(?:env)?(?:\\?[\"'])?\s*[:=]\s*(?:\\?[\"'])?([^\s\"'`<>,;\\]{{{ENTROPY_MIN_LENGTH},}})",
    re.IGNORECASE,
)

# A cheap superset of every detector anchor, so ordinary lines are copied without
# running the full detector set.
_TRIGGER = re.compile(
    r"(?i)token|secret|password|passwd|api[_-]?key|private[_-]?key|sk-|ghp_|github_pat_|gho_|"
    r"xox[baprs]-|akia|aiza|eyj|bearer|basic|org-|<ak-|@|/users/|/home/|https?://|"
    r"glpat-|hf_|k_live_|k_test_|://"
)


class _Hit(NamedTuple):
    """One replacement: an absolute span, its report kind and the matched value.

    ``anchor`` is where the whole match starts (a key/value hit's key word), when
    that is before ``start``; a window keeps a hit whose anchor lies in it.
    """

    start: int
    end: int
    kind: str
    value: str
    literal: str | None = None
    anchor: int | None = None


def _placeholder(kind: str, value: str) -> str:
    """Return the stable, non-reversible replacement for ``value``."""
    digest = hashlib.sha256(value.encode("utf-8")).hexdigest()[:4]
    return f"[REDACTED:{kind}:{digest}]"


def _keep_value(value: str) -> bool:
    """Tell whether ``value`` is a reference, a name or a placeholder, not a secret."""
    return bool(
        _ENV_NAME.fullmatch(value)
        or value.startswith("$")
        or value.startswith("<")
        or value.startswith("process.env")
        or value.startswith("[REDACTED:")
    )


def _shannon(value: str) -> float:
    """Return the Shannon entropy of ``value`` in bits per character."""
    length = len(value)
    counts = Counter(value)
    return -sum((count / length) * math.log2(count / length) for count in counts.values())


def _scan(text: str, offset: int, identifiers: bool) -> list[_Hit]:
    """Return every candidate match in ``text`` with spans shifted by ``offset``."""
    hits: list[_Hit] = []

    for match in _KEY_VALUE.finditer(text):
        if match.group(1):
            continue
        value = match.group(2)
        if _keep_value(value):
            continue
        hits.append(
            _Hit(offset + match.start(2), offset + match.end(2), "key_value", value, None, offset + match.start())
        )

    for match in _BASIC.finditer(text):
        hits.append(_Hit(offset + match.start(1), offset + match.end(1), "basic_auth", match.group(1)))

    for match in _BEARER.finditer(text):
        hits.append(_Hit(offset + match.start(1), offset + match.end(1), "bearer", match.group(1)))

    # A reference (``${DB_PASSWORD}``) or an earlier redaction is no password.
    if "://" in text:
        for match in _URL_PASSWORD.finditer(text):
            if not _keep_value(match.group(1)):
                hits.append(_Hit(offset + match.start(1), offset + match.end(1), "url_credential", match.group(1)))

    if "assword" in text or "ASSWORD" in text:
        for match in _NETRC.finditer(text):
            if not _keep_value(match.group(1)):
                hits.append(_Hit(offset + match.start(1), offset + match.end(1), "netrc", match.group(1)))

    for kind, pattern in _TOKEN_DETECTORS:
        for match in pattern.finditer(text):
            hits.append(_Hit(offset + match.start(), offset + match.end(), kind, match.group(0)))

    if identifiers:
        # Each guard keeps an unanchored detector off long filler runs where its
        # literal cannot occur; without it the greedy local part of _EMAIL
        # backtracks quadratically over a multi-megabyte line.
        if "@" in text:
            for match in _EMAIL.finditer(text):
                hits.append(_Hit(offset + match.start(), offset + match.end(), "email", match.group(0)))
        if "org-" in text:
            for match in _ORG_ID.finditer(text):
                hits.append(_Hit(offset + match.start(), offset + match.end(), "org_id", match.group(0)))
        if "<ak-" in text:
            for match in _ACCESS_KEY.finditer(text):
                hits.append(_Hit(offset + match.start(), offset + match.end(), "access_key", match.group(0)))
        if "/Users/" in text or "/home/" in text:
            for match in _HOME.finditer(text):
                if match.group(1) != "Shared":
                    hits.append(
                        _Hit(offset + match.start(), offset + match.end(), "home_dir", match.group(0), "~")
                    )
        if "http" in text:
            for url in _URL.finditer(text):
                base = offset + url.start()
                for match in _HEX64.finditer(url.group(0)):
                    hits.append(_Hit(base + match.start(), base + match.end(), "url_hex", match.group(0)))
    return hits


def _resolve(hits: list[_Hit]) -> list[_Hit]:
    """Keep the earliest, then longest, non-overlapping matches."""
    ordered = sorted(hits, key=lambda hit: (hit.start, -(hit.end - hit.start)))
    kept: list[_Hit] = []
    end = -1
    for hit in ordered:
        if hit.start >= end:
            kept.append(hit)
            end = hit.end
    return kept


def _scan_windows(line: str, identifiers: bool) -> list[_Hit]:
    """Scan ``line`` in overlapping windows so no match straddles a read boundary."""
    length = len(line)
    if length <= WINDOW:
        return _scan(line, 0, identifiers)
    hits: list[_Hit] = []
    start = 0
    while start < length:
        core_end = min(start + WINDOW, length)
        end = min(core_end + OVERLAP, length)
        while True:
            found = [
                hit
                for hit in _scan(line[start:end], start, identifiers)
                if (hit.start if hit.anchor is None else hit.anchor) < core_end
            ]
            if end < length and any(hit.end == end for hit in found):
                end = min(end + OVERLAP, length)
                continue
            hits.extend(found)
            break
        start = core_end
    return hits


def _apply(line: str, hits: list[_Hit], counts: Counter[str]) -> str:
    """Rewrite ``line`` with ``hits`` and record one count per replacement."""
    pieces: list[str] = []
    position = 0
    for hit in hits:
        if hit.start < position:
            continue
        pieces.append(line[position:hit.start])
        pieces.append(hit.literal if hit.literal is not None else _placeholder(hit.kind, hit.value))
        counts[hit.kind] += 1
        position = hit.end
    pieces.append(line[position:])
    return "".join(pieces)


def _scrub_line(line: str, identifiers: bool, counts: Counter[str]) -> str:
    """Return one line with every detected value replaced."""
    if not _TRIGGER.search(line):
        return line
    return _apply(line, _resolve(_scan_windows(line, identifiers)), counts)


def _scrub_reader(reader: Iterable[str], identifiers: bool, counts: Counter[str]) -> Iterator[str]:
    """Scrub every line of ``reader``; a PEM block spanning lines is one replacement."""
    in_pem = False
    buffered: list[str] = []
    for line in reader:
        if in_pem:
            match = _PEM_END.search(line)
            if match is None:
                buffered.append(line)
                continue
            buffered.append(line[: match.end()])
            counts["pem"] += 1
            in_pem = False
            yield _placeholder("pem", "".join(buffered))
            buffered = []
            tail = line[match.end() :]
            if tail:
                yield _scrub_line(tail, identifiers, counts)
            continue

        begin = _PEM_BEGIN.search(line)
        if begin is None:
            yield _scrub_line(line, identifiers, counts)
            continue

        head = line[: begin.start()]
        if head:
            yield _scrub_line(head, identifiers, counts)
        end_match = _PEM_END.search(line, begin.end())
        if end_match is None:
            in_pem = True
            buffered = [line[begin.start() :]]
            continue
        counts["pem"] += 1
        yield _placeholder("pem", line[begin.start() : end_match.end()])
        tail = line[end_match.end() :]
        if tail:
            yield _scrub_line(tail, identifiers, counts)

    if in_pem:
        counts["pem"] += 1
        yield _placeholder("pem", "".join(buffered))


def _entropy_count(line: str) -> int:
    """Count high-entropy values assigned to a key-like name on ``line``."""
    total = 0
    for match in _ENTROPY.finditer(line):
        value = match.group(1)
        if _keep_value(value):
            continue
        if _shannon(value) >= ENTROPY_MIN_BITS:
            total += 1
    return total


def _residual(text: str, identifiers: bool) -> int:
    """Count what the strict rescan still finds in ``text`` and its serialized form."""
    total = 0
    for line in io.StringIO(text):
        if _TRIGGER.search(line):
            total += len(_resolve(_scan(line, 0, identifiers)))
            total += _entropy_count(line)
    for line in io.StringIO(json.dumps(text)):
        total += len(_resolve(_scan(line, 0, identifiers)))
        total += _entropy_count(line)
    return total


def scrub_text(text: str, opts: dict[str, object] | None = None) -> tuple[str, dict[str, object]]:
    """Redact ``text`` and return the rewritten text and the report.

    Args:
        text: The decoded text to scrub.
        opts: Optional ``strict`` (default False) and ``identifiers``
            (default True) booleans.

    Returns:
        ``(scrubbed_text, report)`` where ``report`` is
        ``{"counts_by_kind": {kind: count}, "residual": count}``.  When
        ``strict`` is on and the rescan finds something, the text is withheld
        and an empty string is returned instead.
    """
    options = dict(opts or {})
    strict = bool(options.get("strict", False))
    identifiers = bool(options.get("identifiers", True))
    counts: Counter[str] = Counter()
    scrubbed = "".join(_scrub_reader(io.StringIO(text), identifiers, counts))
    residual = _residual(scrubbed, identifiers) if strict else 0
    report: dict[str, object] = {"counts_by_kind": dict(counts), "residual": residual}
    if residual:
        return "", report
    return scrubbed, report


class Secret(NamedTuple):
    """One secret found by :func:`find_secrets`: its kind, its 1-based line, its value."""

    kind: str
    line: int
    value: str


# A private key: after the BEGIN line, up to three header or empty lines, then a line
# of key material (32 or more base64 characters, at least one a digit). Lines break at
# a newline or at a JSON-escaped one.
_KEY_BREAK = re.compile(r"\\r\\n|\\n|\r?\n")
_KEY_LINE = re.compile(r"[\"']?([A-Za-z0-9+/=]{32,})(?:\\n)?[\"']?,?")
_KEY_HEADER = re.compile(r"[A-Za-z-]+:.*")
_HEX_VALUE = re.compile(r"[0-9A-Fa-f-]+")
# The rest of a source-code name: identifier segments joined by dots, then an optional
# call or index (``self.settings.secret_name``, ``tokenizer.next_token_or_default()``).
_SEGMENT = r"[A-Za-z_][A-Za-z0-9_]{0,39}"
_CODE_NAME = re.compile(rf"{_SEGMENT}(?:\.{_SEGMENT})*(?:[(\[].*)?")
HEX_MIN_BITS = 3.0


def _strong_value(value: str) -> bool:
    """Tell whether a key/value value is long and random enough to be a secret.

    Hex (and UUIDs) can carry at most 4 bits per character, so they pass from
    ``HEX_MIN_BITS``; any other value from ``ENTROPY_MIN_BITS``.
    """
    if len(value) < ENTROPY_MIN_LENGTH:
        return False
    floor = HEX_MIN_BITS if _HEX_VALUE.fullmatch(value) else ENTROPY_MIN_BITS
    return _shannon(value) >= floor


def _code_name(value: str, quoted: bool) -> bool:
    """Tell whether an unquoted value is a name in source code, not a secret."""
    if quoted or not _CODE_NAME.fullmatch(value):
        return False
    return "." in value or "(" in value or "[" in value


def _key_material(text: str, position: int) -> str | None:
    """Return the first key line after a BEGIN marker that ends at ``position``."""
    pieces = _KEY_BREAK.split(text[position : position + 4096], maxsplit=5)
    for piece in pieces[1:5]:
        stripped = piece.strip()
        if stripped == "" or _KEY_HEADER.fullmatch(stripped):
            continue
        match = _KEY_LINE.fullmatch(stripped)
        if match and any(char.isdigit() for char in match.group(1)):
            return match.group(1)
        return None
    return None


def find_secrets(text: str) -> list[Secret]:
    """Return the secrets in ``text``, for the repository's secret scan.

    A secret is a value one of the token detectors matches (GitHub, GitLab,
    Hugging Face, Slack and its webhooks, Stripe, AWS, Google, JWT, ``sk-`` keys at a
    word start, Bearer and Basic credentials and ``.netrc`` passwords that are not a
    placeholder, a URL's password that is random enough), a private key (a BEGIN marker followed by a line of
    key material), or a value assigned to a key word (token, secret, password,
    api key, private key) of at least ``ENTROPY_MIN_LENGTH`` characters that is
    random enough (:func:`_strong_value`) and is not an unquoted name in source
    code (``secret = self.settings.secret_name``).  A shorter or plainer value,
    which the scrub still redacts, is left out.  Identifiers are never secrets
    here.  Unlike :func:`scrub_text`, the result carries the values; the caller
    must never print them.
    """
    found: list[Secret] = []
    for match in _PEM_BEGIN.finditer(text):
        material = _key_material(text, match.end())
        if material is not None:
            line = text.count("\n", 0, match.start()) + 1
            found.append(Secret("pem", line, match.group(0) + "\n" + material))
    for number, line in enumerate(io.StringIO(text), 1):
        if not _TRIGGER.search(line):
            continue
        tokens: list[_Hit] = []
        for hit in _resolve([hit for hit in _scan_windows(line, False) if hit.kind != "key_value"]):
            if hit.kind == "openai" and hit.start > 0 and line[hit.start - 1].isalnum():
                continue
            if hit.kind in ("bearer", "basic_auth") and _keep_value(hit.value):
                continue
            # "user:password@host" in documentation is a placeholder, not a secret.
            if hit.kind == "url_credential" and not _strong_value(hit.value):
                continue
            tokens.append(hit)
            found.append(Secret(hit.kind, number, hit.value))
        for match in _ENTROPY.finditer(line):
            value = match.group(1)
            begin, finish = match.span(1)
            if any(hit.start < finish and begin < hit.end for hit in tokens):
                continue
            quoted = begin > 0 and line[begin - 1] in "\"'"
            if _keep_value(value) or _code_name(value, quoted) or not _strong_value(value):
                continue
            found.append(Secret("key_value", number, value))
    return sorted(found, key=lambda secret: secret.line)
