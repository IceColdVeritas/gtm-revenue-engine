"""The repository's own rules, held by tests (AGENTS.md, "How we work" and "Lessons and checks").

Copied in part from docs-agent's tests/test_docs.py (IceColdVeritas/doc-ai): the CLAUDE.md
symlink, the pre-push hook, the test runner's hook check and the doc map's coverage. Added for the
template: what .gitignore keeps out, the paths the PR check may never stop covering, that the
template's documents name no model or vendor, and that a project's setup filled AGENTS.md.
"""

import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import check_pr  # noqa: E402

# Folders (and root files) whose every file docs/doc_map.json must cover. A project adds its own
# code and prompt folders here and in the map (AGENTS.md, Opening a pull request, step 2).
MAPPED_FOLDERS = ("tools", ".github", "src", "prompts", ".gitignore", "ruff.toml")
# True in agent-project-template itself; a project's setup deletes TEMPLATE.md.
IS_TEMPLATE = os.path.isfile(os.path.join(ROOT, "TEMPLATE.md"))
# The template's documents name roles, never a model or its vendor (the owner's rule). File and
# folder names that only contain a vendor's word may stand.
GENERIC_DOCUMENTS = ("README.md", "AGENTS.md", "TEMPLATE.md", "HANDOFF.md", "docs/charter.md",
                     "docs/backlog.md", "docs/designs/README.md", "docs/LESSONS.md")
ALLOWED_NAMES = re.compile(r"CLAUDE\.md|claude-ds|\.claude\b")
MODEL_NAME = re.compile(
    r"(?<![a-z0-9])(?:claude|deepseek|qwen|gemini|gemma|llama|mixtral|codestral|devstral|magistral|mistral"
    r"|minimax|openrouter|openai|anthropic|chatgpt|gpt|kimi|grok)"
    r"|(?<![a-z0-9])(?:opus|sonnet|haiku|fable|codex|copilot|glm|nova|phi-?\d|o[134](?:-mini)?|r1|4o"
    r"|command[\s-]r|google|meta|xai|cohere|microsoft|amazon|alibaba|moonshot|zhipu|nvidia|bard)"
    r"(?![a-z0-9])", re.IGNORECASE)
# What a project's setup fills (agent-project-template's TEMPLATE.md, "Set up a new project", step
# 4): every <placeholder> outside code in these files, and these placeholders inside code.
SETUP_FILES = ("AGENTS.md", "HANDOFF.md")
SETUP_IN_CODE = ("<framework commit>",)
PLACEHOLDER = re.compile(r"<[^<>`]+>")
CODE = re.compile(r"```.*?```|`[^`\n]*`", re.S)


def read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as handle:
        return handle.read()


def repository_files():
    """The files git tracks or would add (not ignored), as CI sees them once they are committed."""
    process = subprocess.run(["git", "-C", ROOT, "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                             capture_output=True, check=True)
    for path in sorted(set(os.fsdecode(entry) for entry in process.stdout.split(b"\0") if entry)):
        if os.path.lexists(os.path.join(ROOT, path)):
            yield path


def ignored(paths):
    """The paths of ``paths`` that .gitignore keeps out of git."""
    process = subprocess.run(["git", "-C", ROOT, "check-ignore", "--no-index", "--stdin"],
                             input="\n".join(paths) + "\n", capture_output=True, text=True)
    if process.returncode not in (0, 1):
        raise AssertionError("git check-ignore failed: %s" % process.stderr)
    return process.stdout.split()


class RepositoryTest(unittest.TestCase):
    def test_claude_md_is_the_symlink_to_agents_md(self):
        # A saved copy would drift from AGENTS.md, and agents would read two different rule texts.
        self.assertEqual("AGENTS.md", os.readlink(os.path.join(ROOT, "CLAUDE.md")))

    def test_the_pre_push_hook_refuses_main_only(self):
        hook = os.path.join(ROOT, "tools", "githooks", "pre-push")
        self.assertTrue(os.access(hook, os.X_OK), "the hook is executable")
        push = lambda line: subprocess.run([hook, "origin", "url"], input=line, capture_output=True, text=True)
        self.assertEqual(1, push("refs/heads/x 1 refs/heads/main 2\n").returncode)
        self.assertEqual(1, push("refs/heads/a 1 refs/heads/a 2\nrefs/heads/x 1 refs/heads/main 2\n").returncode)
        for line in ("refs/heads/x 1 refs/heads/v1/x 2\n", "refs/tags/v1 1 refs/tags/v1 2\n", ""):
            self.assertEqual(0, push(line).returncode, line)
        self.assertIn("git config core.hooksPath tools/githooks", read("AGENTS.md"))

    def test_the_test_runner_refuses_a_clone_without_the_hook(self):
        with tempfile.TemporaryDirectory() as clone:
            os.makedirs(os.path.join(clone, "tools"))
            shutil.copy(os.path.join(ROOT, "tools", "run_all.sh"), os.path.join(clone, "tools"))
            subprocess.run(["git", "init", "-q"], cwd=clone, check=True)
            env = {key: value for key, value in os.environ.items() if key != "CI"}
            process = subprocess.run(["sh", "tools/run_all.sh"], cwd=clone, capture_output=True, text=True, env=env)
            self.assertEqual(1, process.returncode)
            self.assertIn("the pre-push hook is off", process.stderr)

    def test_every_file_in_a_mapped_folder_has_its_documents_in_the_map(self):
        doc_map = json.loads(read("docs/doc_map.json"))
        patterns = [pattern for entry in doc_map["entries"] for pattern in entry["sources"]]
        uncovered = [path for path in repository_files() if path.split("/")[0] in MAPPED_FOLDERS
                     and not any(fnmatch.fnmatchcase(path, pattern) for pattern in patterns)]
        self.assertEqual([], uncovered)

    def test_the_doc_map_names_real_files(self):
        doc_map = check_pr.valid_doc_map(json.loads(read("docs/doc_map.json")))
        self.assertEqual("doc_map/1", doc_map["schema"])
        files = list(repository_files())
        for entry in doc_map["entries"]:
            self.assertTrue(entry.get("why"), entry)
            for pattern in entry["sources"]:
                self.assertTrue(any(fnmatch.fnmatchcase(path, pattern) for path in files), pattern)
            for doc in entry["docs"]:
                self.assertTrue(os.path.isfile(os.path.join(ROOT, doc)), doc)

    def test_gitignore_keeps_secrets_and_session_logs_out(self):
        # Independent review (LESSONS T1, points 7 and 8): credential files passed, and runs/ at
        # any depth hid code folders of that name.
        out = [".env", "app/.env", ".env.local", ".envrc", ".credentials.yaml", "credentials.json",
               "mcp-manager.json", ".netrc", ".npmrc", ".pypirc", "key.pem", "tls/server.key", "cert.p12",
               "cert.pfx", "id_rsa", "keys/id_ed25519", "id_ecdsa", "logs/session.jsonl",
               "logs/session.jsonl.zstd", "logs/session.jsonl.gz", "runs/r1/out.json",
               "src/__pycache__/a.cpython-311.pyc", ".DS_Store"]
        self.assertEqual(sorted(out), sorted(ignored(out)))
        kept = ["AGENTS.md", "CLAUDE.md", ".env.example", "tools/precommit_scan.py", "tools/scrub.py",
                "tools/secret_allowance.json", "docs/doc_map.json", "tests/test_repository.py",
                ".github/workflows/tests.yml", "src/app.py", "prompts/main.md", "src/runs/__init__.py",
                "src/app/runs/view.py", "id_rsa.pub", "docs/keys.md"]
        self.assertEqual([], ignored(kept))

    def test_the_file_list_is_what_git_would_commit(self):
        # Independent review (LESSONS T1, point 9): an ignored .DS_Store failed the map's coverage.
        files = list(repository_files())
        self.assertIn("AGENTS.md", files)
        self.assertIn("tools/check_pr.py", files)
        self.assertFalse([path for path in files if path.startswith(".git/") or "__pycache__" in path])
        self.assertEqual([], ignored(files))

    def test_the_pr_check_never_stops_covering_the_checks(self):
        # A project may move its code and prompts (AGENTS.md, Layout); the checks themselves, CI,
        # the map that configures the PR check and the rules file stay covered.
        # On the lean track tests/ as a whole waits for the milestone review (below); the acceptance
        # tests, anchors, and the tests of the tools keep a review per pull request (LESSONS C2,
        # point 2): every test file that exists now is a test of the tools.
        self.assertLessEqual({"tests/acceptance/", "tools/", ".github/", ".gitignore", "docs/doc_map.json",
                              "ruff.toml"}, set(check_pr.REVIEWED))
        tool_tests = {"tests/__init__.py", "tests/scanutil.py", "tests/test_check_main_push.py",
                      "tests/test_check_pr.py", "tests/test_ci_workflow.py", "tests/test_lint_setup.py",
                      "tests/test_precommit_scan.py", "tests/test_repository.py"}
        self.assertLessEqual(tool_tests, set(check_pr.REVIEWED))
        for path in tool_tests:
            self.assertTrue(os.path.isfile(os.path.join(ROOT, path)), path)
        # Lean track (owner, 2026-12-16): the product's code, tests and prompts are reviewed and
        # cold-read once per milestone, in the pull request that changes RELEASES; none drops out.
        self.assertLessEqual({"src/", "tests/", "prompts/"}, set(check_pr.MILESTONE) | set(check_pr.REVIEWED))
        self.assertTrue(check_pr.RELEASES)

    @unittest.skipUnless(IS_TEMPLATE, "only the template's documents must stay generic")
    def test_the_template_documents_name_no_model_or_vendor(self):
        for path in GENERIC_DOCUMENTS:
            text = ALLOWED_NAMES.sub("", read(path))
            self.assertEqual([], MODEL_NAME.findall(text), path)

    def test_the_placeholder_finder(self):
        text = "A <model> and `--body-file <body>` and\n```\n<code>\n```\n<two\nlines> and a -> b."
        self.assertEqual(["<model>", "<two\nlines>"], PLACEHOLDER.findall(CODE.sub("", text)))
        self.assertTrue(PLACEHOLDER.findall(CODE.sub("", read("AGENTS.md"))) or not IS_TEMPLATE)

    @unittest.skipIf(IS_TEMPLATE, "the template keeps its placeholders")
    def test_a_project_setup_filled_its_files(self):
        # Independent review (LESSONS T1, point 2): a list of five placeholders let the others pass.
        for path in SETUP_FILES:
            text = read(path)
            self.assertEqual([], PLACEHOLDER.findall(CODE.sub("", text)), path)
            for placeholder in SETUP_IN_CODE:
                self.assertNotIn(placeholder, text, path)
        self.assertNotIn("agent-project-template` itself", read("AGENTS.md"))
        self.assertNotIn("TEMPLATE.md", read("docs/doc_map.json"))


if __name__ == "__main__":
    unittest.main()
