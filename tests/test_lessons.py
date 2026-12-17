"""docs/LESSONS.md only grows (AGENTS.md, "Lessons"): its table keeps its header and every row
from C1 on. A rewrite that empties the file and keeps only the newest rows fails here (LESSONS
C17)."""

import os
import re
import unittest

LESSONS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "LESSONS.md")
HEADER = "| ID | Date | What happened | Cause | Fix and where it lives | Check that catches it |"


def problems(text):
    """What is wrong with the LESSONS table in ``text``; an empty list when nothing is."""
    lines = text.splitlines()
    found = []
    if not lines or lines[0] != "# LESSONS.md":
        found.append("the title line is missing")
    if HEADER not in lines:
        found.append("the table header is missing")
    for prefix in ("C", "L"):
        numbers = [int(m.group(1)) for m in (re.match(r"\| %s(\d+) \|" % prefix, line) for line in lines) if m]
        if numbers != list(range(1, len(numbers) + 1)):
            found.append("%s rows are not %s1, %s2, … in order: %s" % (prefix, prefix, prefix, numbers))
    return found


class LessonsTest(unittest.TestCase):
    def test_the_table_keeps_its_header_and_every_row(self):
        with open(LESSONS, encoding="utf-8") as handle:
            self.assertEqual([], problems(handle.read()))

    def test_a_file_holding_only_the_newest_rows_fails(self):
        self.assertTrue(problems("\n| C16 | 2026-12-17 | a | b | c | d |\n"))
        self.assertTrue(problems("# LESSONS.md\n\n%s\n|---|\n| C1 | x |\n| C3 | x |\n" % HEADER))
        self.assertEqual([], problems("# LESSONS.md\n\n%s\n|---|\n| C1 | x |\n| C2 | x |\n" % HEADER))


if __name__ == "__main__":
    unittest.main()
