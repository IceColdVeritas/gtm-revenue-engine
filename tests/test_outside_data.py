"""The outside dataset is the one SOURCE.md describes, and the outside check never calls a step covered
without a result (LESSONS C28)."""

import csv
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "outside_data", "leadforge")


class OutsideDataTest(unittest.TestCase):
    def test_every_file_has_the_checksum_in_source_md(self):
        with open(os.path.join(DATA, "SOURCE.md"), encoding="utf-8") as handle:
            stated = dict(re.findall(r"\| `(\w+\.csv)` \| `([0-9a-f]{64})` \|", handle.read()))
        found = {}
        for name in os.listdir(DATA):
            if name.endswith(".csv"):
                with open(os.path.join(DATA, name), "rb") as handle:
                    found[name] = hashlib.sha256(handle.read()).hexdigest()
        self.assertEqual(6, len(found))
        self.assertEqual(stated, found)

    def test_every_covered_step_names_the_metrics_it_publishes(self):
        code = ("import json; from engine import outside as o; "
                "print(json.dumps([[s for s, _, covered, _ in o.COVERAGE if covered != 'no'], o.METRICS]))")
        env = dict(os.environ, PYTHONPATH="src", PYTHONDONTWRITEBYTECODE="1")
        covered, metrics = json.loads(subprocess.check_output([sys.executable, "-c", code], cwd=ROOT, env=env))
        self.assertEqual(sorted(covered), sorted(metrics))
        with open(os.path.join(ROOT, "dashboard", "outside", "results.csv"), encoding="utf-8") as handle:
            published = {row["metric"] for row in csv.DictReader(handle)}
        self.assertEqual(published, {name for names in metrics.values() for name in names})

    def test_a_covered_step_without_a_result_stops_the_check(self):
        """One day earlier, January's cohort is not mature, so the marts hold no rate."""
        with open(os.path.join(ROOT, "config", "leadforge.toml"), encoding="utf-8") as handle:
            text = handle.read()
        self.assertEqual(1, text.count("2024-05-01"))
        with tempfile.TemporaryDirectory() as temp:
            config = os.path.join(temp, "early.toml")
            with open(config, "w", encoding="utf-8") as handle:
                handle.write(text.replace("2024-05-01", "2024-04-30"))
            env = dict(os.environ, PYTHONPATH="src", PYTHONDONTWRITEBYTECODE="1", TZ="UTC")
            process = subprocess.run(
                [sys.executable, "-m", "engine", "outside", "--config", config, "--out", temp],
                cwd=ROOT, env=env, capture_output=True, text=True, timeout=300, check=False)
            self.assertEqual(1, process.returncode, process.stdout[-2000:] + process.stderr[-2000:])
            self.assertIn("mql_to_sql, opportunity_to_won", process.stderr)
            self.assertFalse(os.path.exists(os.path.join(temp, "dashboard", "outside")))


if __name__ == "__main__":
    unittest.main()
