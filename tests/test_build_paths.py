"""`build` writes only under --out, also when --out is relative (CONTRACT.md 2). dbt reads a
relative target or log path from its project folder, src/warehouse/; this test fails when a build
with a relative --out adds or changes any file there."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECT = os.path.join(ROOT, "src", "warehouse")
FIXTURES = os.path.join(ROOT, "tests", "acceptance", "fixtures")


def snapshot(folder):
    """Every file under ``folder`` with its size and modification time."""
    found = {}
    for top, _, files in os.walk(folder):
        for name in files:
            path = os.path.join(top, name)
            info = os.stat(path)
            found[os.path.relpath(path, folder)] = (info.st_size, info.st_mtime_ns)
    return found


@unittest.skipUnless(os.path.exists(os.path.join(ROOT, "src", "engine", "warehouse.py")), "no warehouse module")
class RelativeOutTest(unittest.TestCase):
    def test_git_tracks_no_dbt_output_in_the_project(self):
        # LESSONS C16, C18: dbt output under src/warehouse/ once reached main.
        listing = subprocess.run(["git", "-C", ROOT, "ls-files", "--", "src/warehouse/data", "*dbt_target*"],
                                 capture_output=True, text=True, check=True)
        self.assertEqual("", listing.stdout)

    def test_a_relative_out_writes_nothing_into_the_dbt_project(self):
        temp = tempfile.mkdtemp()
        try:
            before = snapshot(PROJECT)
            out = os.path.relpath(os.path.join(temp, "out"), ROOT)
            env = dict(os.environ, PYTHONPATH="src", PYTHONDONTWRITEBYTECODE="1", TZ="UTC")
            process = subprocess.run(
                [sys.executable, "-m", "engine", "build", "--raw", os.path.relpath(os.path.join(FIXTURES, "raw"), ROOT),
                 "--config", os.path.join(FIXTURES, "engine.toml"), "--out", out],
                cwd=ROOT, env=env, capture_output=True, text=True, timeout=300, check=False)
            self.assertEqual(0, process.returncode, process.stdout[-2000:] + process.stderr[-2000:])
            self.assertTrue(os.path.isdir(os.path.join(temp, "out", "data", "dbt_target")))
            self.assertEqual(before, snapshot(PROJECT))
        finally:
            shutil.rmtree(temp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
