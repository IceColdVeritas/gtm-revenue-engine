"""Shared helpers for the acceptance tests: paths, the engine command, CSV reading and the
calculation rules of CONTRACT.md (business days, percentiles, maturity). Not a test file."""

import atexit
import csv
import datetime
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import types

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FIXTURES = os.path.join(ROOT, "tests", "acceptance", "fixtures")

# CONTRACT.md, section 1: the file whose existence means "the module exists".
MODULE_FILES = {
    "lifecycle": "src/engine/lifecycle.py",
    "generator": "src/engine/generator.py",
    "warehouse": "src/engine/warehouse.py",
    "marts": "src/engine/marts.py",
    "dashboard": "dashboard/data/funnel.csv",
    "run": "src/engine/run.py",
}


def module_exists(name):
    return os.path.exists(os.path.join(ROOT, MODULE_FILES[name]))


def skip_reason(name):
    return "module %s missing: %s does not exist yet" % (name, MODULE_FILES[name])


# CONTRACT.md, section 5: the raw files, their columns in order and their DuckDB types.
RAW_SCHEMA = {
    "accounts": [("account_id", "VARCHAR"), ("name", "VARCHAR"), ("segment", "VARCHAR"),
                 ("employees", "BIGINT"), ("industry", "VARCHAR"), ("region", "VARCHAR"),
                 ("created_at", "TIMESTAMP")],
    "contacts": [("contact_id", "VARCHAR"), ("account_id", "VARCHAR"), ("first_name", "VARCHAR"),
                 ("last_name", "VARCHAR"), ("persona", "VARCHAR"), ("email", "VARCHAR"),
                 ("channel", "VARCHAR"), ("created_at", "TIMESTAMP")],
    "reps": [("rep_id", "VARCHAR"), ("role", "VARCHAR"), ("team", "VARCHAR"), ("region", "VARCHAR")],
    "stage_transitions": [("transition_id", "VARCHAR"), ("entity_type", "VARCHAR"),
                          ("entity_id", "VARCHAR"), ("from_stage", "VARCHAR"), ("to_stage", "VARCHAR"),
                          ("at", "TIMESTAMP"), ("owner_rep_id", "VARCHAR")],
    "product_events": [("event_id", "VARCHAR"), ("account_id", "VARCHAR"), ("contact_id", "VARCHAR"),
                       ("event_type", "VARCHAR"), ("at", "TIMESTAMP")],
    "opportunities": [("opportunity_id", "VARCHAR"), ("account_id", "VARCHAR"), ("contact_id", "VARCHAR"),
                      ("subscription_id", "VARCHAR"), ("opportunity_type", "VARCHAR"), ("motion", "VARCHAR"),
                      ("arr", "BIGINT"), ("created_at", "TIMESTAMP"), ("closed_at", "TIMESTAMP"),
                      ("outcome", "VARCHAR"), ("lost_reason", "VARCHAR"), ("owner_rep_id", "VARCHAR")],
    "subscriptions": [("subscription_id", "VARCHAR"), ("account_id", "VARCHAR"),
                      ("opportunity_id", "VARCHAR"), ("plan", "VARCHAR"), ("seats", "BIGINT"),
                      ("arr", "BIGINT"), ("term_start", "DATE"), ("term_end", "DATE"),
                      ("status", "VARCHAR")],
    "invoices": [("invoice_id", "VARCHAR"), ("subscription_id", "VARCHAR"), ("amount", "BIGINT"),
                 ("issued_at", "TIMESTAMP"), ("paid_at", "TIMESTAMP")],
    "activities": [("activity_id", "VARCHAR"), ("contact_id", "VARCHAR"), ("opportunity_id", "VARCHAR"),
                   ("activity_type", "VARCHAR"), ("rep_id", "VARCHAR"), ("at", "TIMESTAMP")],
}
NULLABLE = {
    "stage_transitions": {"from_stage", "owner_rep_id"},
    "product_events": {"contact_id"},
    "opportunities": {"contact_id", "subscription_id", "closed_at", "lost_reason", "owner_rep_id"},
    "subscriptions": {"opportunity_id", "term_end"},  # only on a free plan (CONTRACT.md 5)
    "invoices": {"paid_at"},
    "activities": {"contact_id", "opportunity_id"},
}
ID_PREFIX = {"accounts": "acc", "contacts": "con", "reps": "rep", "stage_transitions": "trn",
             "product_events": "evt", "opportunities": "opp", "subscriptions": "sub", "invoices": "inv",
             "activities": "act"}

# CONTRACT.md, section 4.
SEGMENTS = ["smb", "mid_market", "enterprise"]
REGIONS = ["na", "emea", "apac"]
INDUSTRIES = ["software", "financial_services", "healthcare", "manufacturing", "retail",
              "professional_services"]
PERSONAS = ["cfo", "controller", "finance_manager", "accountant"]
CHANNELS = ["organic_search", "paid_search", "paid_social", "referral", "events", "outbound", "product"]
ROLES = ["sdr", "ae", "csm"]
TEAMS = ["smb", "mid_market", "enterprise"]
EVENT_TYPES = ["sign_up", "key_action", "invite", "login", "active_user", "join_request",
               "signal_usage_growth", "signal_renewal_usage"]
OPPORTUNITY_TYPES = ["new", "expansion", "renewal"]
MOTIONS = ["self_serve", "sales_assisted", "sales_led"]
OUTCOMES = ["open", "won", "lost"]
LOST_REASONS = ["price", "competitor", "no_decision", "no_budget", "timing", "missing_feature"]
PLANS = ["free", "starter", "growth", "enterprise"]
STATUSES = ["active", "renewed", "expanded", "churned", "upgraded"]
ACTIVITY_TYPES = ["email", "call", "meeting", "task"]
ENTITY_TYPES = ["contact", "opportunity", "account"]
DIMENSIONS = {
    "all": ["all"],
    "segment": SEGMENTS,
    "channel": CHANNELS,
    "region": REGIONS,
    "segment_region": ["%s|%s" % (s, r) for s in SEGMENTS for r in REGIONS],
}

# CONTRACT.md, section 7 (docs/architecture.md 3.1).
STAGES = [  # id, number, entity, owner, self_serve_owner
    ("lead", 1, "contact", "marketing", None),
    ("mql", 2, "contact", "marketing", None),
    ("sql", 3, "contact", "sdr", None),
    ("opportunity", 4, "opportunity", "ae", None),
    ("closed_won", 5, "opportunity", "ae", "none"),
    ("closed_lost", 5, "opportunity", "ae", None),
    ("onboarded", 6, "account", "csm", "automated"),
    ("renewal_due", 7, "account", "csm", "automated"),
    ("renewed", 8, "account", "csm", "automated"),
    ("expanded", 8, "account", "csm", "automated"),
    ("churned", 8, "account", "csm", "automated"),
]
STAGE_ENTITY = {s[0]: s[2] for s in STAGES}
# The "Stage" column of 3.1; stage 8 "Renewed / Expanded / Churned" is three stages.
STAGE_NAMES = {"lead": "Lead", "mql": "MQL", "sql": "SQL", "opportunity": "Opportunity",
               "closed_won": "Closed-won", "closed_lost": "Closed-lost", "onboarded": "Onboarded",
               "renewal_due": "Renewal due", "renewed": "Renewed", "expanded": "Expanded",
               "churned": "Churned"}
EDGES = frozenset([
    ("", "lead"), ("", "mql"), ("lead", "mql"), ("mql", "sql"), ("mql", "closed_won"),
    ("sql", "opportunity"), ("", "opportunity"), ("opportunity", "closed_won"),
    ("opportunity", "closed_lost"), ("closed_won", "onboarded"), ("closed_won", "renewal_due"),
    ("onboarded", "renewal_due"), ("renewal_due", "renewed"), ("renewal_due", "expanded"),
    ("renewal_due", "churned"), ("renewed", "onboarded"), ("expanded", "onboarded"),
])
# CONTRACT.md, section 8 (docs/architecture.md 3.2):
# id, from, to, path, sla, sla_kind, owner_from, owner_to, sla_days, day_unit.
STEPS = [
    ("C1", "lead", ["mql"], "all", None, None, None, None, None, None),
    ("C2", "mql", ["sql"], "sales", "H1", "handoff", "marketing", "sdr", 1, "business"),
    ("C3", "mql", ["closed_won"], "self_serve", None, None, None, None, None, None),
    ("C4", "sql", ["opportunity"], "all", "H2", "handoff", "sdr", "ae", 3, "business"),
    ("C5", "opportunity", ["closed_won"], "all", None, None, None, None, None, None),
    ("C6", "closed_won", ["onboarded"], "all", "H3", "handoff", "ae", "csm", 5, "business"),
    ("C7", "renewal_due", ["renewed", "expanded"], "all", "R1", "deadline", "csm", "csm", 0, "calendar"),
]
STEP_IDS = [s[0] for s in STEPS]
FUNNEL_STEPS = STEP_IDS + ["TP"]  # TP: trial -> paid (docs/architecture.md 4.3)
SLA_IDS = ["H1", "H2", "H3", "R1"]
SLA = {"H1": 1, "H2": 3, "H3": 5, "R1": 0}
DAY_UNIT = {"H1": "business", "H2": "business", "H3": "business", "R1": "calendar"}
SLA_STEP = {"H1": "C2", "H2": "C4", "H3": "C6", "R1": "C7"}

# CONTRACT.md, section 9.
MART_COLUMNS = {
    "funnel.csv": ["step", "cohort_month", "dimension", "dimension_value", "mature", "entered",
                   "converted", "conversion_rate", "median_days", "p90_days", "open_arr", "won_arr",
                   "lost_arr"],
    "handoffs.csv": ["sla", "step", "cohort_month", "dimension", "dimension_value", "mature",
                     "sla_days", "day_unit", "population", "met", "met_share", "median_delay_days",
                     "p90_delay_days", "sla_breach"],
    "arr_bridge.csv": ["month", "start_arr", "new_arr", "new_path1_arr", "expansion_arr",
                       "expansion_path1_arr", "expansion_path2_arr", "contraction_arr", "churn_arr",
                       "end_arr", "nrr", "grr", "path1_signals", "path2_signals"],
    "renewal_timing.csv": ["cohort_month", "dimension", "dimension_value", "mature", "renewals_due", "opened",
                           "opened_90", "opened_60", "opened_30", "share_90", "share_60", "share_30",
                           "median_days_before_end"],
    "activation_risk.csv": ["account_id", "segment", "channel", "region", "term_start",
                            "current_arr", "activated_at", "still_not_activated"],
    # Added by the owner's decision of 2026-12-19 (CONTRACT.md 9).
    "revenue_performance.csv": ["quarter", "motion", "complete", "mature", "leads", "lead_mql_rate", "mqls",
                                "mql_sql_rate", "sqls", "sql_opp_rate", "opportunities", "win_rate", "trials",
                                "trial_paid_rate", "won", "won_self_serve", "won_sales", "new_arr",
                                "avg_deal_arr", "median_cycle_days", "start_arr", "expansion_midterm_arr", "expansion_renewal_arr",
                                "contraction_arr", "churn_arr", "end_arr", "nrr", "grr", "flags"],
}

# Any e-mail address in a field; its domain is group 1.
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)")


def foreign_emails(folder):
    """Every e-mail address in any CSV under ``folder`` whose domain is not example.com."""
    bad = []
    for name in sorted(os.listdir(folder)):
        if name.endswith(".csv"):
            with open(os.path.join(folder, name), encoding="utf-8") as handle:
                for match in EMAIL.finditer(handle.read()):
                    if match.group(1).lower() != "example.com":
                        bad.append("%s: %s" % (name, match.group(0)))
    return bad


def engine(args, cwd=ROOT, timeout=600, path=None):
    """Run ``python3 -m engine <args>`` with PYTHONPATH=src, from ``cwd``, writing no bytecode.
    ``path`` replaces PATH (CONTRACT.md 2: the engine finds dbt through its own interpreter)."""
    env = dict(os.environ)
    env["PYTHONPATH"] = "src"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["TZ"] = "UTC"  # CONTRACT.md 10: every time is UTC, whatever the machine's zone
    if path is not None:
        env["PATH"] = path
    return subprocess.run([sys.executable, "-m", "engine"] + list(args), cwd=cwd, env=env,
                          capture_output=True, text=True, timeout=timeout)


_SHARED = {}


def shared_pipeline(build=False):
    """The full dataset of the committed config, generated once per test run (and built once, when
    a caller asks), shared by the generator, dashboard and run tests (CONTRACT.md 11, "Speed"):
    ``generate --out T`` and then ``build --raw T/data/raw --out T``, from the repository root,
    with the default config, lifecycle and seed. T is removed when the test process ends."""
    if "temp" not in _SHARED:
        temp = tempfile.mkdtemp(prefix="engine-shared-")
        atexit.register(shutil.rmtree, temp, True)
        _SHARED["temp"] = temp
        _SHARED["generate"] = engine(["generate", "--out", temp], timeout=300)
        _SHARED["build"] = None
    temp = _SHARED["temp"]
    raw_dir = os.path.join(temp, "data", "raw")
    if build and _SHARED["build"] is None and _SHARED["generate"].returncode == 0:
        _SHARED["build"] = engine(["build", "--raw", raw_dir, "--out", temp], timeout=600)
    return types.SimpleNamespace(temp=temp, generate=_SHARED["generate"], build=_SHARED["build"],
                                 raw_dir=raw_dir, marts_dir=os.path.join(temp, "dashboard", "data"))


def check_ok(case, process, what):
    case.assertEqual(0, process.returncode, "%s failed:\nstdout:\n%s\nstderr:\n%s"
                     % (what, process.stdout[-4000:], process.stderr[-4000:]))


def read_csv(path):
    """The header and the rows (as dicts) of a CSV file."""
    with open(path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        rows = list(reader)
        return reader.fieldnames, rows


def read_raw(folder):
    return {table: read_csv(os.path.join(folder, table + ".csv"))[1] for table in RAW_SCHEMA}


def load_toml(path):
    with open(path, "rb") as handle:
        return tomllib.load(handle)


def ts(text):
    return datetime.datetime.strptime(text, "%Y-%m-%d %H:%M:%S")


def date(text):
    return datetime.date.fromisoformat(text)


def business_days(a, b):
    """CONTRACT.md, section 10: Monday-Friday dates after a's date up to and including b's date."""
    start, end = a.date(), b.date()
    count = 0
    day = start
    while day < end:
        day += datetime.timedelta(days=1)
        if day.weekday() < 5:
            count += 1
    return count


def quantile(values, p):
    """CONTRACT.md, section 10: linear interpolation between closest ranks; None when empty.
    A value may be math.inf (a missing SLA event, infinitely late); the result is then inf when
    the position touches an infinite rank, and the exact rank value when it falls on one."""
    values = sorted(values)
    if not values:
        return None
    position = (len(values) - 1) * p
    low = int(position)
    high = min(low + 1, len(values) - 1)
    fraction = position - low
    if fraction == 0:
        return values[low]
    if math.isinf(values[high]):
        return math.inf
    return values[low] + (values[high] - values[low]) * fraction


def month_start(moment):
    return datetime.datetime(moment.year, moment.month, 1)


def next_month(moment):
    return datetime.datetime(moment.year + (moment.month == 12), moment.month % 12 + 1, 1)


def is_mature(month, as_of, window_days):
    """CONTRACT.md, section 9: month M is mature when (first day of M+1) + window <= as_of."""
    return next_month(month) + datetime.timedelta(days=window_days) <= as_of


def cohort_months(start_date, as_of):
    """Every month from start_date's month to the month of as_of - 1 day, as 'YYYY-MM'."""
    month = month_start(start_date)
    last = month_start(as_of - datetime.timedelta(days=1))
    months = []
    while month <= last:
        months.append(month.strftime("%Y-%m"))
        month = next_month(month)
    return months


def add_months(day, months):
    """``day`` plus ``months`` calendar months: the same day number, or the month's last day when
    it has fewer days (2025-01-31 + 1 month = 2025-02-28; CONTRACT.md 3.1)."""
    index = day.year * 12 + day.month - 1 + months
    year, month = divmod(index, 12)
    month += 1
    following = datetime.date(year + (month == 12), month % 12 + 1, 1)
    return datetime.date(year, month, min(day.day, (following - datetime.timedelta(days=1)).day))


# CONTRACT.md 1 and 6: the pinned versions (the owner's decision of 2026-12-16).
PINNED_VERSIONS = {"duckdb": "2.0.1", "dbt-core": "1.12.8", "dbt-duckdb": "1.12.0"}


def as_datetime(text):
    return datetime.datetime.combine(date(text), datetime.time())


def min_sample(share, tolerance):
    """Smallest n at which a binomial share's 3 standard deviations fit in the tolerance:
    3 * sqrt(p (1 - p) / n) <= t, so n >= 9 p (1 - p) / t^2 (CONTRACT.md 11)."""
    return math.ceil(9 * share * (1 - share) / tolerance ** 2)


def active_users(times_by_contact, moment):
    """3.4: distinct contacts with an active_user event in the last 30 days, that is in
    (moment - 30 days, moment] (CONTRACT.md 5)."""
    start = moment - datetime.timedelta(days=30)
    return sum(1 for times in times_by_contact.values() if any(start < t <= moment for t in times))
