# Architecture

The lean track's one design document (`HANDOFF.md`, "Owner approvals", 2026-12-16): it stands in
for the framework's Phases 0–3. The owner approves it by merging its pull request. Until then
every parameter below is a proposal. Section 8 records the owner's answers of 2026-12-16; a tool or dependency is approved only where section 8 says so.

Conventions. "Design parameter" marks a number this document chooses, not a fact; the generator
reads every one from its config, so changing one is a config change. Every other number names
its source; tool facts were read on the vendor's own page on 2026-12-16 (section 5, "Sources").

## 1. Goal, measures and non-goals

**Goal.** A hiring manager for GTM Engineering, RevOps or Marketing Automation sees, within 5
minutes on GitHub, a working B2B SaaS revenue engine on synthetic data, from lead to renewal, and
where its funnel leaks.

**Measures** (from the owner's brief, 2026-12-16):

- (a) A fresh reader (role B, cold, no context) understands the engine and finds the planted
  funnel problems (section 4.3) from the README and the dashboard within 5 minutes.
- (b) One command regenerates the data and runs every stage; all tests pass; the dashboard shows
  every conversion and hand-off step of section 3.

**Non-goals.**

- No real personal or company data, ever: no GA4 or Kaggle sample, no Clay or HubSpot exports,
  nothing from the owner's earlier Clay/HubSpot work (owner, 2026-12-16).
- No real e-mail sending, ad spend, payments or enrichment of real people.
- Not a product for customers: no multi-tenant app, no sign-in, no uptime promise.
- No paid service or plan (`docs/charter.md`, "Principles").
- No forecasting or ML model in v1; scoring in milestone 3 is rule-based first.

## 2. The fictional company

**Tallywick** (an invented name, not checked against trademarks; chosen by the owner, section 8)
sells a B2B SaaS tool for finance teams, billed per seat as annual ARR. Hybrid motion:

| Segment | Employees (design parameter) | Motion |
|---|---|---|
| SMB | 1–49 | Self-serve: free trial, buys by card; no sales touch |
| Mid-market | 50–999 | Sales-assisted: trial or demo request, SDR then AE |
| Enterprise | 1,000+ | Sales-led: demo request or outbound, SDR then AE |

A trial from a Mid-market or Enterprise account is routed to sales once it qualifies (MQL, product
path); an SMB trial stays self-serve. Teams: Marketing, SDR, AE, CSM (synthetic rep IDs only).

## 3. Lifecycle stages

### 3.1 Stages

Contacts move through stages 1–3; accounts and opportunities through 4–8. One stage at a time,
forward only, except the terminal stages, which a new opportunity may reopen (expansion).

| # | Stage | Entry criterion | Exit criterion | Owner |
|---|---|---|---|---|
| 1 | Lead | A known contact: form fill, demo request or trial sign-up | Qualifies as MQL, or disqualified, or 90 days without qualifying (design parameter) | Marketing |
| 2 | MQL | Marketing path: fit and behaviour rules met (v1: fixed rules in config; scored in milestone 3). Product path (PQL): trial reached the activation event (design parameter: 3 key actions in 7 days) | Sales path: SDR accepts (SQL) or rejects. Self-serve path: buys (stage 5) or trial ends | Marketing |
| 3 | SQL | SDR accepted and a discovery meeting is booked | AE opens an opportunity, or SDR disqualifies | SDR |
| 4 | Opportunity | AE created it after discovery, with an ARR amount | Closed-won or closed-lost | AE |
| 5 | Closed-won | Contract signed (sales) or first paid invoice (self-serve) | Onboarding starts | AE (sales); none (self-serve) |
| 5 | Closed-lost | AE marks it lost, with a reason from a fixed list | Terminal; may return as a new Lead | AE |
| 6 | Onboarded | Closed-won and activation met within 30 days (design parameter) | Term end | CSM (sales); automated (self-serve) |
| 7 | Renewal due | 90 days before term end (design parameter) | Renewed, expanded or churned | CSM |
| 8 | Renewed / Expanded / Churned | Term end: same ARR or contraction (Renewed), higher ARR (Expanded), no renewal (Churned) | Next term (renewed, expanded) or terminal (churned) | CSM |

### 3.2 Conversions and hand-offs

Each arrow is one step on the dashboard. Hand-offs (H) change owner and carry an SLA (design
parameters, proposals).

| Step | From → to | Hand-off | SLA, measured as |
|---|---|---|---|
| C1 | Lead → MQL | | |
| C2 | MQL → SQL (sales path) | H1 Marketing → SDR | first SDR touch within 1 business day of MQL |
| C3 | MQL → Closed-won (self-serve path) | | |
| C4 | SQL → Opportunity | H2 SDR → AE | opportunity created within 3 business days of SQL |
| C5 | Opportunity → Closed-won / lost | | |
| C6 | Closed-won → Onboarded | H3 AE → CSM | kickoff within 5 business days of close |
| C7 | Onboarded → Renewal due → Renewed / Expanded / Churned | H4 CSM opens the renewal | renewal opportunity at 90 days before term end |

### 3.3 Metrics per step

For each step, by entry-month cohort and by segment, channel and region:

- **Conversion rate** = entities of the cohort that reached the next stage ÷ entities that
  entered the stage, counted once the cohort's window (design parameter: 90 days) has passed.
- **Time in stage**: median and 90th percentile of exit time − entry time, in days; for a
  hand-off also the share that met its SLA.
- **Revenue**: pipeline ARR (open opportunities), won ARR, lost ARR; after the sale an ARR bridge:
  start ARR + new + expansion − contraction − churn = end ARR; net revenue retention =
  (start ARR + expansion − contraction − churn) ÷ start ARR; gross revenue retention =
  (start ARR − contraction − churn) ÷ start ARR.

## 4. Data model and generator

### 4.1 Entities

All IDs are strings with a type prefix (`acc_000123`), so a key never joins to the wrong table.

| Entity | Key | Main fields |
|---|---|---|
| `accounts` | `account_id` | name (invented), segment, employees, industry, region, created_at |
| `contacts` | `contact_id` | `account_id`, persona, email (always `@example.com`, a domain reserved for examples, RFC 2606 section 3), channel, created_at |
| `reps` | `rep_id` | role (SDR, AE, CSM), team, region |
| `stage_transitions` | `transition_id` | entity type and ID, from_stage, to_stage, at, owner `rep_id` |
| `product_events` | `event_id` | `account_id`, `contact_id`, event type (sign-up, key action, invite, …), at |
| `opportunities` | `opportunity_id` | `account_id`, type (new, expansion, renewal), motion, ARR, created_at, closed_at, outcome, lost reason, owner `rep_id` |
| `subscriptions` | `subscription_id` | `account_id`, plan, seats, ARR, term start and end, status |
| `invoices` | `invoice_id` | `subscription_id`, amount, issued_at, paid_at |
| `activities` | `activity_id` | `contact_id` or `opportunity_id`, type (email, call, meeting, task), `rep_id`, at |

Milestone 3 adds `campaigns` and `touches` (for attribution); milestone 4 adds health scores.

### 4.2 Generator

- Python, standard library only (`random.Random(seed)`, `tomllib`, `csv`): no dependency, so
  nothing outside the code changes the output.
- One seed and one config file (`config/engine.toml`) hold every design parameter: volumes,
  months simulated, segment mix, baseline rates per step, delays, SLAs and the planted problems.
  The baseline rates are invented for the story, not industry benchmarks, and the README says so.
- Same seed and config → byte-identical CSV files (test). Fully artificial: names are built from
  invented syllables, e-mails use `example.com`, and a test fails on any other e-mail domain.
- It simulates forward in time: each entity's next step and delay is drawn from the config, so
  the funnel, the hand-off delays and the ARR all come out of one process.

### 4.3 Planted problems

Two, chosen so the dashboard must show both a slow hand-off and a leaky stage. Their size is a
design parameter; the "answer key" is a config section the tests read.

1. **Slow sales hand-off (H1).** Mid-market MQLs in one region get their first SDR touch late
   (median 4 business days against the 1-day SLA, design parameter), and the generator lowers
   MQL → SQL conversion as the delay grows. The hand-off view shows the SLA breach; the
   conversion view shows the cost in pipeline ARR.
2. **Leaky stage (C3).** Self-serve trials from one channel rarely reach activation, so trial →
   paid conversion for that channel is far below the others (design parameter: one third of the
   other channels' rate) while its lead volume looks healthy.

Acceptance tests (section 6) check that the marts and the dashboard show each problem at its
configured size; the fresh reader of measure (a) checks a person finds them.

## 5. Architecture and tool choices

### 5.1 Components and data flow

```mermaid
flowchart LR
  G[Generator<br/>Python, seeded] --> W[(Warehouse<br/>raw → staging → marts)]
  W --> M[Mart CSVs<br/>in git]
  M --> S[Google Sheet] --> D[Dashboard<br/>Data Studio]
  M -. v1.1 .-> F[Web front end<br/>TypeScript, GitHub Pages]
  W -. milestone 2+ .-> C[CRM<br/>HubSpot free]
  C <--> N[n8n<br/>self-hosted, Docker<br/>fixed steps]
  N --> Q[(Work queue<br/>files)]
  Q --> A[AI agents<br/>Claude Code scheduled tasks]
  A --> Q
  C -. sync back .-> W
```

v1 is the solid line: one command regenerates the data, builds the warehouse and writes the mart
CSVs the dashboard reads; the Google Sheet and the Data Studio report are set up once by the owner
(section 5.2, "Dashboard"). From milestone 2 the CRM, n8n and the agents act on the same synthetic records: n8n
runs every fixed step, and each step that needs judgment is written to a work queue (files) that
an agent, run as a Claude Code scheduled task, reads and answers. Results flow back into the
warehouse as files, because a DuckDB file takes one writer at a time, so the dashboard shows the
automated steps too.

### 5.2 Options per component

"Approved" means listed in the framework's `current-setup.md` ("Tools", at commit `cd505ea`,
unchanged on its `main` on 2026-12-16). Everything else is a **proposal for the owner** (rules.md
P5, P3).

**Warehouse and SQL models** (v1)

| Option | Free-tier limits | Data export | Fit |
|---|---|---|---|
| DuckDB (MIT, v2.0.1) + dbt Core (Apache-2.0, v2.0.15) with dbt-duckdb (Apache-2.0, v1.12.0). **Proposal** | None: a local file, no server | The file and plain CSV/Parquet | Runs the same on the Mac and in CI; dbt adds tested, documented SQL models |
| Postgres.app (approved) + dbt Core | Local only | `pg_dump` | Needs a running server; CI needs a service container |
| BigQuery sandbox | 10 GiB storage for the project's lifetime, not refunded on deletion; 1 TiB queries a month; every table expires after 60 days; no DML | Export jobs | A public dashboard would break after 60 days; no billing account allowed (charter) |
| Supabase free (approved) | 2 active projects, 500 MB database, 5 GB egress; paused after 1 week without use | `pg_dump` | Pausing breaks a public link; hosted copy adds nothing for v1 |

**Decision (owner, 2026-12-16):** DuckDB with dbt Core and dbt-duckdb. Postgres.app would let n8n
write into the warehouse over the network; with DuckDB, n8n and the agents write files that the
loader reads (5.1).

**Dashboard** (v1)

| Option | Free-tier limits | Data export | Fit |
|---|---|---|---|
| Data Studio (formerly Looker Studio; Google renamed it on its own pages) reading a Google Sheet. **Owner's choice** | Self-service tier at no charge for creators and viewers; Pro is the paid tier | The Sheet, and the mart CSVs in git | A public link that never sleeps; recruiters know it; the report itself is built in its web editor, not in git |
| Static HTML with Plotly on GitHub Pages | Pages only for public repositories on GitHub Free; site at most 1 GB; soft limit 100 GB a month | The marts | Fully in git; dropped for the owner's choice |
| Streamlit Community Cloud | Apps sleep after 12 hours without traffic; about 2.7 GB memory at most (as of February 2024, the page says) | Code in git | A sleeping app at a hiring manager's first click costs the 5 minutes |
| Metabase OSS (AGPL, enterprise folder commercial), self-hosted | Local only | Its own app database | Only screenshots reach GitHub |
| Evidence (MIT) | Static build | Markdown and SQL in git | Its current docs lead with the hosted Evidence Studio and list the open-source framework under "Legacy Docs"; last release 2026-02-06 (GitHub). Too uncertain |

**Decision (owner, 2026-12-16):** Data Studio, with a Google Sheet as its data source (Excel has
no public web link without OneDrive). Data Studio cannot read a DuckDB file on the Mac, so the run
writes small aggregated mart CSVs into git (`dashboard/data/`), and the Sheet imports each one
from its raw file link with `IMPORTDATA` (owner, 2026-12-16): no key, but only once the
repository is public; until then the owner uploads the CSVs by hand. Google's help page for
`IMPORTDATA` states no refresh interval and no size limit (read 2026-12-16), so the first build
measures how long a pushed change takes to reach the Sheet and keeps the CSVs aggregated. The
report's design (charts, fields, layout) is made once in Data Studio's editor; after that it
shows the Sheet's current data with no further work. The README embeds screenshots of the report
and links to it.

**Web front end** (v1.1; owner, 2026-12-16)

A second view of the same findings: a static TypeScript site on GitHub Pages that tells the funnel
story the Sheet holds (the revenue flow from lead to renewal, each step's conversion and time, the
hand-off SLAs, and the two planted problems), with the planted leak highlighted.

- **Data:** it reads the same mart CSVs in git that the Google Sheet imports, at build time, so
  both views always show the same numbers. Reading the Sheet itself from a browser would need a
  Google API key in public code or a "publish to web" link the owner manages; neither adds data
  the CSVs do not have.
- **Hosting:** GitHub Pages, free for public repositories (5.2, "Dashboard" sources); the
  repository goes public at the v1 release, so this comes after it. Site at most 1 GB, soft limit
  100 GB a month.
- **Tools** (all new; licences and versions from `gh api`, read 2026-12-16; Node.js 24.22.0 and
  npm 11.19.1 are already on this Mac): TypeScript (Apache-2.0, v7.0.2), Vite to build
  (MIT, v8.4.4), and one chart library. Apache ECharts (Apache-2.0, 6.1.0) ships a funnel and a
  Sankey chart (its `src/chart/funnel` and `src/chart/sankey`); Chart.js (MIT, v4.6.3) has
  neither among its built-in chart types (`src/controllers`). Recommendation: ECharts.
- **Checks:** `tsc --noEmit` (TypeScript's own type check) and the site's tests with Node's
  built-in test runner, both from `tools/run_all.sh`; CI installs Node. A linter (ESLint, MIT,
  v10.17.0) is the owner's decision (`AGENTS.md`, "How we work"), section 8.

**CRM** (milestone 2)

| Option | Free-tier limits | Data export | Fit |
|---|---|---|---|
| HubSpot free CRM. **Proposal** (its connector is installed but unused) | Up to 2 users; 1,000 contacts and 1,000 records "across all other standard object types" (the page does not make clear whether per type or in total); no workflows (Professional and up); API 100 requests per 10 s per private app, 250,000 a day per account | API and CSV export | The CRM hiring managers recognise; workflows run in n8n instead. Only a recent slice of the synthetic data fits |
| Twenty (AGPLv3; files marked enterprise are commercial), self-hosted in Docker | Local only | Own Postgres | Open source, no record cap; less familiar to recruiters |
| EspoCRM (AGPL-3.0), self-hosted | Local only | Own database | Mature, older look |
| Salesforce Developer Edition | 5 MB data storage (Salesforce's storage page); whether it is still offered free, and on what terms, not confirmed: its sign-up page returned 404 on 2026-12-16 | API | Later option, if the owner wants a second CRM |
| No CRM: CRM tables in the warehouse | None | Yes | Hides the integration work the role is about |

**Decision (owner, 2026-12-16):** HubSpot free; the owner creates the account (red line 1:
agents never sign up). Salesforce stays a later option. The sync pushes at most the latest 900 contacts (design parameter: 90 % of the 1,000 cap,
leaving room for manual tests) and the matching companies and deals.

**Automation** (milestone 2)

| Option | Free-tier limits | Data export | Fit |
|---|---|---|---|
| n8n Community, self-hosted in Docker (approved) | Sustainable Use License: internal business, non-commercial or personal use; files marked `.ee.` need an enterprise licence (its `LICENSE.md`) | Workflows exported as JSON into git | Approved, already running on the Mac (see note) |
| Activepieces (MIT outside its `ee` folders), self-hosted | Local only | JSON | Freer licence, smaller community (26,134 against 214,321 GitHub stars, read 2026-12-16) |

**Decision (owner, 2026-12-16):** n8n, image `latest`; the README names the n8n version each
release was tested with. The running container uses `n8nio/n8n:latest` and reports 2.48.7, while
`current-setup.md` records the pinned image `docker.n8n.io/n8nio/n8n:2.47.7`; the latest release is
3.6.5 (2026-12-16).

**Enrichment** (milestone 2). Clay's free plan gives 100 data credits and 500 actions a month,
but enriching invented companies returns nothing true. Recommendation: an enrichment step that
looks up a synthetic firmographics table, behind the same interface a real provider would use.

**AI agents** (milestones 2–4). No model runs on a schedule outside Claude: the owner uses the
Claude subscription only (owner, 2026-12-16). Each agent is a prompt under `prompts/` that a Claude
Code scheduled task runs: it reads the open items in the work queue, writes one JSON answer per
item, checked against a schema, and the loader takes the answers back. Both kinds of scheduled task
are approved in `current-setup.md`: the desktop app's (run only while the Mac is on and the app is
open) and Claude Code's cloud scheduled tasks (run on the subscription's usage, research preview,
not used yet there). n8n never calls a model itself, since a model call from n8n needs an API key
that costs per token (`current-setup.md`, n8n row).

Anthropic's consumer terms forbid access by bot or script unless through an API key or where
Anthropic explicitly permits it. A scheduler Anthropic ships in Claude Code reads as such a
permission; that is this document's reading, not Anthropic's statement. A script or n8n calling
Claude on the subscription is not done.

Model swap stays a config change (rules.md P9): `config/models.toml` names the model per agent,
and the queue format does not depend on it. Tests and CI use recorded answers, so they cost
nothing and give the same result every run; a visitor who clones the repository sees the agents'
recorded answers without a subscription.

Options not taken, for the record: Ollama (MIT) with `gpt-oss:20b`, already on this Mac (M1 Max,
32 GiB: `sysctl hw.memsize` = 34,359,738,368 bytes ÷ 2^30); Gemini API free tier (free for Gemini
3.8 Flash and others, not for Gemini 4 Carbon or Neon; content used to improve Google's products);
Groq free plan (`openai/gpt-oss-120b`: 10 requests a minute, 100 a day); DeepSeek (approved, but
paid per token, which the charter forbids). Qwen models stay excluded (`current-setup.md`).

### 5.3 Sources (all read 2026-12-16 in the built-in browser or with `gh api`)

- HubSpot: hubspot.com/pricing/crm (FAQ: contacts, records, users); knowledge.hubspot.com/workflows/
  create-workflows (subscriptions; page updated 2026-11-12); developers.hubspot.com/docs/
  developer-tooling/platform/usage-guidelines (API limits).
- BigQuery: docs.cloud.google.com/bigquery/docs/sandbox, "Limitations" (page updated 2026-12-15).
- Supabase: supabase.com/pricing. GitHub Pages: docs.github.com, "What is GitHub Pages?" and
  "GitHub Pages limits"; Actions on public repositories: docs.github.com, "GitHub Actions billing".
- Streamlit: docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app.
- Evidence: docs.evidence.dev/self-host (navigation). Clay: clay.com/pricing.
- Data Studio: cloud.google.com/data-studio ("Pricing"). Salesforce: help.salesforce.com, "Data
  and File Storage Allocations"; developer.salesforce.com/signup (404).
- Gemini: aistudio.google.com/docs/pricing and /docs/rate-limits. Groq: console.groq.com/docs/
  rate-limits ("Free Plan Limits"). Anthropic: anthropic.com/legal/consumer-terms ("Use of our
  Services"). `IMPORTDATA`: support.google.com/docs/answer/3093335 and /12159115.
- Licences, versions, stars: `gh api repos/<repo>`, `/license` and `/releases/latest` for
  n8n-io/n8n, twentyhq/twenty, duckdb/duckdb, dbt-labs/dbt-core, duckdb/dbt-duckdb,
  evidence-dev/evidence, streamlit/streamlit, metabase/metabase, ollama/ollama,
  activepieces/activepieces, espocrm/espocrm, plotly/plotly.py.
- On this Mac: `docker inspect n8n`, `docker exec n8n n8n --version`, `ollama --version`,
  `ollama list`, `sysctl -n hw.memsize`, `python3 --version` (3.11.3).
- Not checked, because nothing here uses it: the GA4 sample dataset, Zapier, Make.

## 6. Milestones

Each milestone ends in a release the owner can publish on its own: README section, dashboard,
tests green, one fresh-context review (lean track).

### v1 RevOps foundation

Lifecycle definitions, data model, generator, warehouse, revenue funnel dashboard. One command:
`python3 -m engine run` (regenerate → load → models → tests → mart CSVs for the dashboard). Modules and their
acceptance tests (role C writes the tests from this list):

| Module | Acceptance tests |
|---|---|
| `lifecycle` (stages, steps and SLAs of section 3 as data in `config/lifecycle.toml`) | Every stage has an entry and an exit criterion and an owner; every step of 3.2 links two defined stages; the allowed transitions form the graph of 3.1 and nothing else |
| `generator` | Same seed and config give byte-identical files; another seed gives different files; every foreign key resolves; every e-mail ends in `@example.com`; every transition is allowed by `lifecycle`; volumes and segment mix within a tolerance of the config (design parameter: ±5 %); each planted problem present at its configured size within that tolerance |
| `warehouse` (load raw CSV into DuckDB; staging models) | Every raw table loads with the schema of 4.1; primary keys unique and not null; dbt tests pass on every model |
| `marts` (funnel, hand-offs, ARR bridge) | On a hand-built fixture of about 20 records with known answers: conversion rates, medians, 90th percentiles and SLA shares equal the hand calculation; the ARR bridge balances (start + new + expansion − contraction − churn = end) for every month; every step of 3.2 has a row per cohort |
| `dashboard` (the mart CSVs the Sheet reads) | Hold every step of 3.2 with conversion, time in stage and ARR, and an SLA-breach flag per hand-off; both planted problems are the largest gap in their table; the CSVs in git equal what the run writes, so they are never stale |
| `run` (the one command, also in CI) | From a clean clone, one command ends with exit 0 and the mart CSVs; a second run gives identical outputs |

The report's design lives in Data Studio, not in git, so no automated test sees it. At release the owner
checks it against a list in the README (every step of 3.2 shown), and the README's cold read
(measure a) uses the live report.

### v1.1 Web front end

The TypeScript site of 5.2, published on GitHub Pages after v1 makes the repository public. It
is its own release so that v1's measures do not wait for it. Modules and acceptance tests:

| Module | Acceptance tests |
|---|---|
| `web data` (reads and checks the mart CSVs at build time) | Fails the build when a CSV misses a column or a step of 3.2; its numbers equal the CSVs' to the last digit |
| `web views` (funnel and revenue flow, steps, hand-offs, planted problems) | Every step of 3.2 appears with conversion, time in stage and ARR; each SLA breach is flagged; the planted leak is highlighted; the build works with no network and the site needs no server |
| `web publish` (CI builds the site and publishes it to Pages) | The type check and tests pass before publishing; the published site's data files equal the CSVs of the same commit |

### Milestone 2: inbound engine (GTM Engineering)

Trial sign-up (synthetic, from the generator) → enrichment from the synthetic firmographics table
→ AI research and routing agent (segment, territory, a short account brief) → CRM record →
sales hand-off with SLA alerts in n8n (to a local channel or log; no real messages). Dashboard adds
the speed-to-lead view from CRM timestamps.

### Milestone 3: scoring and nurture (Marketing Automation)

Fit + behaviour scoring, versioned in config and tested against labelled synthetic leads; nurture
tracks in n8n (simulated sends); MQL hand-off; first- and multi-touch attribution from `touches`.

### Milestone 4: post-sale retention

Onboarding checklist and activation; churn-risk agent reading usage and activities; renewal and
expansion alerts at H4; the ARR bridge split by cause.

## 7. Repository layout and secrets

What a hiring manager sees, in order: the README's first screen (one sentence on what this is, a
screenshot of the funnel report with the leak visible, a "find the leak" link to the Data Studio
report), then the diagram of
5.1, then "run it yourself" in three commands, then links to this document.

| Path | What |
|---|---|
| `README.md` | the 5-minute page above |
| `config/` | `engine.toml` (seed, parameters, planted problems), `lifecycle.toml`, `models.toml` |
| `src/engine/` | generator, loader, mart export, the `run` command, the work queue |
| `src/warehouse/` | the dbt project: staging, marts, their tests |
| `src/web/` | the TypeScript site (v1.1); keeping it under `src/` leaves `AGENTS.md`'s layout and checks unchanged |
| `src/n8n/` | exported workflow JSON (milestone 2 on) |
| `prompts/` | agent prompts (milestone 2 on; cold-read as `AGENTS.md` says) |
| `tests/` | all tests; `tests/acceptance/` from role C |
| `dashboard/data/` | the mart CSVs the Google Sheet reads, committed |
| `docs/` | this document, charter, backlog, lessons; `docs/img/` for the report's screenshots |

This keeps code in `src/` and prompts in `prompts/`, so `AGENTS.md`'s layout and checks need no
change. Raw generated data (`data/`) goes in `.gitignore`; only the small mart CSVs are
committed.

Secrets: the owner creates every account (Google for the Sheet and report, HubSpot) and enters
every key, in n8n's credential store or a local `.env` (git-ignored); agents never read them (red line 3). Code reads keys from the
environment only. `tools/precommit_scan.py` runs before every commit and in CI; a test will fail on
an exported n8n workflow that holds a credential value. Before the repository goes public, the
scan runs over the whole history.

## 8. Decisions and open questions

**Decided by the owner, 2026-12-16** (paraphrased):

- Warehouse: DuckDB with dbt Core and dbt-duckdb.
- Language: Python 3.11 and SQL; TypeScript only for the web front end (v1.1), which the owner
  added after first ruling it out; new dependencies DuckDB, dbt Core and
  dbt-duckdb, pinned; the generator uses the standard library only. Plotly is not needed (Data
  Studio instead).
- The repository goes public at the v1 release, after the README's cold read and a scan of the
  whole history.
- Dashboard: Data Studio (the free version of Looker Studio), with a Google Sheet as its source.
- CRM: HubSpot free for milestone 2; Salesforce asked about, a later option (5.2).
- No model on a schedule outside the Claude subscription; agents run as Claude Code scheduled
  tasks (5.2).
- Company name "Tallywick"; the answer to the planted problems in `docs/answer.md`, linked at the
  README's end.
- Charter: kept short, pointing to this document (`docs/charter.md`).

- n8n: keep the image `latest`; the README names the version each release was tested with.
- The Google Sheet imports the mart CSVs from the public repository with `IMPORTDATA`; until the
  repository is public the owner uploads them by hand.

- A TypeScript web front end on GitHub Pages as a second view of the findings (v1.1, 5.2).

**Still open** (the web front end's tools, decided before v1.1 starts), each with a
recommendation (R):

1. **Dependencies.** TypeScript, Vite and a chart library: a) Apache ECharts; b) Chart.js;
   c) Observable Plot (ISC, v0.6.19; no funnel or Sankey mark among its `src/marks`). R: a).
2. **Linter for TypeScript.** a) `tsc --noEmit` only, no new tool; b) also ESLint. R: a) for
   v1.1: it needs no new tool; ESLint can follow if a review finds what the type check misses.
