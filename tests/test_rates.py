"""The committed funnel rates stay within the published figures that docs/architecture.md, section
4.2, cites (owner, 2026-12-18): Lead -> MQL and MQL -> SQL inside the cited ranges, trial -> paid and
the win rates within the design's tolerance_points of the cited figure. Fails when a config change
moves a baseline rate out of what the design claims."""

import csv
import os
import tomllib
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FUNNEL = os.path.join(ROOT, "dashboard", "data", "funnel.csv")
CONFIG = os.path.join(ROOT, "config", "engine.toml")

# Section 4.2: First Page Sage, ranges across five channels.
LEAD_TO_MQL = (0.36, 0.44)
MQL_TO_SQL = (0.26, 0.51)
# Section 4.2: single published figures.
TRIAL_TO_PAID = 0.182
# SMB is left out: its opportunities come only from a free or paid account's usage signal, and
# path1_buy_share sets how many of those buy, so no published win rate applies (review C24).
WIN_RATE = {"mid_market": 0.24, "enterprise": 0.18}


def pooled(step, dimension):
    """{dimension value: conversion rate} of the pooled mature rows of one step."""
    with open(FUNNEL, newline="", encoding="utf-8") as handle:
        return {row["dimension_value"]: float(row["conversion_rate"])
                for row in csv.DictReader(handle)
                if row["step"] == step and row["cohort_month"] == "all" and row["dimension"] == dimension
                and row["conversion_rate"]}


@unittest.skipUnless(os.path.exists(FUNNEL), "no funnel.csv")
class PublishedRatesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(CONFIG, "rb") as handle:
            cls.config = tomllib.load(handle)
        cls.tolerance = cls.config["answer_key"]["tolerance_points"]

    def assert_between(self, value, low, high, label):
        self.assertTrue(low <= value <= high, "%s %.4f outside %.2f-%.2f" % (label, value, low, high))

    def test_lead_to_mql_per_segment_lies_in_the_cited_range(self):
        rates = pooled("C1", "segment")
        self.assertEqual({"smb", "mid_market", "enterprise"}, set(rates))
        for segment, rate in rates.items():
            self.assert_between(rate, *LEAD_TO_MQL, "C1 " + segment)

    def test_mql_to_sql_per_sales_segment_lies_in_the_cited_range(self):
        rates = pooled("C2", "segment")
        for segment in ("mid_market", "enterprise"):
            self.assert_between(rates[segment], *MQL_TO_SQL, "C2 " + segment)

    def test_trial_to_paid_outside_the_planted_channel_is_near_the_cited_figure(self):
        planted = self.config["answer_key"]["trial_channel"]
        rates = {channel: rate for channel, rate in pooled("TP", "channel").items() if channel != planted}
        self.assertGreaterEqual(len(rates), 4)
        for channel, rate in rates.items():
            self.assert_between(rate, TRIAL_TO_PAID - self.tolerance, TRIAL_TO_PAID + self.tolerance, "TP " + channel)

    def test_win_rates_are_near_the_cited_medians(self):
        rates = pooled("C5", "segment")
        for segment, median in WIN_RATE.items():
            self.assert_between(rates[segment], median - self.tolerance, median + self.tolerance, "C5 " + segment)


if __name__ == "__main__":
    unittest.main()
