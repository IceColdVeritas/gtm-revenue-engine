"""Tests of src/engine/dates.py: the date helpers of the generator (CONTRACT.md, sections 5 and 10)."""

import datetime
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from engine.dates import add_business_days, add_years

D = datetime.date


class AddBusinessDaysTest(unittest.TestCase):
    def test_zero_days_is_the_same_day(self):
        self.assertEqual(D(2025, 1, 1), add_business_days(D(2025, 1, 1), 0))
        self.assertEqual(D(2025, 1, 4), add_business_days(D(2025, 1, 4), 0))  # a Saturday

    def test_within_a_week(self):
        self.assertEqual(D(2025, 1, 2), add_business_days(D(2025, 1, 1), 1))  # Wednesday -> Thursday
        self.assertEqual(D(2025, 1, 3), add_business_days(D(2025, 1, 1), 2))

    def test_the_weekend_is_skipped(self):
        self.assertEqual(D(2025, 1, 6), add_business_days(D(2025, 1, 3), 1))  # Friday -> Monday
        self.assertEqual(D(2025, 1, 6), add_business_days(D(2025, 1, 4), 1))  # Saturday -> Monday
        self.assertEqual(D(2025, 1, 6), add_business_days(D(2025, 1, 5), 1))  # Sunday -> Monday
        self.assertEqual(D(2025, 1, 10), add_business_days(D(2025, 1, 3), 5))  # Friday -> next Friday

    def test_it_counts_like_the_contract(self):
        # CONTRACT.md 10: the delay from a to b is the number of Monday-Friday dates after a up to b.
        start = D(2025, 1, 1)
        for n in range(15):
            end = add_business_days(start, n)
            days = [start + datetime.timedelta(days=i) for i in range(1, (end - start).days + 1)]
            self.assertEqual(n, sum(1 for day in days if day.weekday() < 5), n)


class AddYearsTest(unittest.TestCase):
    def test_one_year_later(self):
        self.assertEqual(D(2026, 3, 15), add_years(D(2025, 3, 15)))

    def test_29_february_becomes_28_february(self):
        self.assertEqual(D(2025, 2, 28), add_years(D(2024, 2, 29)))


if __name__ == "__main__":
    unittest.main()
