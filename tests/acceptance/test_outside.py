"""Acceptance tests of the outside-data check (docs/architecture.md, section 6, "v1.1 Outside-data
check"): `python3 -m engine outside` maps the public dataset in outside_data/leadforge/ into the
tables of 4.1, runs the marts on it and writes two tables to <out>/dashboard/outside/. The expected
values are counted here from the dataset's own CSV files in plain Python, without the engine. Names,
rounding and rules: tests/acceptance/CONTRACT.md, last section.

The engine runs twice in this file: once on the dataset, shared by three classes, and once on a
copy with one broken key."""

import atexit
import collections
import datetime
import decimal
import os
import shutil
import subprocess
import tempfile
import types
import unittest

from . import _support as S

MODULE = os.path.join("src", "engine", "outside.py")
EXISTS = os.path.exists(os.path.join(S.ROOT, MODULE))
SKIP = "module outside missing: %s does not exist yet" % MODULE

DATA = os.path.join(S.ROOT, "outside_data", "leadforge")
COMMITTED = os.path.join(S.ROOT, "dashboard", "outside")
MARTS = os.path.join(S.ROOT, "dashboard", "data")
AS_OF = datetime.datetime(2024, 5, 1)
COHORT = "2024-01"
WINDOW_DAYS = 90

# The mapping table of the design.
SEGMENT = {"200-499": "mid_market", "500-999": "mid_market", "1000-1999": "enterprise",
           "2000+": "enterprise"}
REGION = {"US": "na", "UK": "emea"}
CHANNEL = {"partner_referral": "referral", "sdr_outbound": "outbound",
           "inbound_marketing": "inbound_marketing"}
MOTION = {"mid_market": "sales_assisted", "enterprise": "sales_led"}  # section 2
OUTCOME = {"closed_won": "won", "closed_lost": "lost", "": "open"}

COVERAGE = {"C1": "no", "C2": "yes", "C3": "no", "C4": "no", "C5": "partly", "C6": "no", "C7": "no",
            "TP": "no", "H1": "no", "H2": "no", "H3": "no", "R1": "no", "arr_bridge": "no",
            "new_arr": "yes"}
COVERAGE_COLUMNS = ["step", "name", "covered", "reason"]
RESULT_COLUMNS = ["metric", "period", "dimension", "dimension_value", "entered", "converted", "value"]
# The step of coverage.csv each metric belongs to.
METRIC_STEP = {"mql_to_sql": "C2", "opportunity_to_won": "C5", "won_deals": "new_arr",
               "new_arr": "new_arr", "avg_deal_arr": "new_arr", "median_cycle_days": "new_arr"}
WHOLE_NUMBERS = {"won_deals", "new_arr", "avg_deal_arr"}


def load(folder=DATA):
    """The dataset as published: the six tables, joined by key."""
    def keyed(table, key):
        rows = S.read_csv(os.path.join(folder, table + ".csv"))[1]
        result = {row[key]: row for row in rows}
        assert len(result) == len(rows), "%s.%s is not unique" % (table, key)
        return result
    return types.SimpleNamespace(
        accounts=keyed("accounts", "account_id"), people=keyed("contacts", "contact_id"),
        leads=keyed("leads", "lead_id"), opportunities=keyed("opportunities", "opportunity_id"),
        customers=keyed("customers", "customer_id"), subscriptions=keyed("subscriptions", "subscription_id"))


def rounded(numerator, denominator, places):
    """numerator / denominator, rounded half up to ``places`` decimals."""
    exact = decimal.Decimal(numerator) / decimal.Decimal(denominator)
    return exact.quantize(decimal.Decimal(1).scaleb(-places), rounding=decimal.ROUND_HALF_UP)


def expected_transitions(data):
    """Every stage change of the mapping: (entity type, entity, from, to, at, rep)."""
    rows = []
    for key, lead in data.leads.items():
        rows.append(("contact", key, "", "mql", S.as_datetime(lead["lead_created_at"]), lead["owner_rep_id"]))
    for key, deal in data.opportunities.items():
        lead = data.leads[deal["lead_id"]]
        rep, created = lead["owner_rep_id"], S.as_datetime(deal["created_at"])
        is_sql = lead["is_sql"] == "true"
        if is_sql:
            rows.append(("contact", deal["lead_id"], "mql", "sql", created, rep))
            rows.append(("opportunity", key, "sql", "opportunity", created, rep))
        if deal["close_outcome"]:
            rows.append(("opportunity", key, "opportunity" if is_sql else "mql", deal["close_outcome"],
                         S.as_datetime(deal["closed_at"]), rep))
    return rows


def expected_results(data):
    """results.csv as {(metric, period, dimension, dimension_value): (entered, converted, value)}."""
    deal_of_lead = {deal["lead_id"]: deal for deal in data.opportunities.values()}
    counts = collections.defaultdict(lambda: [0, 0])

    def count(metric, lead, converted):
        account = data.accounts[lead["account_id"]]
        for dimension, value in (("all", "all"), ("segment", SEGMENT[account["employee_band"]]),
                                 ("region", REGION[account["region"]]),
                                 ("channel", CHANNEL[lead["lead_source"]])):
            cell = counts[metric, COHORT, dimension, value]
            cell[0] += 1
            cell[1] += converted

    for key, lead in data.leads.items():
        if lead["lead_created_at"][:7] == COHORT:
            deal = deal_of_lead.get(key)
            converted = (lead["is_sql"] == "true" and deal is not None and (
                S.date(deal["created_at"]) - S.date(lead["lead_created_at"])).days <= WINDOW_DAYS)
            count("mql_to_sql", lead, converted)
    for deal in data.opportunities.values():
        lead = data.leads[deal["lead_id"]]
        # A deal without an SQL goes from mql to closed_won: it never enters `opportunity`.
        if lead["is_sql"] == "true" and deal["created_at"][:7] == COHORT:
            converted = deal["close_outcome"] == "closed_won" and (
                S.date(deal["closed_at"]) - S.date(deal["created_at"])).days <= WINDOW_DAYS
            count("opportunity_to_won", lead, converted)
    results = {key: (str(entered), str(converted), rounded(converted, entered, 4))
               for key, (entered, converted) in counts.items()}

    quarters = collections.defaultdict(list)
    for subscription in data.subscriptions.values():
        start = S.date(subscription["subscription_start_at"])
        deal = data.opportunities[data.customers[subscription["customer_id"]]["opportunity_id"]]
        quarters["%d-Q%d" % (start.year, (start.month + 2) // 3)].append(deal)
    for quarter, deals in quarters.items():
        arr = sum(int(deal["estimated_acv"]) for deal in deals)
        cycle = S.quantile([(S.date(d["closed_at"]) - S.date(d["created_at"])).days for d in deals], 0.5)
        for metric, value in (("won_deals", decimal.Decimal(len(deals))), ("new_arr", decimal.Decimal(arr)),
                              ("avg_deal_arr", rounded(arr, len(deals), 0)),
                              ("median_cycle_days", decimal.Decimal(str(cycle)))):
            results[metric, quarter, "all", "all"] = ("", "", value)
    return results


def folder_bytes(folder):
    files = {}
    for name in sorted(os.listdir(folder)):
        with open(os.path.join(folder, name), "rb") as handle:
            files[name] = handle.read()
    return files


_RUN = {}


def shared_run():
    """`python3 -m engine outside --out T`, once per test run; T goes when the process ends."""
    if not _RUN:
        temp = tempfile.mkdtemp(prefix="engine-outside-")
        atexit.register(shutil.rmtree, temp, True)
        _RUN["marts_before"] = folder_bytes(MARTS)
        _RUN["process"] = S.engine(["outside", "--out", temp], timeout=300)
        _RUN["marts_after"] = folder_bytes(MARTS)
        _RUN["temp"] = temp
    return types.SimpleNamespace(**_RUN, folder=os.path.join(_RUN["temp"], "dashboard", "outside"))


class OutsideCase(unittest.TestCase):
    """The shared run and the dataset; it holds no test itself."""

    @classmethod
    def setUpClass(cls):
        cls.run_ = shared_run()
        cls.data = load()

    def setUp(self):
        S.check_ok(self, self.run_.process, "engine outside")

    def table(self, name):
        path = os.path.join(self.run_.folder, name)
        self.assertTrue(os.path.isfile(path), "%s was not written" % path)
        return S.read_csv(path)


@unittest.skipUnless(EXISTS, SKIP)
class OutsideMappingTest(OutsideCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        import duckdb  # a missing duckdb fails here once the module exists; it never skips
        path = os.path.join(cls.run_.temp, "data", "warehouse.duckdb")
        cls.db = duckdb.connect(path, read_only=True) if os.path.exists(path) else None

    @classmethod
    def tearDownClass(cls):
        if cls.db is not None:
            cls.db.close()

    def setUp(self):
        super().setUp()
        self.assertIsNotNone(self.db, "the run left no data/warehouse.duckdb")

    def rows(self, entity, columns):
        """The rows of a staging model, cast to the types of CONTRACT.md 5, so only the value counts."""
        types_ = dict(S.RAW_SCHEMA[entity])
        picked = ", ".join('cast("%s" as %s)' % (column, types_[column]) for column in columns)
        return self.db.execute("select %s from staging.stg_%s" % (picked, entity)).fetchall()

    def assert_rows(self, entity, columns, expected):
        """Same rows, each as often as expected; a failure shows only a few differences."""
        actual = collections.Counter(self.rows(entity, columns))
        wanted = collections.Counter(expected)
        missing, extra = wanted - actual, actual - wanted
        self.assertFalse(missing or extra, "stg_%s %s: %d rows missing, for example %s; %d not expected, "
                         "for example %s" % (entity, columns, sum(missing.values()), list(missing)[:3],
                                             sum(extra.values()), list(extra)[:3]))

    def test_accounts(self):
        self.assertEqual(1500, len(self.data.accounts))
        self.assert_rows("accounts", ["account_id", "segment", "region", "employees", "created_at"], [
            (key, SEGMENT[a["employee_band"]], REGION[a["region"]], None, S.as_datetime(a["created_at"]))
            for key, a in self.data.accounts.items()])

    def test_contacts_are_the_leads(self):
        self.assertEqual(5000, len(self.data.leads))
        self.assert_rows(
            "contacts", ["contact_id", "account_id", "persona", "channel", "created_at", "first_name",
                         "last_name", "email"],
            [(key, lead["account_id"], self.data.people[lead["contact_id"]]["role_function"],
              CHANNEL[lead["lead_source"]], S.as_datetime(lead["lead_created_at"]), None, None, None)
             for key, lead in self.data.leads.items()])

    def test_reps(self):
        reps = {lead["owner_rep_id"] for lead in self.data.leads.values()}
        self.assertEqual(10, len(reps))
        self.assert_rows("reps", ["rep_id", "role", "team", "region"],
                         [(rep, "unknown", "unknown", "unknown") for rep in reps])

    def test_opportunities(self):
        self.assertEqual(4641, len(self.data.opportunities))
        expected = []
        for key, deal in self.data.opportunities.items():
            lead = self.data.leads[deal["lead_id"]]
            segment = SEGMENT[self.data.accounts[lead["account_id"]]["employee_band"]]
            closed = S.as_datetime(deal["closed_at"]) if deal["closed_at"] else None
            expected.append((key, lead["account_id"], deal["lead_id"], None, "new", MOTION[segment],
                             int(deal["estimated_acv"]), S.as_datetime(deal["created_at"]), closed,
                             OUTCOME[deal["close_outcome"]], None, lead["owner_rep_id"]))
        self.assert_rows("opportunities", [column for column, _ in S.RAW_SCHEMA["opportunities"]], expected)

    def test_subscriptions(self):
        self.assertEqual(1049, len(self.data.subscriptions))
        expected = []
        for key, subscription in self.data.subscriptions.items():
            customer = self.data.customers[subscription["customer_id"]]
            start = S.date(subscription["subscription_start_at"])
            arr = int(self.data.opportunities[customer["opportunity_id"]]["estimated_acv"])
            expected.append((key, customer["account_id"], customer["opportunity_id"], None, arr, start,
                             S.add_months(start, 12)))
        self.assert_rows("subscriptions", ["subscription_id", "account_id", "opportunity_id", "seats", "arr",
                                           "term_start", "term_end"], expected)

    def stage_rows(self):
        return [(kind, key, start or "", end, at, rep) for kind, key, start, end, at, rep in self.rows(
            "stage_transitions", ["entity_type", "entity_id", "from_stage", "to_stage", "at", "owner_rep_id"])]

    def test_stage_transitions(self):
        expected = expected_transitions(self.data)
        # 5,000 entries + 4,636 SQLs + 4,636 opportunities + 1,049 won + 1,168 lost.
        self.assertEqual(16489, len(expected))
        actual, wanted = collections.Counter(self.stage_rows()), collections.Counter(expected)
        self.assertEqual([], sorted((wanted - actual).elements())[:3], "stage changes missing")
        self.assertEqual([], sorted((actual - wanted).elements())[:3], "stage changes not in the mapping")

    def test_every_stage_change_is_allowed_by_lifecycle(self):
        lifecycle = S.load_toml(os.path.join(S.ROOT, "config", "lifecycle.toml"))
        allowed = {(edge["from"], edge["to"]) for edge in lifecycle["transitions"]}
        entity = {stage["id"]: stage["entity"] for stage in lifecycle["stages"]}
        number = {stage["id"]: stage["number"] for stage in lifecycle["stages"]}
        chains = collections.defaultdict(list)
        for kind, key, start, end, at, _ in self.stage_rows():
            self.assertIn((start, end), allowed, key)
            self.assertEqual(entity[end], kind, key)
            chains[kind, key].append((at, number[end], start, end))
        for key, chain in chains.items():
            chain.sort()
            for before, after in zip(chain, chain[1:], strict=False):
                self.assertEqual(before[3], after[2], "%s: a stage is skipped" % (key,))

    def test_tables_the_dataset_does_not_cover_are_empty(self):
        for entity in ("product_events", "invoices", "activities"):
            self.assertEqual([], self.rows(entity, [S.RAW_SCHEMA[entity][0][0]])[:3], entity)

    def test_keys_are_unique_and_filled(self):
        for entity, columns in S.RAW_SCHEMA.items():
            keys = [row[0] for row in self.rows(entity, [columns[0][0]])]
            self.assertNotIn(None, keys, entity)
            self.assertEqual(len(keys), len(set(keys)), entity)

    def test_every_foreign_key_resolves(self):
        keys = {entity: {row[0] for row in self.rows(entity, [columns[0][0]])}
                for entity, columns in S.RAW_SCHEMA.items()}
        target = {"account_id": "accounts", "contact_id": "contacts", "opportunity_id": "opportunities",
                  "subscription_id": "subscriptions", "rep_id": "reps", "owner_rep_id": "reps"}
        for entity, columns in S.RAW_SCHEMA.items():
            for column, _ in columns[1:]:
                if column in target:
                    found = {row[0] for row in self.rows(entity, [column])} - {None}
                    self.assertEqual([], sorted(found - keys[target[column]])[:3], "%s.%s" % (entity, column))
        plural = {"contact": "contacts", "opportunity": "opportunities", "account": "accounts"}
        orphans = [row[:2] for row in self.stage_rows() if row[1] not in keys[plural[row[0]]]]
        self.assertEqual([], orphans[:3], "stage_transitions.entity_id")

    def test_nothing_is_dated_on_or_after_as_of(self):
        for entity, columns in S.RAW_SCHEMA.items():
            for column, kind in columns:
                if kind in ("TIMESTAMP", "DATE") and column != "term_end":  # a term may end later
                    late = self.db.execute('select count(*) from staging.stg_%s where cast("%s" as timestamp) >= ?'
                                           % (entity, column), [AS_OF]).fetchone()[0]
                    self.assertEqual(0, late, "%s.%s" % (entity, column))

    def test_no_e_mail_address(self):
        for entity, columns in S.RAW_SCHEMA.items():
            for column, kind in columns:
                if kind == "VARCHAR":
                    found = self.db.execute("select count(*) from staging.stg_%s where contains(\"%s\", '@')"
                                            % (entity, column)).fetchone()[0]
                    self.assertEqual(0, found, "%s.%s" % (entity, column))

    def test_an_unknown_channel_gets_its_own_row_in_the_marts(self):
        rows = dict(self.db.execute(
            "select dimension_value, entered from marts.funnel where step = 'C2' and cohort_month = ? "
            "and dimension = 'channel'", [COHORT]).fetchall())
        expected = collections.Counter(CHANNEL[lead["lead_source"]] for lead in self.data.leads.values())
        self.assertEqual(dict(expected), {value: count for value, count in rows.items() if count})


@unittest.skipUnless(EXISTS, SKIP)
class OutsideResultsTest(OutsideCase):
    def test_coverage_has_the_rows_and_answers_of_the_design(self):
        header, rows = self.table("coverage.csv")
        self.assertEqual(COVERAGE_COLUMNS, header)
        self.assertEqual(sorted(COVERAGE), [row["step"] for row in rows])
        self.assertEqual(COVERAGE, {row["step"]: row["covered"] for row in rows})
        for row in rows:
            self.assertTrue(row["name"].strip(), "%s has no name" % row["step"])
            self.assertTrue(row["reason"].strip(), "%s has no reason" % row["step"])

    def test_results_equal_a_count_from_the_files(self):
        header, rows = self.table("results.csv")
        self.assertEqual(RESULT_COLUMNS, header)
        expected = expected_results(self.data)
        self.assertEqual(sorted(expected), [tuple(row[c] for c in RESULT_COLUMNS[:4]) for row in rows],
                         "the rows, in their order")
        for row in rows:
            key = tuple(row[c] for c in RESULT_COLUMNS[:4])
            entered, converted, value = expected[key]
            self.assertEqual((entered, converted), (row["entered"], row["converted"]), key)
            self.assertNotEqual("", row["value"], key)
            self.assertEqual(value, decimal.Decimal(row["value"]), key)
            if row["metric"] in WHOLE_NUMBERS:
                self.assertEqual(str(int(value)), row["value"], key)

    def test_known_totals(self):
        # Counted once with a separate query on the files (2026-12-30), so that a mistake in
        # expected_results, or a changed dataset, shows.
        rows = {(r["metric"], r["period"]): r for r in self.table("results.csv")[1] if r["dimension"] == "all"}
        self.assertEqual(("5000", "4636"), tuple(rows["mql_to_sql", COHORT][c] for c in ("entered", "converted")))
        self.assertEqual(("2386", "575"),
                         tuple(rows["opportunity_to_won", COHORT][c] for c in ("entered", "converted")))
        for quarter, won, arr, average, cycle in (("2024-Q1", 747, 45957639, 61523, 44),
                                                  ("2024-Q2", 302, 18257072, 60454, 64)):
            values = [float(rows[metric, quarter]["value"])
                      for metric in ("won_deals", "new_arr", "avg_deal_arr", "median_cycle_days")]
            self.assertEqual([won, arr, average, cycle], values, quarter)

    def test_an_uncovered_step_has_no_result(self):
        covered = {row["step"]: row["covered"] for row in self.table("coverage.csv")[1]}
        metrics = {row["metric"] for row in self.table("results.csv")[1]}
        self.assertEqual(set(METRIC_STEP), metrics)
        with_result = {METRIC_STEP[metric] for metric in metrics}
        self.assertEqual({step for step, answer in covered.items() if answer != "no"}, with_result)

    def test_no_e_mail_address(self):
        self.assertTrue(os.path.isdir(self.run_.folder))
        for name, content in folder_bytes(self.run_.folder).items():
            self.assertNotIn(b"@", content, name)


@unittest.skipUnless(EXISTS, SKIP)
class OutsideCommittedTest(OutsideCase):
    def test_the_committed_files_equal_a_fresh_run(self):
        self.assertTrue(os.path.isdir(COMMITTED), "dashboard/outside/ does not exist")
        fresh = folder_bytes(self.run_.folder)
        self.assertEqual(["coverage.csv", "results.csv"], sorted(fresh))
        for name, content in fresh.items():
            with open(os.path.join(COMMITTED, name), "rb") as handle:
                self.assertTrue(handle.read() == content,
                                "dashboard/outside/%s is stale: run python3 -m engine outside" % name)

    def test_git_tracks_both_files(self):
        listing = subprocess.run(["git", "-C", S.ROOT, "ls-files", "--", "dashboard/outside"],
                                 capture_output=True, text=True, check=True).stdout.split()
        csvs = [path for path in listing if path.endswith(".csv")]
        self.assertEqual(["dashboard/outside/coverage.csv", "dashboard/outside/results.csv"], sorted(csvs))

    def test_the_marts_of_this_source_are_not_published(self):
        published = [os.path.join(base, name)
                     for base, _, names in os.walk(os.path.join(self.run_.temp, "dashboard"))
                     for name in names if os.path.basename(base) != "outside"]
        self.assertEqual([], published)

    def test_the_engines_own_dashboard_data_is_untouched(self):
        self.assertTrue(self.run_.marts_before == self.run_.marts_after, "the run changed dashboard/data/")
        csvs = {name for name in self.run_.marts_after if name.endswith(".csv")}
        self.assertEqual(set(S.MART_COLUMNS), csvs)


@unittest.skipUnless(EXISTS, SKIP)
class OutsideBrokenInputTest(unittest.TestCase):
    def test_an_orphan_key_stops_the_command(self):
        # An open deal whose lead does not exist: no customer or subscription depends on it, so a
        # join that silently drops the deal would go unnoticed.
        with tempfile.TemporaryDirectory(prefix="engine-outside-broken-") as temp:
            data = os.path.join(temp, "leadforge")
            shutil.copytree(DATA, data)
            path = os.path.join(data, "opportunities.csv")
            with open(path, encoding="utf-8", newline="") as handle:
                text = handle.read()
            old = "opp_000001,lead_000001,2024-01-15,negotiation,"
            self.assertEqual(1, text.count(old))
            with open(path, "w", encoding="utf-8", newline="") as handle:
                handle.write(text.replace(old, old.replace("lead_000001", "lead_999999")))
            process = S.engine(["outside", "--data", data, "--out", os.path.join(temp, "out")], timeout=300)
        output = process.stdout + process.stderr
        self.assertEqual(1, process.returncode, output[-3000:])
        # A crash also exits 1: the command must report the broken table, not fall over.
        self.assertNotIn("Traceback (most recent call last)", output)
        self.assertIn("opportunities", output)


if __name__ == "__main__":
    unittest.main()
