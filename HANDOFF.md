# HANDOFF.md

The current state and the next task, for the next agent. It changes in the same commit as the
change it describes (`AGENTS.md`, "How we work"). A hand-over between two harnesses uses the
framework's manifest with checksums instead (its checklist, "Orchestration & parallel work").

## State

The repository was set up from agent-project-template on 2026-12-16. Built: `lifecycle`
(`config/lifecycle.toml`, `src/engine/lifecycle.py`) and `generator` (`config/engine.toml`,
`src/engine/generator.py`, `python3 -m engine generate`) and `warehouse` (`src/engine/warehouse.py`,
the dbt project in `src/warehouse/`, `python3 -m engine build`) and `marts` (`src/engine/marts.py`,
the dbt models in `src/warehouse/models/intermediate/` and `models/marts/`) and `dashboard` (the mart
CSVs in `dashboard/data/`, set-up steps for the Sheet and Data Studio in `dashboard/README.md`) and
`run` (`src/engine/run.py`, `python3 -m engine run`: generate, then build); every v1 module is
built and all acceptance tests pass. The sixth mart, `revenue_performance` (2026-12-19), has its contract in
`CONTRACT.md` section 9 and is tested by `tests/test_revenue_performance.py` and a dbt unit test. No live runs. `docs/architecture.md` is approved (merged 2026-12-16) and is an anchor; the charter
points to it. The template's checks and rules were cut back to a one-page `AGENTS.md`, the secret
scan, the guard on `main` and Ruff (owner, 2026-12-16); 50 tests guard them. Role C's 70
acceptance tests for v1 are in `tests/acceptance/` (anchors; `CONTRACT.md` is their contract,
`README.md` explains each in plain words); none skips since v1. v1 was
released on 2026-12-30 (`docs/releases.md`).

## Next task

v1 is merged (PR 15, 2026-12-30). The four-page Data Studio report (rebuilt 2026-12-19, last changed
and checked in view mode 2026-12-29) and the owner's demo video (Loom, 2026-12-30) are linked in
`README.md`. A scan of every blob, commit message and pull request text on GitHub found
no secret (2026-12-30; 443 blobs, 75 commits, 17 pull requests). The owner's home folder path is in
two dbt build files from PR 12 (`run_results.json`, `partial_parse.msgpack`; the history keeps them,
owner, 2026-12-18), in `docs/report-guide.md` in commit 2781d7f (branch `v1-release` and PR 15 only,
not in `main`) and in the descriptions of PRs 11, 12 and 14. The repository is public and the
Sheet imports the CSVs live since 2026-12-30 (`dashboard/README.md`). Next: v1.1, the outside-data check
(`docs/architecture.md`, section 6). Its first part is built: `build` stops on a foreign key without
its record (dbt `relationships`, `tests/test_foreign_keys.py`). The adapter waits for the owner's
choice of dataset (first open item). The agent writes all the code (`AGENTS.md`, "How we work").
DuckDB, dbt Core and dbt-duckdb are pinned in `requirements.txt` and installed in `.venv/`; CI
installs the same file. The generator's seed is 4721 (CONTRACT.md, section 11, approved by the
owner); never change it to make a check pass.

## Open items

Only what is still to do or verify; an item is removed once nothing in it is left.

- For the owner, before the v1.1 adapter: which dataset. Tried 2026-12-30 on the hand-made fixture cut
  down to the three tables RavenStack covers: every rate, count and ARR figure in the six marts is
  empty or 0, because they tell new, renewal and churn apart by the opportunity, which RavenStack
  lacks. Others report 8 to 10 subscriptions per account at once and an NRR near 335 %
  (github.com/Giacoap/ravenstack-saas-churn) and duplicate `usage_id` keys
  (github.com/AnishShah26/saas-customer-churn-revenue-risk-analysis). Alternative: leadforge
  (github.com/leadforge-dev/leadforge-datasets, `intermediate_instructor`, MIT, synthetic, marked
  alpha): 1,500 accounts, 4,200 contacts, 5,000 leads, 4,641 opportunities, 1,049 subscriptions,
  60,739 sales activities, no account needed. It covers opportunity to won, sales cycle and new ARR;
  every lead starts as an MQL and no subscription ends, so Lead -> MQL, activation, renewal,
  expansion and churn stay uncovered. Read from its documents and code, no data file opened yet.
  Choosing it changes `docs/architecture.md`, section 6.

- For the owner (review of the marts pull request; CONTRACT.md is an anchor): C7 counts every
  `renewal_due` entry of an account, as R1's population says, although section 8's general rule
  counts an entity once per step (the exception sentence could name C7); TP converts within a fixed
  90 days while maturity uses `cohort_window_days`, so a window below 90 would mark TP cohorts mature
  too early. Two literal readings kept: one SDR touch can be the H1 event of two C2 entries, and a
  mid_market contact's Lead re-entry after an edge-2 MQL adds a C2 entry; neither occurs in the data.
- Measure how long a pushed CSV change takes to reach the Sheet and the report (`docs/architecture.md`,
  section 5.2): possible at the next data change, for example the December data below.
- 2026-Q4 holds October and November only; the owner keeps it in the report and wants December added
  soon. That means moving `as_of` in `config/engine.toml` to 2027-01-01, a fresh run, and a check
  that the earlier months stay the same; the page 1 cards' quarters are set by hand.
- Two anchors for the owner (review C24): `docs/architecture.md` still says page 2 shows steps by
  dimension and the cost in pipeline ARR; `tests/acceptance/test_run.py` says "five mart CSVs".
- `requirements.txt` pins only DuckDB, dbt Core and dbt-duckdb; their own dependencies (57 more) are
  resolved again on each install, so CI and the Mac can drift. A full constraints file is the owner's
  decision (review of the warehouse pull request, M3).
- Two statements in the framework's `current-setup.md` are no longer true, for its improvement
  loop 2: the n8n image is `n8nio/n8n:latest` (2.48.7, kept by the owner), not the pinned 2.47.7;
  DeepSeek, though approved, costs money, which this charter forbids. Agent, since 2026-12-16.
- No check makes sure a milestone is released (with its milestone review) before the repository
  goes public or the next milestone starts. The agent that starts the next milestone or prepares
  the visibility change checks `docs/releases.md` first. Agent, since 2026-12-16.

## Owner approvals

Newest first: each gate the owner approved, each phase the owner let the project skip,
each exception the owner granted, each new tool or dependency, each
`ruff.toml` change the owner decided, and each deletion the owner approved.

- 2026-12-29: page 2 of the report shows one funnel per buying path, with won ARR once per path, and
  every title says what its table or chart shows (`dashboard/README.md`).
- 2026-12-29: series in the report's charts get clearly different hues, no longer shades of blue
  (`dashboard/README.md`, "Colours").
- 2026-12-28: `AGENTS.md` no longer names a model per role; the owner picks the model per session, and
  a change of model is no longer recorded here.
- 2026-12-28: SMB opportunities keep winning about 63 %; `docs/architecture.md` section 4.2 (an
  anchor) says so and the unused `win_share.smb` is deleted. The report shows the sales and
  self-serve win rates in separate cards, keeps 2026-Q4, and explains Opportunity → Won. The README
  names its author by first name. The owner's e-mail address stays in the commit history.
- 2026-12-19: the report's funnel shows new customers only, expansion goes to the flywheel; a
  quarterly revenue performance table per motion (sales; self-serve, with SMB accounts sales
  converts), funnel columns then flywheel columns, expansion split mid-term and at renewal; a
  headline row and a "Net new ARR by quarter" chart; four report pages, the ARR bridge page and
  the notes text box removed; Data Studio stays. An additive edit of the acceptance anchors
  (`CONTRACT.md`, `_support.py`, `README.md`) registers the sixth mart CSV, and
  `docs/architecture.md` section 3.3 and its section 6 marts row describe the new table and the
  four pages (the owner asked for both).
- 2026-12-18: baseline rates from published ranges and figures, 25,000 accounts; history plus a third
  simulated year per fix; the month-end-close market; a strategy step and a retention and
  unit-economics step before milestone 2; no cross-sell (`docs/architecture.md`, section 8).
- 2026-12-18: keep git history as it is: the old blob with the owner's home folder path stays (it
  holds no secret; rewriting `main` would need a force-push).
- 2026-12-18: edit `tests/acceptance/README.md` (an anchor): it said most tests skip; none does
  since v1 (review C19). Share the report as "anyone with the link can view"; remove its unused
  filter "Trials only (step TP)".
- 2026-12-17: two process changes from the v1 release in `AGENTS.md`, "Pull requests": stage files
  by name, and check a pull request is open before pushing to its branch.
- 2026-12-17: delete the 125 dbt build files under `src/warehouse/data/` that PR 12 added by
  mistake (LESSONS C16, C18).
- 2026-12-17: edit the acceptance test `tests/acceptance/test_warehouse.py` (an anchor): its
  queries name contract columns unquoted, and DuckDB 2.0.1 reads the column `at` as a keyword.
- 2026-12-17: the agent writes all the code; the owner no longer writes a piece of each build
  pull request. Reports to the owner stay brief.
- 2026-12-17: the builder picks the generator's seed once and records it here; changing it later
  to make a failing check pass is not allowed, and a failing check goes to the owner.
- 2026-12-17: every MQL from a free account's usage signal counts in C2 and H1, also after an
  earlier MQL, so SDR work on the free-to-paid path stays visible.
- 2026-12-17: edit the acceptance test `tests/acceptance/test_generator.py` (an anchor): its
  activation test read a missing account with a lookup that left an empty entry, which crashed a
  later test against a correct generator.
- 2026-12-16: design changes to `docs/architecture.md` after the acceptance tests' review: the
  "won but not activated" risk on the dashboard, tolerances, the renewal deadline R1 in place of
  hand-off H4 with tiered renewal workflows, two signal-driven expansion paths, planted problem 2
  as trial → paid, the README's "Limits and what broke" and a demo video per release, and v1.1
  with one public synthetic dataset as an outside check (section 8 lists them).
- 2026-12-16: remove the template's checks and rules: the PR check (`tools/check_pr.py`) and its
  tests, the doc map, the tests that guarded the Ruff setup, the CI workflow and the repository rules (kept from
  them: the pre-push hook, the test runner's hook check and the `.gitignore` test, in
  `tests/test_guards.py`), the `automerge` job, rows T1–T9 of `docs/LESSONS.md`, the unused `docs/designs/` folder; `AGENTS.md`
  rewritten to one page. Kept: the secret scan, the guard on `main`, Ruff. Reason: keep the project
  lean; its own tests come from its design. Also: the owner writes one small piece of each build
  pull request, to relearn Python and SQL.
- 2026-12-16: dbt Core 1.12.8 (the latest v1) in place of v2.0.15, which dbt-duckdb cannot use;
  the simulation covers at least 24 months; R1 and the SLA medians count a missing event as
  late; the ARR bridge shows expansion and contraction unnetted; the acceptance tests share one
  generated dataset and drop fixed minimum volumes.
- 2026-12-16: for `docs/architecture.md` (its section 8): DuckDB, dbt Core and dbt-duckdb as new
  dependencies, with Python 3.11 and SQL; Data Studio (free) with a Google Sheet as the dashboard;
  the HubSpot free CRM for milestone 2, its account created by the owner; agents run as Claude Code
  scheduled tasks on the subscription, no other scheduled model; the repository goes public at the
  v1 release; the company name Tallywick and a published answer to the planted problems; a short
  charter that points to the architecture; TypeScript from milestone 2 for a HubSpot card, not a
  separate website; n8n stays on the image `latest`; the
  Google Sheet imports the mart CSVs from the public repository with `IMPORTDATA`.
- 2026-12-16: lean track instead of the framework's full track (phases 0–8 and their gates):
  one architecture document the owner approves (`docs/architecture.md`, in place of Phases 0–3),
  then each milestone built in small pull requests with tests alongside, one fresh-context review
  per milestone, and a cold read of the README at release. Reason: the full process costs more
  time than a portfolio needs.
- 2026-12-16: no reviewer from another vendor in Phases 3 and 7 (exception to P9), and no
  spending beyond the Claude subscription; recorded in `docs/charter.md`, "Principles".
- 2026-12-16: role → model map: A, B, C and D Claude Opus 5.5, all through the owner's Claude
  subscription (D instead of the default low-cost vendor, so P9's move to A's model after failed
  attempts has no effect); E and runtime none yet; `AGENTS.md`.
- 2026-12-16: new private repository `IceColdVeritas/gtm-revenue-engine` from
  agent-project-template, which covers deleting `TEMPLATE.md` from the copy.

## Current phase

Lean track, step 2: building v1. Load: `docs/architecture.md`; `rules.md` of agent-build-framework at the
commit `AGENTS.md` names, and its `current-setup.md` when a model or tool is chosen.
