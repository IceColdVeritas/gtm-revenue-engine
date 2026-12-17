"""Acceptance tests of the `marts` module (docs/architecture.md, section 6): on a hand-built
fixture with known answers, conversion rates, medians, 90th percentiles and SLA shares equal the
hand calculation; the ARR bridge balances (start + new + expansion - contraction - churn = end)
for every month; every step of 3.2 has a row per cohort; the "won but not activated" accounts and
their ARR equal the hand calculation. Each mart CSV comes from a dbt model in the `marts` schema
(CONTRACT.md, section 6).

The fixture is tests/acceptance/fixtures/ (CONTRACT.md, section 13); `python3 -m engine build`
loads it and writes the mart CSVs. Every rule used below is in CONTRACT.md, sections 8 to 10:
cohort = month of entering the step's `from` stage; converted = reached a `to` stage within 90
days (inclusive); time in stage = exit - entry over every entity with a recorded exit from the
`from` stage, converted or not and with no window (3.3); days = timestamp difference / 86,400;
percentiles by linear interpolation
(position p * (n - 1)); H1-H3 delays in business days = Monday-Friday dates after the entry date
up to the event date, no holidays; R1 delays in calendar days = event date - entry date;
as_of 2026-07-01, so 2025-01 .. 2026-03 are mature and 2026-04 .. 2026-06 not.

Times used below (fixture stage_transitions.csv; d = days):
  C1 lead -> mql: con1 01-06 09:00 -> 01-10 15:00 = 4.25 d; con2 01-08 11:00 -> 01-15 09:00
     = 6 d 22 h = 6.916667 d; con3 01-10 00:00 -> 01-12 00:00 = 2.0; con4 01-20 09:00 -> 01-24 09:00
     = 4.0; con5 01-14 10:00 -> 01-21 10:00 = 7.0; con6 none; con7 02-03 -> 02-05 09:00 = 2.0;
     con10 05-14 09:00 -> 05-17 10:00 = 3 d 1 h = 3.041667; con9 2025-09-02 09:00 -> 09-04 09:00
     = 2.0; con8 (2026-04, not mature) 4.0. con11 enters at MQL (a free account's signal): not in
     C1. con2 enters Lead a second time on 2025-10-01 (its account acc2 has the closed-lost opp2):
     a contact counts once per step, in the cohort of its first entry (CONTRACT.md 8), so the
     2025-10 cohort stays empty and con2 is not counted twice.
  C2 mql -> sql (sales path: mid_market, enterprise, and MQLs entered by a free account's signal):
     con1 01-10 15:00 -> 01-20 09:00 = 9.75; con2 01-15 09:00 -> 01-27 09:00 = 12.0; con5 01-21
     10:00 -> 01-28 10:00 = 7.0; con10 05-17 10:00 -> 05-28 09:00 = 10 d 23 h = 10.958333;
     con11 (smb, signal) 06-16 10:00 -> 06-20 09:00 = 3 d 23 h = 3.958333; con9 (enterprise)
     2025-09-04 09:00 -> 09-08 09:00 = 4.0. con4 (smb, already an MQL since 01-24 by its trial,
     in C3) enters MQL again on Mon 2025-03-17 10:00 by the free account acc4's signal (edge 2): an
     edge-2 MQL is always a C2 entry and enters H1, even after an earlier MQL (CONTRACT.md 8,
     chosen here); it never reaches SQL, so it has no recorded exit and no time.
  C3 mql -> closed_won (smb MQLs from a Lead): con3 01-12 00:00 -> 01-23 12:00 = 11 d 12 h
     = 11.5; con4 none (its trial ends: no recorded exit); con7 02-05 09:00 -> 02-12 09:00 = 7.0.
  C4 sql -> opportunity: con1 01-20 09:00 -> 01-22 09:00 = 2.0; con2 01-27 09:00 -> 02-03 14:00
     = 7 d 5 h = 7.208333; con5 01-28 10:00 -> 01-31 10:00 = 3.0; con10 05-28 09:00 -> 06-02
     12:00 = 5 d 3 h = 5.125; con11 06-20 09:00 -> 06-24 09:00 = 4.0; con9 (SQL 2025-09-08) never
     gets an opportunity: entered, not converted, no recorded exit.
  C5 opportunity -> closed_won (every opportunity, also path-1 expansion ones): opp1 01-22 09:00
     -> 02-14 12:00 = 23.125; opp4 01-31 10:00 -> 03-31 10:00 = 59.0; opp2 02-03 14:00 -> lost
     03-20 10:00 = 44 d 20 h = 44.833333 (an exit, not converted); opp11 06-02 12:00 -> 09-01
     12:00 = 91.0, past the 90-day window, so not converted (its ARR still counts as won, its time
     counts); opp12 06-24 09:00 -> 07-01 09:00 = 7.0; opp13 (expansion, acc7) 08-05 09:00 ->
     08-20 09:00 = 15.0; opp14 (expansion, acc5) 2026-03-05 09:00 -> 03-31 09:00 = 26.0;
     opp6 (2026-04) open.
  C6 closed_won -> onboarded (new opportunities only): opp3 01-23 12:00 -> 01-30 12:00 = 7.0;
     opp5 02-12 09:00 -> 02-20 09:00 = 8.0; opp1 02-14 12:00 -> 03-03 12:00 = 17.0; opp4 not activated,
     its account leaves closed_won to renewal_due: 03-31 10:00 -> 12-31 00:00 = 274 d 14 h =
     274.583333; opp12 not activated: 07-01 09:00 -> 2026-04-02 00:00 = 275 d - 9 h = 274.625;
     opp11 09-01 12:00 -> 09-10 12:00 = 9.0.
  C7 renewal_due -> renewed/expanded: acc3 2025-10-25 -> churned 2026-01-23 = 90.0 (an exit); acc7 11-14 -> 2026-02-12 = 90.0;
     acc1 11-16 -> 2026-02-14 = 90.0; acc5 12-31 -> 2026-03-31 = 90.0 (all at 00:00);
     acc4 2026-04-02 and acc9 2026-06-03 not mature, no outcome yet.
  TP trial -> paid (smb Leads entered with a sign_up event): con3 01-10 00:00 -> closed_won 01-23
     12:00 = 13 d 12 h = 13.5; con4 (01-20) never buys itself; con7 02-03 09:00 -> 02-12 09:00
     = 9.0. con6 (smb) has no sign_up event: not a trial.
"""

import json
import os
import shutil
import tempfile
import unittest

from . import _support as S

RAW = os.path.join(S.FIXTURES, "raw")
CONFIG = os.path.join(S.FIXTURES, "engine.toml")
MONTHS = ["2025-%02d" % m for m in range(1, 13)] + ["2026-%02d" % m for m in range(1, 7)]
IMMATURE = {"2026-04", "2026-05", "2026-06"}
N = None  # an empty field

# (entered, converted, conversion_rate, median_days, p90_days, open_arr, won_arr, lost_arr)
# for dimension all; cohorts not listed are empty: (0, 0, N, N, N, 0, 0, 0) when mature,
# (0, N, N, N, N, 0, 0, 0) when not.
FUNNEL_ALL = {
    "C1": {
        # con1..con6 enter; con6 never converts: 5/6. Times 2.0, 4.0, 4.25, 6.916667, 7.0:
        # median = 4.25; p90 at 0.9*4 = 3.6: 6.916667 + 0.6*(7.0 - 6.916667) = 6.966667.
        # ARR of their new opportunities: won opp1 24000 + opp3 3000 + opp4 12000 = 39000; lost opp2 60000.
        "2025-01": (6, 5, 5 / 6, 4.25, 6.966667, 0, 39000, 60000),
        "2025-02": (1, 1, 1.0, 2.0, 2.0, 0, 6000, 0),  # con7; won opp5 6000
        "2025-05": (1, 1, 1.0, 3.041667, 3.041667, 0, 18000, 0),  # con10; won opp11 18000
        "2025-09": (1, 1, 1.0, 2.0, 2.0, 0, 0, 0),  # con9, the closed-lost account's new Lead
        "2026-04": (1, N, N, N, N, 80000, 0, 0),  # con8, not mature; open opp6 80000
        # all = mature months: 9 entered (6 + con7 + con10 + con9), 8 converted = 8/9 = 0.888889;
        # times 2, 2, 2, 3.041667, 4, 4.25, 6.916667, 7: median at 0.5*7 = 3.5:
        # (3.041667 + 4)/2 = 3.520833; p90 at 0.9*7 = 6.3: 6.916667 + 0.3*0.083333 = 6.941667.
        # Won 39000 + 6000 + 18000 = 63000; con9 has no opportunity.
        "all": (9, 8, 8 / 9, 3.520833, 6.941667, 0, 63000, 60000),
    },
    "C2": {
        # con1, con2, con5 all reach SQL: 3/3; times 7.0, 9.75, 12.0: median 9.75;
        # p90 at 1.8: 9.75 + 0.8*2.25 = 11.55. ARR: won 24000 + 12000, lost 60000.
        "2025-01": (3, 3, 1.0, 9.75, 11.55, 0, 36000, 60000),
        # con4 (edge 2) does not convert and has no time; it has no new opportunity of its own
        # (opp12's contact is con11), so no ARR.
        "2025-03": (1, 0, 0.0, N, N, 0, 0, 0),
        "2025-05": (1, 1, 1.0, 10.958333, 10.958333, 0, 18000, 0),  # con10
        "2025-06": (1, 1, 1.0, 3.958333, 3.958333, 0, 4800, 0),  # con11; won opp12 4800
        "2025-09": (1, 1, 1.0, 4.0, 4.0, 0, 0, 0),  # con9, no opportunity
        "2026-04": (1, N, N, N, N, 80000, 0, 0),
        # 6/7 (con4 not converted); times 3.958333, 4, 7, 9.75, 10.958333, 12: median at 2.5:
        # (7 + 9.75)/2 = 8.375; p90 at 0.9*5 = 4.5: 10.958333 + 0.5*1.041667 = 11.479167.
        # Won 36000 + 18000 + 4800 = 58800.
        "all": (7, 6, 6 / 7, 8.375, 11.479167, 0, 58800, 60000),
    },
    "C3": {
        "2025-01": (2, 1, 0.5, 11.5, 11.5, 0, 3000, 0),  # con3 buys, con4 does not
        "2025-02": (1, 1, 1.0, 7.0, 7.0, 0, 6000, 0),  # con7
        # 2/3; times 7.0, 11.5: median 9.25; p90 at 0.9: 7 + 0.9*4.5 = 11.05.
        "all": (3, 2, 2 / 3, 9.25, 11.05, 0, 9000, 0),
    },
    "C4": {
        # 3/3; times 2.0, 3.0, 7.208333: median 3.0; p90 at 1.8: 3 + 0.8*4.208333 = 6.366667.
        "2025-01": (3, 3, 1.0, 3.0, 6.366667, 0, 36000, 60000),
        "2025-05": (1, 1, 1.0, 5.125, 5.125, 0, 18000, 0),  # con10
        "2025-06": (1, 1, 1.0, 4.0, 4.0, 0, 4800, 0),  # con11
        "2025-09": (1, 0, 0.0, N, N, 0, 0, 0),  # con9: no opportunity, no recorded exit
        "2026-04": (1, N, N, N, N, 80000, 0, 0),
        # 5/6 (con9 not converted, no time); times 2, 3, 4, 5.125, 7.208333: median 4.0;
        # p90 at 3.6: 5.125 + 0.6*2.083333 = 6.375.
        "all": (6, 5, 5 / 6, 4.0, 6.375, 0, 58800, 60000),
    },
    "C5": {
        # opp1 and opp4 won: 2/2; times 23.125, 59.0: median 41.0625; p90 23.125 + 0.9*35.875 = 55.4125.
        "2025-01": (2, 2, 1.0, 41.0625, 55.4125, 0, 36000, 0),
        "2025-02": (1, 0, 0.0, 44.833333, 44.833333, 0, 0, 60000),  # opp2 lost after 44.833333
        # opp11 won after 91 days (outside the window), opp12 won after 7.0: 1/2; won 18000 + 4800.
        # Times 7.0, 91.0: median 49.0; p90 7 + 0.9*84 = 82.6.
        "2025-06": (2, 1, 0.5, 49.0, 82.6, 0, 22800, 0),
        "2025-08": (1, 1, 1.0, 15.0, 15.0, 0, 3000, 0),  # opp13, path-1 expansion
        "2026-03": (1, 1, 1.0, 26.0, 26.0, 0, 4000, 0),  # opp14, path-1 expansion
        "2026-04": (1, N, N, N, N, 80000, 0, 0),  # opp6 open, not mature
        # 5/7; times 7, 15, 23.125, 26, 44.833333, 59, 91: median 26.0; p90 at 0.9*6 = 5.4:
        # 59 + 0.4*32 = 71.8. Won 36000 + 22800 + 3000 + 4000 = 65800.
        "all": (7, 5, 5 / 7, 26.0, 71.8, 0, 65800, 60000),
    },
    "C6": {
        "2025-01": (1, 1, 1.0, 7.0, 7.0, 0, 3000, 0),  # opp3
        # opp5 8.0, opp1 17.0: median 12.5; p90 8 + 0.9*9 = 16.1. ARR 6000 + 24000.
        "2025-02": (2, 2, 1.0, 12.5, 16.1, 0, 30000, 0),
        "2025-03": (1, 0, 0.0, 274.583333, 274.583333, 0, 12000, 0),  # opp4: won, not activated
        "2025-07": (1, 0, 0.0, 274.625, 274.625, 0, 4800, 0),  # opp12: won, not activated
        "2025-09": (1, 1, 1.0, 9.0, 9.0, 0, 18000, 0),  # opp11
        # 4/6 (opp13, opp14 are expansions: not in C6); times 7, 8, 9, 17, 274.583333, 274.625:
        # median (9 + 17)/2 = 13.0; p90 at 0.9*5 = 4.5: 274.583333 + 0.5*0.041667 = 274.604167.
        # ARR 3000 + 30000 + 12000 + 4800 + 18000 = 67800.
        "all": (6, 4, 2 / 3, 13.0, 274.604167, 0, 67800, 0),
    },
    "C7": {
        # The window's boundary (CONTRACT.md 10): every renewal here lands at exactly 90.0 days
        # (00:00 to 00:00, UTC; the tests run the engine with TZ=UTC), and 90.0 <= 90 converts. A
        # strict "< 90" or a local-time shift across a daylight-saving change would turn the
        # 2025-11 and 2025-12 rows to not converted.
        "2025-10": (1, 0, 0.0, 90.0, 90.0, 0, 0, 3000),  # acc3 churned at 90.0: sub1 3000 lost
        # acc7 renewed with contraction (opp8's term 7500), acc1 expanded (30000), both at 90.0
        # days: won 7500 + 30000 = 37500.
        "2025-11": (2, 2, 1.0, 90.0, 90.0, 0, 37500, 0),
        "2025-12": (1, 1, 1.0, 90.0, 90.0, 0, 9000, 0),  # acc5 renewed at 9000
        "2026-04": (1, N, N, N, N, 4800, 0, 0),  # acc4, not mature: expiring sub10 4800 open
        "2026-06": (1, N, N, N, N, 18000, 0, 0),  # acc9, not mature: expiring sub8 18000 open
        # Won = the arr of the won renewal opportunity's term: opp8 7500 + opp9 30000 + opp10 9000
        # = 46500 (acc5's add-on sub12, also starting 2026-03-31, is no renewal).
        "all": (4, 3, 0.75, 90.0, 90.0, 0, 46500, 3000),
    },
    "TP": {
        "2025-01": (2, 1, 0.5, 13.5, 13.5, 0, 3000, 0),  # con3 buys, con4 does not
        "2025-02": (1, 1, 1.0, 9.0, 9.0, 0, 6000, 0),  # con7
        # 2/3; times 9.0, 13.5: median 11.25; p90 9 + 0.9*4.5 = 13.05.
        "all": (3, 2, 2 / 3, 11.25, 13.05, 0, 9000, 0),
    },
}

# Rows of cohort all for other dimensions; values not listed in a checked dimension are empty
# (0, 0, N, N, N, 0, 0, 0).
FUNNEL_DIMENSIONS = {
    ("C1", "segment"): {
        # smb: con3, con4, con6, con7: 3/4; times 2.0, 2.0, 4.0: median 2.0; p90 2 + 0.8*2 = 3.6.
        "smb": (4, 3, 0.75, 2.0, 3.6, 0, 9000, 0),
        # mid_market: con1 4.25, con5 7.0, con10 3.041667: median 4.25; p90 at 1.8:
        # 4.25 + 0.8*2.75 = 6.45. Won 24000 + 12000 + 18000 = 54000.
        "mid_market": (3, 3, 1.0, 4.25, 6.45, 0, 54000, 0),
        # con2 6.916667, con9 2.0: 2/2; median 4.458333; p90 2 + 0.9*4.916667 = 6.425.
        "enterprise": (2, 2, 1.0, 4.458333, 6.425, 0, 0, 60000),
    },
    ("C1", "region"): {
        # na: con2, con3, con6, con9: 3/4; times 2.0 (con3), 2.0 (con9), 6.916667: median 2.0;
        # p90 at 1.8: 2 + 0.8*4.916667 = 5.933333.
        "na": (4, 3, 0.75, 2.0, 5.933333, 0, 3000, 60000),
        # emea: con1 4.25, con5 7.0: median 5.625; p90 4.25 + 0.9*2.75 = 6.725.
        "emea": (2, 2, 1.0, 5.625, 6.725, 0, 36000, 0),
        # apac: con4 4.0, con7 2.0, con10 3.041667: median 3.041667; p90 at 1.8:
        # 3.041667 + 0.8*0.958333 = 3.808333. Won 6000 + 18000 (con4 has no opportunity itself).
        "apac": (3, 3, 1.0, 3.041667, 3.808333, 0, 24000, 0),
    },
    ("C1", "channel"): {
        "paid_search": (1, 1, 1.0, 4.25, 4.25, 0, 24000, 0),  # con1
        # events: con2 6.916667, con9 2.0, con10 3.041667: 3/3; median 3.041667; p90 at 1.8:
        # 3.041667 + 0.8*3.875 = 6.141667.
        "events": (3, 3, 1.0, 3.041667, 6.141667, 0, 18000, 60000),
        "paid_social": (2, 2, 1.0, 3.0, 3.8, 0, 3000, 0),  # con3 2.0, con4 4.0
        "referral": (1, 1, 1.0, 7.0, 7.0, 0, 12000, 0),  # con5
        "organic_search": (2, 1, 0.5, 2.0, 2.0, 0, 6000, 0),  # con6 none, con7 2.0
    },
    ("C1", "segment_region"): {
        "smb|na": (2, 1, 0.5, 2.0, 2.0, 0, 3000, 0),  # con3 2.0, con6 none
        "smb|apac": (2, 2, 1.0, 3.0, 3.8, 0, 6000, 0),  # con4 4.0, con7 2.0
        "mid_market|emea": (2, 2, 1.0, 5.625, 6.725, 0, 36000, 0),  # con1, con5
        "mid_market|apac": (1, 1, 1.0, 3.041667, 3.041667, 0, 18000, 0),  # con10
        "enterprise|na": (2, 2, 1.0, 4.458333, 6.425, 0, 0, 60000),  # con2, con9, as enterprise
    },
    ("C2", "segment_region"): {
        # con11 3.958333 and con4 (no SQL, no time): 1/2; both are the free account acc4's
        # signal MQLs; ARR opp12 4800 (con11's).
        "smb|apac": (2, 1, 0.5, 3.958333, 3.958333, 0, 4800, 0),
        # con1 9.75, con5 7.0: median 8.375; p90 7 + 0.9*2.75 = 9.475.
        "mid_market|emea": (2, 2, 1.0, 8.375, 9.475, 0, 36000, 0),
        "mid_market|apac": (1, 1, 1.0, 10.958333, 10.958333, 0, 18000, 0),  # con10
        # con2 12.0, con9 4.0: median 8.0; p90 4 + 0.9*8 = 11.2.
        "enterprise|na": (2, 2, 1.0, 8.0, 11.2, 0, 0, 60000),
    },
    ("C3", "channel"): {
        "paid_social": (2, 1, 0.5, 11.5, 11.5, 0, 3000, 0),  # con3 buys, con4 not
        "organic_search": (1, 1, 1.0, 7.0, 7.0, 0, 6000, 0),  # con7
    },
    ("C5", "region"): {
        # emea: opp1 23.125, opp4 59.0, opp14 26.0: 3/3; median 26.0; p90 at 1.8:
        # 26 + 0.8*33 = 52.4. Won 24000 + 12000 + 4000 = 40000.
        "emea": (3, 3, 1.0, 26.0, 52.4, 0, 40000, 0),
        "na": (1, 0, 0.0, 44.833333, 44.833333, 0, 0, 60000),  # opp2, lost after 44.833333
        # apac: opp11 (91.0, not converted), opp12 7.0, opp13 15.0: 2/3; times 7, 15, 91: median
        # 15.0; p90 at 1.8: 15 + 0.8*76 = 75.8. Won 18000 + 4800 + 3000 = 25800.
        "apac": (3, 2, 2 / 3, 15.0, 75.8, 0, 25800, 0),
    },
    # C5's channel: the opportunity's contact; for an expansion opportunity (no contact) the
    # contact of the account's won new opportunity (CONTRACT.md 8).
    ("C5", "channel"): {
        "paid_search": (1, 1, 1.0, 23.125, 23.125, 0, 24000, 0),  # opp1 (con1)
        # referral: opp4 (con5) 59.0, opp14 (acc5's opp4, con5) 26.0: median 42.5;
        # p90 26 + 0.9*33 = 55.7. Won 12000 + 4000.
        "referral": (2, 2, 1.0, 42.5, 55.7, 0, 16000, 0),
        # events: opp2 (con2) lost after 44.833333, opp11 (con10) after 91.0: 0/2; median
        # 67.916667; p90 44.833333 + 0.9*46.166667 = 86.383333.
        "events": (2, 0, 0.0, 67.916667, 86.383333, 0, 18000, 60000),
        "product": (1, 1, 1.0, 7.0, 7.0, 0, 4800, 0),  # opp12 (con11)
        "organic_search": (1, 1, 1.0, 15.0, 15.0, 0, 3000, 0),  # opp13: acc7's opp5 (con7)
    },
    ("C6", "channel"): {
        "paid_social": (1, 1, 1.0, 7.0, 7.0, 0, 3000, 0),  # opp3 (con3)
        "organic_search": (1, 1, 1.0, 8.0, 8.0, 0, 6000, 0),  # opp5 (con7)
        "paid_search": (1, 1, 1.0, 17.0, 17.0, 0, 24000, 0),  # opp1 (con1)
        "referral": (1, 0, 0.0, 274.583333, 274.583333, 0, 12000, 0),  # opp4 (con5)
        "events": (1, 1, 1.0, 9.0, 9.0, 0, 18000, 0),  # opp11 (con10)
        "product": (1, 0, 0.0, 274.625, 274.625, 0, 4800, 0),  # opp12 (con11)
    },
    ("C7", "segment"): {
        "mid_market": (2, 2, 1.0, 90.0, 90.0, 0, 39000, 0),  # acc1 30000, acc5 9000
        "smb": (2, 1, 0.5, 90.0, 90.0, 0, 7500, 3000),  # acc7 renewed 7500, acc3 churned 3000
    },
    # C7's channel is that of the contact on the account's won new opportunity (CONTRACT.md 8).
    ("C7", "channel"): {
        "paid_social": (1, 0, 0.0, 90.0, 90.0, 0, 0, 3000),  # acc3 (opp3, con3), churned at 90.0
        "organic_search": (1, 1, 1.0, 90.0, 90.0, 0, 7500, 0),  # acc7 (opp5, con7)
        "paid_search": (1, 1, 1.0, 90.0, 90.0, 0, 30000, 0),  # acc1 (opp1, con1)
        "referral": (1, 1, 1.0, 90.0, 90.0, 0, 9000, 0),  # acc5 (opp4, con5)
    },
    ("C7", "region"): {
        "na": (1, 0, 0.0, 90.0, 90.0, 0, 0, 3000),  # acc3, churned at 90.0
        "apac": (1, 1, 1.0, 90.0, 90.0, 0, 7500, 0),  # acc7
        "emea": (2, 2, 1.0, 90.0, 90.0, 0, 39000, 0),  # acc1 30000, acc5 9000
    },
    ("TP", "channel"): {
        "paid_social": (2, 1, 0.5, 13.5, 13.5, 0, 3000, 0),  # con3 buys, con4 not
        "organic_search": (1, 1, 1.0, 9.0, 9.0, 0, 6000, 0),  # con7
    },
}

# (population, met, met_share, median_delay, p90_delay, sla_breach) for dimension all.
# Delays (CONTRACT.md 8 and 10; weekdays from the fixture's dates):
#  H1 (1 business day): con1 MQL Fri 01-10, first SDR touch Mon 01-13 = 1 (the AE call of 01-10
#     does not count); con2 MQL Wed 01-15, touch Mon 01-20 = 3 (the SDR e-mail of 01-10 precedes
#     the MQL); con5 same day = 0; con10 MQL Sat 05-17, touch Tue 05-20 = 2 (Mon 19, Tue 20;
#     counting [entry, event) instead would give 1 and a met SLA); con11 MQL Mon 06-16, touch
#     Tue 06-17 = 1; con9 MQL Thu 2025-09-04, SDR rep2's call Fri 09-05 = 1; con4 MQL (edge 2)
#     Mon 2025-03-17, no SDR activity at all: no event, so its delay is infinite (CONTRACT.md 9);
#     con8 (2026-04) not mature.
#  H2 (3 business days): con1 Mon 01-20 -> Wed 01-22 = 2; con2 Mon 01-27 -> Mon 02-03 = 5; con5
#     Tue 01-28 -> Fri 01-31 = 3; con10 Wed 05-28 -> Mon 06-02 = 3 (Thu, Fri, Mon); con11 Fri
#     06-20 -> Tue 06-24 = 2 (Mon, Tue). con9 is in C4 (SQL 2025-09-08) but has no
#     sql -> opportunity row: outside H2's population (CONTRACT.md 8), so H2 is unchanged by it.
#  H3 (5 business days): opp1 closed Fri 02-14, CSM meeting Fri 02-21 = 5 (the AE rep3's meeting
#     on Mon 02-17 does not count, only a csm's; counting it would give 1); opp4 closed 03-31,
#     only a CSM e-mail, no meeting: no event, so its delay is infinite (CONTRACT.md 9) and stays
#     in the median; opp12 closed Tue 07-01, meeting Mon 07-07 = 4;
#     opp11 closed Mon 09-01, meeting Fri 09-05 = 4. opp3 and opp5 are self-serve: not in it.
#  R1 (0 calendar days): acc3 due Sat 10-25, renewal opened Mon 10-27 = 2 (business days would
#     give 1); acc7 due Fri 11-14, opened Thu 11-20 = 6; acc1 due Sun 11-16, opened the same day
#     = 0, met; acc5 due Wed 12-31, opened Sun 2026-02-15 = 31 + 15 = 46; acc4 (2026-04) and
#     acc9 (2026-06) not mature, no renewal opened yet. Every mature R1 entity has a renewal, so
#     no delay is infinite here.
HANDOFFS_ALL = {
    "H1": {
        # met 2 of 3; delays 0, 1, 3: median 1; p90 at 1.8: 1 + 0.8*2 = 2.6; 1 > 1 no: breach 0.
        "2025-01": (3, 2, 2 / 3, 1.0, 2.6, 0),
        # con4 inf: met 0 of 1; median infinite, written empty; breach 1.
        "2025-03": (1, 0, 0.0, N, N, 1),
        "2025-05": (1, 0, 0.0, 2.0, 2.0, 1),  # con10: 2 > 1
        "2025-06": (1, 1, 1.0, 1.0, 1.0, 0),  # con11
        "2025-09": (1, 1, 1.0, 1.0, 1.0, 0),  # con9
        "2026-04": (1, N, N, N, N, N),
        # met 4 of 7; delays 0, 1, 1, 1, 2, 3, inf: median at 0.5*6 = 3, the rank value 1, not
        # above 1: breach 0; p90 at 0.9*6 = 5.4 lies between 3 and inf: infinite, written empty.
        # (Leaving con4 out would give 6 MQLs, median 1.0 and p90 2.5.)
        "all": (7, 4, 4 / 7, 1.0, N, 0),
    },
    "H2": {
        # met 2 of 3 (5 > 3); delays 2, 3, 5: median 3; p90 3 + 0.8*2 = 4.6; 3 > 3 no: breach 0.
        "2025-01": (3, 2, 2 / 3, 3.0, 4.6, 0),
        "2025-05": (1, 1, 1.0, 3.0, 3.0, 0),  # con10
        "2025-06": (1, 1, 1.0, 2.0, 2.0, 0),  # con11
        "2026-04": (1, N, N, N, N, N),
        # met 4 of 5; delays 2, 2, 3, 3, 5: median 3; p90 at 3.6: 3 + 0.6*2 = 4.2.
        "all": (5, 4, 0.8, 3.0, 4.2, 0),
    },
    "H3": {
        "2025-02": (1, 1, 1.0, 5.0, 5.0, 0),  # opp1: 5 <= 5
        # opp4: delay infinite; the median of (inf) is infinite, written empty; inf > 5: breach 1.
        "2025-03": (1, 0, 0.0, N, N, 1),
        "2025-07": (1, 1, 1.0, 4.0, 4.0, 0),  # opp12
        "2025-09": (1, 1, 1.0, 4.0, 4.0, 0),  # opp11
        # met 3 of 4; delays 4, 4, 5, inf: median at 0.5*3 = 1.5: (4 + 5)/2 = 4.5 <= 5: breach 0;
        # p90 at 0.9*3 = 2.7 lies between 5 and inf: infinite, written empty. (Leaving opp4 out
        # would give median 4.0 and p90 4.8.)
        "all": (4, 3, 0.75, 4.5, N, 0),
    },
    "R1": {
        "2025-10": (1, 0, 0.0, 2.0, 2.0, 1),  # acc3: 2 > 0
        # acc7 6, acc1 0: met 1 of 2; median 3 > 0: breach 1; p90 0 + 0.9*6 = 5.4.
        "2025-11": (2, 1, 0.5, 3.0, 5.4, 1),
        "2025-12": (1, 0, 0.0, 46.0, 46.0, 1),  # acc5
        "2026-04": (1, N, N, N, N, N),  # acc4, not mature
        "2026-06": (1, N, N, N, N, N),  # acc9, not mature
        # delays 0, 2, 6, 46: median 4.0; p90 at 2.7: 6 + 0.7*40 = 34.0; met 1 of 4.
        "all": (4, 1, 0.25, 4.0, 34.0, 1),
    },
}
HANDOFF_DIMENSIONS = {
    ("H1", "segment_region"): {
        # con11 1, con4 inf: met 1 of 2; median of (1, inf) at 0.5 infinite: empty, breach 1.
        "smb|apac": (2, 1, 0.5, N, N, 1),
        "mid_market|emea": (2, 2, 1.0, 0.5, 0.9, 0),  # con1 1, con5 0: p90 0 + 0.9*1
        "mid_market|apac": (1, 0, 0.0, 2.0, 2.0, 1),  # con10 2 > 1
        # con2 3, con9 1: median 2 > 1: breach 1; p90 1 + 0.9*2 = 2.8.
        "enterprise|na": (2, 1, 0.5, 2.0, 2.8, 1),
    },
    ("H2", "segment_region"): {
        "smb|apac": (1, 1, 1.0, 2.0, 2.0, 0),  # con11
        "mid_market|emea": (2, 2, 1.0, 2.5, 2.9, 0),  # con1 2, con5 3: p90 2 + 0.9*1
        "mid_market|apac": (1, 1, 1.0, 3.0, 3.0, 0),  # con10 3
        "enterprise|na": (1, 0, 0.0, 5.0, 5.0, 1),  # con2 5 > 3
    },
    ("H2", "channel"): {
        "paid_search": (1, 1, 1.0, 2.0, 2.0, 0),  # con1
        # con2 5, con10 3: median 4 > 3: breach 1; p90 3 + 0.9*2 = 4.8.
        "events": (2, 1, 0.5, 4.0, 4.8, 1),
        "referral": (1, 1, 1.0, 3.0, 3.0, 0),  # con5
        "product": (1, 1, 1.0, 2.0, 2.0, 0),  # con11
    },
    ("H3", "segment_region"): {
        "smb|apac": (1, 1, 1.0, 4.0, 4.0, 0),  # opp12
        # The owner's case (2026-12-16): the opened event alone is on time (opp1 5 <= 5), but
        # with opp4's missing meeting counted as infinitely late the median of (5, inf) at 0.5 is
        # infinite: written empty, breach 1. An implementation that drops opp4 gets 5.0 and 0.
        "mid_market|emea": (2, 1, 0.5, N, N, 1),
        "mid_market|apac": (1, 1, 1.0, 4.0, 4.0, 0),  # opp11 4
    },
    ("H3", "channel"): {
        "paid_search": (1, 1, 1.0, 5.0, 5.0, 0),  # opp1 (con1)
        "referral": (1, 0, 0.0, N, N, 1),  # opp4 (con5): no event
        "events": (1, 1, 1.0, 4.0, 4.0, 0),  # opp11 (con10)
        "product": (1, 1, 1.0, 4.0, 4.0, 0),  # opp12 (con11)
    },
    ("R1", "segment_region"): {
        "mid_market|emea": (2, 1, 0.5, 23.0, 41.4, 1),  # acc1 0, acc5 46: p90 0 + 0.9*46
        "smb|apac": (1, 0, 0.0, 6.0, 6.0, 1),  # acc7
        "smb|na": (1, 0, 0.0, 2.0, 2.0, 1),  # acc3
    },
}

# ARR bridge (CONTRACT.md 9). Paid subscriptions: sub1 acc3 3000 2025-01-23..2026-01-23
# (churned); sub2 acc7 6000 2025-02-12..2026-02-12, add-on sub11 3000 2025-08-20..2026-02-12 (won
# expansion opp13, path 1), then sub5 7500 (Renewed with contraction); sub3 acc1 24000 2025-02-14..2026-02-14 then sub6 30000
# (Expanded, path 2); sub4 acc5 12000 2025-03-31..2026-03-31 then sub7 9000; sub10 acc4 4800 from
# 2025-07-01 (after the free plan sub9: new ARR tagged path 1); sub8 acc9 18000 from 2025-09-01
# (starts on the 1st: counted at the end of 09-01, so new in September, not in its start ARR).
# Signals (product_events): signal_usage_growth acc4 2025-03-17 and 2025-06-16, acc7 2025-08-04 (path 1);
# signal_renewal_usage acc1 2025-11-16 (path 2).
# (start, new, new_path1, expansion, expansion_path1, expansion_path2, contraction, churn, end,
#  nrr, grr, path1_signals, path2_signals)
BRIDGE = {
    "2025-01": (0, 3000, 0, 0, 0, 0, 0, 0, 3000, N, N, 0, 0),  # acc3; start 0: nrr, grr empty
    "2025-02": (3000, 30000, 0, 0, 0, 0, 0, 0, 33000, 1.0, 1.0, 0, 0),  # acc7 6000 + acc1 24000
    # acc5 from 03-31; acc4's first signal (03-17), still free: 1 path-1 signal.
    "2025-03": (33000, 12000, 0, 0, 0, 0, 0, 0, 45000, 1.0, 1.0, 1, 0),
    "2025-06": (45000, 0, 0, 0, 0, 0, 0, 0, 45000, 1.0, 1.0, 1, 0),  # acc4's second signal, still free
    "2025-07": (45000, 4800, 4800, 0, 0, 0, 0, 0, 49800, 1.0, 1.0, 0, 0),  # acc4 buys: path 1
    # 2025-08: acc7's add-on 3000 = expansion path 1; nrr = (49800 + 3000)/49800 = 1.060241.
    "2025-08": (49800, 0, 0, 3000, 3000, 0, 0, 0, 52800, 52800 / 49800, 1.0, 1, 0),
    "2025-09": (52800, 18000, 0, 0, 0, 0, 0, 0, 70800, 1.0, 1.0, 0, 0),  # acc9 from 09-01
    "2025-11": (70800, 0, 0, 0, 0, 0, 0, 0, 70800, 1.0, 1.0, 0, 1),  # acc1's renewal signal
    # 2026-01: acc3 churns 3000: 70800 - 3000 = 67800; nrr = grr = 67800/70800 = 0.957627.
    "2026-01": (70800, 0, 0, 0, 0, 0, 0, 3000, 67800, 67800 / 70800, 67800 / 70800, 0, 0),
    # 2026-02: acc1 24000 -> 30000 = expansion path 2 6000; acc7 6000 + 3000 -> 7500 =
    # contraction 1500. End 67800 + 6000 - 1500 = 72300; nrr = 72300/67800 = 1.066372;
    # grr = (67800 - 1500)/67800 = 66300/67800 = 0.977876.
    "2026-02": (67800, 0, 0, 6000, 0, 6000, 1500, 0, 72300, 72300 / 67800, 66300 / 67800, 0, 0),
    # 2026-03 (the owner's decision of 2026-12-16: the design's definitions literally, no netting
    # per account): acc5's base term sub4 12000 is renewed by sub7 9000 from 03-31 = contraction
    # 12000 - 9000 = 3000; the won expansion opportunity opp14 adds the add-on sub12 4000 from
    # 03-31 = expansion path 1 4000 (its full ARR); path 2 0. Expansion 4000 + 0 = 4000.
    # End 72300 + 4000 - 3000 = 73300, the same as the terms running at the end of 03-31: acc7
    # 7500 + acc1 30000 + acc5 9000 + 4000 + acc4 4800 + acc9 18000 = 73300.
    # nrr = 73300/72300 = 1.013831; grr = (72300 - 3000)/72300 = 69300/72300 = 0.958506.
    # acc5's signal of 03-02 is a path-1 signal.
    "2026-03": (72300, 0, 0, 4000, 4000, 0, 3000, 0, 73300, 73300 / 72300, 69300 / 72300, 1, 0),
}
# Months with no change: start = end, nrr = grr = 1, no signals.
FLAT = {"2025-04": 45000, "2025-05": 45000, "2025-10": 70800, "2025-12": 70800,
        "2026-04": 73300, "2026-05": 73300, "2026-06": 73300}
BRIDGE_COLUMNS = S.MART_COLUMNS["arr_bridge.csv"][1:]

# Won but not activated (CONTRACT.md 9): first paid terms whose 30 days passed by as_of without 3
# key actions of the account in [term_start, term_start + 30 days).
#  Key actions before term start do not count: acc4's 2025-06-20, 06-23, 06-25 (free plan) are
#  before its term of 2025-07-01.
#  acc3 (term 2025-01-23): key actions 01-24, 01-27, 01-30: activated. acc7 (02-12): 02-13, 02-17,
#  02-20: activated. acc1 (02-14): 02-20, 02-27, 03-03: activated. acc9 (09-01): 09-03, 09-08,
#  09-10: activated. acc5 (2025-03-31): none until 2025-06-10, 06-11, 06-12 (after 04-30):
#  flagged, activated later at the third, 2025-06-12 10:00; current ARR at 2026-06-30 = sub7 9000 + add-on sub12 4000 = 13000.
#  acc4 (2025-07-01): no key action since: flagged, still not activated; current ARR sub10 4800.
#  Count 2, ARR 13000 + 4800 = 17800; the open list is acc4 alone.
RISK = [
    ("acc_000004", "smb", "product", "apac", "2025-07-01", 4800, "", 1),
    ("acc_000005", "mid_market", "referral", "emea", "2025-03-31", 13000, "2025-06-12 10:00:00", 0),
]

# Renewal timing (CONTRACT.md 9, renewal_timing.csv), by Renewal due cohort: days before the term
# end that each renewal opportunity was opened = term_end - created_at date, calendar days.
#  acc3: 2026-01-23 - 2025-10-27 = 4 (Oct 28-31) + 30 + 31 + 23 = 88; acc7: 2026-02-12 -
#  2025-11-20 = 10 + 31 + 31 + 12 = 84; acc1: 2026-02-14 - 2025-11-16 = 14 + 31 + 31 + 14 = 90;
#  acc5: 2026-03-31 - 2026-02-15 = 13 + 31 = 44. acc4, acc9: not mature.
# (renewals_due, opened, opened_90, opened_60, opened_30, share_90, share_60, share_30, median)
TIMING_ALL = {
    "2025-10": (1, 1, 0, 1, 1, 0.0, 1.0, 1.0, 88.0),  # acc3 88
    "2025-11": (2, 2, 1, 2, 2, 0.5, 1.0, 1.0, 87.0),  # acc7 84, acc1 90: median 87
    "2025-12": (1, 1, 0, 0, 1, 0.0, 0.0, 1.0, 44.0),  # acc5 44
    "2026-04": (1, N, N, N, N, N, N, N, N),
    "2026-06": (1, N, N, N, N, N, N, N, N),
    # 44, 84, 88, 90: >= 90 one, >= 60 three, >= 30 four; median (84 + 88)/2 = 86.0.
    "all": (4, 4, 1, 3, 4, 0.25, 0.75, 1.0, 86.0),
}
TIMING_SEGMENT = {
    "smb": (2, 2, 0, 2, 2, 0.0, 1.0, 1.0, 86.0),  # acc3 88, acc7 84
    "mid_market": (2, 2, 1, 1, 2, 0.5, 0.5, 1.0, 67.0),  # acc1 90, acc5 44: median 67
    "enterprise": (0, 0, 0, 0, 0, N, N, N, N),
}


def normal(value):
    """A cell as the CSV and the DuckDB model both give it: empty and NULL alike, numbers by value
    (to 6 decimals), dates and timestamps as their text."""
    if value is None or value == "":
        return ""
    try:
        return ("n", round(float(value), 6))
    except (TypeError, ValueError):
        return ("s", str(value))


@unittest.skipUnless(S.module_exists("marts"), S.skip_reason("marts"))
class MartsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.mkdtemp()
        cls.process = S.engine(["build", "--raw", RAW, "--config", CONFIG, "--out", cls.temp], timeout=300)
        cls.marts = os.path.join(cls.temp, "dashboard", "data")
        cls.tables = {}
        if cls.process.returncode == 0:
            for name in S.MART_COLUMNS:
                cls.tables[name] = S.read_csv(os.path.join(cls.marts, name))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.temp, ignore_errors=True)

    def setUp(self):
        S.check_ok(self, self.process, "build on the fixture")

    def rows(self, name, key_columns):
        result = {}
        for row in self.tables[name][1]:
            key = tuple(row[c] for c in key_columns)
            self.assertNotIn(key, result, "%s: row %s twice" % (name, key))
            result[key] = row
        return result

    def funnel(self):
        return self.rows("funnel.csv", ["step", "cohort_month", "dimension", "dimension_value"])

    def handoffs(self):
        return self.rows("handoffs.csv", ["sla", "cohort_month", "dimension", "dimension_value"])

    def assert_value(self, expected, text, places, where):
        if expected is None:
            self.assertEqual("", text, where)
        else:
            self.assertNotEqual("", text, where)
            self.assertLessEqual(abs(float(text) - expected), 0.5 * 10 ** -places + 1e-9,
                                 "%s: %s against %s" % (where, text, expected))

    def assert_count(self, expected, text, where):
        if expected is None:
            self.assertEqual("", text, where)
        else:
            self.assertRegex(text, r"^-?\d+$", where)
            self.assertEqual(expected, int(text), where)

    def assert_funnel_row(self, expected, row, where):
        entered, converted, rate, median, p90, open_arr, won_arr, lost_arr = expected
        self.assert_count(entered, row["entered"], where + " entered")
        self.assert_count(converted, row["converted"], where + " converted")
        self.assert_value(rate, row["conversion_rate"], 4, where + " conversion_rate")
        self.assert_value(median, row["median_days"], 2, where + " median_days")
        self.assert_value(p90, row["p90_days"], 2, where + " p90_days")
        self.assert_count(open_arr, row["open_arr"], where + " open_arr")
        self.assert_count(won_arr, row["won_arr"], where + " won_arr")
        self.assert_count(lost_arr, row["lost_arr"], where + " lost_arr")

    def assert_handoff_row(self, expected, row, where):
        population, met, share, median, p90, breach = expected
        self.assert_count(population, row["population"], where + " population")
        self.assert_count(met, row["met"], where + " met")
        self.assert_value(share, row["met_share"], 4, where + " met_share")
        self.assert_value(median, row["median_delay_days"], 2, where + " median delay")
        self.assert_value(p90, row["p90_delay_days"], 2, where + " p90 delay")
        self.assert_count(breach, row["sla_breach"], where + " sla_breach")

    def empty(self, cohort):
        return (0, N, N, N, N, 0, 0, 0) if cohort in IMMATURE else (0, 0, N, N, N, 0, 0, 0)

    # -- shape ---------------------------------------------------------------------------------

    def test_the_marts_have_the_columns_of_the_contract(self):
        self.assertEqual(sorted(S.MART_COLUMNS), sorted(n for n in os.listdir(self.marts) if n.endswith(".csv")))
        for name, columns in S.MART_COLUMNS.items():
            self.assertEqual(columns, self.tables[name][0], name)

    def test_every_step_has_a_row_per_cohort_and_dimension_value(self):
        cohorts = MONTHS + ["all"]
        self.assertEqual(cohorts, S.cohort_months(S.as_datetime("2025-01-01"), S.as_datetime("2026-07-01")) + ["all"])
        keys = [(step, c, d, v) for step in S.FUNNEL_STEPS for c in cohorts
                for d, values in S.DIMENSIONS.items() for v in values]
        funnel = self.funnel()
        self.assertEqual(sorted(keys), sorted(funnel))  # 8 steps x 19 cohorts x 23 values = 3496
        keys = [(h, c, d, v) for h in S.SLA_IDS for c in cohorts
                for d, values in S.DIMENSIONS.items() for v in values]
        handoffs = self.handoffs()
        self.assertEqual(sorted(keys), sorted(handoffs))
        for (sla, _, _, _), row in handoffs.items():
            self.assertEqual(S.SLA_STEP[sla], row["step"])
            self.assertEqual(str(S.SLA[sla]), row["sla_days"])
            self.assertEqual(S.DAY_UNIT[sla], row["day_unit"])
        for table in (funnel, handoffs):
            for (_, cohort, _, _), row in table.items():
                self.assertEqual("0" if cohort in IMMATURE else "1", row["mature"], cohort)

    # -- funnel --------------------------------------------------------------------------------

    def test_funnel_equals_the_hand_calculation(self):
        funnel = self.funnel()
        for step in S.FUNNEL_STEPS:
            for cohort in MONTHS + ["all"]:
                expected = FUNNEL_ALL[step].get(cohort, self.empty(cohort))
                self.assert_funnel_row(expected, funnel[(step, cohort, "all", "all")], "%s %s" % (step, cohort))

    def test_funnel_by_dimension_equals_the_hand_calculation(self):
        funnel = self.funnel()
        for (step, dimension), values in FUNNEL_DIMENSIONS.items():
            for value in S.DIMENSIONS[dimension]:
                expected = values.get(value, (0, 0, N, N, N, 0, 0, 0))
                row = funnel[(step, "all", dimension, value)]
                self.assert_funnel_row(expected, row, "%s all %s=%s" % (step, dimension, value))
        # One month: C1 2025-01, smb = con3, con4, con6: 2/3; times 2.0, 4.0: median 3.0;
        # p90 2 + 0.9*2 = 3.8; won opp3 3000.
        self.assert_funnel_row((3, 2, 2 / 3, 3.0, 3.8, 0, 3000, 0),
                               funnel[("C1", "2025-01", "segment", "smb")], "C1 2025-01 smb")

    def test_every_dimension_adds_up_to_the_total(self):
        for table, columns in ((self.funnel(), ("entered", "converted", "open_arr", "won_arr", "lost_arr")),
                               (self.handoffs(), ("population", "met"))):
            groups = {}
            for (first, cohort, dimension, _), row in table.items():
                groups.setdefault((first, cohort, dimension), []).append(row)
            for (first, cohort, dimension), rows in groups.items():
                total = groups[(first, cohort, "all")][0]
                for column in columns:
                    if total[column] == "":
                        continue
                    self.assertEqual(int(total[column]), sum(int(r[column]) for r in rows),
                                     "%s %s %s %s" % (first, cohort, dimension, column))

    # -- hand-offs and R1 ----------------------------------------------------------------------

    def test_handoffs_and_r1_equal_the_hand_calculation(self):
        handoffs = self.handoffs()
        for sla in S.SLA_IDS:
            for cohort in MONTHS + ["all"]:
                default = (0, N, N, N, N, N) if cohort in IMMATURE else (0, 0, N, N, N, N)
                expected = HANDOFFS_ALL[sla].get(cohort, default)
                self.assert_handoff_row(expected, handoffs[(sla, cohort, "all", "all")], "%s %s" % (sla, cohort))
        for (sla, dimension), values in HANDOFF_DIMENSIONS.items():
            for value in S.DIMENSIONS[dimension]:
                expected = values.get(value, (0, 0, N, N, N, N))
                self.assert_handoff_row(expected, handoffs[(sla, "all", dimension, value)],
                                        "%s all %s=%s" % (sla, dimension, value))

    # -- ARR bridge ----------------------------------------------------------------------------

    def test_the_arr_bridge_equals_the_hand_calculation(self):
        rows = self.tables["arr_bridge.csv"][1]
        self.assertEqual(MONTHS, [row["month"] for row in rows])
        for row in rows:
            month = row["month"]
            if month in BRIDGE:
                expected = BRIDGE[month]
            else:
                expected = (FLAT[month], 0, 0, 0, 0, 0, 0, 0, FLAT[month], 1.0, 1.0, 0, 0)
            for column, value in zip(BRIDGE_COLUMNS, expected, strict=True):
                if column in ("nrr", "grr"):
                    self.assert_value(value, row[column], 4, "%s %s" % (month, column))
                else:
                    self.assert_count(value, row[column], "%s %s" % (month, column))

    def test_the_arr_bridge_balances_every_month(self):
        previous_end = 0
        for row in self.tables["arr_bridge.csv"][1]:
            value = {c: int(row[c]) for c in BRIDGE_COLUMNS if c not in ("nrr", "grr")}
            self.assertEqual(value["end_arr"], value["start_arr"] + value["new_arr"] + value["expansion_arr"]
                             - value["contraction_arr"] - value["churn_arr"], row["month"])
            self.assertEqual(value["expansion_arr"], value["expansion_path1_arr"] + value["expansion_path2_arr"],
                             row["month"])
            self.assertLessEqual(value["new_path1_arr"], value["new_arr"], row["month"])
            self.assertEqual(previous_end, value["start_arr"], row["month"])
            previous_end = value["end_arr"]

    # -- won but not activated -----------------------------------------------------------------

    def test_won_but_not_activated_accounts_equal_the_hand_calculation(self):
        rows = self.tables["activation_risk.csv"][1]
        self.assertEqual([r[0] for r in RISK], [row["account_id"] for row in rows])
        for expected, row in zip(RISK, rows, strict=True):
            columns = S.MART_COLUMNS["activation_risk.csv"]
            for column, value in zip(columns, expected, strict=True):
                if column == "current_arr":
                    self.assert_count(value, row[column], row["account_id"] + " current_arr")
                else:
                    self.assertEqual(str(value), row[column], "%s %s" % (row["account_id"], column))
        # Count 2, ARR 4800 + 13000 = 17800, still open: acc4 only.
        self.assertEqual(17800, sum(int(row["current_arr"]) for row in rows))
        self.assertEqual(["acc_000004"], [row["account_id"] for row in rows if row["still_not_activated"] == "1"])

    # -- renewal timing ------------------------------------------------------------------------

    def test_renewal_timing_equals_the_hand_calculation(self):
        rows = self.rows("renewal_timing.csv", ["cohort_month", "dimension", "dimension_value"])
        keys = [(c, d, v) for c in MONTHS + ["all"] for d, values in S.DIMENSIONS.items() for v in values]
        self.assertEqual(sorted(keys), sorted(rows))
        columns = S.MART_COLUMNS["renewal_timing.csv"][4:]

        def check(expected, row, where):
            self.assertEqual("0" if row["cohort_month"] in IMMATURE else "1", row["mature"], where)
            for column, value in zip(columns, expected, strict=True):
                if column.startswith("share") or column.startswith("median"):
                    self.assert_value(value, row[column], 4 if column.startswith("share") else 2, where + " " + column)
                else:
                    self.assert_count(value, row[column], where + " " + column)

        for cohort in MONTHS + ["all"]:
            default = (0, N, N, N, N, N, N, N, N) if cohort in IMMATURE else (0, 0, 0, 0, 0, N, N, N, N)
            check(TIMING_ALL.get(cohort, default), rows[(cohort, "all", "all")], cohort)
        for value, expected in TIMING_SEGMENT.items():
            check(expected, rows[("all", "segment", value)], "all segment=" + value)

    # -- built in dbt ---------------------------------------------------------------------------

    def test_each_mart_csv_comes_from_a_dbt_model_in_the_marts_schema(self):
        import duckdb  # a missing duckdb fails here once the module exists; it never skips
        target = os.path.join(self.temp, "data", "dbt_target")
        with open(os.path.join(target, "manifest.json"), encoding="utf-8") as handle:
            nodes = json.load(handle)["nodes"]
        with open(os.path.join(target, "run_results.json"), encoding="utf-8") as handle:
            results = {r["unique_id"]: r["status"] for r in json.load(handle)["results"]}
        database = duckdb.connect(os.path.join(self.temp, "data", "warehouse.duckdb"), read_only=True)
        try:
            for name in S.MART_COLUMNS:
                model = name[:-len(".csv")]
                found = [uid for uid, node in nodes.items() if node["resource_type"] == "model"
                         and node["name"] == model and node["schema"] == "marts"]
                self.assertEqual(1, len(found), "no dbt model marts.%s" % model)
                self.assertEqual("success", results.get(found[0]), model)
                # The model's content equals its CSV: same columns, same rows (CONTRACT.md 6).
                cursor = database.execute("select * from marts.%s" % model)
                self.assertEqual(S.MART_COLUMNS[name], [d[0] for d in cursor.description], model)
                in_model = sorted(tuple(normal(v) for v in row) for row in cursor.fetchall())
                in_csv = sorted(tuple(normal(r[c]) for c in S.MART_COLUMNS[name]) for r in self.tables[name][1])
                self.assertEqual(in_csv, in_model, model)
        finally:
            database.close()

    # -- artificial data -----------------------------------------------------------------------

    def test_no_email_outside_example_com(self):
        self.assertEqual([], S.foreign_emails(RAW))
        self.assertEqual([], S.foreign_emails(self.marts))


if __name__ == "__main__":
    unittest.main()
