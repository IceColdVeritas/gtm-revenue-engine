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

## Set up the Sheet and the report

The step-by-step guide, with the expected figures for each page, is in
[`docs/report-guide.md`](../docs/report-guide.md). In short: a Google Sheet with one tab per CSV
(uploaded by hand while the repository is private), and a Data Studio report with six pages, the
risk page first. The report's design lives in Data Studio, not in git, so no automated test sees
it; each release checks it against the list in the root `README.md`.

Once the repository is public, each tab can import its CSV live with this formula in cell A1:
`=IMPORTDATA("https://raw.githubusercontent.com/IceColdVeritas/gtm-revenue-engine/main/dashboard/data/funnel.csv")`
(one per file). `IMPORTDATA` converts values as the upload's ticked box would, so check after the
switch that the `cohort_month` filters still match `all` and the months. Note how long a pushed
change takes to reach the Sheet: the design asks the first build to measure it.
