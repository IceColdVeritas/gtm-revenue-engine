"""The warehouse: load the raw CSV files into DuckDB, run dbt, export the marts
(docs/architecture.md, sections 5.2 and 6; tests/acceptance/CONTRACT.md, sections 2, 5 and 6).

`build` writes only under --out: the DuckDB file, dbt's target and logs, and the mart CSVs. dbt runs
with this interpreter (its Python entry point), so the pinned dbt is the one that runs, whatever
else is on PATH.
"""

import csv
import datetime
import os
import subprocess
import sys

import duckdb

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PROJECT = os.path.join(ROOT, "src", "warehouse")

# CONTRACT.md 5: each raw file, its columns in order, and their DuckDB types.
RAW_SCHEMA = {
    "accounts": [("account_id", "VARCHAR"), ("name", "VARCHAR"), ("segment", "VARCHAR"), ("employees", "BIGINT"),
                 ("industry", "VARCHAR"), ("region", "VARCHAR"), ("created_at", "TIMESTAMP")],
    "contacts": [("contact_id", "VARCHAR"), ("account_id", "VARCHAR"), ("first_name", "VARCHAR"),
                 ("last_name", "VARCHAR"), ("persona", "VARCHAR"), ("email", "VARCHAR"), ("channel", "VARCHAR"),
                 ("created_at", "TIMESTAMP")],
    "reps": [("rep_id", "VARCHAR"), ("role", "VARCHAR"), ("team", "VARCHAR"), ("region", "VARCHAR")],
    "stage_transitions": [("transition_id", "VARCHAR"), ("entity_type", "VARCHAR"), ("entity_id", "VARCHAR"),
                          ("from_stage", "VARCHAR"), ("to_stage", "VARCHAR"), ("at", "TIMESTAMP"),
                          ("owner_rep_id", "VARCHAR")],
    "product_events": [("event_id", "VARCHAR"), ("account_id", "VARCHAR"), ("contact_id", "VARCHAR"),
                       ("event_type", "VARCHAR"), ("at", "TIMESTAMP")],
    "opportunities": [("opportunity_id", "VARCHAR"), ("account_id", "VARCHAR"), ("contact_id", "VARCHAR"),
                      ("subscription_id", "VARCHAR"), ("opportunity_type", "VARCHAR"), ("motion", "VARCHAR"),
                      ("arr", "BIGINT"), ("created_at", "TIMESTAMP"), ("closed_at", "TIMESTAMP"),
                      ("outcome", "VARCHAR"), ("lost_reason", "VARCHAR"), ("owner_rep_id", "VARCHAR")],
    "subscriptions": [("subscription_id", "VARCHAR"), ("account_id", "VARCHAR"), ("opportunity_id", "VARCHAR"),
                      ("plan", "VARCHAR"), ("seats", "BIGINT"), ("arr", "BIGINT"), ("term_start", "DATE"),
                      ("term_end", "DATE"), ("status", "VARCHAR")],
    "invoices": [("invoice_id", "VARCHAR"), ("subscription_id", "VARCHAR"), ("amount", "BIGINT"),
                 ("issued_at", "TIMESTAMP"), ("paid_at", "TIMESTAMP")],
    "activities": [("activity_id", "VARCHAR"), ("contact_id", "VARCHAR"), ("opportunity_id", "VARCHAR"),
                   ("activity_type", "VARCHAR"), ("rep_id", "VARCHAR"), ("at", "TIMESTAMP")],
}

# No extension is ever downloaded or loaded by itself (CONTRACT.md 2).
DUCKDB_SETTINGS = {"autoinstall_known_extensions": False, "autoload_known_extensions": False}


class BuildError(Exception):
    """A step of the build failed: a load error, or a failed dbt model or test."""


def connect(path, read_only=False):
    return duckdb.connect(path, read_only=read_only, config=dict(DUCKDB_SETTINGS))


def load(raw_folder, db_path):
    """Load every raw CSV into schema `raw`, with the contract's column types; empty fields are NULL."""
    if os.path.exists(db_path):
        os.remove(db_path)  # a build starts from an empty warehouse: the file is build output
    db = connect(db_path)
    try:
        db.execute("create schema raw")
        for table, columns in RAW_SCHEMA.items():
            path = os.path.join(raw_folder, table + ".csv")
            with open(path, newline="", encoding="utf-8") as handle:
                header = next(csv.reader(handle), [])
            expected = [name for name, _ in columns]
            if header != expected:
                raise BuildError("%s: columns %s, expected %s" % (path, header, expected))
            definition = ", ".join('"%s" %s' % column for column in columns)
            types = "{%s}" % ", ".join("'%s': '%s'" % column for column in columns)
            db.execute("create table raw.%s (%s)" % (table, definition))
            db.execute("insert into raw.%s select * from read_csv(?, header = true, columns = %s, "
                       "nullstr = '', quote = '\"', escape = '\"', auto_detect = false)" % (table, types), [path])
    except duckdb.Error as error:
        raise BuildError("load: %s" % error)
    finally:
        db.close()


def run_dbt(out, db_path, variables):
    """`dbt build` (every model and test) with dbt's files under ``out``/data/; raises on failure.
    dbt runs in a child process of this same interpreter (sys.executable), so the pinned dbt is the
    one that runs and its DuckDB connection is closed before the marts are exported."""
    target = os.path.join(out, "data", "dbt_target")
    logs = os.path.join(out, "data", "dbt_logs")
    env = dict(os.environ, ENGINE_DUCKDB_PATH=db_path, DBT_SEND_ANONYMOUS_USAGE_STATS="false",
               PYTHONDONTWRITEBYTECODE="1")
    args = [sys.executable, "-m", "dbt.cli.main", "build", "--project-dir", PROJECT, "--profiles-dir", PROJECT,
            "--target-path", target, "--log-path", logs, "--no-partial-parse", "--no-use-colors",
            "--vars", variables]
    process = subprocess.run(args, env=env, capture_output=True, text=True, check=False)
    if process.returncode != 0:
        raise BuildError("dbt build failed:\n%s%s" % (process.stdout[-3000:], process.stderr[-3000:]))


def export_marts(db_path, folder):
    """Write each table of schema `marts` to ``folder``/<table>.csv (CONTRACT.md 9)."""
    db = connect(db_path, read_only=True)
    try:
        tables = [row[0] for row in db.execute(
            "select table_name from information_schema.tables where table_schema = 'marts' order by table_name"
        ).fetchall()]
        if tables:
            os.makedirs(folder, exist_ok=True)
        for table in tables:
            cursor = db.execute("select * from marts.%s" % table)
            names = [d[0] for d in cursor.description]
            with open(os.path.join(folder, table + ".csv"), "w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle, lineterminator="\n")
                writer.writerow(names)
                for row in cursor.fetchall():
                    writer.writerow([cell(value) for value in row])
    finally:
        db.close()


def cell(value):
    if value is None:
        return ""
    if isinstance(value, datetime.datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, datetime.date):
        return value.isoformat()
    return str(value)


def build(raw_folder, config, out):
    """Load ``raw_folder``, run dbt with the config's [simulation] and [metrics], export the marts."""
    data = os.path.join(out, "data")
    os.makedirs(data, exist_ok=True)
    db_path = os.path.join(data, "warehouse.duckdb")
    load(raw_folder, db_path)
    sim, metrics = config["simulation"], config["metrics"]
    window = metrics["cohort_window_days"]
    if isinstance(window, bool) or not isinstance(window, int) or window < 1:
        raise BuildError("config: [metrics] cohort_window_days must be a positive whole number, not %r" % (window,))
    variables = "{start_date: '%s', as_of: '%s', cohort_window_days: %d}" % (
        sim["start_date"], sim["as_of"], metrics["cohort_window_days"])
    run_dbt(out, db_path, variables)
    export_marts(db_path, os.path.join(out, "dashboard", "data"))
