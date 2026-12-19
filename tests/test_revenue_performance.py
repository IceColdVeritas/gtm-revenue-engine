"""revenue_performance.csv against the two marts it must agree with (funnel.csv, arr_bridge.csv),
on the committed CSVs; the acceptance test test_dashboard.py keeps those equal to a fresh run.
The dbt unit test in src/warehouse/models/marts/_marts.yml checks the flags and the flywheel on a
hand-built quarter."""

import collections
import csv
import math
import os
import unittest

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dashboard", "data")
MOTION = {"smb": "self_serve", "mid_market": "sales", "enterprise": "sales"}
FLOWS = ["new_arr", "expansion_midterm_arr", "expansion_renewal_arr", "contraction_arr", "churn_arr"]


def rows(name):
    with open(os.path.join(DATA, name), encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def quarter(month):
    return "%s-Q%d" % (month[:4], (int(month[5:7]) - 1) // 3 + 1)


def outside(rate, n, low, high):
    """The flag rule: more than 3 standard errors below low or above high."""
    if rate < low - 3 * math.sqrt(low * (1 - low) / n):
        return "low"
    if rate > high + 3 * math.sqrt(high * (1 - high) / n):
        return "high"
    return None


class RevenuePerformanceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.table = rows("revenue_performance.csv")
        cls.bridge = rows("arr_bridge.csv")
        cls.funnel = rows("funnel.csv")

    def test_one_row_per_quarter_and_motion_in_order(self):
        keys = [(r["quarter"], r["motion"]) for r in self.table]
        self.assertEqual(sorted(set(keys)), keys)
        quarters = sorted({quarter(r["month"]) for r in self.bridge})
        self.assertEqual([(q, m) for q in quarters for m in ("sales", "self_serve")], keys)

    def test_the_flywheel_balances_in_every_row(self):
        for r in self.table:
            n = {c: int(r[c]) for c in ["start_arr", "end_arr"] + FLOWS}
            self.assertEqual(n["end_arr"], n["start_arr"] + n["new_arr"] + n["expansion_midterm_arr"]
                             + n["expansion_renewal_arr"] - n["contraction_arr"] - n["churn_arr"], r["quarter"])

    def test_both_motions_add_up_to_the_monthly_arr_bridge(self):
        sums = collections.defaultdict(lambda: collections.Counter())
        start, end = {}, {}
        for r in self.bridge:
            q = quarter(r["month"])
            sums[q]["new_arr"] += int(r["new_arr"])
            sums[q]["expansion_midterm_arr"] += int(r["expansion_path1_arr"])
            sums[q]["expansion_renewal_arr"] += int(r["expansion_path2_arr"])
            sums[q]["contraction_arr"] += int(r["contraction_arr"])
            sums[q]["churn_arr"] += int(r["churn_arr"])
            start.setdefault(q, int(r["start_arr"]))
            end[q] = int(r["end_arr"])
        for q in sums:
            mine = [r for r in self.table if r["quarter"] == q]
            for column in FLOWS:
                self.assertEqual(sums[q][column], sum(int(r[column]) for r in mine), (q, column))
            self.assertEqual(start[q], sum(int(r["start_arr"]) for r in mine), q)
            self.assertEqual(end[q], sum(int(r["end_arr"]) for r in mine), q)

    def test_funnel_volumes_equal_the_funnel_mart(self):
        entered = collections.Counter()
        for r in self.funnel:
            if r["dimension"] == "segment" and r["cohort_month"] != "all":
                key = (quarter(r["cohort_month"]), MOTION[r["dimension_value"]])
                entered[key + (r["step"],)] += int(r["entered"])
        for r in self.table:
            key = (r["quarter"], r["motion"])
            self.assertEqual(entered[key + ("C1",)], int(r["leads"]), key)
            self.assertEqual(entered[key + ("C2",)] + entered[key + ("C3",)], int(r["mqls"]), key)
            self.assertEqual(entered[key + ("C4",)], int(r["sqls"]), key)
            self.assertEqual(entered[key + ("TP",)], int(r["trials"]), key)
            # C5 also counts expansion opportunities; the table counts new ones only.
            self.assertLessEqual(int(r["opportunities"]), entered[key + ("C5",)], key)

    def test_won_splits_and_the_average_deal(self):
        for r in self.table:
            won = int(r["won"])
            self.assertEqual(won, int(r["won_self_serve"]) + int(r["won_sales"]), r["quarter"])
            if won:
                # Half up, as DuckDB rounds (251,700 / 8 = 31,462.5 -> 31,463).
                self.assertEqual(math.floor(int(r["new_arr"]) / won + 0.5), int(r["avg_deal_arr"]), r["quarter"])
            else:
                self.assertEqual("", r["avg_deal_arr"])

    def test_rates_only_for_mature_quarters_and_flags_follow_the_rule(self):
        rates = ["lead_mql_rate", "mql_sql_rate", "sql_opp_rate", "win_rate", "trial_paid_rate"]
        for r in self.table:
            if r["mature"] == "0":
                self.assertEqual([""] * 5, [r[c] for c in rates], r["quarter"])
                self.assertEqual("", r["flags"], r["quarter"])
                continue
            expected = []
            checks = [("lead_mql", "lead_mql_rate", "leads", 0.36, 0.44), ("trial_paid", "trial_paid_rate", "trials", 0.182, 0.182)]
            if r["motion"] == "sales":  # sales MQLs are all C2 entries (C3 is smb only)
                checks.insert(1, ("mql_sql", "mql_sql_rate", "mqls", 0.26, 0.51))
            for token, rate, n, low, high in checks:
                if r[rate] != "":
                    side = outside(float(r[rate]), int(r[n]), low, high)
                    if side:
                        expected.append("%s_%s" % (token, side))
            self.assertEqual(" ".join(expected), r["flags"], (r["quarter"], r["motion"]))


if __name__ == "__main__":
    unittest.main()
