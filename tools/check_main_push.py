#!/usr/bin/env python3
"""CI check of every push to main: main changes only through merged pull requests.

GitHub offers no branch protection for this private repository on its plan, so a commit can reach
main without a pull request (AGENTS.md, How we work). This check cannot stop that; it fails, and
GitHub emails the owner, when a push to main

- was forced (main was rewound or rewritten), or
- does not move main forward from where it was (the compare is not "ahead"), or
- brings any commit that no merged pull request contains.

One push passes without a pull request: the one that creates main with a root commit (no parent),
as GitHub does when it makes a project's repository from the template. Nothing was on main yet.

A merge by the automerge job starts no push run; a merge the owner makes in GitHub does, and its
commits all belong to the merged pull request.

    BEFORE=<sha> AFTER=<sha> FORCED=true|false REPO=<owner/name> python3 tools/check_main_push.py

It reads GitHub through ``gh api`` (GH_TOKEN in CI). Exit codes: 0 the push is clean, 1 it is not,
2 usage or API error. Standard library only.
"""

import json
import os
import subprocess
import sys

ZERO = "0" * 40


def gh_api(path):
    """GitHub's answer to ``path`` as parsed JSON; RuntimeError on failure."""
    process = subprocess.run(["gh", "api", path], capture_output=True, text=True, check=False)
    if process.returncode != 0:
        raise RuntimeError("gh api %s: %s" % (path, process.stderr.strip()))
    return json.loads(process.stdout)


def check(before, after, forced, repo, api=gh_api):
    """Problems of one push to main; empty means every commit came through a merged PR."""
    if forced:
        return ["the push to main was forced: main was rewound or rewritten"]
    if before and before != ZERO:
        compare = api("repos/%s/compare/%s...%s" % (repo, before, after))
        if compare.get("status") != "ahead":
            return ["the push does not move main forward from %s (compare status %r)"
                    % (before[:12], compare.get("status"))]
        commits = [commit["sha"] for commit in compare.get("commits", [])]
        if compare.get("total_commits", len(commits)) > len(commits):
            commits.append(after)
    else:
        if not api("repos/%s/commits/%s" % (repo, after)).get("parents"):
            return []  # main created with a root commit: a new repository
        commits = [after]
    problems = []
    for sha in commits:
        pulls = api("repos/%s/commits/%s/pulls" % (repo, sha))
        if not any(pull.get("merged_at") for pull in pulls):
            problems.append("%s reached main without a merged pull request" % sha[:12])
    return problems


def main():
    try:
        before, after, repo = os.environ["BEFORE"], os.environ["AFTER"], os.environ["REPO"]
    except KeyError as error:
        print("main check: error: %s is not set" % error, file=sys.stderr)
        return 2
    try:
        problems = check(before, after, os.environ.get("FORCED", "false") == "true", repo)
    except (RuntimeError, json.JSONDecodeError, KeyError) as error:
        print("main check: error: %s" % error, file=sys.stderr)
        return 2
    for problem in problems:
        print("main check: FAILED: %s (AGENTS.md, How we work)" % problem, file=sys.stderr)
    if problems:
        return 1
    print("main check: ok (every commit of the push came through a merged pull request)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
