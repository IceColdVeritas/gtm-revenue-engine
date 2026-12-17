"""Acceptance tests of the `warehouse` module (docs/architecture.md, section 6): every raw table
loads with the schema of 4.1; primary keys unique and not null; dbt tests pass on every model.
They load the hand-built fixture with `python3 -m engine build`. Names and types:
tests/acceptance/CONTRACT.md, sections 2, 5 and 6."""

import importlib.metadata
import json
import os
import shutil
import sys
import tempfile
import unittest

from . import _support as S

RAW = os.path.join(S.FIXTURES, "raw")
CONFIG = os.path.join(S.FIXTURES, "engine.toml")


# PATH without the user's tool folders: the engine must find dbt through the interpreter that runs
# it, never as the first `dbt` on PATH (CONTRACT.md 2).
BARE_PATH = "/usr/bin:/bin"
DBT_PROJECT = os.path.join(S.ROOT, "src", "warehouse", "dbt_project.yml")
PROFILES = os.path.join(S.ROOT, "src", "warehouse", "profiles.yml")
# CONTRACT.md 2: `flags:` at the start of a line (a comment may follow); its block runs over the
# next lines that are blank or indented (comments included) and holds the key, indented, with
# `false` and at most a comment after it. The block ends at the first non-blank line at column 0.
FLAGS_RULE = (r"(?m)^flags:[ \t]*(?:#.*)?\n(?:(?:[ \t]+.*|[ \t]*)\n)*?"
              r"[ \t]+send_anonymous_usage_stats:[ \t]*(?i:false)[ \t]*(?:#.*)?$")


def build(raw, out):
    return S.engine(["build", "--raw", raw, "--config", CONFIG, "--out", out], timeout=300, path=BARE_PATH)


def broken_copy(temp, table, change):
    """A copy of the fixture's raw folder whose ``table`` lines pass through ``change``."""
    raw = os.path.join(temp, "raw")
    shutil.copytree(RAW, raw)
    with open(os.path.join(raw, table + ".csv"), encoding="utf-8") as handle:
        lines = handle.read().splitlines()
    with open(os.path.join(raw, table + ".csv"), "w", encoding="utf-8") as handle:
        handle.write("\n".join(change(lines)) + "\n")
    return raw


@unittest.skipUnless(S.module_exists("warehouse"), S.skip_reason("warehouse"))
class WarehouseTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import duckdb  # a missing duckdb fails here once the module exists; it never skips
        cls.temp = tempfile.mkdtemp()
        cls.process = build(RAW, cls.temp)
        cls.db_path = os.path.join(cls.temp, "data", "warehouse.duckdb")
        cls.target = os.path.join(cls.temp, "data", "dbt_target")
        cls.db = duckdb.connect(cls.db_path, read_only=True) if os.path.exists(cls.db_path) else None

    @classmethod
    def tearDownClass(cls):
        if cls.db is not None:
            cls.db.close()
        shutil.rmtree(cls.temp, ignore_errors=True)

    def setUp(self):
        S.check_ok(self, self.process, "build on the fixture")
        self.assertIsNotNone(self.db, "no DuckDB file at %s" % self.db_path)

    def columns(self, schema, table):
        return self.db.execute(
            "select column_name, data_type from information_schema.columns "
            "where table_schema = ? and table_name = ? order by ordinal_position", [schema, table]).fetchall()

    def test_every_raw_table_loads_with_the_schema_of_4_1(self):
        tables = {row[0] for row in self.db.execute(
            "select table_name from information_schema.tables where table_schema = 'raw'").fetchall()}
        self.assertEqual(set(S.RAW_SCHEMA), tables)
        for table, columns in S.RAW_SCHEMA.items():
            self.assertEqual(columns, self.columns("raw", table), table)

    def test_every_row_and_every_empty_field_arrives(self):
        for table, columns in S.RAW_SCHEMA.items():
            _, rows = S.read_csv(os.path.join(RAW, table + ".csv"))
            count = self.db.execute("select count(*) from raw.%s" % table).fetchone()[0]
            self.assertEqual(len(rows), count, table)
            for column, _ in columns:
                empty = sum(1 for row in rows if row[column] == "")
                nulls = self.db.execute('select count(*) from raw.%s where "%s" is null' % (table, column)).fetchone()[0]
                self.assertEqual(empty, nulls, "%s.%s" % (table, column))

    def test_primary_keys_are_unique_and_not_null(self):
        for schema, name in (("raw", "%s"), ("staging", "stg_%s")):
            for table, columns in S.RAW_SCHEMA.items():
                key = columns[0][0]
                relation = "%s.%s" % (schema, name % table)
                total, distinct, nulls = self.db.execute(
                    'select count(*), count(distinct "%s"), count(*) - count("%s") from %s' % (key, key, relation)).fetchone()
                self.assertEqual(0, nulls, relation)
                self.assertEqual(total, distinct, relation)
                expected = len(S.read_csv(os.path.join(RAW, table + ".csv"))[1])
                self.assertEqual(expected, total, relation)

    def test_dbt_tests_pass_on_every_model(self):
        with open(os.path.join(self.target, "manifest.json"), encoding="utf-8") as handle:
            nodes = json.load(handle)["nodes"]
        with open(os.path.join(self.target, "run_results.json"), encoding="utf-8") as handle:
            results = {r["unique_id"]: r["status"] for r in json.load(handle)["results"]}
        models = {uid: node for uid, node in nodes.items() if node["resource_type"] == "model"}
        tests = {uid: node for uid, node in nodes.items() if node["resource_type"] == "test"}
        names = {node["name"] for node in models.values()}
        for table in S.RAW_SCHEMA:
            self.assertIn("stg_" + table, names)
        # CONTRACT.md 6: the schemas are exactly `staging` and `marts` (dbt-duckdb's default
        # naming would give `main_staging`; the project overrides generate_schema_name).
        for node in models.values():
            if node["name"].startswith("stg_"):
                self.assertEqual("staging", node["schema"], node["name"])
        for uid in models:
            self.assertEqual("success", results.get(uid), uid)
        for uid in tests:
            self.assertEqual("pass", results.get(uid), uid)
        tested = {dep for node in tests.values() for dep in node["depends_on"]["nodes"]}
        for uid, node in models.items():
            self.assertIn(uid, tested, "model %s has no dbt test" % node["name"])
        # Every staging model tests its primary key for unique and not_null.
        for table, columns in S.RAW_SCHEMA.items():
            uid = [u for u, node in models.items() if node["name"] == "stg_" + table][0]
            kinds = set()
            for node in tests.values():
                meta = node.get("test_metadata") or {}
                column = node.get("column_name") or meta.get("kwargs", {}).get("column_name")
                if uid in node["depends_on"]["nodes"] and column == columns[0][0]:
                    kinds.add(meta.get("name"))
            self.assertLessEqual({"unique", "not_null"}, kinds, "stg_" + table)

    def test_a_duplicate_primary_key_fails_the_build(self):
        with tempfile.TemporaryDirectory() as temp:
            raw = broken_copy(temp, "accounts", lambda lines: lines + [lines[1]])
            process = build(raw, os.path.join(temp, "out"))
            self.assertEqual(1, process.returncode, process.stdout[-2000:] + process.stderr[-2000:])

    def test_an_empty_primary_key_fails_the_build(self):
        # The last contact line loses its first field, the contact_id (CONTRACT.md 6: exit 1 on
        # an empty key); the line keeps its other fields.
        def blank_key(lines):
            last = lines[-1].split(",", 1)
            self.assertRegex(last[0], r"^con_\d{6,}$")  # the change is real
            return lines[:-1] + ["," + last[1]]

        with tempfile.TemporaryDirectory() as temp:
            raw = broken_copy(temp, "contacts", blank_key)
            process = build(raw, os.path.join(temp, "out"))
            self.assertEqual(1, process.returncode, process.stdout[-2000:] + process.stderr[-2000:])

    def test_dbt_sends_no_usage_stats_and_uses_no_packages(self):
        # CONTRACT.md 2: no network. dbt_project.yml turns anonymous usage stats off under
        # `flags:` (written at the start of a line, its keys indented with spaces or tabs, block
        # style); there is no packages.yml or dependencies.yml to download.
        with open(DBT_PROJECT, encoding="utf-8") as handle:
            text = handle.read()
        self.assertRegex(text, FLAGS_RULE, "send_anonymous_usage_stats: false not found under flags:")
        for name in ("packages.yml", "dependencies.yml"):
            self.assertFalse(os.path.exists(os.path.join(S.ROOT, "src", "warehouse", name)), name)

    def test_duckdb_never_installs_or_loads_an_extension_by_itself(self):
        # CONTRACT.md 2: DuckDB downloads a known extension on first use unless told not to; the
        # profile turns that off (settings, block style, keys indented) and lists no
        # `extensions:` to install. The test cannot cut the network; it reads the profile.
        with open(PROFILES, encoding="utf-8") as handle:
            text = handle.read()
        for setting in ("autoinstall_known_extensions", "autoload_known_extensions"):
            self.assertRegex(text, r"(?m)^[ \t]+%s:[ \t]*(?i:false)[ \t]*$" % setting, setting)
        self.assertNotRegex(text, r"(?m)^[ \t]*extensions:", "the profile installs extensions")


@unittest.skipUnless(S.module_exists("warehouse"), S.skip_reason("warehouse"))
class VersionTest(unittest.TestCase):
    """The installed versions equal the pins (CONTRACT.md 1), read in the interpreter that runs
    the tests, the one that also runs the engine. Never skips once the warehouse module exists."""

    def test_the_installed_versions_equal_the_pins(self):
        for package, pinned in S.PINNED_VERSIONS.items():
            try:
                installed = importlib.metadata.version(package)
            except importlib.metadata.PackageNotFoundError:
                installed = None
            self.assertEqual(pinned, installed, "%s in %s" % (package, sys.executable))


if __name__ == "__main__":
    unittest.main()
