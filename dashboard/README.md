# The dashboard

`dashboard/data/` holds the six mart CSVs that `PYTHONPATH=src .venv/bin/python -m engine run`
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
| `revenue_performance.csv` | quarter × motion (`sales` = mid-market and enterprise, `self_serve` = SMB) | the funnel of new customers (leads, MQLs, SQLs, new opportunities, won, trials and the rates between them, new ARR, average deal) next to the flywheel (start ARR, expansion mid-term and at renewal, contraction, churn, end ARR, NRR, GRR), and benchmark flags |

Codes (C1–C7, H1–H3, R1, TP): the table in the root `README.md`. `cohort_month = all` pools the
mature months only; a cohort month is mature once its last entrant had its full 90 days to convert. Rows of months that are not mature show only what has entered so far.

## The outside check (v1.1)

`dashboard/outside/` holds what the same marts find in leadforge, a synthetic dataset made by someone
else (`outside_data/leadforge/SOURCE.md`); `PYTHONPATH=src .venv/bin/python -m engine outside` writes
it. `coverage.csv` says for each step whether that dataset covers it and why not; `results.csv` holds
the covered steps only. There, `value` is a rate for `mql_to_sql` and `opportunity_to_won` (leads and
deals that started in January 2024), a count for `won_deals`, dollars as the author estimates them for `new_arr` and `avg_deal_arr` (the mean of all 4,641 deals, 61,033, is above the
42,000 its description gives), and days for
`median_cycle_days`. `mql_to_sql` uses the dataset's SQL flag; it has no SQL date, so the opportunity's stands in. **The two
quarters are no trend:** all leads come from January 2024 and are followed for 90 days, so a deal closed
in April tends to have a longer cycle, 2024-Q2 holds April only, and the cycle leaves out deals still open. The win rate is a lower bound: 1,169 of the 2,386 deals
opened in January were still open when the data ends. It leaves out the 2,250 opened in February and March, while the
quarters count all 1,049 wins: 575 of those January deals, 469 from later deals and 5 won without an SQL. The report's page 5 shows both tables.

`outside` replaces the local `data/warehouse.duckdb` with leadforge's rows, among them marts whose steps
it does not cover; run `python3 -m engine run` again before you query that file for Tallywick.

## The Sheet and the report

A Google Sheet with one tab per CSV (eight: six from `dashboard/data/`, two from `dashboard/outside/`),
imported live from this repository since 2026-12-30, and a Data Studio report with the five
pages below. The report's design lives in Data Studio, not in git, so no automated test sees
it; each release checks it against the list in the root `README.md`.

Each tab holds one formula, in cell A1. `revenue_performance` uses a plain `IMPORTDATA`:

```
=IMPORTDATA("https://raw.githubusercontent.com/IceColdVeritas/gtm-revenue-engine/main/dashboard/data/revenue_performance.csv")
```

The other five of `dashboard/data/` keep every value as text, as the report expects, because a plain `IMPORTDATA` turns a
month such as `2024-12` into a date. For `funnel`:

```
=ARRAYFORMULA(LET(d,IMPORTDATA("https://raw.githubusercontent.com/IceColdVeritas/gtm-revenue-engine/main/dashboard/data/funnel.csv"),IF(d="",,IF(ISNUMBER(d)*(SEQUENCE(1,COLUMNS(d))=2),TEXT(d,"yyyy-mm"),TO_TEXT(d)))))
```

The `2` is the position of the date column: `handoffs` 3, `arr_bridge` 1, `renewal_timing` 1,
`activation_risk` 5 (there with the format `yyyy-mm-dd`). A new column before it moves that number.
The tab `outside_coverage` uses a plain `IMPORTDATA`; `outside_results` uses the formula above with `d` in
place of `TO_TEXT(d)` and position 2, so its numbers stay numbers and only the period is text.
Before the switch, all six files of `dashboard/data/` were compared with the uploaded tabs: no value differed. In a copy of the Sheet,
the formulas show `#REF!` until someone clicks "Allow access". Still to measure: how long a pushed
change takes to reach the Sheet (`HANDOFF.md`, "Open items").

## The report's pages (owner, 2026-12-19)

**Titles (owner, 2026-12-29):** 24 px bold (18 px on page 5); first the subject in capitals, then in plain words what
the table or chart shows.

**Colours (owner, 2026-12-29):** series side by side or stacked get different hues, never shades of
one. Red means risk or loss, nothing else. A bar chart with one series is blue `#257de0`.
Each buying path keeps its own colour in titles, headers, funnels and cards: sales navy `#1f4e9e`,
self-serve green `#008566`. Page 1's
chart: new ARR blue, expansion mid-term yellow `#f2a600`, expansion at renewal green `#008a17`,
contraction purple `#6a4ce2`, churn red `#ec4647`, ending ARR a near-black line. Page 3's chart by
month colours by bar order, so every choice in the dropdown gets its own hues (first three: blue,
orange `#f47230`, aqua `#00b894`). Rates in tables are plain numbers, without shading.

1. **Revenue performance:** two rows of four cards from `revenue_performance` (new ARR, new
   customers, win rate for sales and for self-serve (owner, 2026-12-28), average deal and sales cycle (`median_cycle_days`), each against the same quarter a year earlier) with
   the count and current ARR of `activation_risk` (won but not activated; the risk stays at the
   top, `docs/architecture.md`, section 3.3); a chart of net new ARR by quarter (new and both
   expansions above zero, contraction and churn below, ending ARR as a line); then one table
   per motion, one row per quarter, the funnel columns followed by the flywheel columns, each
   rate in an untitled column between the two counts it links. The two `activation_risk` cards
   have a red figure and a thin red border. The chart and both tables carry the filter
   "Exclude 2024-Q4" (owner, 2026-12-19 and 2026-12-22): the data starts in December 2024, so
   that quarter is one month without rates. 2026-Q4 holds October and November only (`complete` = 0);
   it stays (owner, 2026-12-28), and the Definitions page says so.
2. **Funnel diagnostics:** two funnels from `funnel`, one per buying path (owner, 2026-12-29):
   sales with the entries of C1, C2, C4, C5 and C6, self-serve (SMB) with C1, C2 + C3 and C6. Won ARR
   shows once per path, on a card below its funnel (the `won_arr` of C6): per step it rises at C6,
   because self-serve customers skip C2, C4 and C5, and cannot be read. Two notes: the counts cover
   months with their full 90 days, and opportunities (C5) also count expansion (`CONTRACT.md`
   section 8); the self-serve funnel includes SMB customers sales converted. Then one table, every
   step by segment: entered, conversion, median days; trial → paid by channel, table and chart,
   where the planted leaky channel shows; `handoffs` with the median delay
   against `sla_days` and the breach flag for H1–H3 and R1 by segment and region, where the planted slow hand-off
   shows.
3. **Risk and renewals:** the list of `activation_risk` accounts still not activated, and
   `renewal_timing`, the share opened 90 or more days ahead and the median days before the
   term end, with a dropdown for the breakdown, the report's only one.
4. **Definitions and method:** each metric's definition, the cohort rule, the benchmarks and
   their sources (the volumes count step entries: a contact counts once per step, at its first
   entry, except that each MQL from a free account's signal is a new MQL entry,
   `tests/acceptance/CONTRACT.md` section 8).
5. **Outside check** (v1.1): the engine on leadforge, from the two `outside_` tabs. MQL → SQL and
   opportunity → won, for all leads and by channel, region and segment (filter "Outside check: rates":
   period 2024-01); won deals, new ARR, average deal and median days to win by quarter (filter "Outside
   check: quarters": period contains "Q"); and every step with whether that data covers it and why. The
   page says that the win rate is "at least", that the two quarters are no trend and that the dollars
   are estimates. Cross-filtering is off on its three tables.
