#!/usr/bin/env python3
"""CI check of every push to main: main changes only through merged pull requests.

GitHub offers no branch protection for this private repository on its plan, so a commit can reach
main without a pull request (AGENTS.md, Guards). This check cannot stop that; it fails, and
GitHub emails the owner, when a push to main

- was forced (main was rewound or rewritten), or
- does not move main forward from where it was (the compare is not "ahead"), or
- brings any commit that no pull request merged into main contains.

One push passes without a pull request: the one that creates main with a root commit (no parent),
as GitHub does when it makes a project's repository from the template. Nothing was on main yet.

A merge the owner makes in GitHub starts a push run, and its commits all belong to the merged pull
request.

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
    into_main, missing = set(), []
    for sha in commits:
        pulls = api("repos/%s/commits/%s/pulls" % (repo, sha))
        numbers = {pull["number"] for pull in pulls if pull.get("merged_at") and pull["base"]["ref"] == "main"}
        into_main |= numbers
        if not numbers:
            missing.append(sha)
    if missing:
        # A stacked pull request: GitHub names only the one into the feature branch for its
        # commits, but the pull request that brought that branch into main lists them.
        contained = set()
        for number in into_main:
            contained |= pull_commits(repo, number, api)
        missing = [sha for sha in missing if sha not in contained]
    return ["%s reached main without a merged pull request" % sha[:12] for sha in missing]


def pull_commits(repo, number, api):
    """The commits of one pull request (GitHub lists at most 250, 100 a page)."""
    found = set()
    for page in (1, 2, 3):
        listed = api("repos/%s/pulls/%d/commits?per_page=100&page=%d" % (repo, number, page))
        found |= {commit["sha"] for commit in listed}
        if len(listed) < 100:
            break
    return found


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
        print("main check: FAILED: %s (AGENTS.md, Guards)" % problem, file=sys.stderr)
    if problems:
        return 1
    print("main check: ok (every commit of the push came through a merged pull request)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
