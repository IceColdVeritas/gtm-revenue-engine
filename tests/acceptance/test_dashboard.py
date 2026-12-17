"""Acceptance tests of the `dashboard` module (docs/architecture.md, section 6): the mart CSVs the
Sheet reads hold every step of 3.2 with conversion, time in stage and ARR, an SLA-breach flag per
hand-off and for R1, trial -> paid by channel, and the "won but not activated" accounts with their
count and ARR; both planted problems are the largest gap in their table; the CSVs in git equal
what generate + build write with the committed config, so they are never stale. Names, "largest
gap", noise margins and tolerances: tests/acceptance/CONTRACT.md, sections 9, 11 and 12. Uses the
dataset generated and built once per test run (_support.shared_pipeline), not `run`: the run
module is built after the dashboard (CONTRACT.md 1)."""

import collections
import datetime
import math
import os
import statistics
import unittest

from . import _support as S

COMMITTED = os.path.join(S.ROOT, "dashboard", "data")


@unittest.skipUnless(S.module_exists("dashboard"), S.skip_reason("dashboard"))
class DashboardTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = S.load_toml(os.path.join(S.ROOT, "config", "engine.toml"))
        cls.shared = S.shared_pipeline(build=True)
        cls.written = cls.shared.marts_dir
        cls.tables = {}
        if cls.shared.build is not None and cls.shared.build.returncode == 0:
            for name in S.MART_COLUMNS:
                cls.tables[name] = S.read_csv(os.path.join(cls.written, name))

    def setUp(self):
        S.check_ok(self, self.shared.generate, "python3 -m engine generate (shared)")
        self.assertIsNotNone(self.shared.build)
        S.check_ok(self, self.shared.build, "python3 -m engine build (shared)")

    def csvs(self, folder):
        return sorted(name for name in os.listdir(folder) if name.endswith(".csv"))

    def test_the_csvs_in_git_equal_what_generate_and_build_write(self):
        self.assertEqual(sorted(S.MART_COLUMNS), self.csvs(self.written))
        self.assertEqual(self.csvs(self.written), self.csvs(COMMITTED))
        for name in self.csvs(self.written):
            with open(os.path.join(self.written, name), "rb") as a, open(os.path.join(COMMITTED, name), "rb") as b:
                self.assertTrue(a.read() == b.read(), "%s in git is stale: run python3 -m engine run" % name)

    def test_every_step_has_conversion_time_in_stage_and_arr(self):
        header, rows = self.tables["funnel.csv"]
        self.assertEqual(S.MART_COLUMNS["funnel.csv"], header)
        simulation = self.config["simulation"]
        months = S.cohort_months(S.as_datetime(simulation["start_date"]), S.as_datetime(simulation["as_of"]))
        totals = {(r["step"], r["cohort_month"]): r for r in rows if r["dimension"] == "all"}
        for step in S.FUNNEL_STEPS:  # C1-C7 and TP, trial -> paid
            for cohort in months + ["all"]:
                self.assertIn((step, cohort), totals)
            row = totals[(step, "all")]
            for column in ("entered", "converted", "conversion_rate", "median_days", "p90_days"):
                self.assertNotEqual("", row[column], "%s %s" % (step, column))
            self.assertGreater(int(row["converted"]), 0, step)
            for column in ("open_arr", "won_arr", "lost_arr"):
                self.assertRegex(row[column], r"^\d+$", "%s %s" % (step, column))

    def test_every_handoff_and_r1_has_an_sla_breach_flag(self):
        header, rows = self.tables["handoffs.csv"]
        self.assertEqual(S.MART_COLUMNS["handoffs.csv"], header)
        totals = {r["sla"]: r for r in rows if r["dimension"] == "all" and r["cohort_month"] == "all"}
        self.assertEqual(sorted(S.SLA_IDS), sorted(totals))
        for sla, row in totals.items():
            self.assertIn(row["sla_breach"], ("0", "1"), sla)
            self.assertEqual(str(S.SLA[sla]), row["sla_days"], sla)
            self.assertEqual(S.DAY_UNIT[sla], row["day_unit"], sla)
        for row in rows:
            self.assertIn(row["sla_breach"], ("", "0", "1"))

    def test_planted_problem_1_is_the_largest_gap_of_the_h1_table(self):
        key = self.config["answer_key"]
        # Noise margin (CONTRACT.md 11): only rows whose population is at least
        # min_sample(0.5, 0.10) = 225 are compared, so each median is within tolerance_days of
        # its true value; the planted slice's true median is at least 2 * tolerance_days above
        # every other's, so the strict comparison fails by noise in at most about 0.3 %.
        # An empty median in such a row is infinite (CONTRACT.md 9: missing touches count as
        # infinitely late), so it counts as +inf, not as a row to leave out.
        least = S.min_sample(0.5, 0.10)
        rows = [r for r in self.tables["handoffs.csv"][1] if r["sla"] == "H1" and r["cohort_month"] == "all"
                and r["dimension"] == "segment_region" and int(r["population"]) >= least]
        gap = {r["dimension_value"]: (math.inf if r["median_delay_days"] == "" else float(r["median_delay_days"]))
               - int(r["sla_days"]) for r in rows}
        planted = "%s|%s" % (key["h1_segment"], key["h1_region"])
        self.assertIn(planted, gap, "the planted slice is missing or has fewer than %d MQLs" % least)
        others = [g for value, g in gap.items() if value != planted]
        self.assertTrue(others, "no other segment and region with %d MQLs to compare" % least)
        self.assertGreater(gap[planted], max(others), gap)
        row = [r for r in rows if r["dimension_value"] == planted][0]
        self.assertEqual("1", row["sla_breach"])
        target = key["h1_median_business_days"]
        self.assertNotEqual("", row["median_delay_days"], "the planted slice's median is infinite (too many untouched MQLs)")
        median = float(row["median_delay_days"])
        self.assertLessEqual(abs(median - target), key["tolerance_days"], median)
        # 4.3 "the conversion view shows the cost in pipeline ARR": in C2's segment_region rows of
        # h1_segment, the planted row has the lowest pipeline ARR (open + won + lost) per MQL
        # (CONTRACT.md 11), up to the noise: no other row lies below it by more than 3 standard
        # errors of the difference, from the per-MQL ARR of the shared raw data.
        per_mql = {}
        for r in self.tables["funnel.csv"][1]:
            if (r["step"], r["cohort_month"], r["dimension"]) == ("C2", "all", "segment_region") \
                    and r["dimension_value"].startswith(key["h1_segment"] + "|") and int(r["entered"]) > 0:
                arr = int(r["open_arr"]) + int(r["won_arr"]) + int(r["lost_arr"])
                per_mql[r["dimension_value"]] = arr / int(r["entered"])
        self.assertIn(planted, per_mql, per_mql)
        self.assertGreater(len(per_mql), 1, per_mql)
        errors = self.per_mql_arr_errors(key["h1_segment"])
        for value, arr in per_mql.items():
            if value != planted:
                se = math.sqrt(errors.get(planted, 0.0) ** 2 + errors.get(value, 0.0) ** 2)
                self.assertGreaterEqual(arr - per_mql[planted], -3 * se,
                                        "%s has less pipeline ARR per MQL than the planted row beyond the noise: %s"
                                        % (value, per_mql))

    def per_mql_arr_errors(self, segment):
        """segment_region value -> standard error of its mean pipeline ARR per MQL: the C2 cohort
        of mature months (each contact's first MQL entry and every edge-2 entry); per entry, the ARR
        of the contact's new opportunities created at or after that C2 entry and before the
        contact's next C2 entry; SE = sample standard deviation / sqrt(n)."""
        raw = S.read_raw(self.shared.raw_dir)
        simulation = self.config["simulation"]
        as_of = S.as_datetime(simulation["as_of"])
        window = self.config["metrics"]["cohort_window_days"]
        accounts = {a["account_id"]: a for a in raw["accounts"]}
        contacts = {c["contact_id"]: c for c in raw["contacts"]}
        entries, seen = collections.defaultdict(list), set()  # contact -> its C2 entry times
        for row in sorted(raw["stage_transitions"], key=lambda r: (r["at"], r["transition_id"])):
            if row["to_stage"] != "mql":
                continue
            first = row["entity_id"] not in seen
            seen.add(row["entity_id"])
            if first or row["from_stage"] == "":  # the first MQL, and every edge-2 MQL (CONTRACT.md 8)
                entries[row["entity_id"]].append(S.ts(row["at"]))
        values = collections.defaultdict(list)
        for contact, times in entries.items():
            account = accounts[contacts[contact]["account_id"]]
            if account["segment"] != segment:
                continue
            for i, start in enumerate(times):
                if not S.is_mature(S.month_start(start), as_of, window):
                    continue
                # CONTRACT.md 9: the contact's new opportunities created at or after this entry
                # and before its next C2 entry, so none is counted twice.
                end = times[i + 1] if i + 1 < len(times) else None
                arr = sum(int(o["arr"]) for o in raw["opportunities"]
                          if o["opportunity_type"] == "new" and o["contact_id"] == contact
                          and S.ts(o["created_at"]) >= start and (end is None or S.ts(o["created_at"]) < end))
                values["%s|%s" % (segment, account["region"])].append(arr)
        return {k: statistics.stdev(v) / math.sqrt(len(v)) for k, v in values.items() if len(v) > 1}

    def test_planted_problem_2_is_the_largest_gap_of_the_trial_to_paid_table(self):
        key = self.config["answer_key"]
        rows = [r for r in self.tables["funnel.csv"][1] if r["step"] == "TP" and r["cohort_month"] == "all"]
        total = [r for r in rows if r["dimension"] == "all"][0]
        channels = {r["dimension_value"]: r for r in rows if r["dimension"] == "channel" and int(r["entered"]) > 0}
        planted = key["trial_channel"]
        self.assertIn(planted, channels)
        self.assertNotEqual("", total["conversion_rate"], "TP all has no conversion rate")
        gap = {c: float(total["conversion_rate"]) - float(r["conversion_rate"]) for c, r in channels.items()}
        others = [c for c in channels if c != planted]
        self.assertTrue(others, "no other channel to compare")
        self.assertGreater(gap[planted], max(gap[c] for c in others), gap)
        # Noise margin (CONTRACT.md 11): every other channel's rate is above the planted one's by
        # at least tolerance_points - 3 SE, with 3 SE <= tolerance_points.
        n1, c1 = int(channels[planted]["entered"]), int(channels[planted]["converted"])
        for channel in others:
            n0, c0 = int(channels[channel]["entered"]), int(channels[channel]["converted"])
            p1, p0 = c1 / n1, c0 / n0
            se = math.sqrt(p1 * (1 - p1) / n1 + p0 * (1 - p0) / n0)
            self.assertLessEqual(3 * se, key["tolerance_points"],
                                 "%s against %s: data too small to tell apart (3 SE = %.4f)" % (channel, planted, 3 * se))
            self.assertGreaterEqual(p0 - p1, key["tolerance_points"] - 3 * se, "%s %.4f, %s %.4f" % (channel, p0, planted, p1))
        other_entered = sum(int(channels[c]["entered"]) for c in others)
        other_converted = sum(int(channels[c]["converted"]) for c in others)
        self.assertGreater(other_converted, 0, "no other channel's trial bought: the ratio is undefined")
        ratio = float(channels[planted]["conversion_rate"]) / (other_converted / other_entered)
        target = key["trial_rate_ratio"]
        self.assertLessEqual(abs(ratio - target), key["trial_ratio_tolerance_relative"] * target, ratio)
        # 4.3: its volume is at least the mean m of the other channels' sign-ups, less the noise
        # margin 3 * sqrt(m) (CONTRACT.md 11).
        mean = other_entered / len(others)
        self.assertGreaterEqual(int(channels[planted]["entered"]), mean - 3 * math.sqrt(mean))

    def test_won_but_not_activated_accounts_with_count_and_arr(self):
        header, rows = self.tables["activation_risk.csv"]
        self.assertEqual(S.MART_COLUMNS["activation_risk.csv"], header)
        self.assertTrue(rows, "no won-but-not-activated account")
        ids = [r["account_id"] for r in rows]
        self.assertEqual(sorted(set(ids)), ids)
        for row in rows:
            self.assertRegex(row["current_arr"], r"^\d+$", row["account_id"])
            self.assertEqual(row["activated_at"] == "", row["still_not_activated"] == "1", row["account_id"])
        self.assertTrue([r for r in rows if r["still_not_activated"] == "1"], "no account still not activated")
        # Its size (3.3, design parameter 15 %): the rows / the won accounts whose first term
        # started at least 30 days before as_of, from the run's raw data (CONTRACT.md 9).
        raw = S.read_raw(self.shared.raw_dir)
        as_of = S.as_datetime(self.config["simulation"]["as_of"])
        won = {o["opportunity_id"] for o in raw["opportunities"] if o["opportunity_type"] == "new" and o["outcome"] == "won"}
        counted = [s for s in raw["subscriptions"] if s["opportunity_id"] in won
                   and S.as_datetime(s["term_start"]) + datetime.timedelta(days=30) <= as_of]
        key = self.config["answer_key"]
        self.assertGreaterEqual(len(counted), S.min_sample(key["not_activated_share"], key["tolerance_points"]))
        self.assertLessEqual(abs(len(rows) / len(counted) - key["not_activated_share"]), key["tolerance_points"],
                             "%d of %d" % (len(rows), len(counted)))

    def test_renewal_timing_is_shown(self):
        # 3.3 "Renewal timing", for the tiers of milestone 4: every renewal of a mature cohort
        # counted against 90, 60 and 30 days; the shares never grow with the tier's length.
        header, rows = self.tables["renewal_timing.csv"]
        self.assertEqual(S.MART_COLUMNS["renewal_timing.csv"], header)
        total = [r for r in rows if r["cohort_month"] == "all" and r["dimension"] == "all"][0]
        self.assertGreater(int(total["renewals_due"]), 0)
        self.assertLessEqual(float(total["share_90"]), float(total["share_60"]))
        self.assertLessEqual(float(total["share_60"]), float(total["share_30"]))

    def test_no_email_outside_example_com(self):
        self.assertEqual([], S.foreign_emails(self.written))
        self.assertEqual([], S.foreign_emails(COMMITTED))


if __name__ == "__main__":
    unittest.main()
