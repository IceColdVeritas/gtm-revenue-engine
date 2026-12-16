#!/usr/bin/env python3
"""CI check: a pull request carries what AGENTS.md ("How we work") asks of every change.

1. A PR that changes a file REVIEWED names (the checks themselves: tools, their tests, CI,
   .gitignore, ruff.toml, the acceptance tests, which are anchors, and the doc map
   docs/doc_map.json, which configures this check) records its independent review
   in its body, under ``## Independent review``.
2. A PR that changes a file COLD_READ names records the cold read of the changed text under
   ``## Cold read``. On the lean track (owner, 2026-12-16) COLD_READ is empty: the product's code,
   tests and prompts (MILESTONE) are reviewed once per milestone instead, in rule 6.
3. Every PR changes HANDOFF.md, or says why not under ``## Handoff unchanged``.
4. A PR that needs a review or a cold read (rules 1, 2 and 6) changes docs/LESSONS.md: each review
   and each cold read gets a row there.
5. For each file the PR changes, docs/doc_map.json names the documents that describe it; each of
   them is changed in the PR, or listed under ``## Docs unchanged`` as "- `path`: why".
6. A milestone release PR, one that changes RELEASES (docs/releases.md) where the base already has
   it, records both: the independent review of everything the milestone changed since the last
   release, and the cold read of the README and of the milestone's prompts. The PR that creates
   RELEASES is no release. The check cannot see which commits a review covered, nor that a
   release happens at all; AGENTS.md says when it must.

In CI and with ``--base``, the base branch's doc map and its REVIEWED, COLD_READ and RELEASES (read
from its tools/check_pr.py) apply as well, so a PR cannot weaken the rules it is checked against.

A required section must hold text with a letter or digit, outside headings, HTML comments and code
blocks (an unclosed comment or code fence hides the rest, as on GitHub). The check cannot tell a
thorough review from a shallow one; it stops a PR that skipped a step.

    python3 tools/check_pr.py                                   # in CI
    python3 tools/check_pr.py --body-file BODY.md --base main   # by hand, before gh pr create
    python3 tools/check_pr.py --body-file BODY.md --files a b   # by hand, with a file list

With ``--base REF`` the files come from ``git diff --name-only --no-renames -z REF...HEAD`` (what
the branch changed since it left REF); a git error exits 2 rather than passing an empty list. In
CI the body comes from the environment variable PR_BODY (the pull request event's body), and the
files from ``git diff --name-only --no-renames -z HEAD^1 HEAD`` (a rename counts with both names,
and no path is quoted): the checkout of a pull request event is its merge commit, whose first
parent is the base branch (the workflow fetches two commits). The body is the one the event
carried: a PR opened without a section needs it added to its body and a new push. Exit codes: 0
every rule holds, 1 at least one does not, 2 usage or git error. Standard library only.
"""

import ast
import fnmatch
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Path prefixes. A project changes them when its code or prompts live elsewhere; AGENTS.md ("How
# we work" and "Opening a pull request") names the same paths, and tests/test_check_pr.py fails
# when they differ. Lean track (owner, 2026-12-16): only the checks get a review per PR; the
# product's code, tests and prompts get one per milestone, in its release PR.
REVIEWED = (".github/", ".gitignore", "docs/doc_map.json", "ruff.toml", "tests/__init__.py", "tests/acceptance/",
            "tests/scanutil.py", "tests/test_check_main_push.py", "tests/test_check_pr.py", "tests/test_ci_workflow.py",
            "tests/test_lint_setup.py", "tests/test_precommit_scan.py", "tests/test_repository.py", "tools/")
COLD_READ = ()
# What waits for the milestone review instead of a review per PR; no check reads it, AGENTS.md and
# the tests do.
MILESTONE = ("prompts/", "src/", "tests/")
RELEASES = "docs/releases.md"
HEADING = "## Independent review"
COLD_HEADING = "## Cold read"
HANDOFF_HEADING = "## Handoff unchanged"
DOCS_HEADING = "## Docs unchanged"
DOC_MAP = "docs/doc_map.json"
NEXT_HEADING = re.compile(r"^ {0,3}#{1,2}\s")
COMMENT = re.compile(r"<!--.*?(?:-->|\Z)", re.S)
FENCE = re.compile(r"^ {0,3}(```|~~~).*?(?:^ {0,3}\1[^\n]*$|\Z)", re.S | re.M)
DOC_LINE = re.compile(r"^\s*[-*]\s+`?([^`:\s]+)`?\s*:\s*.*[A-Za-z0-9]")


def needs_review(files, prefixes=REVIEWED):
    """The files of the change that need the independent review."""
    return sorted(path for path in files if path.startswith(tuple(prefixes)))


def needs_cold_read(files, prefixes=COLD_READ):
    """The files of the change that need a cold read."""
    return sorted(path for path in files if path.startswith(tuple(prefixes)))


def prefixes_in(source):
    """{"REVIEWED": (...), "COLD_READ": (...), "RELEASES": "..."} as assigned in the source of a
    check_pr.py; a name it does not assign as a tuple of strings (RELEASES: a string) is left
    out."""
    found = {}
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) \
                and node.targets[0].id in ("REVIEWED", "COLD_READ", "RELEASES"):
            try:
                value = ast.literal_eval(node.value)
            except ValueError:
                continue
            name = node.targets[0].id
            if name == "RELEASES" and isinstance(value, str) or name != "RELEASES" and \
                    isinstance(value, tuple) and all(isinstance(item, str) for item in value):
                found[name] = value
    return found


def base_prefixes(revision):
    """REVIEWED and COLD_READ as tools/check_pr.py assigns them at ``revision``; empty when it has
    no such file there."""
    process = subprocess.run(["git", "show", "%s:tools/check_pr.py" % revision], capture_output=True,
                             text=True, check=False)
    return prefixes_in(process.stdout) if process.returncode == 0 else {}


def exists_at(revision, path):
    """``path`` is a file in git at ``revision``."""
    return subprocess.run(["git", "cat-file", "-e", "%s:%s" % (revision, path)], capture_output=True,
                          check=False).returncode == 0


def _is_heading(line, heading):
    """``line`` is ``heading`` as GitHub renders it: at most three spaces before it, any run of
    spaces after the hashes, optional closing hashes."""
    hashes, title = heading.split(" ", 1)
    return re.fullmatch(r" {0,3}%s +%s *(?:#+ *)?" % (re.escape(hashes), re.escape(title)),
                        line.rstrip()) is not None


def section(body, heading=HEADING):
    """The text under ``heading`` up to the next heading of level 1 or 2, HTML comments and fenced
    code left out of both; None without it."""
    text = FENCE.sub("", COMMENT.sub("", (body or "").replace("\r\n", "\n")))
    lines = text.split("\n")
    for index, line in enumerate(lines):
        if _is_heading(line, heading):
            rest = []
            for following in lines[index + 1:]:
                if NEXT_HEADING.match(following):
                    break
                rest.append(following)
            return "\n".join(rest).strip()
    return None


def _filled(text):
    return text is not None and any(re.search(r"[A-Za-z0-9]", line) and not line.lstrip().startswith("#")
                                    for line in text.split("\n"))


def _shown(paths):
    return ", ".join(paths[:5]) + (" and %d more" % (len(paths) - 5) if len(paths) > 5 else "")


def valid_doc_map(doc_map):
    """The doc map when it has the doc_map/1 shape; ValueError otherwise."""
    entries = doc_map.get("entries") if isinstance(doc_map, dict) else None
    if not isinstance(entries, list) or not all(
            isinstance(entry, dict) and isinstance(entry.get("sources"), list)
            and isinstance(entry.get("docs"), list) for entry in entries):
        raise ValueError("%s needs a list 'entries' of objects with lists 'sources' and 'docs'" % DOC_MAP)
    return doc_map


def load_doc_map(root=ROOT):
    with open(os.path.join(root, DOC_MAP), encoding="utf-8") as handle:
        return valid_doc_map(json.load(handle))


def base_doc_map(revision):
    """The doc map as it stands at ``revision``, or None when it has none there."""
    process = subprocess.run(["git", "show", "%s:%s" % (revision, DOC_MAP)], capture_output=True,
                             text=True, check=False)
    return valid_doc_map(json.loads(process.stdout)) if process.returncode == 0 else None


def merged(*maps):
    """One doc map holding the entries of every given map."""
    return {"schema": "doc_map/1", "entries": [entry for doc_map in maps if doc_map
                                               for entry in doc_map["entries"]]}


def mapped_docs(files, doc_map):
    """{document: [the changed files that map to it]} for every document the doc map names."""
    docs = {}
    for entry in doc_map["entries"]:
        hits = sorted(path for path in files if any(fnmatch.fnmatchcase(path, pattern)
                                                     for pattern in entry["sources"]))
        for doc in entry["docs"] if hits else ():
            docs.setdefault(doc, set()).update(hits)
    return {doc: sorted(sources) for doc, sources in docs.items()}


def check(files, body, doc_map=None, reviewed_prefixes=REVIEWED, cold_prefixes=COLD_READ,
          releases=(RELEASES,)):
    """Problems of one pull request; empty means every rule holds."""
    problems, files = [], list(files)
    reviewed, cold = needs_review(files, reviewed_prefixes), needs_cold_read(files, cold_prefixes)
    release = sorted(path for path in files if path in releases)
    if release:
        # A milestone release (rule 6): both reviews, whatever else the PR changes.
        reviewed, cold = sorted(set(reviewed) | set(release)), sorted(set(cold) | set(release))
    for paths, heading, why in ((reviewed, HEADING, "independent review"),
                                (cold, COLD_HEADING, "cold read")):
        if not paths:
            continue
        text = section(body, heading)
        if text is None:
            problems.append("the PR changes %s, but its body has no '%s' section (AGENTS.md, "
                            "How we work: the %s)" % (_shown(paths), heading, why))
        elif not _filled(text):
            problems.append("the '%s' section of the PR body is empty" % heading)
    if (reviewed or cold) and "docs/LESSONS.md" not in files:
        problems.append("the PR records a review or a cold read but does not change docs/LESSONS.md "
                        "(each gets a row there)")
    if "HANDOFF.md" not in files and not _filled(section(body, HANDOFF_HEADING)):
        problems.append("the PR does not change HANDOFF.md and its body has no '%s' section with "
                        "the reason" % HANDOFF_HEADING)
    if doc_map is not None:
        unchanged = set()
        for line in (section(body, DOCS_HEADING) or "").split("\n"):
            match = DOC_LINE.match(line)
            if match:
                unchanged.add(match.group(1))
        for doc, sources in sorted(mapped_docs(files, doc_map).items()):
            if doc not in files and doc not in unchanged:
                problems.append("%s describes %s: change it, or list it under '%s' as "
                                "\"- `%s`: why\"" % (doc, _shown(sources), DOCS_HEADING, doc))
    return problems


def changed_files(*revisions):
    """The files git lists as changed between ``revisions``, every path whole; None after a git
    error (reported on stderr)."""
    process = subprocess.run(["git", "diff", "--name-only", "--no-renames", "-z", *revisions],
                             capture_output=True, text=True, check=False)
    if process.returncode != 0:
        print("pr check: error: git diff: %s" % process.stderr.strip(), file=sys.stderr)
        return None
    return [path for path in process.stdout.split("\0") if path]


USAGE = "usage: python3 tools/check_pr.py [--body-file BODY.md (--base REF | --files PATH...)]"


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] in (["-h"], ["--help"]):
        print(__doc__.strip())
        return 0
    if args:
        by_base = len(args) == 4 and args[2] == "--base"
        if len(args) < 3 or args[0] != "--body-file" or args[2] not in ("--files", "--base") or \
                args[2] == "--base" and not by_base:
            print(USAGE, file=sys.stderr)
            return 2
        try:
            with open(args[1], encoding="utf-8") as handle:
                body = handle.read()
        except OSError as error:
            print("pr check: error: %s" % error, file=sys.stderr)
            return 2
        files = changed_files(args[3] + "...HEAD") if by_base else args[3:]
        base = args[3] if by_base else None
    else:
        if "PR_BODY" not in os.environ:
            print("pr check: error: PR_BODY is not set (run it in a pull request's CI job, or "
                  "pass --body-file and --base or --files)", file=sys.stderr)
            return 2
        body = os.environ["PR_BODY"]
        files = changed_files("HEAD^1", "HEAD")
        base = "HEAD^1"
    if files is None:
        return 2
    try:
        doc_map = load_doc_map(os.getcwd() if os.path.isfile(DOC_MAP) else ROOT)
        if base is not None:
            doc_map = merged(doc_map, base_doc_map(base))
    except (OSError, ValueError) as error:
        print("pr check: error: %s: %s" % (DOC_MAP, error), file=sys.stderr)
        return 2
    reviewed, cold, releases = set(REVIEWED), set(COLD_READ), {RELEASES}
    if base is not None:
        try:
            prefixes = base_prefixes(base)
        except SyntaxError as error:
            print("pr check: error: the base branch's tools/check_pr.py: %s" % error, file=sys.stderr)
            return 2
        reviewed.update(prefixes.get("REVIEWED", ()))
        cold.update(prefixes.get("COLD_READ", ()))
        releases.update([prefixes["RELEASES"]] if "RELEASES" in prefixes else [])
        # Creating the releases file releases nothing; changing it does.
        releases = {path for path in releases if exists_at(base, path)}
    problems = check(files, body, doc_map, sorted(reviewed), sorted(cold), sorted(releases))
    for problem in problems:
        print("pr check: FAILED: %s" % problem, file=sys.stderr)
    if problems:
        return 1
    print("pr check: ok (%d file(s) changed, every rule holds)" % len(files))
    return 0


if __name__ == "__main__":
    sys.exit(main())
