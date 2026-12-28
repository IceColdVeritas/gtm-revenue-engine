"""The CI check of every push to main (tools/check_main_push.py; docs-agent LESSONS C16, C17).

GitHub offers no branch protection for this private repository on its plan. The first version of
the main-guard job checked only the pushed head commit: a forced push back to an older merged
commit passed, and so did a direct commit hidden under a later one. These tests drive the check
with a stand-in for GitHub's API.
"""

import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import check_main_push

REPO = "owner/repo"
A, B, C, D = ("a" * 40, "b" * 40, "c" * 40, "d" * 40)


def api(compare, merged, roots=(), base="main"):
    """A stand-in for gh api: ``compare`` answers the compare call, ``merged`` lists the commits
    a pull request merged into ``base`` contains, ``roots`` the commits without a parent."""
    def answer(path):
        if "/pulls/1/commits" in path:
            return [{"sha": sha} for sha in sorted(merged)]
        if "/compare/" in path:
            return compare
        sha = path.split("/commits/")[1].split("/")[0]
        if not path.endswith("/pulls"):
            return {"sha": sha, "parents": [] if sha in roots else [{"sha": A}]}
        return [{"number": 1, "merged_at": "2026-11-07T00:00:00Z", "base": {"ref": base}}] if sha in merged else []
    return answer


class CheckMainPushTest(unittest.TestCase):
    def test_a_merged_pull_request_passes(self):
        compare = {"status": "ahead", "total_commits": 2, "commits": [{"sha": B}, {"sha": C}]}
        self.assertEqual([], check_main_push.check(A, C, False, REPO, api(compare, {B, C})))

    def test_a_pull_request_merged_into_another_branch_does_not_count(self):
        compare = {"status": "ahead", "total_commits": 1, "commits": [{"sha": B}]}
        problems = check_main_push.check(A, B, False, REPO, api(compare, {B}, base="some-feature"))
        self.assertEqual(["%s reached main without a merged pull request" % B[:12]], problems)

    def test_a_stacked_pull_request_passes_through_the_one_into_main(self):
        # Review C26: for B, GitHub names only pull request 1 into a feature branch; the merge
        # commit C names pull request 2 into main, whose commit list holds B but not D.
        def stacked(path):
            if "/compare/" in path:
                return {"status": "ahead", "total_commits": 3, "commits": [{"sha": B}, {"sha": D}, {"sha": C}]}
            if "/pulls/2/commits" in path:
                return [{"sha": B}]
            number, base = (2, "main") if "/commits/%s/" % C in path else (1, "some-feature")
            return [{"number": number, "merged_at": "2026-12-28T00:00:00Z", "base": {"ref": base}}]
        problems = check_main_push.check(A, C, False, REPO, stacked)
        self.assertEqual(["%s reached main without a merged pull request" % D[:12]], problems)

    def test_a_forced_push_fails_even_to_a_merged_commit(self):
        problems = check_main_push.check(A, B, True, REPO, api({"status": "ahead", "commits": []}, {B}))
        self.assertIn("forced", problems[0])

    def test_a_push_that_does_not_move_main_forward_fails(self):
        for status in ("behind", "diverged", "identical"):
            problems = check_main_push.check(A, B, False, REPO, api({"status": status, "commits": []}, {B}))
            self.assertIn("does not move main forward", problems[0], status)

    def test_every_commit_of_the_push_is_checked_not_only_the_head(self):
        compare = {"status": "ahead", "total_commits": 3, "commits": [{"sha": B}, {"sha": C}, {"sha": D}]}
        problems = check_main_push.check(A, D, False, REPO, api(compare, {B, D}))
        self.assertEqual(["%s reached main without a merged pull request" % C[:12]], problems)

    def test_a_long_push_still_checks_its_head(self):
        compare = {"status": "ahead", "total_commits": 300, "commits": [{"sha": B}]}
        problems = check_main_push.check(A, D, False, REPO, api(compare, {B}))
        self.assertEqual(["%s reached main without a merged pull request" % D[:12]], problems)

    def test_a_first_push_checks_its_commit(self):
        self.assertEqual([], check_main_push.check(check_main_push.ZERO, B, False, REPO, api({}, {B})))
        self.assertTrue(check_main_push.check("", B, False, REPO, api({}, set())))

    def test_the_root_commit_of_a_new_repository_passes(self):
        # Independent review (template LESSONS T1, point 1): GitHub makes a project's repository from the
        # template with one root commit on main and no pull request; the guard failed on it.
        self.assertEqual([], check_main_push.check(check_main_push.ZERO, B, False, REPO, api({}, set(), {B})))
        self.assertEqual([], check_main_push.check("", B, False, REPO, api({}, set(), {B})))
        # Only when main is created: a root commit pushed onto an existing main is checked.
        compare = {"status": "ahead", "total_commits": 1, "commits": [{"sha": B}]}
        self.assertTrue(check_main_push.check(A, B, False, REPO, api(compare, set(), {B})))
        self.assertIn("forced", check_main_push.check(check_main_push.ZERO, B, True, REPO, api({}, set(), {B}))[0])

    def test_the_command_line_needs_its_values(self):
        env = {key: value for key, value in os.environ.items() if key not in ("BEFORE", "AFTER", "REPO")}
        process = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "check_main_push.py")],
                                 capture_output=True, text=True, env=env)
        self.assertEqual(2, process.returncode)

    def test_ci_runs_it_on_every_push_to_main_in_a_group_of_its_own(self):
        with open(os.path.join(ROOT, ".github", "workflows", "tests.yml"), encoding="utf-8") as handle:
            workflow = handle.read()
        self.assertIn("run: python3 tools/check_main_push.py", workflow)
        self.assertIn("FORCED: ${{ github.event.forced }}", workflow)
        self.assertIn("BEFORE: ${{ github.event.before }}", workflow)
        self.assertIn("format('push-{0}', github.run_id)", workflow)


if __name__ == "__main__":
    unittest.main()
