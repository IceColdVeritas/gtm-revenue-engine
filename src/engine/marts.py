"""The marts: the six dashboard tables (docs/architecture.md, section 6; tests/acceptance/CONTRACT.md,
sections 8 to 10). dbt builds them in schema `marts` (src/warehouse/models/marts/); this module
writes each to <out>/dashboard/data/<name>.csv, in a fixed row order.
"""

import csv
import datetime
import os

# CONTRACT.md 9: each mart and the row order of its CSV, given by the export's `order by all` (a
# table keeps no row order): arr_bridge in month order and activation_risk in account order
# (their first columns); funnel, handoffs and renewal_timing in a fixed order of their key columns;
# revenue_performance by quarter, then motion.
MARTS = ["funnel", "handoffs", "renewal_timing", "arr_bridge", "activation_risk", "revenue_performance"]


def cell(value):
    """A value as CONTRACT.md 5 and 9 write it: empty for NULL, timestamps and dates as text."""
    if value is None:
        return ""
    if isinstance(value, datetime.datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, datetime.date):
        return value.isoformat()
    return str(value)


def export(db, folder):
    """Write every mart of the open DuckDB connection ``db`` to ``folder``/<mart>.csv."""
    os.makedirs(folder, exist_ok=True)
    for name in MARTS:
        cursor = db.execute("select * from marts.%s order by all" % name)
        columns = [d[0] for d in cursor.description]
        with open(os.path.join(folder, name + ".csv"), "w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle, lineterminator="\n")
            writer.writerow(columns)
            for row in cursor.fetchall():
                writer.writerow([cell(value) for value in row])
