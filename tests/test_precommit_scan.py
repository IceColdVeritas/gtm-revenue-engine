"""Tests for tools/precommit_scan.py, copied from docs-agent (IceColdVeritas/doc-ai).

The interface these tests pin:

* ``python tools/precommit_scan.py [PATH ...]`` run from the repository root;
  with no PATH it scans the repository root it lives in,
* a PATH may be a folder (walked recursively) or a file,
* it exits 0 when nothing is wrong and non-zero when it finds a secret (one
  ``find_secrets`` of ``tools/scrub.py`` finds, or a residual after the strict scrub)
  or a session log (``*.jsonl``, any case, also compressed) whose path
  ``ALLOWED_JSONL`` does not name,
* in a git work tree it scans each file of the index as staged and as in the work tree,
* a made-up test value passes only when ``tools/secret_allowance.json`` lists its
  fingerprint for its file (docs-agent LESSONS L26),
* the finding text names the offending path and never the secret value.

Every made-up secret is built at run time, so this file holds none.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
import sys

if HERE not in sys.path:
    sys.path.insert(0, HERE)

import scanutil as pu


def fingerprint(kind, value):
    """The scan's fingerprint, computed independently: kind and 16 hex digits of PBKDF2."""
    digest = hashlib.pbkdf2_hmac("sha256", value.encode("utf-8"),
                                 b"precommit_scan allowance", 200_000)
    return "%s:%s" % (kind, digest.hex()[:16])


def spread(symbols, repeat):
    """A value of ``len(symbols) * repeat`` characters with entropy log2(len(symbols))."""
    return "".join(symbols * repeat)


def upper_token(length):
    return pu.redactable_token(length).upper()


def key_lines(count=2):
    """Base64-looking lines as long as a private key's."""
    return [pu.redactable_token(63) + "7" for _ in range(count)]


BEGIN = "-----BEGIN " + "RSA PRIVATE KEY-----"
END = "-----END " + "RSA PRIVATE KEY-----"


class PrecommitScanTests(unittest.TestCase):
    def assert_flagged(self, process, needle, what):
        output = pu.combined(process)
        self.assertNotEqual(process.returncode, 0,
                            "the scan must fail on %s (exit 0, output %r)" % (what, output))
        self.assertIn(needle, output.replace(os.sep, "/"),
                      "the failure must name %r; output was %r" % (needle, output))
        return output

    def test_precommit_scan_flags_planted_fake_token_and_jsonl(self):
        # (a) one defect: a secret the normal pass deliberately leaves alone
        #     (the value starts with '+', so only the strict rescan can see it).
        with tempfile.TemporaryDirectory() as folder:
            secret = pu.high_entropy_token(40)
            self.assertGreaterEqual(len(secret), 24)
            self.assertGreaterEqual(pu.entropy(secret), 3.5,
                                    "the planted value must be inside the pinned entropy rule")
            pu.write(os.path.join(folder, "notes.md"),
                     "Release notes.\nThe stored api_key: %s\n" % secret)
            process = pu.run_scan(folder)
            output = self.assert_flagged(process, "notes.md", "a planted residual secret")
            self.assertNotIn(secret, output,
                             "the scan must never echo the value it found")

        # (b) one defect: a committed session log, with nothing secret in it.
        with tempfile.TemporaryDirectory() as folder:
            pu.write(os.path.join(folder, "session.jsonl"), pu.CLEAN_JSONL)
            self.assert_flagged(pu.run_scan(folder), "session.jsonl",
                                "a committed .jsonl that ALLOWED_JSONL does not name")

    def test_precommit_scan_flags_a_secret_the_normal_pass_redacts(self):
        # docs-agent LESSONS L26: the scan used to fail only on a *residual*, so a secret the
        # scrubber recognizes and redacts passed. It is a finding now.
        with tempfile.TemporaryDirectory() as folder:
            value = pu.high_entropy_token(32, prefix="")
            pu.write(os.path.join(folder, "notes.md"),
                     "Release notes.\nThe stored api_key: %s\n" % value)
            output = self.assert_flagged(pu.run_scan(folder), "notes.md:2:",
                                         "a key/value secret the normal pass redacts")
            self.assertIn(fingerprint("key_value", value), output)
            self.assertNotIn(value, output)

    def test_precommit_scan_flags_a_token_in_the_first_middle_and_last_file(self):
        names = ["a.md", "m/n.md", "z.md"]
        for position, name in enumerate(names):
            with self.subTest(position=position):
                with tempfile.TemporaryDirectory() as folder:
                    secret = pu.high_entropy_token(40)
                    for other in names:
                        path = os.path.join(folder, *other.split("/"))
                        pu.write(path, "Release notes.\nNothing secret here.\n")
                    pu.write(os.path.join(folder, *name.split("/")),
                             "Release notes.\nThe stored api_key: %s\n" % secret)
                    self.assert_flagged(pu.run_scan(folder), name,
                                        "a residual secret in %s" % name)

    def test_precommit_scan_does_not_fail_on_binary_files(self):
        with tempfile.TemporaryDirectory() as folder:
            with open(os.path.join(folder, "favicon.bin"), "wb") as handle:
                handle.write(bytes(range(128, 256)) * 8)
            pu.write(os.path.join(folder, "notes.md"), "Release notes.\nNothing secret here.\n")
            process = pu.run_scan(folder)
            self.assertEqual(process.returncode, 0,
                             "a binary file has no text to scan, output %r"
                             % pu.combined(process))

    def test_precommit_scan_uses_the_strict_rescan_threshold(self):
        # Both sides of the pinned 24-character entropy threshold. The value
        # starts with '+', so only the strict rescan can judge it.
        with tempfile.TemporaryDirectory() as folder:
            short = pu.high_entropy_token(23)
            pu.write(os.path.join(folder, "notes.md"),
                     "Release notes.\nThe stored api_key: %s\n" % short)
            process = pu.run_scan(folder)
            self.assertEqual(process.returncode, 0,
                             "a 23-character value is one below the pinned threshold, output %r"
                             % pu.combined(process))
        with tempfile.TemporaryDirectory() as folder:
            long_value = pu.high_entropy_token(24)
            pu.write(os.path.join(folder, "notes.md"),
                     "Release notes.\nThe stored api_key: %s\n" % long_value)
            self.assert_flagged(pu.run_scan(folder), "notes.md",
                                "a 24-character value, the first flagged length")

    def test_precommit_scan_flags_every_kind_of_token(self):
        cases = {
            "github": "ghp_" + pu.redactable_token(36),
            "github_pat": "github_pat_" + pu.redactable_token(30),
            "slack": "xoxb-" + pu.redactable_token(20),
            "aws": "AKIA" + upper_token(16),
            "google": "AIza" + pu.redactable_token(35),
            "jwt": "eyJ" + pu.redactable_token(12) + "." + pu.redactable_token(12)
                   + "." + pu.redactable_token(12),
            "openai": "sk-" + "ant-" + pu.redactable_token(30),
            "bearer": "Authorization: Bearer " + pu.redactable_token(30),
            "basic_auth": "Authorization: Basic " + pu.redactable_token(20),
            "pem": "\n".join([BEGIN] + key_lines() + [END]),
            # Independent review (template LESSONS T1, point 7): these passed the scan.
            "gitlab": "glpat-" + pu.redactable_token(20),
            "huggingface": "hf_" + pu.redactable_token(34),
            "stripe": "sk_" + "live_" + pu.redactable_token(24),
            "slack_webhook": "https://hooks.slack.com/services/T" + upper_token(8) + "/B"
                             + upper_token(8) + "/" + pu.redactable_token(24),
            "netrc": "machine api.example.com login deploy password " + pu.redactable_token(30),
            "url_credential": "DATABASE=postgres://admin:" + pu.high_entropy_token(24, prefix="")
                              + "@db.example.com/app",
        }
        for kind, text in cases.items():
            with self.subTest(kind=kind):
                with tempfile.TemporaryDirectory() as folder:
                    pu.write(os.path.join(folder, "notes.md"),
                             "Release notes.\nSee below.\n%s\nThe end.\n" % text)
                    output = self.assert_flagged(pu.run_scan(folder), "notes.md:3:",
                                                 "a %s value" % kind)
                    self.assertIn("(%s:" % kind, output)
                    for piece in text.split("\n"):
                        if len(piece) >= 20 and "PRIVATE KEY" not in piece:
                            self.assertNotIn(piece.split()[-1], output)

    def test_precommit_scan_passes_names_plain_values_and_key_blocks_without_material(self):
        # Source code names a token or a key block without holding one; the scan
        # must not fail on it (docs-agent's core/pdftext.py has `token = lexer.next_token()`).
        with tempfile.TemporaryDirectory() as folder:
            pu.write(os.path.join(folder, "code.py"), "\n".join([
                "token = lexer.next_token()",
                "password = os.environ[\"APP_PASSWORD\"]",
                "api_key: " + "a" * 10 + "b" * 10 + "c" * 10,
                "api_key: " + pu.high_entropy_token(23, prefix=""),
                "pem = [",
                "    \"" + BEGIN + "\",",
                "    f\"{body}\",",
                "    \"" + END + "\",",
                "]",
                "tail = \"" + BEGIN + "\"  # a block that never ends",
                "rest = compute_the_rest_of_the_file(value)",
                "url = \"postgres://user:password@localhost:5432/app\"",
                "url = f\"https://user:${DB_PASSWORD}@db.example.com\"",
                "netrc = \"machine example.com login me password $NETRC_PASSWORD\"",
                "",
            ]))
            process = pu.run_scan(folder)
            self.assertEqual(process.returncode, 0, pu.combined(process))

    def test_precommit_scan_flags_a_key_value_secret_from_the_entropy_threshold_on(self):
        with tempfile.TemporaryDirectory() as folder:
            value = pu.high_entropy_token(24, prefix="")
            pu.write(os.path.join(folder, "notes.md"), "The stored api_key: %s\n" % value)
            self.assert_flagged(pu.run_scan(folder), "notes.md:1:",
                                "a 24-character key/value secret")

    def test_precommit_scan_reports_the_line_of_each_secret_after_a_key_block(self):
        with tempfile.TemporaryDirectory() as folder:
            token = "ghp_" + pu.redactable_token(36)
            lines = (["Intro.", BEGIN] + key_lines(3) + [END, "Then.", BEGIN] + key_lines(1)
                     + [END, "Use " + token])
            pu.write(os.path.join(folder, "notes.md"), "\n".join(lines) + "\n")
            output = self.assert_flagged(pu.run_scan(folder), "notes.md:2:", "a key block")
            self.assertIn("notes.md:8: a secret (pem:", output)
            self.assertIn("notes.md:11: a secret (%s)" % fingerprint("github", token), output)

    def test_precommit_scan_is_clean_on_the_repository(self):
        process = pu.run_scan()
        self.assertEqual(process.returncode, 0,
                         "the precommit scan must be clean on the repository:\n%s"
                         % pu.combined(process))



class ScanRoot:
    """A copy of the scan and its scrubber in a temporary root, with its own allowance."""

    def root(self, tmp, allowance=None, allowed_jsonl=None):
        root = os.path.join(tmp, "copy")
        os.makedirs(os.path.join(root, "tools"))
        shutil.copy(pu.SCANNER, os.path.join(root, "tools", "precommit_scan.py"))
        shutil.copy(pu.repo_file("tools", "scrub.py"), os.path.join(root, "tools", "scrub.py"))
        if allowed_jsonl is not None:
            # Whatever the project lists, the copy lists exactly ``allowed_jsonl`` (one line).
            scanner = os.path.join(root, "tools", "precommit_scan.py")
            with open(scanner, encoding="utf-8") as handle:
                text = handle.read()
            text, count = re.subn(r"(?m)^ALLOWED_JSONL\b.*$",
                                  "ALLOWED_JSONL = %r" % (tuple(allowed_jsonl),), text)
            assert count == 1, "the scan's ALLOWED_JSONL must stay one line"
            with open(scanner, "w", encoding="utf-8") as handle:
                handle.write(text)
        if allowance is not None:
            text = allowance if isinstance(allowance, str) else json.dumps(allowance)
            pu.write(os.path.join(root, "tools", "secret_allowance.json"), text)
        return root

    def scan(self, root, *paths):
        env = dict(os.environ, GIT_CEILING_DIRECTORIES=os.path.dirname(root))
        return subprocess.run(
            [sys.executable, os.path.join(root, "tools", "precommit_scan.py"), *paths],
            cwd=root, capture_output=True, text=True, timeout=120, env=env)

    def note(self, root, name, *values):
        body = "".join("The stored api_key: %s\n" % value for value in values)
        pu.write(os.path.join(root, *name.split("/")), "Notes.\n" + body)

    def git(self, root, *args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=root,
                       check=True, capture_output=True)



class AllowanceTests(ScanRoot, unittest.TestCase):
    """A made-up test value passes only by its fingerprint, listed for its file."""

    def test_a_listed_fingerprint_passes_only_in_its_file(self):
        value = pu.high_entropy_token(32, prefix="")
        with tempfile.TemporaryDirectory() as tmp:
            root = self.root(tmp, {"files": {"tests/notes.md": [fingerprint("key_value", value)]}})
            self.note(root, "tests/notes.md", value)
            process = self.scan(root)
            self.assertEqual(0, process.returncode, pu.combined(process))
            self.note(root, "docs/notes.md", value)
            process = self.scan(root)
            self.assertNotEqual(0, process.returncode)
            output = pu.combined(process).replace(os.sep, "/")
            self.assertIn("docs/notes.md:2:", output)
            self.assertNotIn("tests/notes.md:", output)
            self.assertNotIn(value, output)

    def test_an_unlisted_value_beside_a_listed_one_fails(self):
        listed = pu.high_entropy_token(32, prefix="")
        other = pu.high_entropy_token(32, prefix="")
        with tempfile.TemporaryDirectory() as tmp:
            root = self.root(tmp, {"files": {"tests/notes.md": [fingerprint("key_value", listed)]}})
            self.note(root, "tests/notes.md", listed, other)
            process = self.scan(root)
            self.assertNotEqual(0, process.returncode)
            output = pu.combined(process)
            self.assertIn(fingerprint("key_value", other), output)
            self.assertNotIn(fingerprint("key_value", listed), output)

    def test_a_fingerprint_its_file_no_longer_holds_fails_without_a_path(self):
        value = pu.high_entropy_token(32, prefix="")
        gone = fingerprint("key_value", pu.high_entropy_token(32, prefix=""))
        with tempfile.TemporaryDirectory() as tmp:
            root = self.root(tmp, {"files": {
                "tests/notes.md": [fingerprint("key_value", value), gone],
                "tests/deleted.md": [gone],
            }})
            self.note(root, "tests/notes.md", value)
            process = self.scan(root)
            self.assertNotEqual(0, process.returncode)
            output = pu.combined(process).replace(os.sep, "/")
            self.assertIn("tools/secret_allowance.json: lists %s for tests/notes.md" % gone, output)
            self.assertIn("tools/secret_allowance.json: lists %s for tests/deleted.md" % gone, output)
            # With a PATH the scan covers part of the tree, so it cannot tell.
            process = self.scan(root, os.path.join(root, "tests", "notes.md"))
            self.assertEqual(0, process.returncode, pu.combined(process))

    def test_without_an_allowance_file_nothing_is_allowed(self):
        value = pu.high_entropy_token(32, prefix="")
        with tempfile.TemporaryDirectory() as tmp:
            root = self.root(tmp)
            self.note(root, "tests/notes.md", value)
            process = self.scan(root)
            self.assertEqual(1, process.returncode, pu.combined(process))

    def test_a_malformed_allowance_stops_the_scan(self):
        good = fingerprint("key_value", pu.high_entropy_token(32, prefix=""))
        cases = {
            "not json": "{",
            "no files": {"about": "x"},
            "a list of files": {"files": ["tests/notes.md"]},
            "an empty list": {"files": {"tests/notes.md": []}},
            "a value instead of a fingerprint": {"files": {"tests/notes.md": ["key_value:" + "z" * 16]}},
            "a short fingerprint": {"files": {"tests/notes.md": [good[:-1]]}},
            "a fingerprint twice": {"files": {"tests/notes.md": [good, good]}},
        }
        for name, allowance in cases.items():
            with self.subTest(case=name):
                with tempfile.TemporaryDirectory() as tmp:
                    root = self.root(tmp, allowance)
                    self.note(root, "tests/notes.md", "plain")
                    process = self.scan(root)
                    self.assertEqual(2, process.returncode, pu.combined(process))
                    self.assertIn("secret_allowance.json", pu.combined(process))

    def test_the_repository_allowance_lists_only_test_files(self):
        with open(pu.repo_file("tools", "secret_allowance.json"), encoding="utf-8") as handle:
            files = json.load(handle)["files"]
        for path in files:
            with self.subTest(path=path):
                self.assertTrue(path.startswith("tests/"),
                                "only made-up test values may be allowed: %s" % path)


class AllowedJsonlTests(ScanRoot, unittest.TestCase):
    """A session log enters only by its path in ALLOWED_JSONL, and is scanned like any file."""

    FIXTURE = "tests/fixtures/session.jsonl"

    def test_an_unlisted_session_log_fails_in_any_case_and_compressed(self):
        # Independent review (template LESSONS T1, point 6): a.JSONL and a compressed log passed.
        for name in ("tests/fixtures/session.jsonl", "a.JSONL", "logs/b.jsonl.gz", "c.jsonl.zstd"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                root = self.root(tmp, allowed_jsonl=[])
                path = os.path.join(root, *name.split("/"))
                if name.endswith(("gz", "zstd")):
                    os.makedirs(os.path.dirname(path), exist_ok=True)
                    with open(path, "wb") as handle:
                        handle.write(bytes(range(256)))
                else:
                    pu.write(path, pu.CLEAN_JSONL)
                process = self.scan(root)
                self.assertEqual(1, process.returncode, pu.combined(process))
                self.assertIn(name + ": a session log", pu.combined(process))
        with tempfile.TemporaryDirectory() as tmp:
            root = self.root(tmp, allowed_jsonl=[])
            pu.write(os.path.join(root, "notes.jsonld"), "{}\n")
            pu.write(os.path.join(root, "jsonl.md"), "Notes.\n")
            self.assertEqual(0, self.scan(root).returncode)

    def test_the_repository_allows_only_test_fixtures(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("_scan_under_test", pu.SCANNER)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for path in module.ALLOWED_JSONL:
            with self.subTest(path=path):
                self.assertTrue(path.startswith("tests/"), path)
                self.assertTrue(os.path.isfile(pu.repo_file(*path.split("/"))), path)

    def test_a_listed_path_is_allowed_by_its_path_not_its_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.root(tmp, allowed_jsonl=[self.FIXTURE])
            pu.write(os.path.join(root, *self.FIXTURE.split("/")), pu.CLEAN_JSONL)
            pu.write(os.path.join(root, "notes.md"), "Release notes.\nNothing secret here.\n")
            process = self.scan(root)
            self.assertEqual(0, process.returncode, pu.combined(process))
            pu.write(os.path.join(root, "logs", "session.jsonl"), pu.CLEAN_JSONL)
            process = self.scan(root)
            self.assertEqual(1, process.returncode, pu.combined(process))
            self.assertIn("logs/session.jsonl", pu.combined(process))
            self.assertNotIn(self.FIXTURE + ":", pu.combined(process))

    def test_a_listed_session_log_is_still_scanned(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.root(tmp, allowed_jsonl=[self.FIXTURE])
            secret = pu.high_entropy_token(40)
            pu.write(os.path.join(root, *self.FIXTURE.split("/")),
                     '{"note": "the stored api_key: %s"}\n' % secret)
            process = self.scan(root)
            self.assertEqual(1, process.returncode, pu.combined(process))
            self.assertIn(self.FIXTURE, pu.combined(process))
            self.assertNotIn(secret, pu.combined(process))

    def test_a_listed_path_outside_the_repository_is_not_allowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.root(tmp, allowed_jsonl=["session.jsonl"])
            outside = os.path.join(tmp, "elsewhere")
            pu.write(os.path.join(outside, "session.jsonl"), pu.CLEAN_JSONL)
            process = self.scan(root, outside)
            self.assertEqual(1, process.returncode, pu.combined(process))


class GitIndexTests(ScanRoot, unittest.TestCase):
    """In a git work tree the scan reads what the next commit holds (template LESSONS T1, point 5)."""

    def repository(self, tmp):
        root = self.root(tmp)
        self.git(root, "init", "-q")
        pu.write(os.path.join(root, "notes.md"), "Release notes.\nNothing secret here.\n")
        self.git(root, "add", "-A")
        return root

    def test_a_tracked_file_that_gitignore_names_fails_whatever_it_holds(self):
        # v1 milestone review (LESSONS C24): a forced .env with a short password passed.
        with tempfile.TemporaryDirectory() as tmp:
            root = self.repository(tmp)
            # As on Linux, where git tells .key from .KEY (LESSONS L4): a Mac must test the same.
            self.git(root, "config", "core.ignorecase", "false")
            shutil.copy(os.path.join(pu.ROOT, ".gitignore"), os.path.join(root, ".gitignore"))
            names = [".env", "config/credentials.json", "runs/out.json", "server.key"]
            for name in names + ["config/plain.json", "src/runs/code.py"]:
                pu.write(os.path.join(root, *name.split("/")), "{}\n")
            self.git(root, "add", ".")
            self.assertEqual(0, self.scan(root).returncode, "untracked ignored files are no finding")
            names.append("sub/Server.KEY")  # Linux takes it with a plain add
            pu.write(os.path.join(root, "sub", "Server.KEY"), "{}\n")
            self.git(root, "add", "-f", ".")
            process = self.scan(root)
            self.assertEqual(1, process.returncode)
            flagged = [line.split(":")[0] for line in pu.combined(process).splitlines() if ".gitignore names" in line]
            self.assertEqual(sorted(names), flagged)

    def test_a_repository_git_cannot_read_stops_the_scan(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.repository(tmp)
            pu.write(os.path.join(root, ".git", "index"), "broken")
            process = self.scan(root)
            self.assertEqual(2, process.returncode)
            self.assertIn("git could not list its files", pu.combined(process))

    def test_a_staged_secret_fails_when_the_work_tree_is_clean(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.repository(tmp)
            token = "ghp_" + pu.redactable_token(36)
            pu.write(os.path.join(root, "notes.md"), "Release notes.\n%s\n" % token)
            self.git(root, "add", "notes.md")
            pu.write(os.path.join(root, "notes.md"), "Release notes.\nNothing secret here.\n")
            process = self.scan(root)
            self.assertEqual(1, process.returncode, pu.combined(process))
            self.assertIn("notes.md:2: a secret (%s)" % fingerprint("github", token), pu.combined(process))
            self.assertNotIn(token, pu.combined(process))

    def test_a_staged_file_deleted_from_the_work_tree_is_scanned(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.repository(tmp)
            pu.write(os.path.join(root, "gone.md"), "Notes.\n%s\n" % ("ghp_" + pu.redactable_token(36)))
            self.git(root, "add", "gone.md")
            os.remove(os.path.join(root, "gone.md"))
            process = self.scan(root)
            self.assertEqual(1, process.returncode, pu.combined(process))
            self.assertIn("gone.md:2: a secret", pu.combined(process))

    def test_a_work_tree_secret_in_a_tracked_file_fails_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.repository(tmp)
            self.assertEqual(0, self.scan(root).returncode, pu.combined(self.scan(root)))
            token = "ghp_" + pu.redactable_token(36)
            pu.write(os.path.join(root, "notes.md"), "Release notes.\n%s\n" % token)
            process = self.scan(root)
            self.assertEqual(1, process.returncode)
            self.assertEqual(1, pu.combined(process).count("notes.md:2: a secret"))
            self.git(root, "add", "notes.md")
            process = self.scan(root)
            self.assertEqual(1, pu.combined(process).count("notes.md:2: a secret"),
                             "the same secret staged and in the work tree is one finding")


class FindSecretsTests(unittest.TestCase):
    """``find_secrets`` of tools/scrub.py directly: what it finds and what it leaves
    (docs-agent LESSONS C25)."""

    def setUp(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("_test_scrub", pu.repo_file("tools", "scrub.py"))
        self.scrub = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = self.scrub
        spec.loader.exec_module(self.scrub)

    def kinds(self, text):
        return [(secret.kind, secret.line) for secret in self.scrub.find_secrets(text)]

    def test_a_base64_value_is_judged_whole(self):
        value = (pu.redactable_token(10) + "/" + pu.redactable_token(10) + "+"
                 + pu.redactable_token(10) + "=")
        for line in ("secret = " + value, 'password: "%s"' % value, "API_KEY=" + value):
            with self.subTest(line=line):
                self.assertEqual([("key_value", 1)], self.kinds(line + "\n"))
                self.assertEqual(value, self.scrub.find_secrets(line)[0].value)

    def test_the_entropy_floors_for_hex_and_other_values(self):
        hex9, hex7 = spread("0123456789abcdef"[:9], 3), spread("3456789", 4)
        text9, text11, text12 = spread("ghijkmnpq", 3), spread("ghijkmnpqrs", 3), spread("ghijkmnpqrst", 2)
        cases = [
            (hex9, True),    # hex, 27 characters at log2(9) = 3.17 bits: from 3.0
            (hex7, False),   # hex at 2.81 bits
            (text9, False),  # not hex at 3.17 bits: below 3.5
            (text11, False), # not hex at 3.46 bits
            (text12, True),  # not hex at 3.58 bits
        ]
        for value, secret in cases:
            with self.subTest(value=value):
                found = self.kinds("token: %s\n" % value)
                self.assertEqual([("key_value", 1)] if secret else [], found)

    def test_a_uuid_or_random_hex_key_is_found(self):
        import uuid
        for value in (str(uuid.uuid4()), "".join(secrets_hex(32))):
            with self.subTest(value=len(value)):
                self.assertEqual([("key_value", 1)], self.kinds("DATADOG_API_KEY=%s\n" % value))

    def test_names_in_code_and_placeholders_are_not_secrets(self):
        lines = [
            "Write a task-specific prompt for the risk-assessment-and-planning step.",
            "secret = self.settings.notion_integration_secret",
            "token = tokenizer.next_token_or_default_value()",
            "token = tokens" + "[index_of_the_current_item_in_the_list]",
            "Authorization: Bearer YOUR_NOTION_INTEGRATION_TOKEN",
            "Authorization: Bearer $NOTION_TOKEN_FROM_THE_ENVIRONMENT",
            "Authorization: Bearer <your-notion-integration-token>",
        ]
        for line in lines:
            with self.subTest(line=line):
                self.assertEqual([], self.kinds(line + "\n"))

    def test_a_quoted_or_long_segmented_value_is_still_a_secret(self):
        dotted = "ya29." + pu.redactable_token(60)
        quoted = "abc." + pu.redactable_token(30)
        for line in ("token = " + dotted, 'token = "%s"' % quoted):
            with self.subTest(line=line):
                self.assertEqual([("key_value", 1)], self.kinds(line + "\n"))
        self.assertEqual([("openai", 1)], self.kinds("key sk-" + pu.redactable_token(20) + "\n"))

    def test_a_private_key_needs_key_material_right_after_its_begin_line(self):
        sha = secrets_hex(40)
        cases = {
            "no end": ("x\n" + BEGIN + "\n" + "\n".join(key_lines(4)) + "\n", [("pem", 2)]),
            "wrapped at 32": (BEGIN + "\n" + "\n".join(pu.redactable_token(31) + "7" for _ in range(4))
                              + "\n" + END + "\n", [("pem", 1)]),
            "headers": (BEGIN + "\nProc-Type: 4,ENCRYPTED\nDEK-Info: AES-128-CBC,ABC\n\n"
                        + "\n".join(key_lines(2)) + "\n" + END + "\n", [("pem", 1)]),
            "json-escaped": ('{"key": "' + BEGIN + "\\n" + "\\n".join(key_lines(2)) + "\\n" + END
                             + '"}\n', [("pem", 1)]),
            "in source code": ('lk.lineno(text, "' + BEGIN + '")\nrest = 1\n# commit ' + sha + "\n", []),
            "body by name": ('pem = [\n    "' + BEGIN + '",\n    pem_body,\n    "' + END + '",\n]\n', []),
            "a long name, no digit": ('"' + BEGIN + '",\n    pemBodyLinesJoinedTogetherAsOneString,\n', []),
            "after a sentence": ("The marker " + BEGIN + " starts it:\n" + key_lines(1)[0] + "7\n",
                                 [("pem", 1)]),
        }
        for name, (text, expected) in cases.items():
            with self.subTest(case=name):
                self.assertEqual(expected, self.kinds(text))

    def test_a_key_value_secret_across_a_window_boundary_is_found_and_redacted(self):
        value = pu.high_entropy_token(32, prefix="")
        for shift in range(0, 14):
            with self.subTest(shift=shift):
                line = "x" * (self.scrub.WINDOW - shift) + " api_key: " + value + " tail" + "y" * 100
                self.assertIn(("key_value", 1), self.kinds(line))
                scrubbed, _report = self.scrub.scrub_text(line, {"strict": False, "identifiers": False})
                self.assertNotIn(value, scrubbed)


def secrets_hex(length):
    import secrets as random_source
    return random_source.token_hex(length)[:length]


class SymlinkAndOutsideTests(ScanRoot, unittest.TestCase):
    """The allowance matches a repository file however it is reached, and nothing outside."""

    def test_the_allowance_holds_through_a_symlinked_root(self):
        value = pu.high_entropy_token(32, prefix="")
        with tempfile.TemporaryDirectory() as tmp:
            root = self.root(tmp, {"files": {"tests/notes.md": [fingerprint("key_value", value)]}})
            self.note(root, "tests/notes.md", value)
            link = os.path.join(tmp, "link")
            os.symlink(root, link)
            for script_root, path in ((link, os.path.join(os.path.realpath(root), "tests", "notes.md")),
                                      (os.path.realpath(root), os.path.join(link, "tests", "notes.md"))):
                with self.subTest(script=script_root):
                    process = subprocess.run(
                        [sys.executable, os.path.join(script_root, "tools", "precommit_scan.py"), path],
                        cwd=tmp, capture_output=True, text=True, timeout=120)
                    self.assertEqual(0, process.returncode, pu.combined(process))

    def test_a_file_outside_the_repository_is_never_allowed(self):
        value = pu.high_entropy_token(32, prefix="")
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
            root = self.root(tmp, {"files": {"tests/notes.md": [fingerprint("key_value", value)]}})
            self.note(outside, "tests/notes.md", value)
            process = self.scan(root, outside)
            self.assertEqual(1, process.returncode, pu.combined(process))
            self.assertIn("tests/notes.md:2:", pu.combined(process).replace(os.sep, "/"))


if __name__ == "__main__":
    unittest.main()
