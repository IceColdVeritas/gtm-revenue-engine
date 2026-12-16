"""The guards this project keeps besides the secret scan and main-guard (AGENTS.md, "Guards"):
CLAUDE.md as the symlink to AGENTS.md, the pre-push hook that refuses a push to main, the test runner that refuses a clone without that
hook, and the .gitignore lines that keep secrets and session logs out of git.

Kept from agent-project-template's tests/test_repository.py when the project dropped the rest of
the template's checks (owner, 2026-12-16).
"""

import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def ignored(paths):
    """The paths of ``paths`` that .gitignore keeps out of git."""
    process = subprocess.run(["git", "-C", ROOT, "check-ignore", "--no-index", "--stdin"],
                             input="\n".join(paths) + "\n", capture_output=True, text=True)
    if process.returncode not in (0, 1):
        raise AssertionError("git check-ignore failed: %s" % process.stderr)
    return process.stdout.split()


class GuardTest(unittest.TestCase):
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

    def test_the_test_runner_refuses_a_clone_without_the_hook(self):
        with tempfile.TemporaryDirectory() as clone:
            os.makedirs(os.path.join(clone, "tools"))
            shutil.copy(os.path.join(ROOT, "tools", "run_all.sh"), os.path.join(clone, "tools"))
            subprocess.run(["git", "init", "-q"], cwd=clone, check=True)
            env = {key: value for key, value in os.environ.items() if key != "CI"}
            process = subprocess.run(["sh", "tools/run_all.sh"], cwd=clone, capture_output=True, text=True, env=env)
            self.assertEqual(1, process.returncode)
            self.assertIn("the pre-push hook is off", process.stderr)

    def test_gitignore_keeps_secrets_and_session_logs_out(self):
        out = [".env", "app/.env", ".env.local", ".envrc", ".credentials.yaml", "credentials.json",
               "mcp-manager.json", ".netrc", ".npmrc", ".pypirc", "key.pem", "tls/server.key", "cert.p12",
               "cert.pfx", "id_rsa", "keys/id_ed25519", "id_ecdsa", "logs/session.jsonl",
               "logs/session.jsonl.zstd", "logs/session.jsonl.gz", "runs/r1/out.json",
               "src/__pycache__/a.cpython-311.pyc", ".DS_Store"]
        self.assertEqual(sorted(out), sorted(ignored(out)))
        kept = ["AGENTS.md", "CLAUDE.md", ".env.example", "tools/precommit_scan.py", "tools/scrub.py",
                "tools/secret_allowance.json", "tests/test_guards.py", ".github/workflows/tests.yml",
                "src/app.py", "prompts/main.md", "src/runs/__init__.py", "src/app/runs/view.py",
                "id_rsa.pub", "docs/keys.md", "config/engine.toml", "dashboard/data/funnel.csv"]
        self.assertEqual([], ignored(kept))


if __name__ == "__main__":
    unittest.main()
