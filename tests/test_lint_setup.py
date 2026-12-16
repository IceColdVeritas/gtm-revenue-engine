"""The Python linter in the workflow (owner's decision, 2026-11-09).

Ruff runs first in tools/run_all.sh, which every agent runs before each commit and CI runs on
every pull request. ruff.toml holds its rules and the lowest version it accepts; CI installs
exactly that version. These tests fail when the linter drops out of run_all.sh or CI, when CI's
version and ruff.toml's drift apart, when a rule family that finds bugs leaves the selection or
a rule is silenced, or when the settings stop reaching the code.
"""

import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import tokenize
import sys
import tomllib
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import check_pr  # noqa: E402

RUFF = os.environ.get("RUFF", "ruff")
# The rules ruff.toml selects (ruff.toml says what each finds) and the four it leaves out on purpose.
SELECTED = ("E4", "E7", "E9", "F", "B")
IGNORED = ("E402", "E731", "E741", "B904")
# Codes outside the selection that the code names in a suppression today. Any other code fails:
# Ruff redirects some old codes to selected rules (RUF011 to B035, PLW0130 to B033), so a code
# outside the selected families is not safe by its name alone (LESSONS T3).
UNSELECTED_IN_USE = ()
# An inline suppression (the word noqa after a hash, with or without codes, also with a space
# before the colon) or a file- or range-wide comment that starts with "ruff:" or "flake8:".
NOQA = re.compile(r"#\s*noqa\b(?P<codes>\s*:[\s,A-Z0-9]*)?", re.IGNORECASE)
RUFF_COMMENT = re.compile(r"#\s*(?:ruff|flake8)\s*:", re.IGNORECASE)
# Every file Ruff lints by default: Python files, stubs and notebooks.
PYTHON_FILES = ("*.py", "*.pyi", "*.ipynb")


def allowed(code):
    """Whether a suppression may name this rule code: one ruff.toml ignores, or one in use outside it."""
    return code in IGNORED or code in UNSELECTED_IN_USE


def suppressions(text):
    """Each comment that switches off a rule ruff.toml selects: (line number, the comment).

    Only comments count, as for Ruff: the word in a string or a docstring suppresses nothing.
    """
    found = []
    for token in tokenize.generate_tokens(io.StringIO(text).readline):
        if token.type != tokenize.COMMENT:
            continue
        comment, number = token.string, token.start[0]
        if RUFF_COMMENT.search(comment):
            found.append((number, comment))
            continue
        for match in NOQA.finditer(comment):
            codes = re.findall(r"[A-Z]+[0-9]+", (match.group("codes") or "").upper())
            if not codes or not all(allowed(code) for code in codes):
                found.append((number, comment))
    return found


def file_suppressions(path):
    """suppressions() of a tracked file; a notebook's code cells are read one by one."""
    if not path.endswith(".ipynb"):
        return suppressions(read(path))
    found = []
    for cell in json.loads(read(path)).get("cells", []):
        if cell.get("cell_type") == "code":
            source = cell.get("source", "")
            found += suppressions(source if isinstance(source, str) else "".join(source))
    return found


def tracked(*patterns):
    """The files git tracks that match the patterns (all with none)."""
    output = subprocess.run(["git", "ls-files", "-z", "--", *patterns], cwd=ROOT, capture_output=True,
                            check=True).stdout
    return [os.fsdecode(entry) for entry in output.split(b"\0") if entry]


def tracked_python():
    """The Python files, stubs and notebooks git tracks."""
    return tracked(*PYTHON_FILES)


def read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as handle:
        return handle.read()


def ruff(*args, cwd=ROOT):
    if shutil.which(RUFF) is None:
        raise AssertionError("ruff not found; ask the owner to install it: brew install ruff (AGENTS.md, Commands)")
    return subprocess.run([RUFF, *args], cwd=cwd, capture_output=True, text=True, timeout=120)


class LintSetupTest(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(ROOT, "ruff.toml"), "rb") as handle:
            self.config = tomllib.load(handle)

    def test_ci_installs_the_version_ruff_toml_requires(self):
        required = re.fullmatch(r">=(\d+\.\d+\.\d+)", self.config["required-version"])
        self.assertIsNotNone(required, self.config["required-version"])
        workflow = read(".github/workflows/tests.yml")
        self.assertEqual([required.group(1)], re.findall(r"pip install ruff==(\S+)", workflow))
        self.assertLess(workflow.index("pip install ruff=="), workflow.index("run: ./tools/run_all.sh"))

    def test_the_rules_that_find_bugs_stay_selected(self):
        # Exactly these settings: any other key (per-file ignores, an exclude, builtins, allowed
        # unused imports, a looser dummy-variable pattern) could switch a rule off unseen
        # (LESSONS T3).
        self.assertEqual({"required-version", "target-version", "lint"}, set(self.config))
        lint = self.config["lint"]
        self.assertEqual({"select", "ignore"}, set(lint))
        self.assertEqual(sorted(SELECTED), sorted(lint["select"]))
        self.assertEqual(sorted(IGNORED), sorted(lint["ignore"]))
        self.assertEqual("py311", self.config["target-version"])
        self.assertIn("ruff.toml", check_pr.REVIEWED)

    def test_every_folder_is_linted_with_ruff_toml(self):
        # Ruff takes the settings file nearest to each file: a .ruff.toml, a pyproject.toml or a
        # second ruff.toml in a folder would replace these rules there (LESSONS T3).
        folders = sorted({os.path.dirname(path) for path in tracked_python()})
        self.assertIn("tools", folders)
        for folder in folders:
            sample = next(path for path in tracked_python() if os.path.dirname(path) == folder)
            result = ruff("check", "--no-cache", "--show-settings", sample)
            self.assertEqual(0, result.returncode, result.stdout + result.stderr)
            self.assertIn('Settings path: "%s"' % os.path.join(ROOT, "ruff.toml"), result.stdout, folder)
            for line in ("linter.per_file_ignores = {}", "linter.exclude = []", "linter.builtins = []",
                         "linter.pyflakes.allowed_unused_imports = []"):
                self.assertIn(line, result.stdout.splitlines(), (folder, line))

    def test_no_comment_switches_a_selected_rule_off(self):
        found = []
        for path in tracked_python():
            found += ["%s:%d: %s" % (path, number, line) for number, line in file_suppressions(path)]
        self.assertEqual([], found)

    def test_the_suppression_finder(self):
        for line in ("x = 1  # noqa", "import os  # noqa: F401", "import os  # NOQA:F401,E402",
                     "zip(a, b)  # noqa: B905 - lengths differ", "# ruff: noqa", "# ruff: noqa: F401",
                     "# ruff: disable[F401]", "# flake8: noqa", "x = 1  #noqa:B007",
                     "x = {1, 1}  # noqa: PLW0130", "x = {'a': 1 for y in z}  # noqa: RUF011",
                     "x = 1  # noqa: FBT001", "import os  # noqa : F401"):
            self.assertEqual(1, len(suppressions(line)), line)
        for line in ("import x  # noqa: E402", "import x  # noqa : E402",
                     "x = 'noqa'",
                     "# the word noqa appears in prose here"):
            self.assertEqual([], suppressions(line), line)

    def test_a_notebook_is_read_cell_by_cell(self):
        notebook = {"cells": [{"cell_type": "markdown", "source": ["# ruff: noqa in prose\n"]},
                              {"cell_type": "code", "source": ["import os  # noqa: F401\n", "x = 1\n"]}]}
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            path = os.path.join(folder, "n.ipynb")
            with open(path, "w", encoding="utf-8") as handle:
                json.dump(notebook, handle)
            self.assertEqual([(1, "# noqa: F401")], file_suppressions(os.path.relpath(path, ROOT)))

    def test_every_python_script_ends_in_py(self):
        # Ruff lints only files with a Python extension: a script with a python #! line and no
        # .py would never be linted (LESSONS T3).
        scripts = []
        for path in tracked():
            full = os.path.join(ROOT, path)
            if os.path.isfile(full) and not os.path.islink(full) and not path.endswith((".py", ".pyi")):
                with open(full, "rb") as handle:
                    first = handle.readline(200)
                if first.startswith(b"#!") and b"python" in first:
                    scripts.append(path)
        self.assertEqual([], scripts)

    def test_run_all_runs_the_linter_before_the_tests(self):
        script = read("tools/run_all.sh")
        self.assertIn('"$RUFF" check --no-cache .', script)
        self.assertLess(script.index('"$RUFF" check'), script.index('"$PYTHON" -B -m unittest discover'))

    def run_all(self, ruff_exit):
        """run_all.sh with stand-ins that record their arguments: Ruff exits ruff_exit, Python 0.

        Returns the result, Ruff's arguments, and whether the tests were started. A stand-in sees
        the exact command, so a flag that weakens it (--exit-zero, --select, --extend-exclude,
        --isolated) or a `|| true` fails here (LESSONS T3).
        """
        with tempfile.TemporaryDirectory() as folder:
            stand_in = os.path.join(folder, "stand-in")
            with open(stand_in, "w", encoding="utf-8") as handle:
                handle.write('#!/bin/sh\nprintf "%s\\n" "$@" > "$RECORD"\nexit "$EXIT"\n')
            os.chmod(stand_in, 0o755)
            ruff_log, python_log = os.path.join(folder, "ruff.log"), os.path.join(folder, "python.log")
            python = os.path.join(folder, "python")
            with open(python, "w", encoding="utf-8") as handle:
                handle.write('#!/bin/sh\nRECORD="%s" EXIT=0 exec "%s" "$@"\n' % (python_log, stand_in))
            os.chmod(python, 0o755)
            env = dict(os.environ, RUFF=stand_in, PYTHON=python, RECORD=ruff_log, EXIT=str(ruff_exit), CI="1")
            result = subprocess.run(["sh", "tools/run_all.sh"], cwd=ROOT, env=env, capture_output=True,
                                    text=True, timeout=120)
            arguments = read(ruff_log).split() if os.path.exists(ruff_log) else None
            return result, arguments, os.path.exists(python_log)

    def test_run_all_stops_when_the_linter_is_missing(self):
        env = dict(os.environ, RUFF="no-such-ruff-on-this-machine", PYTHON="false", CI="1")
        result = subprocess.run(["sh", "tools/run_all.sh"], cwd=ROOT, env=env, capture_output=True,
                                text=True, timeout=120)
        self.assertEqual(1, result.returncode, result.stdout + result.stderr)
        self.assertIn("ruff not found", result.stderr)
        self.assertNotIn("== python", result.stdout)

    def test_run_all_lints_the_whole_repository_and_stops_on_a_finding(self):
        result, arguments, tests_started = self.run_all(1)
        self.assertEqual(["check", "--no-cache", "."], arguments)
        self.assertNotEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertFalse(tests_started, "the tests ran although the linter found something")

    def test_run_all_starts_the_tests_once_the_linter_passes(self):
        result, arguments, tests_started = self.run_all(0)
        self.assertEqual(["check", "--no-cache", "."], arguments)
        self.assertTrue(tests_started, result.stdout + result.stderr)

    def test_the_settings_reach_every_python_file_in_git(self):
        result = ruff("check", "--no-cache", "--show-files", ".")
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        linted = {os.path.relpath(line.strip(), ROOT) for line in result.stdout.splitlines()
                  if line.strip().endswith(".py")}
        expected = set(tracked_python())
        self.assertTrue(expected)
        self.assertEqual([], sorted(expected - linted))

    def test_the_linter_fails_on_the_mistakes_it_is_there_for(self):
        mistakes = (
            "import os\n"                          # F401: an unused import
            "\n"
            "\n"
            "def first(pairs, labels):\n"
            "    for index, pair in pairs:\n"      # B007: a loop variable left unused
            "        print(pair)\n"
            "    print(dict(zip(pairs, labels)))\n"  # B905: zip() of lists that may differ in length
            "    return undefined_name\n"           # F821: an undefined name
        )
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "mistakes.py")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(mistakes)
            result = ruff("check", "--no-cache", "--config", os.path.join(ROOT, "ruff.toml"),
                          "--output-format", "concise", path, cwd=folder)
        self.assertEqual(1, result.returncode, result.stdout + result.stderr)
        # At least these: a newer Ruff may find more in the same lines (LESSONS T3).
        found = set(re.findall(r": ([A-Z]+\d+) ", result.stdout))
        self.assertLessEqual({"F401", "B007", "B905", "F821"}, found, result.stdout)


if __name__ == "__main__":
    unittest.main()
