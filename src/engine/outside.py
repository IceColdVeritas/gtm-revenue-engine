"""The outside-data check (docs/architecture.md, section 6, "v1.1"): run the same marts on a dataset
somebody else made, and publish only what that dataset can prove.

Missing is not zero: on empty tables a mart reports, for example, every won account as "not
activated". So the marts themselves are not published; COVERAGE says for each step whether the
dataset covers it, and `results.csv` holds the covered steps only.
"""

import csv
import os

from . import marts, warehouse

DAY, TEXT = "DATE", "VARCHAR"
TABLES = {
    "accounts": [("account_id", TEXT), ("company_name", TEXT), ("industry", TEXT), ("region", TEXT),
                 ("employee_band", TEXT), ("estimated_revenue_band", TEXT), ("process_maturity_band", TEXT),
                 ("created_at", DAY)],
    "contacts": [("contact_id", TEXT), ("account_id", TEXT), ("job_title", TEXT), ("role_function", TEXT),
                 ("seniority", TEXT), ("buyer_role", TEXT), ("email_domain_type", TEXT), ("created_at", DAY)],
    "leads": [("lead_id", TEXT), ("contact_id", TEXT), ("account_id", TEXT), ("lead_created_at", DAY),
              ("lead_source", TEXT), ("first_touch_channel", TEXT), ("current_stage", TEXT),
              ("owner_rep_id", TEXT), ("is_sql", "BOOLEAN"), ("converted_within_90_days", "BOOLEAN"),
              ("conversion_timestamp", DAY)],
    "opportunities": [("opportunity_id", TEXT), ("lead_id", TEXT), ("created_at", DAY), ("stage", TEXT),
                      ("estimated_acv", "BIGINT"), ("close_outcome", TEXT), ("closed_at", DAY)],
    "customers": [("customer_id", TEXT), ("opportunity_id", TEXT), ("account_id", TEXT),
                  ("customer_start_at", DAY)],
    "subscriptions": [("subscription_id", TEXT), ("customer_id", TEXT), ("plan_name", TEXT),
                      ("subscription_start_at", DAY), ("subscription_status", TEXT)],
}

# step, name, covered, reason; in the order of the file.
COVERAGE = [
    ("C1", "Lead to MQL", "no", "The dataset records no stage before MQL"),
    ("C2", "MQL to SQL", "yes", "The dataset marks which leads became SQLs, and follows every lead for 90 days"),
    ("C3", "MQL to won, self-serve", "no", "The dataset has no self-serve sales"),
    ("C4", "SQL to opportunity", "no", "The dataset gives no date for the SQL, so the step cannot be measured"),
    ("C5", "Opportunity to won", "partly", "The win rate counts deals opened in January. They are followed "
     "for fewer than 90 days and many are still open, so it is a lower bound"),
    ("C6", "Won to onboarded", "no", "The dataset has no product usage"),
    ("C7", "Renewal due to renewed", "no", "No subscription reaches its end"),
    ("H1", "First SDR touch on an MQL", "no", "The dataset does not say which reps are SDRs"),
    ("H2", "Opportunity opened in time after the SQL", "no", "The dataset gives no date for the SQL"),
    ("H3", "Kickoff after a won deal", "no", "The dataset does not say which reps are CSMs"),
    ("R1", "Renewal started in time", "no", "No subscription reaches its end"),
    ("TP", "Trial to paid", "no", "The dataset has no trials"),
    ("arr_bridge", "ARR bridge, retention", "no", "No subscription reaches its end, so nothing can churn or renew"),
    ("new_arr", "New ARR from won deals", "yes", "Every won deal has a date and an estimated value"),
]
# The metrics that prove each covered step.
METRICS = {"C2": ["mql_to_sql"], "C5": ["opportunity_to_won"],
           "new_arr": ["won_deals", "new_arr", "avg_deal_arr", "median_cycle_days"]}

RATES = """
select case step when 'C2' then 'mql_to_sql' when 'C5' then 'opportunity_to_won' end as metric,
       cohort_month, dimension, dimension_value, entered, converted, conversion_rate
from marts.funnel
where step in ('C2', 'C5') and cohort_month <> 'all' and mature = 1 and entered > 0
  and dimension in ('all', 'segment', 'region', 'channel')
"""
DEALS = """
unpivot (
    select quarter, won::double as won_deals, new_arr::double as new_arr, avg_deal_arr::double as avg_deal_arr,
           median_cycle_days::double as median_cycle_days
    from marts.revenue_performance where motion = 'sales' and won > 0
) on won_deals, new_arr, avg_deal_arr, median_cycle_days into name metric value value
"""


def results(db):
    """The rows of results.csv, read from the marts."""
    rows = [tuple(marts.cell(value) for value in row) for row in db.execute(RATES).fetchall()]
    for quarter, metric, value in db.execute(DEALS).fetchall():
        rows.append((metric, quarter, "all", "all", "", "", str(value) if value % 1 else "%d" % value))
    return sorted(rows)


def write(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def check(folder, config, out):
    """Build the warehouse from the dataset in ``folder`` and write the two tables."""
    db = warehouse.connect(warehouse.transform(folder, config, out, "leadforge", TABLES), read_only=True)
    try:
        found = results(db)
    finally:
        db.close()
    present = {row[0] for row in found}
    missing = [metric for step, _, covered, _ in COVERAGE if covered != "no"
               for metric in METRICS[step] if metric not in present]
    if missing:
        raise warehouse.BuildError("no result for %s, which the coverage table calls covered: check the data, "
                                   "and that as_of is 90 days after the leads' month" % ", ".join(missing))
    target = os.path.join(out, "dashboard", "outside")
    os.makedirs(target, exist_ok=True)
    write(os.path.join(target, "coverage.csv"), ["step", "name", "covered", "reason"], COVERAGE)
    write(os.path.join(target, "results.csv"),
          ["metric", "period", "dimension", "dimension_value", "entered", "converted", "value"], found)
