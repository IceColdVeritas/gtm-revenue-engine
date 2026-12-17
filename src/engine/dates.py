"""Date helpers shared by the engine (tests/acceptance/CONTRACT.md, sections 5 and 10)."""

import datetime


def add_years(day, years=1):
    """``day`` plus whole years; 29 February becomes 28 February in a year without it
    (CONTRACT.md 5: a term ends one year after it starts)."""
    try:
        return day.replace(year=day.year + years)
    except ValueError:
        return day.replace(year=day.year + years, day=28)


def add_business_days(day, n):
    """The date ``n`` business days (Monday to Friday) after ``day``; ``day`` itself when n is 0.

    It counts like CONTRACT.md 10: only the dates after ``day`` that fall on Monday to Friday.
    Examples: Wednesday 2025-01-01 + 1 = Thursday 2025-01-02; Friday 2025-01-03 + 1 = Monday
    2025-01-06; Saturday 2025-01-04 + 1 = Monday 2025-01-06; any day + 0 = that day.
    """
    while n > 0:
        day += datetime.timedelta(days=1)
        if day.weekday() < 5:
            n -= 1
    return day
