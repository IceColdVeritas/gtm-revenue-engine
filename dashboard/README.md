# The dashboard

`dashboard/data/` holds the five mart CSVs that `PYTHONPATH=src .venv/bin/python -m engine run`
(generate, then build) writes from the committed config (`config/engine.toml`, seed 4721). A test (`tests/acceptance/test_dashboard.py`) fails
when they differ from a fresh run, so the files in git are never stale. A Google Sheet imports
them, and a Data Studio report shows the Sheet (`docs/architecture.md`, section 5.2). The owner
sets up both once.

| File | One row per | What it shows |
|---|---|---|
| `funnel.csv` | step (C1–C7, TP = trial → paid) × cohort month (and `all`) × dimension value | entered, converted, conversion rate, median and 90th-percentile days in stage, open, won and lost ARR |
| `handoffs.csv` | SLA (H1–H3, R1) × cohort × dimension value | population, met share, median and 90th-percentile delay, the SLA-breach flag |
| `arr_bridge.csv` | month | start ARR; new ARR (`new_path1_arr`: from accounts that had a free plan); expansion (`expansion_path1_arr`: add-ons bought during a term after a usage signal; `expansion_path2_arr`: renewals above the old ARR); contraction; churn; end ARR; NRR = (start + expansion − contraction − churn) ÷ start; GRR = (start − contraction − churn) ÷ start; `path1_signals`, `path2_signals`: usage signals that month |
| `renewal_timing.csv` | Renewal due cohort × dimension value | renewals opened 90, 60 and 30 days before the term end |
| `activation_risk.csv` | account won but not activated | segment, channel, region, current ARR, activated later or not |

Codes (C1–C7, H1–H3, R1, TP): the table in the root `README.md`. `cohort_month = all` pools the
mature months only; a cohort month is mature once its last entrant had its full 90 days to convert. Rows of months that are not mature show only what has entered so far.

## Set up the Sheet (owner, once)

1. Create a Google Sheet named `Tallywick revenue engine` with five tabs, one per CSV, each named
   as the file without `.csv`.
2. While the repository is private, fill each tab by hand: File → Import → Upload → the CSV from
   `dashboard/data/` → "Replace current sheet".
3. Once the repository is public (at the v1 release), replace the uploads with this formula in
   cell A1 of each tab, with that tab's file name:
   `=IMPORTDATA("https://raw.githubusercontent.com/IceColdVeritas/gtm-revenue-engine/main/dashboard/data/funnel.csv")`.
   After the first push that changes a CSV, note how long the Sheet takes to show it (the design
   asks the first build to measure this).

## Build the report (owner, once, in Data Studio)

1. Create a report with the Sheet as its data source, one source per tab.
2. Put these pages in this order:
   1. **Risk:** the count and current ARR of `activation_risk` (the accounts won but not
      activated), with the list of accounts still not activated. This page goes first
      (`docs/architecture.md`, section 3.3).
   2. **Funnel:** `funnel`, `cohort_month = all`, dimension `all`: conversion rate, median and 90th
      percentile days for every step C1–C7, with a dimension control (segment, channel, region,
      segment_region).
   3. **Hand-offs:** `handoffs`, `cohort_month = all`, dimension `segment_region`: the median delay against
      `sla_days` and the breach flag for H1–H3 and R1. The planted slow hand-off shows here.
   4. **Trial → paid:** `funnel` step `TP`, `cohort_month = all`, dimension `channel`, next to steps C1 and C3.
      The planted leaky channel shows here.
   5. **ARR bridge:** `arr_bridge` by month: start, new, expansion, contraction, churn and end,
      with NRR and GRR.
   6. **Renewal timing:** `renewal_timing`, the shares opened 90, 60 and 30 days ahead.
3. Share the report as "anyone with the link can view", and add its link to the root `README.md`.

At release the owner checks the report against the list in `README.md`. No automated test sees it.
