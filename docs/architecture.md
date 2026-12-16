# Architecture

The lean track's one design document (`HANDOFF.md`, "Owner approvals", 2026-12-16): it stands in
for the framework's Phases 0–3. The owner approves it by merging its pull request. Until then
every tool, dependency and parameter below is a proposal. Sections 1–7 are the design; section 8
holds the questions the owner decides.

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

**Tallywick** (an invented name, not checked against trademarks; the owner may rename it,
section 8 Q8) sells a B2B SaaS tool for finance teams,
billed per seat as annual ARR. Hybrid motion:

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
  W --> D[Dashboard<br/>static site + images]
  W -. milestone 2+ .-> C[CRM]
  C <--> N[n8n<br/>self-hosted, Docker]
  N --> A[AI agents<br/>one interface, model by config]
  A --> C
  C -. sync back .-> W
```

v1 is the solid line: generator → warehouse → dashboard, run by one command. From milestone 2
the CRM, n8n and the agents act on the same synthetic records, and their results flow back into
the warehouse, so the dashboard shows the automated steps too.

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

**Recommendation:** DuckDB with dbt Core. Plain SQL files run by Python is the fallback if the
owner declines dbt.

**Dashboard** (v1)

| Option | Free-tier limits | Data export | Fit |
|---|---|---|---|
| Static HTML built by Python with Plotly (MIT, v7.2.0), on GitHub Pages, plus PNGs in the README. **Proposal** (Plotly; GitHub is approved) | Pages: public repositories only on GitHub Free; site at most 1 GB; soft limit 100 GB bandwidth a month | The marts themselves | Opens at once, never sleeps, built in CI from the same command; images show in the README with no click |
| Streamlit Community Cloud | Apps sleep after 12 hours without traffic; about 2.7 GB memory at most (as of February 2024, the page says) | Code in git | A sleeping app at a hiring manager's first click costs the 5 minutes |
| Metabase OSS (AGPL, enterprise folder commercial), self-hosted | Local only | Its own app database | Good RevOps look, but only screenshots reach GitHub |
| Evidence (MIT) | Static build | Markdown and SQL in git | Its current docs lead with the hosted Evidence Studio and list the open-source framework under "Legacy Docs"; last release 2026-02-06 (GitHub). Too uncertain |

**Recommendation:** static Plotly site on GitHub Pages, which needs the repository public
(section 8 Q3).

**CRM** (milestone 2)

| Option | Free-tier limits | Data export | Fit |
|---|---|---|---|
| HubSpot free CRM. **Proposal** (its connector is installed but unused) | Up to 2 users; 1,000 contacts and 1,000 records "across all other standard object types" (the page does not make clear whether per type or in total); no workflows (Professional and up); API 100 requests per 10 s per private app, 250,000 a day per account | API and CSV export | The CRM hiring managers recognise; workflows run in n8n instead. Only a recent slice of the synthetic data fits |
| Twenty (AGPLv3; files marked enterprise are commercial), self-hosted in Docker | Local only | Own Postgres | Open source, no record cap; less familiar to recruiters |
| EspoCRM (AGPL-3.0), self-hosted | Local only | Own database | Mature, older look |
| No CRM: CRM tables in the warehouse | None | Yes | Hides the integration work the role is about |

**Recommendation:** HubSpot free, the owner creates the account (red line 1: agents never sign
up). The sync pushes at most the latest 900 contacts (design parameter: 90 % of the 1,000 cap,
leaving room for manual tests) and the matching companies and deals.

**Automation** (milestone 2)

| Option | Free-tier limits | Data export | Fit |
|---|---|---|---|
| n8n Community, self-hosted in Docker (approved) | Sustainable Use License: internal business, non-commercial or personal use; files marked `.ee.` need an enterprise licence (its `LICENSE.md`) | Workflows exported as JSON into git | Approved, already running on the Mac (see note) |
| Activepieces (MIT outside its `ee` folders), self-hosted | Local only | JSON | Freer licence, smaller community (26,134 against 214,321 GitHub stars, read 2026-12-16) |

**Recommendation:** n8n. Note for the owner: the running container uses image
`n8nio/n8n:latest` and reports version 2.48.7, while `current-setup.md` records the pinned image
`docker.n8n.io/n8nio/n8n:2.47.7`; the latest release is 3.6.5 (2026-12-16). The project pins one
version in its own `docker-compose.yml` (section 8 Q6).

**Enrichment** (milestone 2). Clay's free plan gives 100 data credits and 500 actions a month,
but enriching invented companies returns nothing true. Recommendation: an enrichment step that
looks up a synthetic firmographics table, behind the same interface a real provider would use.

**AI agents** (milestones 2–4). One Python interface, `complete(messages, schema) → JSON`, and one
adapter per provider; `config/models.toml` names the provider and model per agent, so a swap is a
config change (rules.md P9). Every agent returns JSON checked against a schema; tests and CI use a
recorded-response adapter, so they cost nothing and give the same answer every run.

| Option | Free-tier limits | Data | Fit |
|---|---|---|---|
| Claude through the owner's subscription (approved) | Subscription usage limits | Synthetic only | For building and recorded demos. Anthropic's consumer terms forbid automated access by bot or script unless through an API key or where Anthropic explicitly permits it; whether scheduled Claude Code runs on the subscription count as permitted is **open**: not assumed either way |
| Ollama (MIT, v0.40.6 installed) with `gpt-oss:20b` (13 GB, already pulled). **Proposal** | None; runs on this Mac (M1 Max, 32 GiB: `sysctl hw.memsize` = 34,359,738,368 bytes ÷ 2^30) | Stays on the Mac | Free for anything scheduled; quality on our tasks not measured yet |
| Gemini API free tier. **Proposal** | Free tier for Gemini 3.8 Flash and others, not for Gemini 4 Carbon or Neon; per-model limits shown only in AI Studio; content used to improve Google's products | Sent to Google | Acceptable for synthetic data only; needs an account and key |
| Groq free plan. **Proposal** | `openai/gpt-oss-120b`: 10 requests a minute, 100 a day, 8K tokens a minute, 200K a day | Sent to Groq | 100 requests a day fits a demo, not a backfill |
| DeepSeek API (approved) | Paid per token | | Excluded: the charter allows no spending |

Qwen models (one is on this Mac) stay excluded (`current-setup.md`, owner decision).
**Recommendation:** Ollama `gpt-oss:20b` for anything that runs on a schedule, Claude for building
and demos, the recorded adapter for tests; Gemini as a second option once evals exist.

### 5.3 Sources (all read 2026-12-16 in the built-in browser or with `gh api`)

- HubSpot: hubspot.com/pricing/crm (FAQ: contacts, records, users); knowledge.hubspot.com/workflows/
  create-workflows (subscriptions; page updated 2026-11-12); developers.hubspot.com/docs/
  developer-tooling/platform/usage-guidelines (API limits).
- BigQuery: docs.cloud.google.com/bigquery/docs/sandbox, "Limitations" (page updated 2026-12-15).
- Supabase: supabase.com/pricing. GitHub Pages: docs.github.com, "What is GitHub Pages?" and
  "GitHub Pages limits"; Actions on public repositories: docs.github.com, "GitHub Actions billing".
- Streamlit: docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app.
- Evidence: docs.evidence.dev/self-host (navigation). Clay: clay.com/pricing.
- Gemini: aistudio.google.com/docs/pricing and /docs/rate-limits. Groq: console.groq.com/docs/
  rate-limits ("Free Plan Limits"). Anthropic: anthropic.com/legal/consumer-terms ("Use of our
  Services").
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
`python3 -m engine run` (regenerate → load → models → tests → dashboard). Modules and their
acceptance tests (role C writes the tests from this list):

| Module | Acceptance tests |
|---|---|
| `lifecycle` (stages, steps and SLAs of section 3 as data in `config/lifecycle.toml`) | Every stage has an entry and an exit criterion and an owner; every step of 3.2 links two defined stages; the allowed transitions form the graph of 3.1 and nothing else |
| `generator` | Same seed and config give byte-identical files; another seed gives different files; every foreign key resolves; every e-mail ends in `@example.com`; every transition is allowed by `lifecycle`; volumes and segment mix within a tolerance of the config (design parameter: ±5 %); each planted problem present at its configured size within that tolerance |
| `warehouse` (load raw CSV into DuckDB; staging models) | Every raw table loads with the schema of 4.1; primary keys unique and not null; dbt tests pass on every model |
| `marts` (funnel, hand-offs, ARR bridge) | On a hand-built fixture of about 20 records with known answers: conversion rates, medians, 90th percentiles and SLA shares equal the hand calculation; the ARR bridge balances (start + new + expansion − contraction − churn = end) for every month; every step of 3.2 has a row per cohort |
| `dashboard` | Builds with no network; shows every step of 3.2 with conversion, time in stage and ARR; flags each SLA breach; both planted problems appear as the largest gap in their view; writes the PNGs the README embeds |
| `run` (the one command, also in CI) | From a clean clone, one command ends with exit 0 and the dashboard files; a second run gives identical outputs |

Plus a cold read of the README at release (measure a).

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

What a hiring manager sees, in order: the README's first screen (one sentence on what this is, the
funnel image with the leak visible, a "find the leak" link to the dashboard), then the diagram of
5.1, then "run it yourself" in three commands, then links to this document.

| Path | What |
|---|---|
| `README.md` | the 5-minute page above |
| `config/` | `engine.toml` (seed, parameters, planted problems), `lifecycle.toml`, `models.toml` |
| `src/engine/` | generator, loader, dashboard builder, the `run` command, agent interface and adapters |
| `src/warehouse/` | the dbt project: staging, marts, their tests |
| `src/n8n/` | exported workflow JSON (milestone 2 on) |
| `prompts/` | agent prompts (milestone 2 on; cold-read as `AGENTS.md` says) |
| `tests/` | all tests; `tests/acceptance/` from role C |
| `docs/` | this document, charter, backlog, lessons; `docs/img/` for the README's PNGs |
| `site/` | the built dashboard: built in CI and published to Pages, not committed |

This keeps code in `src/` and prompts in `prompts/`, so `AGENTS.md`'s layout and checks need no
change. Generated data (`data/`) and `site/` go in `.gitignore`.

Secrets: the owner creates every account and enters every key, in n8n's credential store or a
local `.env` (git-ignored); agents never read them (red line 3). Code reads keys from the
environment only. `tools/precommit_scan.py` runs before every commit and in CI; a test will fail on
an exported n8n workflow that holds a credential value. Before the repository goes public, the
scan runs over the whole history.

## 8. Open questions for the owner

Each with options and a recommendation (R).

1. **Warehouse and modelling.** a) DuckDB + dbt Core + dbt-duckdb; b) Postgres.app + dbt Core;
   c) plain SQL run by Python, no dbt. R: a), three new dependencies, pinned.
2. **Language and dependencies.** Python 3.11 and SQL; dependencies DuckDB, dbt Core, dbt-duckdb,
   Plotly (all with licences in 5.2); the generator stays standard library. R: approve.
3. **Public repository.** GitHub Pages needs a public repository on GitHub Free. a) public at the
   v1 release, after the README's cold read and a history scan; b) public now; c) stay private and
   show only PNGs (the dashboard link is lost). R: a).
4. **Dashboard.** a) static Plotly site on Pages; b) Streamlit Community Cloud; c) Metabase,
   screenshots only. R: a).
5. **CRM (milestone 2).** a) HubSpot free, account created by the owner, sync capped at 900
   contacts; b) Twenty self-hosted; c) warehouse tables only. R: a).
6. **n8n version.** a) the project pins one version in its own compose file, and
   `current-setup.md` is corrected in the framework's next improvement loop; b) keep `latest`.
   R: a).
7. **Model for scheduled runs.** a) Ollama `gpt-oss:20b` on the Mac (approve Ollama as a tool);
   b) Gemini free tier (account and key by the owner; Google may use the content); c) Groq free
   plan; d) no scheduled model calls, Claude only when the owner runs it. Separately: whether
   scheduled Claude Code runs on the subscription fit Anthropic's terms stays open until the owner
   checks with Anthropic; until then none is set up. R: a), with b) as the fallback.
8. **Company name and planted answer.** a) keep "Tallywick" and put the answer to the
   planted problems in `docs/answer.md`, linked at the README's end; b) another name, or no
   published answer. R: a).
9. **Charter.** Its Goal, Done when, Users, Non-goals, Size and Budget are still placeholders.
   a) fill them from sections 1 and 6 in the next pull request; b) leave the charter as is and
   point it to this document. R: a).
