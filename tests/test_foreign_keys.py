"""`build` stops when a raw file names a record that does not exist: one orphan per foreign key of
CONTRACT.md 5, each planted in the hand-made fixture. The build that must pass is the acceptance
tests' own; here all orphans go into one build, and dbt's results must name every one of them."""

import csv
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIXTURES = os.path.join(ROOT, "tests", "acceptance", "fixtures")
KEYS = [
    ("contacts", "account_id"), ("stage_transitions", "owner_rep_id"), ("product_events", "account_id"),
    ("product_events", "contact_id"), ("opportunities", "account_id"), ("opportunities", "contact_id"),
    ("opportunities", "subscription_id"), ("opportunities", "owner_rep_id"), ("subscriptions", "account_id"),
    ("subscriptions", "opportunity_id"), ("invoices", "subscription_id"), ("activities", "contact_id"),
    ("activities", "opportunity_id"), ("activities", "rep_id"),
]
ENTITIES = ["contact", "opportunity", "account"]


def plant(raw, table, column, wanted=lambda row: True):
    """Write a value nothing knows into the first filled ``column`` of a wanted row of ``table``."""
    path = os.path.join(raw, table + ".csv")
    with open(path, encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    row = next(r for r in rows if r[column] and r[column] != "orphan" and wanted(r))
    row[column] = "orphan"
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


class ForeignKeyTest(unittest.TestCase):
    def test_the_build_stops_and_names_every_orphan(self):
        temp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, temp, ignore_errors=True)
        raw, out = os.path.join(temp, "raw"), os.path.join(temp, "out")
        shutil.copytree(os.path.join(FIXTURES, "raw"), raw)
        for table, column in KEYS:
            plant(raw, table, column)
        for entity in ENTITIES:
            plant(raw, "stage_transitions", "entity_id", lambda r, e=entity: r["entity_type"] == e)
        plant(raw, "stage_transitions", "entity_type", lambda r: r["entity_id"] != "orphan")
        env = dict(os.environ, PYTHONPATH="src", PYTHONDONTWRITEBYTECODE="1", TZ="UTC")
        process = subprocess.run(
            [sys.executable, "-m", "engine", "build", "--raw", raw, "--config",
             os.path.join(FIXTURES, "engine.toml"), "--out", out],
            cwd=ROOT, env=env, capture_output=True, text=True, timeout=300, check=False)
        self.assertEqual(1, process.returncode, process.stdout[-2000:] + process.stderr[-2000:])
        target = os.path.join(out, "data", "dbt_target")
        with open(os.path.join(target, "manifest.json"), encoding="utf-8") as handle:
            nodes = json.load(handle)["nodes"]
        with open(os.path.join(target, "run_results.json"), encoding="utf-8") as handle:
            failed = [nodes[r["unique_id"]] for r in json.load(handle)["results"] if r["status"] == "fail"]
        self.assertIn("accepted_values", {n["test_metadata"]["name"] for n in failed})
        failed = [n for n in failed if n["test_metadata"]["name"] == "relationships"]
        found = {(n["attached_node"].split(".")[-1], n["column_name"]) for n in failed}
        self.assertEqual(set(), {("stg_" + table, column) for table, column in KEYS} - found)
        names = {n["name"] for n in failed}
        self.assertEqual(set(), {"stage_transitions_%s_exists" % e for e in ENTITIES} - names)


if __name__ == "__main__":
    unittest.main()
