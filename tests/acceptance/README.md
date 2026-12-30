# Acceptance tests of v1, in plain words

These tests say when v1 of the revenue engine is done. They were written from the design
(`docs/architecture.md`) before the code. `CONTRACT.md` in this folder lists every name, number
and rule the tests rely on; `_support.py` holds the shared helpers (paths, how to start the
engine, the calculation rules).

A test class "skips" (does not run) until the file of its part of the engine exists. Every
part exists since v1, so none skips and all must pass. Run them all with
`./tools/run_all.sh` from the repository root. DuckDB 2.0.1, dbt Core 1.12.8 and dbt-duckdb
1.12.0 must be installed in the `python3` that `run_all.sh` uses: the first `python3` on `PATH`
(for example an activated virtual environment), or the one you name with
`PYTHON=/path/to/python3 ./tools/run_all.sh`.

## One line per test class

| File and class | What it checks | Why it matters for the revenue engine |
|---|---|---|
| `test_lifecycle.py`, `LifecycleTest` | The stage file (`config/lifecycle.toml`) lists the 11 stages, the 17 allowed moves between them, the steps C1 to C7 and the four time limits (SLAs) exactly as the design does, and its checker finds broken stage files. | Every other number depends on stages and moves being defined once and correctly; a wrong move would let bad data through. |
| `test_generator.py`, `GeneratorTest` | The made-up data: the same seed gives the same files, another seed gives others; every link between files resolves; every e-mail ends in `@example.com`; every stage move is allowed; volumes, segment mix, activation, both expansion paths and both planted problems come out at the sizes the config asks for, within the design's tolerances and with a margin for chance. | The dashboard can only show a problem the data really contains; the planted problems are the answer key that proves the engine finds them. |
| `test_warehouse.py`, `WarehouseTest` | Loading the small hand-made dataset into DuckDB: every table arrives with the right columns and types, no row or empty field is lost, keys are unique and filled, a duplicate or empty key stops the build, every dbt model passes its dbt tests, and the dbt and DuckDB settings forbid usage statistics, packages and extension downloads (the test reads those settings; it cannot cut the network). | The warehouse is the base of every metric; a silently lost row or duplicate key would skew every rate. |
| `test_warehouse.py`, `VersionTest` | The installed DuckDB, dbt Core and dbt-duckdb are exactly the pinned versions (2.0.1, 1.12.8, 1.12.0). | Another version can compute or name things differently; the pins keep every run comparable. |
| `test_marts.py`, `MartsTest` | On the small hand-made dataset, the numbers in the five tables role C defined (funnel, hand-offs, ARR bridge, renewal timing, won but not activated) equal a calculation done by hand: every `all` row and the dimension rows listed in the test; in the other dimension rows of the funnel and hand-off tables only the counts and ARR are checked, by adding up to the totals; their rates, medians and other tables' dimension rows are not hand-checked. Each of the six tables comes from a dbt model with the contract's columns; the sixth, revenue performance (added 2026-12-19), is checked by `tests/test_revenue_performance.py` and a dbt unit test. | This is where the business metrics are defined; hand calculations catch wrong formulas that look plausible. |
| `test_dashboard.py`, `DashboardTest` | The tables in `dashboard/data/` hold every step, every SLA flag, trial to paid by channel and the at-risk accounts; both planted problems stand out as the largest gap; the tables in git equal what the engine writes now. | The Sheet is what people look at; it must show the problems and never be out of date. |
| `test_run.py`, `ReleaseTest` | Once `docs/releases.md` names v1, every part of the engine and all six tables exist. This class never skips. | Stops a release while some tests are still skipping. |
| `test_run.py`, `CompletenessTest` | Once the last part (`run`) exists, every other part exists too, git tracks the six tables and ignores the raw data folder. | No test class can stay skipped for ever, and raw data never enters git. |
| `test_run.py`, `RunTest` | From a fresh copy of the repository, one command (`python3 -m engine run`) finishes without error, writes the six tables, changes nothing else, and writes the same files as a second, separate pass. | Anyone can rebuild the whole dashboard with one command and get the same answer. |
| `test_outside.py`, `OutsideMappingTest` | Someone else's public dataset (leadforge, in `outside_data/leadforge/`) after one run of `python3 -m engine outside`: every account, lead, rep, deal and subscription arrives once with the values the design's mapping gives it, every link resolves, every stage move is allowed, nothing is dated on or after 1 May 2024, and no e-mail address is stored. | The engine can only be tested on outside data if that data comes in complete and unchanged. |
| `test_outside.py`, `OutsideResultsTest` | The two result tables: the list of steps says which ones the dataset covers, exactly as the design does; each rate, deal count and amount equals a count made directly from the dataset's files, without the engine; a step that is not covered has no result. | It shows the engine calculates correctly on data it was not built for, and that missing data is never shown as a zero or a finding. |
| `test_outside.py`, `OutsideCommittedTest` | The two tables in `dashboard/outside/` are in git and equal a fresh run byte for byte; the other tables of this dataset are not published, and `dashboard/data/` keeps its six tables unchanged. | What people read is never out of date, and the outside check cannot change the engine's own dashboard. |
| `test_outside.py`, `OutsideBrokenInputTest` | A copy of the dataset with one deal that points to a lead that does not exist makes the command stop with an error that names the table. | A deal must never disappear silently: every rate after it would be wrong. |

## How to read the marts fixture

The fixture is a tiny, made-up company in `fixtures/` (9 accounts, 11 people in the funnel plus
14 product users), small enough to calculate every number by hand. Its config is
`fixtures/engine.toml`: cohorts from January 2025 to June 2026, and "today" is 1 July 2026.

1. **The data:** `fixtures/raw/*.csv`, one file per table. IDs such as `con_000002` (a contact),
   `opp_000004` (an opportunity) and `acc_000005` (an account) are short-named in the comments
   as `con2`, `opp4`, `acc5`.
2. **What each record is for:** `CONTRACT.md`, section 13, has one line per case (for example,
   "`opp_000004`: won, not activated within 30 days (activated later), no kickoff meeting").
3. **The times:** the docstring at the top of `test_marts.py` lists, per step, each entity's
   entry and exit time and the days in between (for example "con2 01-08 11:00 -> 01-15 09:00 =
   6.916667 d").
4. **The expected numbers:** each table in `test_marts.py` has the calculation in a comment
   next to the row:
   - `FUNNEL_ALL` and `FUNNEL_DIMENSIONS`: how many entered a step, how many moved on within 90
     days, the median and 90th-percentile days, and the money (ARR) of their deals.
   - `HANDOFFS_ALL` and `HANDOFF_DIMENSIONS`: how many business days each hand-off took against
     its limit (the delays are listed in the comment above `HANDOFFS_ALL`). A missing follow-up
     counts as infinitely late; an infinite median is shown as an empty cell.
   - `BRIDGE` and `FLAT`: the ARR bridge per month: start, new, expansion, contraction, churn,
     end, and the retention rates NRR and GRR.
   - `RISK`: the accounts that bought but did not start using the product in their first 30 days.
   - `TIMING_ALL` and `TIMING_SEGMENT`: how many days before the contract end each renewal was
     opened.
5. **Words used:** a *cohort* is everyone who entered a step in the same month; *mature* means
   that month's 90-day window has passed, so its numbers are final; the *median* is the middle
   value and the *90th percentile* the value 90 % stay under, both by the rule in `CONTRACT.md`,
   section 10; *business days* count Monday to Friday only.
