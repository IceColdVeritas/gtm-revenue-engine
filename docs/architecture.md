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

- No real personal or company data, ever: no GA4 sample, no Clay or HubSpot exports, nothing
  from the owner's earlier Clay/HubSpot work (owner, 2026-12-16). The one outside dataset is a
  public synthetic one, used only as the check of v1.1 (section 6).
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
path); an SMB trial stays self-serve. A trial that does not buy falls back to a free plan with
limited features (design parameter: up to 3 users); its usage keeps being recorded, so a growing
free account can become a sales lead (expansion path 1, section 3.4). Teams: Marketing, SDR, AE, CSM (synthetic rep IDs only).

## 3. Lifecycle stages

### 3.1 Stages

Contacts move through stages 1–3, opportunities through 4–5, accounts through 6–8. One stage at a
time, forward only, except where the edge table below says otherwise (owner, 2026-12-16).

**Activation of a won account** (design parameters): at least 3 key actions by the account's users
within 30 days of its term start, for every segment. An account that misses it is flagged "won but
not activated" for that term, a risk the dashboard shows at the top (section 3.3); it skips
Onboarded and moves to Renewal due like any other account. A later activation is recorded and
takes the account off the open risk list, but the flag stays counted for that term.

**Free plan.** A free account is a `subscriptions` row with plan `free` and ARR 0. It is no
Closed-won, and the ARR bridge leaves it out.

Leads that are disqualified or time out, MQLs that sales rejects and trials that end without a
purchase leave the funnel without a further stage; they count as not converted.

| # | Stage | Entry criterion | Exit criterion | Owner |
|---|---|---|---|---|
| 1 | Lead | A known contact: form fill, demo request or trial sign-up | Qualifies as MQL, or disqualified, or 90 days without qualifying (design parameter) | Marketing |
| 2 | MQL | Marketing path: fit and behaviour rules met (v1: fixed rules in config; scored in milestone 3). Product path (PQL): trial reached the activation event (design parameter: 3 key actions in 7 days), or a free account's usage-growth signal (section 3.4) | Sales path: SDR accepts (SQL) or rejects. Self-serve path: buys (stage 5) or trial ends | Marketing |
| 3 | SQL | SDR accepted and a discovery meeting is booked | AE opens an opportunity, or SDR disqualifies | SDR |
| 4 | Opportunity | AE created it after discovery, with an ARR amount | Closed-won or closed-lost | AE |
| 5 | Closed-won | Contract signed (sales) or first paid invoice (self-serve) | The account starts its term: Onboarded once activated, or Renewal due without activation | AE (sales); none (self-serve) |
| 5 | Closed-lost | AE marks it lost, with a reason from a fixed list | Terminal; a contact of the account may enter again as a new Lead | AE |
| 6 | Onboarded | Activation met within 30 days of term start (design parameter); or the next term of a renewed or expanded account starts | 90 days before term end (Renewal due) | CSM (sales); automated (self-serve) |
| 7 | Renewal due | 90 days before term end (design parameter), every segment | Renewed, expanded or churned | CSM (sales); automated (self-serve) |
| 8 | Renewed / Expanded / Churned | Term end: same ARR or contraction (Renewed), higher ARR (Expanded), no renewal (Churned) | Next term starts: Onboarded (renewed, expanded); terminal (churned) | CSM (sales); automated (self-serve) |

Allowed transitions, the only ones (each stage change is one row in `stage_transitions`):

| From | To | Entity | When |
|---|---|---|---|
| (entry) | Lead | contact | form fill, demo request or trial sign-up; also a contact of a closed-lost account entering again |
| (entry) | MQL | contact | a free account's usage-growth signal (product path, section 3.4), as a new entry |
| Lead | MQL | contact | C1 |
| MQL | SQL | contact | C2, sales path |
| MQL | Closed-won | contact → opportunity | C3, self-serve purchase (an opportunity with motion self-serve) |
| SQL | Opportunity | contact → opportunity | C4 |
| (entry) | Opportunity | opportunity | an expansion opportunity of path 1 (section 3.4); the account keeps its stage |
| Opportunity | Closed-won or Closed-lost | opportunity | C5 |
| Closed-won | Onboarded | opportunity → account | C6, activation met |
| Closed-won | Renewal due | opportunity → account | won but not activated, at 90 days before term end |
| Onboarded | Renewal due | account | 90 days before term end |
| Renewal due | Renewed, Expanded or Churned | account | C7, at term end |
| Renewed or Expanded | Onboarded | account | the next term starts |

A won expansion opportunity changes the account's ARR, not its stage.

### 3.2 Conversions and hand-offs

Each arrow is one step on the dashboard. Hand-offs (H1–H3) change owner and carry an SLA (design
parameters). R1 is no hand-off: the CSM keeps the account and the renewal (owner, 2026-12-16); it
is the CSM's own deadline, measured like an SLA. H1–H3 count business days (Monday to Friday),
R1 calendar days. The SLA-breach flag of a row (step, cohort, dimension) is set when the row's
median delay exceeds the SLA. The tiers of milestone 4 (90, 60, 30 days) are about the customer's
response after R1, not about when the renewal is opened.

| Step | From → to | Hand-off | SLA, measured as |
|---|---|---|---|
| C1 | Lead → MQL | | |
| C2 | MQL → SQL (sales path) | H1 Marketing → SDR | first SDR touch within 1 business day of MQL |
| C3 | MQL → Closed-won (self-serve path) | | |
| C4 | SQL → Opportunity | H2 SDR → AE | opportunity created within 3 business days of SQL |
| C5 | Opportunity → Closed-won / lost | | |
| C6 | Closed-won → Onboarded | H3 AE → CSM | kickoff within 5 business days of close |
| C7 | Renewal due → Renewed / Expanded (Churned counts as not converted) | R1 renewal start (CSM, a deadline; every segment, automated for self-serve) | renewal opportunity opened on the day of Renewal due, 90 calendar days before term end, not earlier; opened later, or not at all, is a breach |

### 3.3 Metrics per step

For each step, by entry-month cohort and by segment, channel and region:

- **Conversion rate** = entities of the cohort that reached the next stage ÷ entities that
  entered the stage, counted once the cohort's window (design parameter: 90 days) has passed.
- **Time in stage**: median and 90th percentile of exit time − entry time, in days; for a
  hand-off also the share that met its SLA.
- **Revenue**: pipeline ARR (open opportunities), won ARR, lost ARR; after the sale an ARR bridge:
  start ARR + new + expansion − contraction − churn = end ARR; net revenue retention =
  (start ARR + expansion − contraction − churn) ÷ start ARR; gross revenue retention =
  (start ARR − contraction − churn) ÷ start ARR. Expansion is split by path: path 1 is the ARR
  of won expansion opportunities; path 2 is the ARR increase of Expanded renewals. A free
  account's first purchase is new ARR, tagged path 1 in its own column.
- **Risk: won but not activated** (owner, 2026-12-16): accounts whose term passed 30 days without
  activation (3.1), as a count and the ARR of their current subscription, with the list of accounts
  still not activated. The generator makes a share of won accounts miss activation (design
  parameter: 15 %), so its size is known. The
  dashboard shows it at the top, as a risk; milestone 4 acts on it.
- **Renewal timing**: for each renewal opportunity, term end − its `created_at`, in calendar days, so the
  tiers of milestone 4 (90, 60 and 30 days) can be measured from v1 on.
- **Revenue performance** (owner, 2026-12-19): per calendar quarter and motion (sales: mid-market
  and enterprise; self-serve: SMB, also a free SMB account that sales converts), the funnel of
  new customers next to the flywheel of the customer base. The funnel counts new business only
  (expansion opportunities belong to the flywheel; step C5 above still counts both); won and new
  ARR count the new terms starting in the quarter, so they agree with the ARR bridge. The
  flywheel holds start ARR, expansion mid-term (path 1) and at renewal (path 2), contraction,
  churn, end ARR, NRR and GRR. A rate more than 3 standard errors outside a published benchmark
  is flagged.
- **Dashboard pages** (owner, 2026-12-19): (1) Revenue performance: headline figures with the
  won-but-not-activated risk, "Net new ARR by quarter", and the quarterly funnel + flywheel table
  per motion; (2) Funnel diagnostics: steps by dimension, trial → paid by channel, hand-off SLAs;
  (3) Risk and renewals: the accounts still not activated and renewal timing; (4) Definitions and
  method.

### 3.4 Signals and expansion (owner, 2026-12-16)

Signals are events in the data that tell a team to act: in v1 the generator writes them to
`product_events`; from milestone 2, enrichment adds firmographic ones. Expansion has two paths:

Active users of an account = distinct contacts with an "active user" event in the last 30 days.

1. **Usage growth, at any time.** A free account reaches its user cap (3 users, section 2) and
   more of its people try to join; a paid account's active users reach at least 5 and grow by 50 %
   against the count 30 days earlier (design parameters). The signal overrides the self-serve rule
   of section 2, in every segment: an SDR reaches out with the enriched account data and proposes
   a company-wide plan, and an AE owns the deal. For a free account this is a new MQL (product
   path) and its purchase is new ARR; for a paid account it is an expansion opportunity mid-term,
   and its added ARR is expansion. A share of signalled accounts buys (design parameter: 25 %
   within 90 days).
2. **At renewal.** At Renewal due, active users above 90 % of the current subscription's seats
   (design parameter) lead to a larger renewal, Expanded, for a share of those accounts (design
   parameter: 50 %).

In v1 the generator writes both paths and their signals, and the marts show them. The workflows
that act on a signal come in milestone 2 (path 1) and milestone 4 (path 2).

## 4. Data model and generator

### 4.1 Entities

All IDs are strings with a type prefix (`acc_000123`), so a key never joins to the wrong table.

| Entity | Key | Main fields |
|---|---|---|
| `accounts` | `account_id` | name (invented), segment, employees, industry, region, created_at |
| `contacts` | `contact_id` | `account_id`, persona, email (always `@example.com`, a domain reserved for examples, RFC 2606 section 3), channel, created_at |
| `reps` | `rep_id` | role (SDR, AE, CSM), team, region |
| `stage_transitions` | `transition_id` | entity type and ID, from_stage, to_stage, at, owner `rep_id` |
| `product_events` | `event_id` | `account_id`, `contact_id`, event type (sign-up, key action, invite, active user, …), at |
| `opportunities` | `opportunity_id` | `account_id`, type (new, expansion, renewal), motion, ARR, created_at, closed_at, outcome, lost reason, owner `rep_id` |
| `subscriptions` | `subscription_id` | `account_id`, plan, seats, ARR, term start and end, status |
| `invoices` | `invoice_id` | `subscription_id`, amount, issued_at, paid_at |
| `activities` | `activity_id` | `contact_id` or `opportunity_id`, type (email, call, meeting, task), `rep_id`, at |

Milestone 3 adds `campaigns` and `touches` (for attribution); milestone 4 adds health scores.

### 4.2 Generator

- Python, standard library only (`random.Random(seed)`, `tomllib`, `csv`): no dependency, so
  nothing outside the code changes the output.
- One seed and one config file (`config/engine.toml`) hold every design parameter: volumes,
  months simulated (at least 24, owner 2026-12-16), segment mix, baseline rates per step,
  delays, SLAs and the planted problems.
  Lead → MQL and MQL → SQL lie inside published B2B SaaS ranges, and trial → paid and the
  mid-market and enterprise win rates are set near published figures (owner, 2026-12-18); the README
  says so. SMB opportunities come only from a usage signal (3.4): the share of signals that buy sets
  their number of wins, so they win about 63 %, not the published 31 % for small deals (owner,
  2026-12-28). Enterprise deals ($37,500–90,000 a year) use the $50k–100k median. Sources, all vendor or agency data, read 2026-12-18: Lead → MQL 36–44 % and MQL → SQL
  26–51 % across five channels (First Page Sage, "B2B SaaS Funnel Conversion Benchmarks", updated
  2025-06-11, data from 50+ client companies); trial → paid 18.2 % for opt-in trials without a card
  (the same source, as quoted by Flint, "B2B SaaS Free Trial Conversion Rate Statistics",
  2026-04-29); win rate medians 31 % below $10k ACV, 24 % at $10k–50k, 18 % at $50k–100k (Optifai's
  study of 939 B2B SaaS companies, as published by Prospeo, "SaaS Win Rate Benchmarks 2026").
- Same seed and config → byte-identical CSV files (test). Fully artificial: names are built from
  invented syllables, e-mails use `example.com`, and a test fails on any other e-mail domain.
- It simulates forward in time: each entity's next step and delay is drawn from the config, so
  the funnel, the hand-off delays and the ARR all come out of one process.

### 4.3 Planted problems

Two, chosen so the dashboard must show both a slow hand-off and a leaky trial path. Their size is a
design parameter; the "answer key" is a config section the tests read.

1. **Slow sales hand-off (H1).** Mid-market MQLs in one region get their first SDR touch late
   (median 4 business days against the 1-day SLA, design parameter), and the generator lowers
   MQL → SQL conversion as the delay grows. The hand-off view shows the SLA breach; the
   conversion view shows the cost in pipeline ARR.
2. **Leaky trial (self-serve).** Self-serve trials from one channel rarely reach activation, so
   trial → paid conversion for that channel is far below the others: its rate is one third of
   the other channels' pooled rate (design parameter). The rate = self-serve (SMB) trial sign-ups
   (Lead) that reach Closed-won within 90 days of sign-up ÷ those sign-ups, for mature cohorts
   (3.3); a trial lasts 14 days (design parameter). Its volume looks healthy: its number of trial
   sign-ups is at least the mean of the other channels'. The
   dashboard shows trial → paid by channel next to the steps C1 and C3 where the trials drop out.

Acceptance tests (section 6) check that the marts and the dashboard show each problem at its
configured size; the fresh reader of measure (a) checks a person finds them.

## 5. Architecture and tool choices

### 5.1 Components and data flow

```mermaid
flowchart LR
  G[Generator<br/>Python, seeded] --> W[(Warehouse<br/>raw → staging → marts)]
  W --> M[Mart CSVs<br/>in git]
  M --> S[Google Sheet] --> D[Dashboard<br/>Data Studio]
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
| DuckDB (MIT, v2.0.1) + dbt Core (Apache-2.0, v1.12.8, the latest v1) with dbt-duckdb (Apache-2.0, v1.12.0). **Proposal**. Not dbt Core v2.0.15: a rewrite that dbt-duckdb 1.12.0 cannot use (it requires `dbt-adapters>=1,<2`, its PyPI page) | None: a local file, no server | The file and plain CSV/Parquet | Runs the same on the Mac and in CI; dbt adds tested, documented SQL models |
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
tests green, one fresh-context review (lean track). The README has a section "Limits and what
broke" that each release updates, and each release has a short demo video (about 2 minutes,
recorded by the owner) linked from the README (owner, 2026-12-16).

Tolerances (design parameters, owner 2026-12-16): counts and volumes within ±5 % relative;
medians in days within ±0.5 days; rates and shares within ±5 percentage points; the ratio of planted problem 2 within
±20 % relative of one third (0.267 to 0.400, that is one third × 0.8 and × 1.2).

### v1 RevOps foundation

Lifecycle definitions, data model, generator, warehouse, revenue funnel dashboard. One command:
`python3 -m engine run` (regenerate → load → models → tests → mart CSVs for the dashboard). Modules and their
acceptance tests (role C writes the tests from this list):

| Module | Acceptance tests |
|---|---|
| `lifecycle` (stages, steps and SLAs of section 3 as data in `config/lifecycle.toml`) | Every stage has an entry and an exit criterion and an owner; every step of 3.2 links two defined stages; the allowed transitions form the graph of 3.1 and nothing else |
| `generator` | Same seed and config give byte-identical files; another seed gives different files; every foreign key resolves; every e-mail ends in `@example.com`; every transition is allowed by `lifecycle`; volumes and segment mix within the tolerances above; each planted problem present at its configured size within its tolerance; both expansion paths and their signals present |
| `warehouse` (load raw CSV into DuckDB; staging models) | Every raw table loads with the schema of 4.1; primary keys unique and not null; dbt tests pass on every model |
| `marts` (funnel, hand-offs, ARR bridge; revenue performance, 2026-12-19, is checked by its own tests, `tests/acceptance/CONTRACT.md` section 9) | On a hand-built fixture of about 20 records with known answers: conversion rates, medians, 90th percentiles and SLA shares equal the hand calculation; the ARR bridge balances (start + new + expansion − contraction − churn = end) for every month; every step of 3.2 has a row per cohort; the "won but not activated" accounts and their ARR equal the hand calculation |
| `dashboard` (the mart CSVs the Sheet reads) | Hold every step of 3.2 with conversion, time in stage and ARR, an SLA-breach flag per hand-off and for R1, trial → paid by channel, and the "won but not activated" accounts with their count and ARR; both planted problems are the largest gap in their table; the CSVs in git equal what the run writes, so they are never stale |
| `run` (the one command, also in CI) | From a clean clone, one command ends with exit 0 and the mart CSVs; a second run gives identical outputs |

The report's design lives in Data Studio, not in git, so no automated test sees it. At release the owner
checks it against a list in the README (every step of 3.2 shown, the risk "won but not activated"
at the top), and the README's cold read
(measure a) uses the live report.

### v1.1 Outside-data check

After v1's release, so the engine is shown not to be tuned to its own data (owner, 2026-12-16): a
set of dbt staging models (an adapter) maps one public synthetic dataset, made by someone else, into
the tables of 4.1 it covers, and the same marts run on it.

**Dataset** (owner, 2026-12-30): leadforge, bundle `releases/v0.1.0-alpha/intermediate_instructor` of
github.com/leadforge-dev/leadforge-datasets at commit `39ebe8c`, MIT licence, by Shay Palachy Affek:
a fictional vendor of procurement software, 5,000 leads created in January 2024, each followed for
90 days. It replaces RavenStack, which has no deals: without them the marts cannot tell new, renewal
and churned revenue apart, so every rate and ARR figure stays empty or 0. Six of its tables are used:
`accounts`, `contacts`, `leads`, `opportunities`, `customers`, `subscriptions`. `sales_activities` is
left out (it does not say which role a rep has, so no SLA can be measured), and so are its web tables.

**Files.** `outside_data/leadforge/` holds the six tables as `<table>.csv` (all rows and columns as
published, sorted by their key, so the secret scan can read them), the author's `LICENSE`, and
`SOURCE.md` (address, commit, checksums of the originals, how they were converted). The settings are
in `config/leadforge.toml` (`[simulation]` `start_date` 2024-01-01, `as_of` 2024-05-01; `[metrics]`
`cohort_window_days` 90), the first day on which January's cohort is mature. No row is dated on or after `as_of`.

**Mapping** (adapter models `leadforge_<entity>`; they are switched on only for this source, and the
staging models `stg_<entity>` then read them instead of the raw tables):

| Table of 4.1 | From leadforge |
|---|---|
| `accounts` | one row per account; key kept. `segment` from `employee_band`: 200-499 and 500-999 `mid_market`, 1000-1999 and 2000+ `enterprise`; `region`: US `na`, UK `emea`; `employees` empty (only a band is known) |
| `contacts` | one row per **lead**, `contact_id` = `lead_id`: there the lead, not the person, enters the funnel, and one person can have several. `persona` = the person's `role_function`; `channel` from `lead_source`: `partner_referral` `referral`, `sdr_outbound` `outbound`, `inbound_marketing` kept as its own value (it could be any inbound channel); no name or e-mail. People without a lead are not in the funnel and are left out |
| `reps` | the distinct `owner_rep_id`; `role`, `team`, `region` `unknown` |
| `opportunities` | one row per opportunity; key kept. `opportunity_type` `new`, `motion` by segment as in section 2, `arr` = `estimated_acv` (an estimate; no contract value exists), `outcome` `won`, `lost`, or `open` when empty; `lost_reason` empty |
| `subscriptions` | one row per subscription; key kept. Account and opportunity through `customers`; `arr` = the opportunity's; `term_end` one year after the start (its card says annual pricing); `seats` empty |
| `stage_transitions` | contact: entry to `mql` at `lead_created_at` (every lead starts there); `mql` to `sql` when the opportunity is created, if `is_sql`. Opportunity: `sql` to `opportunity` at its creation if `is_sql`; then `closed_won` or `closed_lost` at `closed_at`, from `opportunity`. The few won without an SQL (`is_sql` false) go `mql` to `closed_won`. Owner = the lead's rep |
| `product_events`, `invoices`, `activities` | empty |

**Missing is not zero.** On empty tables some marts would report a false finding, for example every
won account as "not activated" or every hand-off as breached. So the marts of this source are not
published. `python3 -m engine outside` (options `--data`, default `outside_data/leadforge`; `--config`,
default `config/leadforge.toml`; `--out`, default `.`) builds them and writes only two tables to
`<out>/dashboard/outside/`:

- `coverage.csv` (`step`, `name`, `covered`, `reason`): one row for each of C1 to C7, TP, H1, H2, H3, R1,
  the ARR bridge (`arr_bridge`) and new revenue (`new_arr`). `covered` is `yes`, `partly` or `no`. `yes`:
  C2, new_arr. `partly`: C5, because a deal is seen for fewer than 90 days, so its win rate is a lower
  bound. All others `no`: C1 (no stage before MQL is recorded), C3 and TP (no self-serve), C4 and H2 (the
  dataset gives no SQL date; the mapping uses the opportunity's), H1 and H3 (no rep roles), C6 (no product events), C7, R1 and
  arr_bridge (no subscription reaches its end).
- `results.csv` (`metric`, `period`, `dimension`, `dimension_value`, `entered`, `converted`, `value`): only
  covered steps, read from the marts. `mql_to_sql` (C2) and `opportunity_to_won` (C5) for the cohort
  `2024-01`, by `all`, `segment`, `region` and `channel`, only for values that occur; `value` is the
  conversion rate. For the `sales` motion and each quarter with data (`2024-Q1`, and `2024-Q2`, which
  holds April only), dimension `all`: `won_deals`, `new_arr`, `avg_deal_arr` and
  `median_cycle_days`, with `entered` and `converted` empty.

Rows are sorted by their columns in order. Both files are committed and equal what the command writes. `dashboard/data/` and the marts
of the engine's own data do not change. A channel the engine does not know gets its own row in the
marts instead of vanishing from the breakdown, and an account that wins several new deals counts once,
by its first term, in `activation_risk`.

**Tests:** every row and key of the mapped tables arrives, every foreign key resolves, every
stage change is allowed by `lifecycle`; the results equal a count made directly from the
dataset's files, without the engine; uncovered steps are shown as such and never have a result; the
committed files equal a fresh run. The report gets its own page for the two tables, as findings
without an answer key, with credit to the author.

### Milestone 2: inbound engine (GTM Engineering)

Trial sign-up (synthetic, from the generator) → enrichment from the synthetic firmographics table
→ AI research and routing agent (segment, territory, a short account brief) → CRM record →
sales hand-off with SLA alerts in n8n (to a local channel or log; no real messages). Expansion
path 1 (section 3.4): the usage-growth signal starts a workflow that gives the SDR the enriched
account data and a proposal for a company-wide plan. Dashboard adds the speed-to-lead view from
CRM timestamps.

TypeScript enters here, where a GTM engineer writes it (owner, 2026-12-16): a HubSpot card on the
company record (a UI extension, a React component; HubSpot's docs say TypeScript is fully
supported and recommended, developers.hubspot.com, "UI extensions overview", read 2026-12-16)
that shows the agent's account brief and the reason for its routing. That page does not say
which HubSpot plans allow UI extensions: this is checked before the milestone starts. If the free
account does not allow them, the TypeScript goes into n8n's Code node instead (JavaScript or
Python, docs.n8n.io, "Using the Code node", read 2026-12-16). The tools it needs (TypeScript,
Node.js, a linter or not) are the owner's decision at that point.

### Milestone 3: scoring and nurture (Marketing Automation)

Fit + behaviour scoring, versioned in config and tested against labelled synthetic leads; nurture
tracks in n8n (simulated sends); MQL hand-off; first- and multi-touch attribution from `touches`.

### Milestone 4: post-sale retention

Onboarding checklist and activation. The "won but not activated" accounts go on a list that
starts a workflow: Customer Success and support are alerted, investigate the cause and address
it, and the customer is contacted so they know their needs are taken care of (simulated
messages). Renewal workflows, owned by Customer Success, start at the earliest 90 days before term
end and grow more urgent while the customer does not act or engage: at 90 days the regular
renewal workflow, at 60 days more urgency and follow-ups, at 30 days the retention workflow for
customers at high risk of churn, with maximum urgency (owner, 2026-12-16). Expansion path 2 at
renewal (section 3.4). A churn-risk agent reads usage and activities; the ARR bridge is split by
cause.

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
| `src/n8n/` | exported workflow JSON (milestone 2 on) |
| `prompts/` | agent prompts (milestone 2 on; cold-read as `AGENTS.md` says) |
| `tests/` | all tests; `tests/acceptance/` from role C |
| `dashboard/data/` | the mart CSVs the Google Sheet reads, committed |
| `dashboard/outside/`, `outside_data/` | v1.1: the outside check's two result tables, and the dataset with its licence |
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
- Language: Python 3.11 and SQL; TypeScript from milestone 2, for a HubSpot card (section 6), not
  as a separate website; new dependencies DuckDB, dbt Core and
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

**Decided by the owner, 2026-12-16, on the acceptance tests' questions** (paraphrased):

- A won account that never activates is a risk, shown at the top of the dashboard; it moves on
  to Renewal due, and milestone 4 runs a Customer Success workflow on it (3.1, 3.3, 6).
- Tolerances as in section 6; the planted ratio within ±20 % relative of one third.
- Renewals stay with Customer Success; the former hand-off H4 is the deadline R1 "renewal
  start"; tiered renewal workflows at 90, 60 and 30 days in milestone 4.
- Expansion on two signal-driven paths, usage growth at any time and at renewal (3.4).
- Planted problem 2 measured as trial → paid by channel (4.3).
- The README's "Limits and what broke" and a short demo video per release (6).
- v1.1: an adapter for one public synthetic dataset as an outside check (6); synthetic data stays
  the engine's own source.

**Decided by the owner, 2026-12-18** (paraphrased):

- Baseline rates from published ranges and figures (4.2); the generator makes 25,000 accounts so every
  acceptance check keeps its sample size at the lower rates.
- Two years of simulated history stay the baseline. Each later milestone builds the fix for a
  broken part, and the simulation runs on into a third year, once with the fix and once without
  (same seed), so the ARR the fix adds is measured.
- Market: Tallywick automates the month-end close for finance teams (reconciliations, close
  checklist, reporting), with PLG for SMB, sales-assisted mid-market and account-based enterprise.
  A strategy document (market, ICP, personas, pricing, each motion's goal and hand-offs), built on
  public data such as US Census business counts and BLS occupation data, comes after the v1
  release and before milestone 2.
- Then, before milestone 2, a step for retention and unit economics: churn, upsell and downsell by
  segment, channel and region; the share of customers lost; churn reasons; NRR by segment; LTV and
  CAC (which need a cost table and a gross-margin assumption). No cross-sell: Tallywick sells one
  product.

**Decided by the owner, 2026-12-30** (paraphrased): v1.1 uses leadforge instead of RavenStack (section 6).

**Still open:** where the demo videos are hosted (the owner decides at the v1 release).
