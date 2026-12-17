"""Acceptance tests of the `run` module (docs/architecture.md, section 6): from a clean clone, one
command ends with exit 0 and the mart CSVs; a second pass gives identical outputs (every CSV the
run writes, raw and mart, byte for byte; not the DuckDB file). A clean clone is a copy of the
files git tracks. The second pass is the dataset generated and built once per test run in another
folder (_support.shared_pipeline: generate, then build, as `run` does), so it cannot reuse the
run's data/ and the comparison also shows that the output does not depend on --out. The run
writes nothing outside data/ and the five mart CSVs. ReleaseTest never skips: once
docs/releases.md names v1, every module file must exist. Names: tests/acceptance/CONTRACT.md,
sections 1, 2 and 12."""

import hashlib
import os
import re
import shutil
import subprocess
import tempfile
import unittest

from . import _support as S


def tracked_files(*paths):
    listing = subprocess.run(["git", "-C", S.ROOT, "ls-files", "-z", "--"] + list(paths),
                             capture_output=True, check=True)
    return [p for p in listing.stdout.decode("utf-8").split("\0") if p]


def clean_clone(target):
    for path in tracked_files():
        source = os.path.join(S.ROOT, path)
        if os.path.isfile(source):
            os.makedirs(os.path.dirname(os.path.join(target, path)), exist_ok=True)
            shutil.copy2(source, os.path.join(target, path))


def all_files(folder):
    """Every file under ``folder``, relative path -> sha256."""
    files = {}
    for base, _, names in os.walk(folder):
        for name in names:
            path = os.path.join(base, name)
            with open(path, "rb") as handle:
                files[os.path.relpath(path, folder)] = hashlib.sha256(handle.read()).hexdigest()
    return files


def snapshot(clone):
    """Every CSV the run writes (data/ and dashboard/data/), path -> bytes."""
    files = {}
    for folder in ("data", os.path.join("dashboard", "data")):
        top = os.path.join(clone, folder)
        for base, _, names in os.walk(top):
            for name in names:
                if name.endswith(".csv"):
                    path = os.path.join(base, name)
                    with open(path, "rb") as handle:
                        files[os.path.relpath(path, clone)] = handle.read()
    return files


MART_PATHS = {os.path.join("dashboard", "data", name) for name in S.MART_COLUMNS}


RELEASES = os.path.join(S.ROOT, "docs", "releases.md")
# CONTRACT.md 1: "v1", "v1.0", "v1.0.0" as a word; not "v1.1", "v1.0.1", "v10" or "v1x".
RELEASE_LINE = re.compile(r"(?mi)\bv1(?:\.0)*(?![\w.]*\d)(?!\w)")


class ReleaseTest(unittest.TestCase):
    """Never skips, so no module's tests can skip at a release (CONTRACT.md 1)."""

    def test_a_released_v1_has_every_module_and_mart(self):
        text = ""
        if os.path.exists(RELEASES):
            with open(RELEASES, encoding="utf-8") as handle:
                text = handle.read()
        # A line that names v1 as a word, also written v1.0 or v1.0.0, but not v1.1 or v10
        # (AGENTS.md: the release adds its line there).
        if not RELEASE_LINE.search(text):
            return
        missing = [path for path in S.MODULE_FILES.values() if not os.path.exists(os.path.join(S.ROOT, path))]
        self.assertEqual([], missing, "v1 is released but modules are missing")
        on_disk = sorted(n for n in os.listdir(os.path.join(S.ROOT, "dashboard", "data")) if n.endswith(".csv"))
        self.assertEqual(sorted(S.MART_COLUMNS), on_disk)


@unittest.skipUnless(S.module_exists("run"), S.skip_reason("run"))
class CompletenessTest(unittest.TestCase):
    def test_every_module_exists_once_run_does(self):
        # Without this, the other modules' tests could skip for ever (CONTRACT.md 1).
        missing = [path for path in S.MODULE_FILES.values() if not os.path.exists(os.path.join(S.ROOT, path))]
        self.assertEqual([], missing)

    def test_the_mart_csvs_are_tracked_by_git(self):
        self.assertEqual(sorted(MART_PATHS), sorted(tracked_files("dashboard/data")))

    def test_git_ignores_the_generated_data(self):
        # 7: "Raw generated data (data/) goes in .gitignore".
        for path in ("data/raw/accounts.csv", "data/warehouse.duckdb", "data/dbt_target/manifest.json"):
            process = subprocess.run(["git", "check-ignore", "-q", "--no-index", path], cwd=S.ROOT,
                                     capture_output=True, text=True, check=False)
            self.assertEqual(0, process.returncode, "%s is not ignored by git" % path)


@unittest.skipUnless(S.module_exists("run"), S.skip_reason("run"))
class RunTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.mkdtemp()
        cls.clone = os.path.join(cls.temp, "clone")
        clean_clone(cls.clone)
        cls.before = all_files(cls.clone)
        cls.first = S.engine(["run"], cwd=cls.clone, timeout=600)
        cls.after = all_files(cls.clone)
        cls.first_files = snapshot(cls.clone)
        cls.shared = S.shared_pipeline(build=True)
        cls.second_files = snapshot(cls.shared.temp)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.temp, ignore_errors=True)

    def test_one_command_from_a_clean_clone_ends_with_exit_0_and_the_mart_csvs(self):
        self.assertTrue(os.path.isfile(os.path.join(self.clone, S.MODULE_FILES["run"])),
                        "src/engine/run.py is not tracked by git")
        S.check_ok(self, self.first, "python3 -m engine run in a clean clone")
        for name in S.MART_COLUMNS:
            path = os.path.join(self.clone, "dashboard", "data", name)
            self.assertTrue(os.path.isfile(path), name)
            header, rows = S.read_csv(path)
            self.assertEqual(S.MART_COLUMNS[name], header, name)
            self.assertTrue(rows, "%s is empty" % name)
        raw = sorted(n for n in os.listdir(os.path.join(self.clone, "data", "raw")) if n.endswith(".csv"))
        self.assertEqual(sorted(t + ".csv" for t in S.RAW_SCHEMA), raw)
        self.assertTrue(os.path.isfile(os.path.join(self.clone, "data", "warehouse.duckdb")))

    def test_the_run_writes_nothing_outside_data_and_the_mart_csvs(self):
        S.check_ok(self, self.first, "the first run")
        self.assertEqual([], sorted(set(self.before) - set(self.after)), "files deleted")
        changed = sorted(p for p in self.after if self.before.get(p) != self.after[p])
        outside = [p for p in changed if not p.startswith("data" + os.sep) and p not in MART_PATHS]
        self.assertEqual([], outside)
        written = sorted(n for n in os.listdir(os.path.join(self.clone, "dashboard", "data")))
        self.assertEqual(sorted(S.MART_COLUMNS), written)

    def test_a_second_pass_gives_identical_outputs(self):
        S.check_ok(self, self.first, "the run")
        S.check_ok(self, self.shared.generate, "the shared generate")
        self.assertIsNotNone(self.shared.build)
        S.check_ok(self, self.shared.build, "the shared build")
        self.assertEqual(sorted(self.first_files), sorted(self.second_files))
        for path in self.first_files:
            self.assertTrue(self.first_files[path] == self.second_files[path], "%s differs" % path)

    def test_no_email_outside_example_com(self):
        S.check_ok(self, self.first, "the first run")
        self.assertEqual([], S.foreign_emails(os.path.join(self.clone, "data", "raw")))
        self.assertEqual([], S.foreign_emails(os.path.join(self.clone, "dashboard", "data")))


if __name__ == "__main__":
    unittest.main()
