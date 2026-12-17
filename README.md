# gtm-revenue-engine

A working B2B SaaS revenue engine, from lead to renewal, on synthetic data: it generates 24 months
of a fictional company, builds a warehouse with tested SQL models, and feeds a dashboard that shows
where the funnel leaks. Built to show GTM Engineering, RevOps and Marketing Automation work.

**[Find the leak: open the dashboard](<REPORT-LINK>)**. Two problems are planted in the data. Can
you spot them in under 5 minutes? The answer is at the end of this page.

![The funnel report](docs/img/funnel.png)

## The company

**Tallywick** (invented) sells a finance tool, billed per seat as annual recurring revenue (ARR),
to three segments: SMB buys on its own after a 14-day trial; Mid-market and Enterprise buy through
sales. Every lead moves through 11 stages, from Lead to Renewed, Expanded or Churned, and every
hand-off between teams has a deadline (an SLA). Expansion comes on two paths: usage growth during a
term, and usage at renewal. The rules live in
[`docs/architecture.md`](docs/architecture.md), section 3, and as data in
[`config/lifecycle.toml`](config/lifecycle.toml).

## How it works

```mermaid
flowchart LR
  G[Generator<br/>Python, seeded] --> W[(Warehouse<br/>DuckDB + dbt<br/>raw → staging → marts)]
  W --> M[Mart CSVs<br/>in git]
  M --> S[Google Sheet] --> D[Dashboard<br/>Data Studio]
```

1. **Generator** (`src/engine/generator.py`): about 14,000 accounts, 56,000 contacts and 42,000
   stage changes, seeded, so the same seed gives byte-identical files. Every number it uses is in
   [`config/engine.toml`](config/engine.toml).
2. **Warehouse** (`src/warehouse/`): DuckDB and dbt load the raw files, test every key, and build
   five marts: the funnel by step, the hand-offs against their SLAs, the ARR bridge, renewal timing,
   and the accounts won but never activated.
3. **Dashboard**: the marts are committed as CSV files in [`dashboard/data/`](dashboard/data/); a
   Google Sheet imports them and a Data Studio report shows them.

## Run it yourself

Python 3.11 on macOS or Linux; everything is free and runs offline.

```bash
python3.11 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt
PYTHONPATH=src .venv/bin/python -m engine run
PYTHON=.venv/bin/python ./tools/run_all.sh
```

The first command installs the pinned DuckDB and dbt; the second regenerates the data and
rebuilds every mart (about 5 seconds); the third runs the linter and all tests, among them 70
acceptance tests written from the design before the code.

## What the dashboard shows

The owner checks the report against this list at each release:

- [ ] At the top: the accounts won but not activated (no 3 key actions in their first 30 days),
      their count and current ARR, and the list of those still not activated.
- [ ] Every funnel step C1–C7 with conversion, time in stage and ARR, by segment, channel and
      region.
- [ ] Every hand-off H1–H3 and the renewal deadline R1 with its SLA, median delay and breach flag.
- [ ] Trial → paid by channel, next to steps C1 and C3.
- [ ] The ARR bridge by month: new, expansion, contraction, churn, NRR and GRR.
- [ ] Renewal timing: renewals opened 90, 60 and 30 days before the term end.

## Limits and what broke

Limits:

- The data is synthetic. The engine has not yet met data it did not generate; v1.1 adds a public
  synthetic dataset as an outside check.
- Business days count Monday to Friday with no holidays, in UTC.
- In the generated data no account activates after its first 30 days, so every "won but not
  activated" account is still not activated; the marts handle a late activation (a test covers
  it), but the dashboard never shows one.
- The report's design lives in Data Studio, not in git, so no automated test sees it.

What broke while building v1, each with the check that now catches it
([`docs/LESSONS.md`](docs/LESSONS.md)):

- Two acceptance tests were wrong, not the code: one reused data an earlier test had changed
  (C11), one put a column named `at` into SQL unquoted, a keyword in DuckDB 2.0.1 (C13).
- A build with a relative output folder made dbt write 125 files into the source tree, and they
  were committed (C16).
- The lessons file itself was emptied three times by a faulty append (C17).

## Demo

<DEMO-VIDEO-LINK> (about 2 minutes).

## More

- [`docs/architecture.md`](docs/architecture.md): the design, every rule and number with its
  source.
- [`tests/acceptance/`](tests/acceptance/): the acceptance tests and their contract.
- [`dashboard/README.md`](dashboard/README.md): what each mart holds and how the report is built.
- [`docs/answer.md`](docs/answer.md): **the answer**: the two planted problems and where the
  dashboard shows them.
