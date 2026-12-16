"""The CI workflow merges only green, labelled pull requests (AGENTS.md, "Merging").

CI merges a pull request that carries the label automerge once the tests job passes; without the
label the owner merges, and agents never add it unless the charter records the owner's
permission. These checks read the workflow as text: a merge must never run before or without a
green tests job, for a branch from another repository, after the label was removed, or for a
commit other than the tested one.
"""

import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKFLOW = os.path.join(ROOT, ".github", "workflows", "tests.yml")


def job(text, name):
    """The block of one job: from its key to the next job key at the same indent."""
    match = re.search(r"^  %s:\n(.*?)(?=^  [A-Za-z_-]+:\n|\Z)" % re.escape(name), text, re.S | re.M)
    if match is None:
        raise AssertionError("job %r not found in %s" % (name, WORKFLOW))
    return match.group(1)


class CiWorkflowTest(unittest.TestCase):
    def setUp(self):
        with open(WORKFLOW, encoding="utf-8") as handle:
            self.text = handle.read()

    def test_tests_job_runs_the_secret_scan_and_every_suite(self):
        tests = job(self.text, "tests")
        self.assertIn("python3 tools/precommit_scan.py", tests)
        self.assertIn("./tools/run_all.sh", tests)
        self.assertIn("python3 tools/check_pr.py", tests)

    def test_one_run_per_push_and_never_a_cancelled_one(self):
        # A "labeled" trigger started a second run for every PR opened with its label, which
        # cancelled the first; GitHub emailed the owner about each cancelled run (2026-11-06).
        types = re.search(r"pull_request:\n\s+types: \[([^\]]*)\]", self.text).group(1)
        self.assertEqual(["opened", "synchronize", "reopened"], [t.strip() for t in types.split(",")])
        self.assertIn("cancel-in-progress: false", self.text)
        self.assertNotIn("cancel-in-progress: true", self.text)

    def test_automerge_needs_a_green_tests_job_and_the_label(self):
        merge = job(self.text, "automerge")
        self.assertRegex(merge, r"(?m)^    needs: tests$", "the merge must wait for the tests job")
        self.assertIn("github.event_name == 'pull_request'", merge)
        self.assertIn("github.event.pull_request.head.repo.full_name == github.repository", merge)
        # The label is read from GitHub when the tests pass: the event may predate the label.
        self.assertIn("gh pr view \"$PR_URL\" --json labels", merge)
        self.assertNotIn("github.event.pull_request.labels", merge)
        self.assertNotIn("always()", merge, "a merge must never run after a failed tests job")

    def test_automerge_rechecks_the_label_and_merges_only_the_tested_commit(self):
        merge = job(self.text, "automerge")
        self.assertIn("grep -qx automerge", merge)
        self.assertIn('--match-head-commit "$HEAD_SHA"', merge)
        self.assertIn("HEAD_SHA: ${{ github.event.pull_request.head.sha }}", merge)
        self.assertIn("contents: write", merge)

    def test_only_the_merge_job_may_write(self):
        top = self.text.split("\njobs:", 1)[0]
        self.assertIn("contents: read", top)
        self.assertNotIn("write", job(self.text, "tests"))


if __name__ == "__main__":
    unittest.main()
