# The dashboard

`dashboard/data/` holds the six mart CSVs that `python3 -m engine build` writes from the committed
config (`config/engine.toml`, seed 4721). A test (`tests/acceptance/test_dashboard.py`) fails
when they differ from a fresh run, so the files in git are never stale. A Google Sheet imports
them, and a Data Studio report shows the Sheet (`docs/architecture.md`, section 5.2). The owner
sets up both once.

| File | One row per | What it shows |
|---|---|---|
| `funnel.csv` | step (C1–C7, TP = trial → paid) × cohort month (and `all`) × dimension value | entered, converted, conversion rate, median and 90th-percentile days in stage, open, won and lost ARR |
| `handoffs.csv` | SLA (H1–H3, R1) × cohort × dimension value | population, met share, median and 90th-percentile delay, the SLA-breach flag |
| `arr_bridge.csv` | month | start ARR, new (path 1 tagged), expansion (paths 1 and 2), contraction, churn, end ARR, NRR, GRR, signals |
| `renewal_timing.csv` | Renewal due cohort × dimension value | renewals opened 90, 60 and 30 days before the term end |
| `activation_risk.csv` | account won but not activated | segment, channel, region, current ARR, activated later or not |
| `revenue_performance.csv` | quarter × motion (`sales` = mid-market and enterprise, `self_serve` = SMB) | the funnel of new customers (leads, MQLs, SQLs, new opportunities, won, trials and the rates between them, new ARR, average deal) next to the flywheel (start ARR, expansion mid-term and at renewal, contraction, churn, end ARR, NRR, GRR), and benchmark flags |

The `all` cohort pools the mature months only. A cohort month is mature once its last entrant had
its full 90-day window. Rows of months that are not mature show only what has entered so far.

## Set up the Sheet (owner, once)

1. Create a Google Sheet named `Tallywick revenue engine` with six tabs, one per CSV, each named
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
2. Put these four pages in this order (owner, 2026-12-19):
   1. **Revenue performance:** a headline row from `revenue_performance` (new ARR, new customers,
      win rate, average deal and sales cycle (`median_cycle_days`), each against the same quarter a year earlier) with
      the count and current ARR of `activation_risk` (won but not activated; the risk stays at the
      top, `docs/architecture.md`, section 3.3); a chart "Net new ARR by quarter" (new and both
      expansions above zero, contraction and churn below, ending ARR as a line); then one table
      per motion, one row per quarter, the funnel columns followed by the flywheel columns, each
      rate in an untitled column between the two counts it links. The two `activation_risk` cards
      have a red figure and a thin red border. The chart and both tables carry the filter
      "Exclude 2024-Q4" (owner, 2026-12-19 and 2026-12-22): the data starts in December 2024, so
      that quarter is one month without rates.
   2. **Funnel diagnostics:** `funnel` by step and dimension (segment, channel, region,
      segment_region): conversion, median and 90th-percentile days; trial → paid by channel next
      to steps C1 and C3, where the planted leaky channel shows; `handoffs` with the median delay
      against `sla_days` and the breach flag for H1–H3 and R1, where the planted slow hand-off
      shows.
   3. **Risk and renewals:** the list of `activation_risk` accounts still not activated, and
      `renewal_timing`, the share opened 90 or more days ahead and the median days before the
      term end, with a dropdown for the breakdown, the report's only one.
   4. **Definitions and method:** each metric's definition, the cohort rule, the benchmarks and
      their sources (the volumes count step entries: a contact counts once per step, at its first
      entry, except that each MQL from a free account's signal is a new MQL entry,
      `tests/acceptance/CONTRACT.md` section 8). The metrics carry the same text as field
      descriptions.
3. Share the report as "anyone with the link can view", and add its link to the root `README.md`.

At release the owner checks the report against the list in `README.md`. No automated test sees it.
