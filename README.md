# gtm-revenue-engine

A working B2B SaaS revenue engine, from lead to renewal, on synthetic data: it generates 24 months
of a fictional company, builds a warehouse with tested SQL models, and feeds a dashboard that shows
where the funnel leaks. v1 is the RevOps foundation, v1.1 adds a check on outside data; GTM Engineering and Marketing
Automation come in the next milestones.

**[Find the leak: open the dashboard](https://datastudio.google.com/reporting/43cd1c59-3afe-40b5-b3c3-c6cc7f5805c3)**. Two problems are planted in the data.
Can you spot them in under 5 minutes? Start on the page "Funnel
diagnostics"; the table below explains its codes. The answer is linked at the end of this page.

![Funnel diagnostics page: the sales funnel and the self-serve funnel, each with the ARR it won](docs/img/funnel.png)

Built by Fidel: I set the design, the metric definitions and the review rules, and made the decisions;
Claude Code wrote the code.

## The company

**Tallywick** (invented) sells a finance tool, billed per seat as annual recurring revenue (ARR),
to three segments: SMB mostly buys on its own after a 14-day trial (free accounts whose usage
signals interest go to sales); Mid-market and Enterprise buy through sales. The lifecycle has 11 stages, from Lead to Renewed, Expanded or Churned; each lead follows one
path through them, and every hand-off between teams has a deadline (an SLA). Customers expand
during a term, when their usage grows, or at renewal. The rules live in
[`docs/architecture.md`](docs/architecture.md), section 3, and as data in
[`config/lifecycle.toml`](config/lifecycle.toml).

The dashboard's step and hand-off tables use these short codes:

| Code | Step or deadline | Who is responsible |
|---|---|---|
| C1 | Lead → MQL (marketing-qualified lead) | Marketing |
| C2 | MQL → SQL (sales-qualified lead): Mid-market and Enterprise, plus SMB free accounts whose usage signals interest | SDR (sales development rep) |
| C3 | MQL → Closed-won, SMB self-serve | none: the buyer pays online |
| C4 | SQL → Opportunity | AE (account executive) |
| C5 | Opportunity → Closed-won | AE |
| C6 | Closed-won → Onboarded (3 key actions, the product's core tasks, within 30 days) | CSM (customer success manager) |
| C7 | Renewal due → Renewed or Expanded (Churned counts as lost) | CSM |
| TP | Trial sign-up → paid within 90 days, SMB | none |
| H1 | Marketing → SDR: first SDR touch on an MQL within 1 business day | SDR |
| H2 | SDR → AE: opportunity opened within 3 business days of the SQL | AE |
| H3 | AE → CSM: kickoff meeting within 5 business days of the close | CSM |
| R1 | Renewal opportunity opened on the day of Renewal due, 90 days before the term end | CSM |

A hand-off is breached (the red rows) when its median delay is longer than the SLA; the share that met
the SLA is shown beside it.

A cohort is everyone who entered a step in the same month; in the CSV files, `cohort_month = all` pools the months that have
had their full 90 days to convert. Channels: five bring leads and trials (organic and paid search,
paid social, referral, events); `outbound` reaches Mid-market and Enterprise; `product` marks people who join
through the product (users added to an account, a free account's signal).

## How it works

```mermaid
flowchart LR
  G[Generator<br/>Python, seeded] --> W[(Warehouse<br/>DuckDB + dbt<br/>raw → staging → marts)]
  W --> M[Mart CSVs<br/>in git]
  M --> S[Google Sheet] --> D[Dashboard<br/>Data Studio]
```

1. **Generator** (`src/engine/generator.py`): 25,000 accounts, 100,000 contacts and about
   50,000 stage changes, seeded, so the same seed gives byte-identical files. Its design parameters are in
   [`config/engine.toml`](config/engine.toml) (spoiler: they name the two planted problems).
2. **Warehouse** (`src/warehouse/`): DuckDB and dbt load the raw files, test every primary key, and build
   six marts: the funnel by step, the hand-offs against their SLAs, the ARR bridge, renewal timing,
   the accounts won but never activated, and the quarterly revenue performance per motion.
3. **Dashboard**: the marts are committed as CSV files in [`dashboard/data/`](dashboard/data/); a
   Google Sheet imports them and a Data Studio report shows them.

## Run it yourself

Python 3.11 on macOS or Linux; everything is free and runs offline after the install.

```bash
git clone https://github.com/IceColdVeritas/gtm-revenue-engine && cd gtm-revenue-engine
python3.11 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt
PYTHONPATH=src .venv/bin/python -m engine run
```

The second line installs the pinned DuckDB and dbt; the third regenerates the data and
rebuilds every mart into `dashboard/data/` (about 10 seconds). To run the linter and all tests,
among them 93 acceptance tests written from the design before the code:

```bash
.venv/bin/python -m pip install ruff==0.17.4
# in this clone only: a hook that blocks direct pushes to main; the test script asks for it
git config core.hooksPath tools/githooks
PYTHON=.venv/bin/python RUFF=.venv/bin/ruff ./tools/run_all.sh
```

## What the dashboard shows

Five pages (each release is checked against this list):

1. **Revenue performance:** the headline figures; at the top, the accounts won but not activated
   (fewer than 3 key actions in their first 30 days), their count and ARR at risk; net new ARR by
   quarter; and one table per buying path (sales, self-serve) that puts the funnel of new customers next
   to what existing customers do: expansion, contraction, churn, NRR (net revenue retention) and GRR (gross
   revenue retention). NRR and GRR are per quarter, so they sit near 100 %, not at yearly levels.
2. **Funnel diagnostics:** one funnel per buying path (sales, self-serve) with the ARR it won; every
   step C1–C7 and TP by customer segment, with conversion and time to convert;
   trial → paid by channel; every hand-off H1–H3 and the renewal deadline R1 by segment and region,
   with its SLA, median delay and breach flag.
3. **Risk and renewals:** the list of accounts still not activated, and the share of renewals
   opened 90 or more days before the term end.
4. **Definitions and method:** what each metric counts, and the sources of the benchmarks.
5. **Outside check:** the same engine on a dataset made by someone else, and which steps that data
   can and cannot show (see "Limits and what broke").

The mart CSVs hold more than the report shows: every step by segment, channel, region and cohort
month, the ARR bridge by month, and renewals opened 60 and 30 days ahead.

## Limits and what broke

Limits:

- The data is synthetic. To test the engine on data it was not built around, it also runs on
  [leadforge](https://github.com/leadforge-dev/leadforge-datasets), a synthetic dataset by Shay Palachy
  Affek (MIT licence). That exposed two wrong assumptions, both fixed: a channel the engine did not know
  vanished from the breakdown, and an account was expected to win only one new deal. The results equal a
  separate count from the dataset's files. leadforge covers MQL → SQL and new revenue; its win rate is only
  a lower bound, because many deals are still open when the data ends. The other steps are marked as not
  covered in [`dashboard/outside/`](dashboard/outside/). Run it with
  `PYTHONPATH=src .venv/bin/python -m engine outside`; it replaces the local warehouse file, so run
  `engine run` again afterwards.
- Lead → MQL, MQL → SQL, trial → paid and the Mid-market and Enterprise win rates follow published
  B2B SaaS figures (vendor and agency data, cited in `docs/architecture.md`, section 4.2), not a real
  company. The other rates, such as SQL → Opportunity, activation and renewal, are assumptions.
- SMB opportunities come only from accounts whose usage signals interest, so they win far more often
  (63 %) than the published 31 % for small deals. The report therefore
  shows their win rate (the self-serve card) apart from that of Mid-market and Enterprise.
- Business days count Monday to Friday with no holidays, in UTC.
- In the generated data no account activates after its first 30 days, so every "won but not
  activated" account is still not activated; the marts handle a late activation (a test covers
  it), but the dashboard never shows one.
- The report's design lives in Data Studio, not in git, so no automated test sees it.

What broke while building v1, each with the check that now catches it (the row numbers are those of
[`docs/LESSONS.md`](docs/LESSONS.md), not step codes):

- Expansion deals sat in the new-customer funnel, which flattered it. The quarterly tables on
  page 1 now count new customers only, and expansion has its own columns (row L1). The funnel on page 2
  still counts expansion opportunities, and says so in a note.
- MQLs that sales never touched were left out of the median delay in a test. They now count as
  infinitely late (row C9).
- Mid-market Lead → MQL was set above its published range; a test now compares the rates with the
  figures they cite (row C22).
- The NRR, GRR and sales-cycle formulas were right but untested: six wrong versions passed every
  test. All six now fail (row C24).

## Demo

[Watch the demo video](https://www.loom.com/share/d877f9e649da497f8d1d90072162390b) (about 3 minutes, recorded before page 5 was added; it gives away the answer).

## More

- [`docs/architecture.md`](docs/architecture.md): the design, every rule and number with its
  source.
- [`tests/acceptance/`](tests/acceptance/): the acceptance tests and their contract.
- [`dashboard/README.md`](dashboard/README.md): what each mart holds and how the report is built.
- [`docs/answer.md`](docs/answer.md): **the answer**: the two planted problems and where the
  dashboard shows them.
