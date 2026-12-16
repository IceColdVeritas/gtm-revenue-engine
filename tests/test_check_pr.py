"""The CI check of every pull request (tools/check_pr.py).

Copied from docs-agent (IceColdVeritas/doc-ai), where one agent built and tested changes alone
and rules on reviews, cold reads, HANDOFF.md and LESSONS.md were held by nothing but discipline.
The check holds them, and docs/doc_map.json names the documents each kind of file is described in.
The paths below follow REVIEWED, MILESTONE and RELEASES as this project sets them for the lean
track (owner, 2026-12-16): tools/ needs a review per PR, src/, tests/ and prompts/ only in a
milestone release, which changes docs/releases.md.
"""

import os
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import check_pr  # noqa: E402

SCRIPT = os.path.join(ROOT, "tools", "check_pr.py")
BODY = ("## Summary\n\nA change.\n\n## Independent review\n\nA fresh agent found 2 points; both fixed.\n\n"
        "## Cold read\n\n3 points, all pinned.\n\n## Tests\n\nok\n")
RECORDS = ["HANDOFF.md", "docs/LESSONS.md"]


def read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as handle:
        return handle.read()


def repo_with_empty_map(repo):
    """A git repository whose doc map names no document, so only rules 1 to 4 apply."""
    git = lambda *args: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
                                       cwd=repo, check=True, capture_output=True)
    os.makedirs(os.path.join(repo, "docs"))
    with open(os.path.join(repo, check_pr.DOC_MAP), "w", encoding="utf-8") as handle:
        handle.write('{"schema": "doc_map/1", "entries": []}\n')
    return git


class CheckPrTest(unittest.TestCase):
    def test_a_code_change_needs_the_review_section(self):
        self.assertEqual([], check_pr.check(["src/app.py"] + RECORDS, BODY))
        for folder in check_pr.REVIEWED:
            problems = check_pr.check([folder + "x.py"] + RECORDS, "## Summary\n\nNo review.\n")
            self.assertEqual(1, len(problems), folder)
            self.assertIn("no '## Independent review' section", problems[0])

    def test_product_code_tests_and_prompts_wait_for_the_milestone_review(self):
        # Lean track (owner, 2026-12-16): one review per milestone, not per PR.
        for folder in check_pr.MILESTONE:
            self.assertEqual([], check_pr.check([folder + "x.py", "HANDOFF.md"], "## Summary\n"), folder)
            self.assertFalse(check_pr.needs_review([folder + "x.py"]), folder)
        self.assertEqual(["tests/acceptance/test_funnel.py"],
                         check_pr.needs_review(["tests/acceptance/test_funnel.py", "tests/test_funnel.py"]))

    def test_a_milestone_release_needs_the_review_and_the_cold_read(self):
        release = [check_pr.RELEASES] + RECORDS
        self.assertEqual([], check_pr.check(release, BODY))
        self.assertEqual([], check_pr.check(release + ["src/app.py", "prompts/main.md"], BODY))
        problems = check_pr.check(release, "## Summary\n\nv1.\n")
        self.assertEqual(2, len(problems), problems)
        self.assertIn("no '## Independent review' section", problems[0])
        self.assertIn("no '## Cold read' section", problems[1])
        only_review = "## Independent review\n\n2 points, fixed.\n"
        self.assertIn("no '## Cold read' section", check_pr.check(release, only_review)[0])
        self.assertIn("'## Cold read' section of the PR body is empty",
                      check_pr.check(release, only_review + "## Cold read\n\n## Tests\n")[0])
        self.assertIn("does not change docs/LESSONS.md",
                      check_pr.check([check_pr.RELEASES, "HANDOFF.md"], BODY)[0])
        # Only that file marks a release: a file of the same name elsewhere does not.
        self.assertEqual([], check_pr.check(["docs/old/releases.md", "HANDOFF.md"], "## Summary\n"))

    def test_every_pr_changes_handoff_or_says_why(self):
        self.assertIn("does not change HANDOFF.md", check_pr.check(["README.md"], "## Summary\n")[0])
        self.assertEqual([], check_pr.check(["README.md"], "## Handoff unchanged\n\nA typo only.\n"))
        self.assertTrue(check_pr.check(["README.md"], "## Handoff unchanged\n\n<!-- why -->\n"))
        self.assertEqual([], check_pr.check(["README.md", "HANDOFF.md"], ""))

    def test_a_review_or_a_cold_read_needs_its_lessons_row(self):
        for path in ("tools/x.py", check_pr.RELEASES):
            problems = check_pr.check([path, "HANDOFF.md"], BODY)
            self.assertEqual(1, len(problems), path)
            self.assertIn("does not change docs/LESSONS.md", problems[0])

    def test_each_mapped_document_is_changed_or_named_unchanged_with_a_reason(self):
        # A fixed map, so a new entry in docs/doc_map.json does not change this test.
        doc_map = {"schema": "doc_map/1", "entries": [
            {"sources": ["src/app.py"], "docs": ["prompts/main.md", "AGENTS.md", "README.md", "docs/ARCHITECTURE.md"]},
            {"sources": ["src/*.py"], "docs": ["README.md", "docs/ARCHITECTURE.md"]},
            {"sources": ["tools/*"], "docs": ["AGENTS.md"]}]}
        files = ["src/app.py", "README.md"] + RECORDS
        problems = check_pr.check(files, BODY, doc_map)
        self.assertEqual(["AGENTS.md", "docs/ARCHITECTURE.md", "prompts/main.md"],
                         sorted(problem.split(" ")[0] for problem in problems))
        body = BODY + ("\n## Docs unchanged\n\n- `prompts/main.md`: no step changed\n"
                       "- `AGENTS.md`: the commands stay\n- docs/ARCHITECTURE.md: same flow\n")
        self.assertEqual([], check_pr.check(files, body, doc_map))
        no_reason = body.replace("the commands stay", "")
        self.assertEqual(["AGENTS.md"], [p.split(" ")[0] for p in check_pr.check(files, no_reason, doc_map)])
        self.assertEqual({"AGENTS.md": ["tools/x.py"]}, check_pr.mapped_docs(["tools/x.py"], doc_map))
        self.assertEqual({}, check_pr.mapped_docs(["docs/LESSONS.md", "HANDOFF.md"], doc_map))

    def test_an_empty_or_misplaced_section_fails(self):
        empty = "## Independent review\n\n## Tests\n\nok\n"
        self.assertIn("is empty", check_pr.check(["tools/a.py"] + RECORDS, empty)[0])
        self.assertIn("is empty", check_pr.check(["tools/a.py"] + RECORDS, "## Independent review\n   \n")[0])
        for body in ("### Independent review\n\npoints\n", "Independent review: done\n",
                     "## Independent reviews\n\npoints\n", None, ""):
            self.assertTrue(check_pr.check(["tools/a.py"] + RECORDS, body), repr(body))
        self.assertEqual([], check_pr.check(["tools/a.py"] + RECORDS, "## Independent review\r\n\r\npoints\r\n"))
        self.assertEqual("points\n### Point 1\ndetail",
                         check_pr.section("## Independent review\npoints\n### Point 1\ndetail\n# End\n"))

    def test_a_section_hidden_in_a_comment_or_code_or_holding_only_headings_fails(self):
        # Independent review, 2026-11-07 (docs-agent LESSONS C12, point 7).
        for body in ("<!--\n## Independent review\n\npoints\n-->\n",
                     "```\n## Independent review\n\npoints\n```\n",
                     "## Independent review\n\n<!-- fill in -->\n",
                     "## Independent review\n\n### Points\n\n## Tests\n"):
            self.assertTrue(check_pr.check(["tools/app.py"] + RECORDS, body), repr(body))
        self.assertEqual([], check_pr.check(["tools/app.py"] + RECORDS,
                                            "## Independent review\n\n### Points\n\n1. fixed\n"))

    def test_sections_are_read_as_github_renders_them(self):
        # Independent review (docs-agent LESSONS C17): an indented heading is code on GitHub, an unclosed
        # comment or fence hides the rest, and "-" is no reason.
        files = ["tools/app.py"] + RECORDS
        for body in ("    ## Independent review\n\npoints\n",
                     "## Independent review\n\n<!-- points\n",
                     "## Independent review\n\n```\npoints\n",
                     "## Independent review\n\n-\n\n## Tests\n",
                     "## Independent review\n\n ## Tests\n\nok\n"):
            self.assertTrue(check_pr.check(files, body), repr(body))
        for body in ("##  Independent review\n\npoints\n", "## Independent review ##\n\npoints\n",
                     "   ## Independent review\n\npoints\n"):
            self.assertEqual([], check_pr.check(files, body), repr(body))
        doc_map = check_pr.load_doc_map()
        for reason in ("-", ".", " "):
            body = "## Handoff unchanged\n\nx\n\n## Docs unchanged\n\n- `AGENTS.md`: %s\n" % reason
            self.assertTrue(check_pr.check(["tools/x.py", "docs/LESSONS.md"], BODY + body, doc_map), reason)

    def test_the_map_and_the_symlink_count_as_what_they_are(self):
        # Independent review (docs-agent LESSONS C17): the map configures this check. Since 2026-11-23
        # the rule texts, CLAUDE.md included, get no cold read; on the lean track prompts get theirs
        # in the milestone release.
        self.assertIn("no '## Independent review' section",
                      check_pr.check(["docs/doc_map.json"] + RECORDS, "## Cold read\n\nx\n")[0])
        self.assertEqual([], check_pr.check(["CLAUDE.md", "AGENTS.md"] + RECORDS, "## Summary\n"))
        self.assertIn("no '## Cold read' section",
                      check_pr.check([check_pr.RELEASES] + RECORDS, "## Independent review\n\nx\n")[0])

    def test_a_pr_cannot_weaken_the_map_it_is_checked_against(self):
        base = {"schema": "doc_map/1", "entries": [{"sources": ["src/*.py"], "docs": ["prompts/main.md"], "why": "x"}]}
        weakened = {"schema": "doc_map/1", "entries": []}
        files = ["src/run_check.py", "docs/doc_map.json"] + RECORDS
        self.assertEqual([], check_pr.check(files, BODY, weakened))
        problems = check_pr.check(files, BODY, check_pr.merged(weakened, base))
        self.assertEqual(["prompts/main.md"], [problem.split(" ")[0] for problem in problems])
        with self.assertRaises(ValueError):
            check_pr.valid_doc_map({"schema": "doc_map/1"})
        with tempfile.TemporaryDirectory() as repo:
            git = repo_with_empty_map(repo)
            git("init", "-q", "-b", "main")
            with open(os.path.join(repo, check_pr.DOC_MAP), "w", encoding="utf-8") as handle:
                handle.write('{"schema": "doc_map/1", "entries": [{"sources": ["src/*"], "docs": ["prompts/main.md"]}]}')
            git("add", "-A")
            git("commit", "-q", "-m", "base")
            git("switch", "-q", "-c", "feature")
            os.makedirs(os.path.join(repo, "src"))
            with open(os.path.join(repo, check_pr.DOC_MAP), "w", encoding="utf-8") as handle:
                handle.write('{"schema": "doc_map/1", "entries": []}')
            for name in ("src/run_check.py", "HANDOFF.md"):
                with open(os.path.join(repo, name), "w", encoding="utf-8") as handle:
                    handle.write("x\n")
            os.makedirs(os.path.join(repo, "docs"), exist_ok=True)
            with open(os.path.join(repo, "docs", "LESSONS.md"), "w", encoding="utf-8") as handle:
                handle.write("x\n")
            git("add", "-A")
            git("commit", "-q", "-m", "weaken the map")
            body = os.path.join(repo, "..", os.path.basename(repo) + "-weak.md")
            with open(body, "w", encoding="utf-8") as handle:
                handle.write(BODY)
            try:
                process = subprocess.run([sys.executable, SCRIPT, "--body-file", body, "--base", "main"],
                                         cwd=repo, capture_output=True, text=True)
                self.assertEqual(1, process.returncode, process.stdout + process.stderr)
                self.assertIn("prompts/main.md describes src/run_check.py", process.stderr)
                with open(os.path.join(repo, check_pr.DOC_MAP), "w", encoding="utf-8") as handle:
                    handle.write('{"schema": "doc_map/1"}')
                git("commit", "-q", "-am", "break the map")
                process = subprocess.run([sys.executable, SCRIPT, "--body-file", body, "--base", "main"],
                                         cwd=repo, capture_output=True, text=True)
                self.assertEqual(2, process.returncode, "a malformed map is an error, not a failed rule")
            finally:
                os.remove(body)

    def test_in_ci_a_rename_out_of_a_reviewed_folder_needs_the_review(self):
        # Independent review, 2026-11-07 (docs-agent LESSONS C12, point 2): git diff --name-only lists only a
        # rename's new name, and quotes unusual paths.
        with tempfile.TemporaryDirectory() as repo:
            git = repo_with_empty_map(repo)
            os.makedirs(os.path.join(repo, "tools"))
            for name in ("tools/check_a.py", "docs.md", "HANDOFF.md"):
                with open(os.path.join(repo, name), "w", encoding="utf-8") as handle:
                    handle.write("x = 1\n" * 20)
            git("init", "-q")
            git("add", "-A")
            git("commit", "-q", "-m", "base")
            run = lambda body: subprocess.run([sys.executable, SCRIPT], cwd=repo, capture_output=True, text=True,
                                              env=dict(os.environ, PR_BODY=body))
            git("mv", "tools/check_a.py", "notes_check_a.py")
            git("commit", "-q", "-m", "move a check out of the tools")
            process = run("## Handoff unchanged\n\na test\n")
            self.assertEqual(1, process.returncode, process.stdout + process.stderr)
            self.assertIn("tools/check_a.py", process.stderr)
            process = run(BODY + "\n## Handoff unchanged\n\na test\n")
            self.assertEqual(1, process.returncode)
            self.assertIn("does not change docs/LESSONS.md", process.stderr)
            with open(os.path.join(repo, "tools café.py"), "w", encoding="utf-8") as handle:
                handle.write("y = 2\n")
            os.rename(os.path.join(repo, "tools café.py"), os.path.join(repo, "tools", "café \"x\".py"))
            git("add", "-A")
            git("commit", "-q", "-m", "a path git quotes")
            self.assertEqual(1, run("## Handoff unchanged\n\nx\n").returncode)
            git("rm", "-q", "docs.md")
            git("commit", "-q", "-m", "docs only")
            process = run("## Handoff unchanged\n\nA removed note.\n")
            self.assertEqual(0, process.returncode, process.stdout + process.stderr)
            self.assertIn("every rule holds", process.stdout)

    def test_by_hand_the_branch_against_its_base_is_listed_by_git_itself(self):
        # Independent review at the V1.1 sign-off (docs-agent LESSONS C15): a shell's $(git diff ...) passed an
        # empty list after a git error, quoted unusual paths and split paths with spaces.
        with tempfile.TemporaryDirectory() as repo:
            git = repo_with_empty_map(repo)
            with open(os.path.join(repo, "README.md"), "w", encoding="utf-8") as handle:
                handle.write("base\n")
            git("init", "-q", "-b", "main")
            git("add", "-A")
            git("commit", "-q", "-m", "base")
            git("switch", "-q", "-c", "feature")
            os.makedirs(os.path.join(repo, "tools"))
            os.makedirs(os.path.join(repo, "docs"), exist_ok=True)
            for name in ("tools/café \"x\".py", "HANDOFF.md", "docs/LESSONS.md"):
                with open(os.path.join(repo, name), "w", encoding="utf-8") as handle:
                    handle.write("y = 2\n")
            git("add", "-A")
            git("commit", "-q", "-m", "a path git quotes, with a space")
            body = os.path.join(repo, "..", os.path.basename(repo) + "-body.md")
            with open(body, "w", encoding="utf-8") as handle:
                handle.write("## Summary\n\nNo review.\n")
            try:
                run = lambda base: subprocess.run([sys.executable, SCRIPT, "--body-file", body, "--base", base],
                                                  cwd=repo, capture_output=True, text=True)
                process = run("main")
                self.assertEqual(1, process.returncode, process.stdout + process.stderr)
                self.assertIn("tools/café \"x\".py", process.stderr)
                process = run("no-such-branch")
                self.assertEqual(2, process.returncode, "a git error is no pass")
                self.assertIn("git diff", process.stderr)
                with open(body, "w", encoding="utf-8") as handle:
                    handle.write(BODY)
                process = run("main")
                self.assertEqual(0, process.returncode, process.stdout + process.stderr)
                self.assertEqual(2, subprocess.run([sys.executable, SCRIPT, "--body-file", body, "--base"],
                                                   cwd=repo, capture_output=True).returncode)
            finally:
                os.remove(body)

    def test_docs_alone_need_no_review_or_cold_read(self):
        self.assertEqual([], check_pr.check(
            ["docs/LESSONS.md", "HANDOFF.md", "README.md", "docs/roadmap.md", "srcutils/x.py",
             "my-tests/x.py", "agents/x.md"], ""))

    def test_the_command_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            body = os.path.join(tmp, "body.md")
            with open(body, "w", encoding="utf-8") as handle:
                handle.write("## Summary\n\nNo review.\n")
            run = lambda *files: subprocess.run([sys.executable, SCRIPT, "--body-file", body, "--files", *files],
                                                capture_output=True, text=True, cwd=ROOT)
            self.assertEqual(1, run("tools/app.py", *RECORDS).returncode)
            self.assertEqual(0, run("docs/LESSONS.md", "HANDOFF.md").returncode)
            process = subprocess.run([sys.executable, SCRIPT], capture_output=True, text=True,
                                     env={key: value for key, value in os.environ.items() if key != "PR_BODY"})
            self.assertEqual(2, process.returncode, "outside CI without PR_BODY")
            self.assertEqual(2, subprocess.run([sys.executable, SCRIPT, "--files", "a"],
                                               capture_output=True).returncode)

    def test_ci_runs_it_on_every_pull_request(self):
        workflow = read(".github/workflows/tests.yml")
        self.assertIn("fetch-depth: 2", workflow, "HEAD^1 must exist for git diff")
        self.assertRegex(workflow, r"if: github\.event_name == 'pull_request'\n\s+env:\n\s+"
                                   r"PR_BODY: \$\{\{ github\.event\.pull_request\.body \}\}\n\s+"
                                   r"run: python3 tools/check_pr\.py\n")

    def test_agents_md_names_the_same_folders_and_headings(self):
        text = read("AGENTS.md")
        between = lambda part, start, end: " ".join(part.split()).split(start, 1)[1].split(end, 1)[0]
        spans = lambda part: sorted(re.findall(r"`([^`]+)`", part))
        rule = next(part for part in text.split("\n- ") if part.startswith("Independent review:"))
        self.assertEqual(sorted(check_pr.REVIEWED), spans(between(rule, "that changes ", " is opened")))
        procedure = text.split("### Opening a pull request")[1].split("\n## ")[0]
        self.assertIn("tools/check_pr.py", procedure)
        for heading in (check_pr.HEADING, check_pr.COLD_HEADING, check_pr.HANDOFF_HEADING, check_pr.DOCS_HEADING):
            self.assertIn("`%s`" % heading, procedure, heading)
        # The documents first (step 2), then the review of the diff as it then stands (step 3), so
        # a document changed for the map is reviewed too (LESSONS T2, point 3).
        self.assertLess(procedure.index("\n2. For each document"), procedure.index("\n3. When the PR changes"))
        step = procedure.split("\n3. ")[1].split("\n4. ")[0]
        self.assertIn("`REVIEWED`", between(step, "When the PR changes ", ": the independent review"))
        self.assertEqual([check_pr.RELEASES], spans(between(step, "When it changes ", ": the milestone review")))
        self.assertFalse(check_pr.COLD_READ, "the lean track has no cold read per PR")
        milestone = next(part for part in text.split("\n- ") if part.startswith("Milestone review:"))
        self.assertEqual(sorted(check_pr.MILESTONE), spans(between(milestone, "Files under ", " get no review")))
        self.assertIn("`%s`" % check_pr.RELEASES, milestone)
        self.assertIn("`%s`" % check_pr.DOC_MAP, procedure)

    def test_the_lists_are_read_whatever_the_folder_names(self):
        # Independent review (LESSONS T1, point 4): hyphens, digits and capitals failed the test above.
        source = 'REVIEWED = ("web-app/", "Src2/", "role_prompts/x.md")\nCOLD_READ = ("role-prompts/",)\n'
        self.assertEqual({"REVIEWED": ("web-app/", "Src2/", "role_prompts/x.md"), "COLD_READ": ("role-prompts/",)},
                         check_pr.prefixes_in(source))
        self.assertEqual({}, check_pr.prefixes_in("REVIEWED = make()\nCOLD_READ = [1]\n"))
        self.assertEqual({"RELEASES": "docs/r.md"}, check_pr.prefixes_in('RELEASES = "docs/r.md"\n'))
        self.assertEqual({}, check_pr.prefixes_in('RELEASES = ("docs/r.md",)\nREVIEWED = "tools/"\n'))
        self.assertEqual(["web-app/a.py"], check_pr.needs_review(["web-app/a.py", "web/a.py"], ("web-app/",)))

    def test_the_pr_that_creates_the_releases_file_is_no_release(self):
        # Independent review (LESSONS C2, point 1): the PR that added docs/releases.md failed rule 6.
        with tempfile.TemporaryDirectory() as repo:
            git = repo_with_empty_map(repo)
            git("init", "-q", "-b", "main")
            git("add", "-A")
            git("commit", "-q", "-m", "base")
            git("switch", "-q", "-c", "feature")
            for name, text in ((check_pr.RELEASES, "None yet.\n"), ("HANDOFF.md", "x\n")):
                with open(os.path.join(repo, name), "w", encoding="utf-8") as handle:
                    handle.write(text)
            git("add", "-A")
            git("commit", "-q", "-m", "create the releases file")
            body = os.path.join(repo, "..", os.path.basename(repo) + "-create.md")
            with open(body, "w", encoding="utf-8") as handle:
                handle.write("## Summary\n\nNo release.\n")
            try:
                run = lambda base: subprocess.run([sys.executable, SCRIPT, "--body-file", body, "--base", base],
                                                  cwd=repo, capture_output=True, text=True)
                process = run("main")
                self.assertEqual(0, process.returncode, process.stdout + process.stderr)
                git("switch", "-q", "-c", "release", "feature")
                with open(os.path.join(repo, check_pr.RELEASES), "a", encoding="utf-8") as handle:
                    handle.write("- v1, 2026-12-30, abc1234\n")
                git("commit", "-q", "-am", "release v1")
                process = run("feature")
                self.assertEqual(1, process.returncode, process.stdout + process.stderr)
                self.assertIn("no '## Cold read' section", process.stderr)
            finally:
                os.remove(body)

    def test_a_pr_cannot_weaken_the_lists_it_is_checked_against(self):
        # Independent review (LESSONS T1, point 10): a PR that dropped tools/ from REVIEWED in its
        # own check_pr.py needed no review for its change to tools/.
        with tempfile.TemporaryDirectory() as repo:
            git = repo_with_empty_map(repo)
            os.makedirs(os.path.join(repo, "tools"))
            with open(SCRIPT, encoding="utf-8") as handle:
                script = handle.read()
            copy = os.path.join(repo, "tools", "check_pr.py")
            with open(copy, "w", encoding="utf-8") as handle:
                handle.write(script)
            with open(os.path.join(repo, check_pr.RELEASES), "w", encoding="utf-8") as handle:
                handle.write("None yet.\n")
            git("init", "-q", "-b", "main")
            git("add", "-A")
            git("commit", "-q", "-m", "base")
            git("switch", "-q", "-c", "feature")
            weakened = re.sub(r"(?ms)^REVIEWED = \(.*?\)$", 'REVIEWED = ("src/",)', script)
            weakened = re.sub(r"(?m)^RELEASES = .*$", 'RELEASES = "docs/none.md"', weakened)
            with open(copy, "w", encoding="utf-8") as handle:
                handle.write(weakened)
            os.makedirs(os.path.join(repo, "docs"), exist_ok=True)
            for name in ("HANDOFF.md", check_pr.RELEASES, "docs/LESSONS.md"):
                with open(os.path.join(repo, name), "w", encoding="utf-8") as handle:
                    handle.write("x\n")
            git("add", "-A")
            git("commit", "-q", "-m", "weaken the lists")
            body = os.path.join(repo, "..", os.path.basename(repo) + "-lists.md")
            with open(body, "w", encoding="utf-8") as handle:
                handle.write("## Summary\n\nNo review.\n")
            try:
                run = lambda: subprocess.run([sys.executable, copy, "--body-file", body, "--base", "main"],
                                             cwd=repo, capture_output=True, text=True)
                process = run()
                self.assertEqual(1, process.returncode, process.stdout + process.stderr)
                self.assertIn("tools/check_pr.py", process.stderr)
                self.assertIn("no '## Independent review' section", process.stderr)
                self.assertIn(check_pr.RELEASES, process.stderr)
                self.assertIn("no '## Cold read' section", process.stderr)
                with open(body, "w", encoding="utf-8") as handle:
                    handle.write(BODY)
                process = run()
                self.assertEqual(0, process.returncode, process.stdout + process.stderr)
            finally:
                os.remove(body)

if __name__ == "__main__":
    unittest.main()
