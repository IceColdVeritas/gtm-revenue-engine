# Contract for v1 (the builder's reader)

The acceptance tests in this folder rely on every name, number and rule below. `docs/architecture.md`
(here "the design", sections as "§") is the source; where the design settles a point, the line
quotes or names its section; where it leaves a choice open, the line says "chosen here" and why. Build exactly this. Column, key and value names are snake_case.

## 1. Modules, files and when their tests run

Each test class skips while the file in the right-hand column is missing, and never once it exists.
So that no class can skip for ever, `test_run.py` fails once `src/engine/run.py` exists while any
other file of this table is missing (chosen here: `run` is built last). Its class `ReleaseTest`
never skips: once `docs/releases.md` names `v1` as a word, also written `v1.0` or `v1.0.0`, any
case (not `v1.1`, `v1.0.1` or `v10`; AGENTS.md: the release adds its line there), every file of this table must exist and `dashboard/data/` must
hold the six mart CSVs.

| Module (§6) | Test file | Runs once this file exists | Source |
|---|---|---|---|
| `lifecycle` | `test_lifecycle.py` | `src/engine/lifecycle.py` | chosen here: §7 puts code in `src/engine/` |
| `generator` | `test_generator.py` | `src/engine/generator.py` | chosen here, as above |
| `warehouse` | `test_warehouse.py` | `src/engine/warehouse.py` (loader and dbt call) | chosen here; the dbt project lives in `src/warehouse/` (§7) |
| `marts` | `test_marts.py` | `src/engine/marts.py` (exports the mart CSVs) | chosen here |
| `dashboard` | `test_dashboard.py` | `dashboard/data/funnel.csv` (the committed mart CSVs) | §5.2, §7: `dashboard/data/` |
| `run` | `test_run.py` | `src/engine/run.py` | chosen here |

- `src/engine/__init__.py` and `src/engine/__main__.py` make `python3 -m engine` work with
  `PYTHONPATH=src`, run from the repository root (chosen here: §6 names `python3 -m engine run`).
- Config: `config/engine.toml` and `config/lifecycle.toml` (§4.2, §6, §7).
- Mart CSVs in git: `dashboard/data/funnel.csv`, `dashboard/data/handoffs.csv`,
  `dashboard/data/arr_bridge.csv`, `dashboard/data/renewal_timing.csv`,
  `dashboard/data/activation_risk.csv`, `dashboard/data/revenue_performance.csv` (§5.2 names the
  folder; the file names are chosen here: one per mart of §6 "funnel, hand-offs, ARR bridge", one
  for §3.3 "Renewal timing", one for §6's "the 'won but not activated' accounts with their count
  and ARR", one for §3.3's quarterly revenue performance, added by the owner's decision of
  2026-12-19). `dashboard/data/` holds exactly these six CSV files, and git tracks all six (`test_run.py` checks with
  `git ls-files`). Git ignores `data/` (§7 "Raw generated data (`data/`) goes in `.gitignore`";
  `test_run.py` checks with `git check-ignore`).
- Tests need, besides Python 3.11's standard library: `duckdb` (DuckDB 2.0.1) importable, and dbt
  Core 1.12.8 with dbt-duckdb 1.12.0 installed, in the interpreter that runs the tests: the tests
  start the engine with that same interpreter (`sys.executable`) and import `duckdb` in it
  (warehouse and marts tests). So when `./tools/run_all.sh` runs the suite with the project's
  virtual environment's `python3`, all three belong in that environment; a `duckdb` or `dbt`
  installed elsewhere (another Python, Homebrew, `PATH`) is never used. `run_all.sh` runs
  `${PYTHON:-python3}`: the `python3` first on `PATH` (an activated virtual environment's), or the
  interpreter named by the `PYTHON` environment variable. When their module exists and either is
  missing, the tests fail, they do not skip. `test_warehouse.py`'s `VersionTest` (runs once
  `src/engine/warehouse.py` exists, never skips after) checks with `importlib.metadata` in that
  interpreter that `duckdb` is 2.0.1, `dbt-core` 1.12.8 and `dbt-duckdb` 1.12.0. Chosen here.
- How the engine finds dbt (chosen here: the pinned dbt must be the one that runs, whatever else
  is on the machine): through the interpreter that runs the engine (`sys.executable`), either
  dbt's Python entry point imported in that interpreter or the `dbt` script in that interpreter's
  scripts folder (`sysconfig.get_path("scripts")`, or the user scheme's for a `pip --user`
  install). Never the first `dbt` on `PATH`: the warehouse tests run `build` with `PATH` set to
  `/usr/bin:/bin`.
- The tests run the engine with `PYTHONDONTWRITEBYTECODE=1` and `TZ=UTC` (section 10), and
  `test_lifecycle.py` imports `engine.lifecycle` without leaving `src/` on `sys.path`.

## 2. Command line

All subcommands run from the folder that holds `config/` and `src/`, with `PYTHONPATH=src`.

| Command | Does | Source |
|---|---|---|
| `python3 -m engine generate [--config C] [--lifecycle L] [--seed S] [--out O]` | writes the raw CSVs (§5 below) into `O/data/raw/` | chosen here: the generator alone, so its tests need no dbt |
| `python3 -m engine build --raw R [--config C] [--lifecycle L] [--out O]` | loads every CSV of folder `R` into `O/data/warehouse.duckdb`, runs `dbt build` (all models and their tests), writes dbt's `manifest.json` and `run_results.json` into `O/data/dbt_target/`, and exports the mart CSVs into `O/dashboard/data/` | chosen here: lets the marts tests feed the hand-built fixture |
| `python3 -m engine run [--config C] [--lifecycle L] [--seed S] [--out O]` | `generate`, then `build --raw O/data/raw` with the same options | §6: regenerate → load → models → tests → mart CSVs |

- Defaults: `--config config/engine.toml`, `--lifecycle config/lifecycle.toml`, `--seed` the
  config's top-level `seed`, `--out .` (the repository root). So a plain `python3 -m engine run`
  writes `data/raw/*.csv`, `data/warehouse.duckdb`, `data/dbt_target/` and `dashboard/data/*.csv`
  (§7: `data/` is git-ignored, `dashboard/data/` committed). Chosen here: one `--out` root keeps
  every test run in a temporary folder.
- A command writes nothing outside `--out` (dbt's logs, target, `.user.yml` and partial-parse
  files included) and needs no file outside the repository (no `~/.dbt/profiles.yml`: the profile
  lives in `src/warehouse/`), no network and no dbt package. Chosen here: tests run from a
  temporary clean clone and offline. `test_run.py` lists every file of a clean clone before and
  after `python3 -m engine run`: no file is deleted, and only files under `data/` and the six
  mart CSVs are new or changed.
- No network (chosen here): `src/warehouse/dbt_project.yml` turns dbt's anonymous usage stats off
  with `send_anonymous_usage_stats: false` under its top-level `flags:` key, and
  `src/warehouse/` holds no `packages.yml` or `dependencies.yml` (the warehouse tests read these
  files). The key's place under `flags:` is where dbt Core 1.12.8 reads it (section 6). Layout
  the test reads (block style, no `{ }`): `flags:` at the start of a line (a `#` comment may
  follow); its block is the following lines that are blank or indented with spaces or tabs
  (indented comments included) and ends at the first non-blank line starting at column 0; in it,
  on its own indented line, `send_anonymous_usage_stats: false` (`false` in any case, at most a
  `#` comment after it). The rule does not check how deep the key is indented.
- No extension download (chosen here): DuckDB installs and loads a known extension from the
  network on first use unless told not to. `src/warehouse/profiles.yml` sets, under the output's
  `settings:` (dbt-duckdb passes them to DuckDB), `autoinstall_known_extensions: false` and
  `autoload_known_extensions: false`, each on its own indented line, and has no `extensions:`
  key; every DuckDB connection the engine opens itself sets the same two options. The warehouse
  test reads the profile; it cannot cut the network, so the rest is for the reviewer.
- The files a run writes do not depend on `--out` (chosen here: the dashboard test compares a run
  into a temporary folder with the committed CSVs).
- Exit codes: `0` success; `1` any step failed (a load error, a failed dbt model or dbt test, a
  config error); `2` a usage error (argparse's own). Chosen here.

## 3. Config

### 3.1 `config/engine.toml` (§4.2: one file holds every design parameter)

Keys the tests read. The builder adds every other parameter (rates, delays, …) under names of its
choice.

| Key | Meaning | Source |
|---|---|---|
| `seed` (top level, integer) | default seed | §4.2 |
| `[simulation] start_date` | `"YYYY-MM-DD"`, first simulated day | §4.2 "months simulated"; key chosen here |
| `[simulation] as_of` | `"YYYY-MM-DD"`, the day after the last simulated day; no timestamp in the raw data is on or after it | chosen here: decides when a cohort's window has passed (§3.3) |
| `[metrics] cohort_window_days` | 90 | §3.3 (design parameter) |
| simulation length | `as_of` on or after `start_date` plus 24 calendar months, by date: the same day number 24 months later, or that month's last day when it is shorter (chosen here; `_support.add_months`). Start 2025-01-01 needs `as_of` 2027-01-01 or later; start 2025-01-31 needs 2027-01-31 | the owner's decision (2026-12-16; design change in PR 6, now in the design): C7 needs a won term (12 months), its `renewal_due` 90 days before the term end, and that cohort month mature (the next month plus 90 days); 24 months gives C7 and R1 enough mature cohorts |
| `[answer_key]` keys | section 11 | §4.3, §6 |
| `[volumes] accounts` | number of accounts generated | §4.2 "volumes"; key chosen here |
| `[volumes] contacts` | number of contacts generated: Leads, free accounts' new MQLs and users added to accounts | as above |
| `[segment_mix] smb`, `mid_market`, `enterprise` | share of accounts per segment; sum 1 | §4.2 "segment mix" |

`build` reads only `[simulation]` and `[metrics]` from its `--config`; the fixture's
`tests/acceptance/fixtures/engine.toml` holds only those (its 18 months are below the 24 of a
generated dataset; that is fine, `build` takes any range).

The tests edit copies of `config/engine.toml` as text (chosen here): every key they replace
(`h1_region`, `trial_channel`, and `accounts`, `contacts` under `[volumes]`) is written at the
start of its line as `key = value`, one per line, the value being plain digits for a number (no
`_`, no sign, no exponent) and a double-quoted string without escapes for a text, followed by
nothing but blanks or a `#` comment. Written otherwise, the key is not found and the generator
test fails with a message naming this rule. The generator accepts any positive
`[volumes]`; the determinism checks use a tenth of the committed ones (integer division, at least
1).

### 3.2 `config/lifecycle.toml` (§6, `lifecycle`)

```toml
[[stages]]            # one table per stage, in the order of section 7 below
id = "lead"           # stage id, section 7
number = 1            # §3.1 "#"
name = "Lead"         # §3.1 "Stage"
entity = "contact"    # contact, opportunity or account, section 7
entry = "..."         # §3.1 entry criterion, non-blank text
exit = "..."          # §3.1 exit criterion, non-blank text
owner = "marketing"   # §3.1 owner (sales path)
# self_serve_owner = "none"   only where §3.1 names a second owner: closed_won "none";
#                              onboarded, renewal_due, renewed, expanded, churned "automated"

[[steps]]             # one table per step C1–C7, section 8
id = "C2"
from = "mql"
to = ["sql"]          # the stage(s) that count as converted
path = "sales"        # all, sales or self_serve (section 8)
sla = "H1"            # the next six keys only on a step with an SLA: H1–H3 or R1 (section 8)
sla_kind = "handoff"  # "handoff" (H1–H3) or "deadline" (R1), §3.2
owner_from = "marketing"
owner_to = "sdr"      # R1: "csm" to "csm", the owner does not change (§3.2)
sla_days = 1
day_unit = "business" # "business" (H1–H3) or "calendar" (R1), §3.2

[[transitions]]       # one table per allowed edge, section 7
from = "lead"         # "" for the entry edge
to = "mql"
```

`src/engine/lifecycle.py` offers (chosen here; the tests import only these):

- `load(path="config/lifecycle.toml") -> dict`: the parsed file (a relative path is read from the
  current folder).
- `validate(data: dict) -> list[str]`: one message per problem, `[]` when valid. A problem is: a
  stage whose `entry`, `exit` or `owner` is missing or blank; a step whose `from` or any `to` is
  not a defined stage id; a transition whose `to`, or a non-empty `from`, is not a defined stage
  id. Blank (chosen here): a string with nothing left after Python's `str.strip()`, so `""`,
  spaces, tabs and line ends; non-blank is any other string. Empty means `""` only.
- `allowed_transitions(data: dict | None = None) -> frozenset[tuple[str, str]]`: the
  `(from, to)` pairs of `[[transitions]]`, of `load()` when `data` is None.

## 4. Value lists (all chosen here, from the design's wording where it has one)

| Field | Values | Source |
|---|---|---|
| `segment` | `smb`, `mid_market`, `enterprise` | §2 |
| employees per segment | smb 1–49, mid_market 50–999, enterprise ≥ 1,000 | §2 |
| `region` | `na`, `emea`, `apac` | chosen here: three regions keep the planted region visible |
| `industry` | `software`, `financial_services`, `healthcare`, `manufacturing`, `retail`, `professional_services` | chosen here |
| `persona` | `cfo`, `controller`, `finance_manager`, `accountant` | chosen here: a finance team's buyers (§2) |
| `channel` | `organic_search`, `paid_search`, `paid_social`, `referral`, `events`, `outbound`, `product` | chosen here; `outbound` from §2 (Enterprise); `product` for a contact that joins through the product: a free account's new MQL (§3.4 path 1) or a user added to an account; only for those |
| rep `role` | `sdr`, `ae`, `csm` | §4.1 |
| rep `team` | `smb`, `mid_market`, `enterprise` | chosen here: the segment the rep serves |
| `event_type` | `sign_up`, `key_action`, `invite`, `login`, `active_user`, `join_request`, `signal_usage_growth`, `signal_renewal_usage` | §4.1 "sign-up, key action, invite, active user, …"; §3.4 "the generator writes them to `product_events`": the last three chosen here (section 5) |
| `opportunity_type` | `new`, `expansion`, `renewal` | §4.1 |
| `motion` | `self_serve`, `sales_assisted`, `sales_led` | §2 |
| `outcome` | `open`, `won`, `lost` | chosen here |
| `lost_reason` | `price`, `competitor`, `no_decision`, `no_budget`, `timing`, `missing_feature` | §3.1 "a fixed list"; values chosen here |
| `plan` | `free`, `starter`, `growth`, `enterprise` | `free`: §3.1 "Free plan"; the others chosen here |
| subscription `status` | `active`, `renewed`, `expanded`, `churned`, `upgraded` | chosen here, from §3.1 stage 8; `upgraded` ends a free plan when the account buys |
| `activity_type` | `email`, `call`, `meeting`, `task` | §4.1 |
| `entity_type` | `contact`, `opportunity`, `account` | §3.1 "Contacts … accounts and opportunities" |
| mart `dimension` | `all`, `segment`, `channel`, `region`, `segment_region` | §3.3 "by segment, channel and region"; `segment_region` chosen here (section 9) |

## 5. Raw CSV files

Format (chosen here): UTF-8, comma-separated, a header row, `\n` line ends, no index column. An
empty field is a null. Timestamps `YYYY-MM-DD HH:MM:SS` in UTC with no zone suffix; dates
`YYYY-MM-DD`; money in whole US dollars as integers. IDs are a prefix, `_`, and at least 6 digits
(`acc_000123`, §4.1). One file per entity of §4.1, named `<entity>.csv`, columns in this order,
loaded into DuckDB schema `raw` as table `<entity>` with these types:

| File | Columns (DuckDB type; `?` = may be empty) |
|---|---|
| `accounts.csv` | `account_id` (VARCHAR, `acc_`), `name` (VARCHAR), `segment` (VARCHAR), `employees` (BIGINT), `industry` (VARCHAR), `region` (VARCHAR), `created_at` (TIMESTAMP) |
| `contacts.csv` | `contact_id` (VARCHAR, `con_`), `account_id` (VARCHAR), `first_name` (VARCHAR), `last_name` (VARCHAR), `persona` (VARCHAR), `email` (VARCHAR), `channel` (VARCHAR), `created_at` (TIMESTAMP) |
| `reps.csv` | `rep_id` (VARCHAR, `rep_`), `role` (VARCHAR), `team` (VARCHAR), `region` (VARCHAR) |
| `stage_transitions.csv` | `transition_id` (VARCHAR, `trn_`), `entity_type` (VARCHAR), `entity_id` (VARCHAR), `from_stage` (VARCHAR ?), `to_stage` (VARCHAR), `at` (TIMESTAMP), `owner_rep_id` (VARCHAR ?) |
| `product_events.csv` | `event_id` (VARCHAR, `evt_`), `account_id` (VARCHAR), `contact_id` (VARCHAR ?), `event_type` (VARCHAR), `at` (TIMESTAMP) |
| `opportunities.csv` | `opportunity_id` (VARCHAR, `opp_`), `account_id` (VARCHAR), `contact_id` (VARCHAR ?), `subscription_id` (VARCHAR ?), `opportunity_type` (VARCHAR), `motion` (VARCHAR), `arr` (BIGINT), `created_at` (TIMESTAMP), `closed_at` (TIMESTAMP ?), `outcome` (VARCHAR), `lost_reason` (VARCHAR ?), `owner_rep_id` (VARCHAR ?) |
| `subscriptions.csv` | `subscription_id` (VARCHAR, `sub_`), `account_id` (VARCHAR), `opportunity_id` (VARCHAR ?), `plan` (VARCHAR), `seats` (BIGINT), `arr` (BIGINT), `term_start` (DATE), `term_end` (DATE ?), `status` (VARCHAR) |
| `invoices.csv` | `invoice_id` (VARCHAR, `inv_`), `subscription_id` (VARCHAR), `amount` (BIGINT), `issued_at` (TIMESTAMP), `paid_at` (TIMESTAMP ?) |
| `activities.csv` | `activity_id` (VARCHAR, `act_`), `contact_id` (VARCHAR ?), `opportunity_id` (VARCHAR ?), `activity_type` (VARCHAR), `rep_id` (VARCHAR), `at` (TIMESTAMP) |

Columns beyond §4.1's "main fields", chosen here: `first_name`, `last_name` (the e-mail is built
from them, §4.2); `opportunities.contact_id` (the contact whose SQL or self-serve MQL created a
`new` opportunity; empty for renewal and expansion), `opportunities.subscription_id` (for a
`renewal`, the term it renews; empty otherwise), `subscriptions.opportunity_id` (the won
opportunity that started the term; empty only on a free plan). They let each step link its
entities (section 8).

Rules (the generator tests check them; chosen here where §4.1 is silent):

- Every non-empty `*_id` column other than the file's own key resolves to its file;
  `stage_transitions.entity_id` resolves in the file `entity_type` names; `owner_rep_id` and
  `rep_id` resolve in `reps.csv`. A contact or opportunity on an event, opportunity or activity
  belongs to the same account. An activity has exactly one of `contact_id`, `opportunity_id`.
- Every `email` is `<local part>@example.com` (§4.1, §4.2), and no field of any CSV, raw or mart,
  holds an e-mail address with another domain.
- `contacts.created_at` equals the contact's first entry transition (`"" → lead` or `"" → mql`).
  A user added to an account (channel `product`) may have no transition: it only carries
  product events (chosen here, so that active users can grow past the funnel's contacts).
- `closed_at` is empty exactly when `outcome` is `open`; `lost_reason` is set exactly when
  `outcome` is `lost`.
- A subscription is one annual term (§2): `term_end` is the next term's `term_start`; a renewed or
  expanded term is followed by a term starting on its `term_end`; a churned one is not.
- Renewed or Expanded (§3.1 stage 8): a won `renewal` opportunity has exactly one term (the
  subscription with its `opportunity_id`). With old = the `arr` of the account's paid terms that
  end on that term's `term_start` (base term and add-ons): the account's row at 00:00:00 of that
  day is `renewal_due → expanded` when the new term's `arr` > old, and `renewal_due → renewed`
  when it is ≤ old (a lower renewal is Renewed, with contraction in the bridge). The generator
  test checks every won renewal whose new term starts before `as_of` (a term starting on or after
  `as_of` has no stage row yet, section 5).
- Free plan (§3.1 "a `subscriptions` row with plan `free` and ARR 0"; §2 "A trial that does not buy
  falls back to a free plan"): `arr` 0, no `opportunity_id`; `term_end` empty while it lasts, and
  the paid term's `term_start` with status `upgraded` once the account buys. Only a free plan has
  `arr` 0 or no `opportunity_id`.
- Path-1 expansion (§3.4: "an expansion opportunity mid-term, and its added ARR is expansion";
  chosen here how it is stored): a won `expansion` opportunity adds a subscription row with that
  `opportunity_id`, its `arr`, `term_start` its close date and `term_end` the current term's
  end. At the term end the next term holds the combined ARR. The opportunity has no
  `contact_id` and no `subscription_id`.
- Product events (chosen here): `active_user` marks a contact active at that time;
  `join_request` (no contact) is a person trying to join a free account at its 3-user cap;
  `signal_usage_growth` (no contact) is the path-1 signal of §3.4, on a free or a paid account;
  `signal_renewal_usage` (no contact) is the path-2 signal, at the account's `renewal_due` time.
- Active users of an account at time t (§3.4 "distinct contacts with an 'active user' event in
  the last 30 days"): its distinct contacts with an `active_user` event in (t − 30 days, t]
  (the half-open window chosen here).
- Signal rules (§3.4; the generator tests check each signal):
  - path 1, free account (a free plan running at t): 3 active users (§2 "up to 3 users") and a
    `join_request` in (t − 30 days, t] ("more of its people try to join");
  - path 1, paid account (a paid term running at t): active users ≥ 5 and ≥ 1.5 × the active
    users at t − 30 days;
  - an account gets no second `signal_usage_growth` within 90 days of one (chosen here, so that
    each signal has its own 90-day outcome);
  - path 2: at each `renewal_due` time t, a `signal_renewal_usage` at t exactly when active
    users > 0.9 × the seats of the account's paid terms running at t (base term and add-ons).
- Signal outcomes (§3.4, the generator tests check them on signals whose 90 days, or whose
  renewal outcome, lie before `as_of`): a path-1 signal at t "buys" when the account wins an
  opportunity (`new` on a free account, `expansion` on a paid one) created at or after t and
  closed by t + 90 days; the share that buys is within `tolerance_points` of `path1_buy_share`
  (25 %). Of the path-2 signals, the share whose renewal is `expanded` is within
  `tolerance_points` of `path2_expanded_share` (50 %). No renewal is `expanded` without the
  signal.
- Signals and their outcomes (the generator tests check them): every `"" → mql` row is a contact
  of an account on a free plan with an earlier `signal_usage_growth`; every `expansion`
  opportunity's account had a `signal_usage_growth` at or before its `created_at`; every
  `expanded` row's account had a `signal_renewal_usage` at its `renewal_due` time. Both paths
  appear: at least one free account buys after its signal, one expansion opportunity is won, one
  renewal is Expanded (§6 "both expansion paths and their signals present").
- Activation (§3.1: "at least 3 key actions by the account's users within 30 days of its term
  start"): for every won `new` opportunity whose term started at least 30 days before `as_of`
  (found from opportunities and subscriptions, not from stage rows), activated means 3 or more
  `key_action` events of the account in [`term_start`, `term_start` + 30 days). An activated
  account's first row is `closed_won → onboarded` at its third key action; an account not
  activated has `closed_won → renewal_due` at 00:00 of `term_end − 90 days` once that is before
  `as_of`, and no `onboarded` row before it. Key actions before `term_start` (a free plan's)
  do not count. The share not activated is within `tolerance_points` of `not_activated_share`
  (§3.3 "design parameter: 15 %").
- Trials (smb contacts whose Lead entry has a `sign_up` event, section 8): the `lead → mql` row
  is at a `key_action` of the contact with at least 3 in the 7 days up to it (§3.1 "trial reached
  the activation event (3 key actions in 7 days)"); a self-serve purchase closes at most 14 days
  after the sign-up (§4.3 "a trial lasts 14 days"); a trial that does not buy is followed by a
  free plan of its account starting on the sign-up date + 14 days (§2 "falls back to a free
  plan").
- Leads: a `lead → mql` row is at most 90 days after the Lead entry (§3.1 "90 days without
  qualifying").
- Terms (§2 "annual ARR"): a base term (its opportunity `new` or `renewal`) ends one year after
  it starts (29 February → 28 February); an add-on ends with the base term it runs in.
- A self-serve `new` opportunity's `closed_at` equals the first `paid_at` of its subscription's
  invoices (§3.1 Closed-won "first paid invoice (self-serve)").
- A renewal opportunity is never created before its term's `term_end − 90 days` (§3.2 R1 "not
  earlier").
- Every timestamp (`created_at`, `at`, `closed_at`, `issued_at`, `paid_at`) is on or after
  `start_date` and before `as_of`. `term_end` may lie after `as_of`.

## 6. DuckDB schemas and dbt

Versions (the owner's decision of 2026-12-16; design change in PR 6): dbt Core 1.12.8 with
dbt-duckdb 1.12.0 and DuckDB 2.0.1, pinned.

DuckDB schemas (chosen here): `raw` (the loaded CSVs), `staging` (one dbt model per raw table,
named `stg_<entity>`, same primary key column), `marts` (one dbt model per mart CSV, named as the
file without `.csv`: `marts.funnel`, `marts.handoffs`, `marts.arr_bridge`,
`marts.renewal_timing`, `marts.activation_risk`, `marts.revenue_performance`; each CSV is that model's rows, so the marts are
built in dbt, not in Python). The schema names are exactly `staging` and `marts` (chosen here),
in DuckDB and in each node's `schema` in `manifest.json`: dbt's default `generate_schema_name`
joins the profile's schema and the custom one (`main_marts` with dbt-duckdb's default schema
`main`), so the project overrides it with a macro in `src/warehouse/macros/` that returns the
custom schema name unchanged. Every dbt model has at least one dbt
test; every staging model has dbt's `unique` and `not_null` tests on its primary key. The tests
read dbt's `manifest.json` and `run_results.json` in `<out>/data/dbt_target/`: every model's
status is `success` and every test's `pass`; each mart model has the CSV's columns in its order
and the same rows (values compared as numbers to 6 decimals, empty equal to NULL, dates and
timestamps as their text).
`build` exits 1 when a raw file breaks a primary key (a duplicate key or an empty one); the
warehouse tests try both.

Artifact fields the tests read: in `manifest.json`, `nodes` → each node's `resource_type`
(`model`, `test`), `name`, `schema`, `depends_on.nodes`, `column_name` and
`test_metadata.name` / `test_metadata.kwargs.column_name`; in `run_results.json`, `results` →
`unique_id` and `status` (`success` for a model, `pass` for a test). These are the fields of dbt
Core 1.12.8 (manifest schema v12; run results schema v5, `core/dbt/artifacts/schemas/run/v5`;
`send_anonymous_usage_stats` a project flag in `core/dbt/contracts/project.py`), as a reviewer
read them in the v1.12.8 source.

## 7. Stages and allowed transitions

Stage ids, in this order (§3.1; ids chosen here):

| id | # | entity | owner | self_serve_owner |
|---|---|---|---|---|
| `lead` | 1 | contact | marketing | |
| `mql` | 2 | contact | marketing | |
| `sql` | 3 | contact | sdr | |
| `opportunity` | 4 | opportunity | ae | |
| `closed_won` | 5 | opportunity | ae | none |
| `closed_lost` | 5 | opportunity | ae | |
| `onboarded` | 6 | account | csm | automated |
| `renewal_due` | 7 | account | csm | automated |
| `renewed` | 8 | account | csm | automated |
| `expanded` | 8 | account | csm | automated |
| `churned` | 8 | account | csm | automated |

Entity per stage: §3.1 "Contacts move through stages 1–3, opportunities through 4–5, accounts
through 6–8." Owners: §3.1's owner column ("CSM (sales); automated (self-serve)" for stages 6–8).
Stage 8's three outcomes are three stages because a transition names one `to_stage` (chosen
here).

A transition row's `entity_type` is the entity of its `to_stage`. Allowed edges (`from → to`):
§3.1, "Allowed transitions, the only ones". The empty `from` marks an entry (chosen here).

| # | Edge | §3.1 "When" |
|---|---|---|
| 1 | `"" → lead` | form fill, demo request or trial sign-up; also a contact of a closed-lost account entering again |
| 2 | `"" → mql` | a free account's usage-growth signal (product path, section 3.4), as a new entry |
| 3 | `lead → mql` | C1 |
| 4 | `mql → sql` | C2, sales path |
| 5 | `mql → closed_won` | C3, self-serve purchase; row entity: the `new` opportunity with motion `self_serve`, whose `contact_id` is the MQL |
| 6 | `sql → opportunity` | C4; row entity: the opportunity, whose `contact_id` is the SQL contact |
| 7 | `"" → opportunity` | an expansion opportunity of path 1; "the account keeps its stage" |
| 8 | `opportunity → closed_won` | C5 |
| 9 | `opportunity → closed_lost` | C5 |
| 10 | `closed_won → onboarded` | C6, activation met; row entity: the account |
| 11 | `closed_won → renewal_due` | won but not activated, at 90 days before term end; row entity: the account |
| 12 | `onboarded → renewal_due` | 90 days before term end |
| 13 | `renewal_due → renewed` | C7, at term end |
| 14 | `renewal_due → expanded` | C7, at term end |
| 15 | `renewal_due → churned` | C7, at term end |
| 16 | `renewed → onboarded` | the next term starts |
| 17 | `expanded → onboarded` | the next term starts |

Not edges: §3.1 "Leads that are disqualified or time out, MQLs that sales rejects and trials that
end without a purchase leave the funnel without a further stage; they count as not converted."
They get no transition. `renewal` opportunities have no stage transitions (chosen here: the
account's stage 7–8 rows record the outcome). "A won expansion opportunity changes the account's
ARR, not its stage" (§3.1): an expansion opportunity's rows are edges 7 and 8 or 9 only.

Order (the generator tests check it): per entity, rows sorted by `at` then `transition_id` form a
chain: each row's `from_stage` equals the previous row's `to_stage`, except a contact's new entry
(`"" → lead` or `"" → mql`) after its earlier rows: a new Lead only for a contact whose account
has a closed-lost opportunity closed at or before it (§3.1 "a contact of a closed-lost account
entering again"), a new MQL only for a contact of an account on a free plan with a
`signal_usage_growth` at or before it (§3.1 edge 2). An entity's first
row has `from_stage` `""` (a contact, or an expansion opportunity of an account with a paid term),
`sql` or `mql` (an opportunity: its contact reached that stage at or before) or `closed_won` (an
account: it has one won `new` opportunity, closed at or before). Timestamps (chosen here):
`renewal_due` at 00:00:00 of `term_end − 90 days`; `renewed`, `expanded`, `churned` and the next
term's `onboarded` at 00:00:00 of `term_end`; the first `onboarded` at the third key action
(section 5, "Activation").

## 8. Steps, SLAs and their populations

A step's cohort is the set of entities entering its `from` stage; its entry month is the
cohort month. An entity counts once per step, with its first entry (chosen here, so that a
re-entry is never counted twice): a contact that enters `lead` again (edge 1) stays in the
cohort of its first entry, and the later entry adds no row, time or ARR to any cohort; its
conversion and exit are those after the first entry. One exception (chosen here, so that the
owner sees all SDR work on the free → paid path): every `"" → mql` entry (edge 2, a free
account's signal) is a C2 entry of its own month and enters H1, even when the contact had an
earlier MQL (for example a trial's self-serve MQL, which stays in C3); its conversion is the
first `mql → sql` at or after it, its H1 event the first SDR activity at or after it. An entity converts when it reaches a `to` stage at most `cohort_window_days` after
its entry (inclusive). Steps (§3.2; TP from §4.3):

| Step | from → to | path | Cohort entity, and how it converts | SLA |
|---|---|---|---|---|
| C1 | `lead` → `mql` | all | contact entering by edge 1; its `lead → mql` | |
| C2 | `mql` → `sql` | sales | contact entering `mql` whose account is `mid_market` or `enterprise`, or that entered by edge 2 (§3.4 "The signal overrides the self-serve rule of section 2, in every segment"); its `mql → sql` | H1 |
| C3 | `mql` → `closed_won` | self_serve | every other `mql` entry (an `smb` contact by edge 3); a `mql → closed_won` row of an opportunity with that `contact_id` | |
| C4 | `sql` → `opportunity` | all | contact; a `sql → opportunity` row of an opportunity with that `contact_id` | H2 |
| C5 | `opportunity` → `closed_won` | all | opportunity entering by edge 6 or 7; its `opportunity → closed_won` (`closed_lost` does not convert) | |
| C6 | `closed_won` → `onboarded` | all | `new` opportunity entering `closed_won` by edge 5 or 8; its account's `closed_won → onboarded` at or after it (an expansion opportunity is not in C6: §3.1, its account keeps its stage) | H3 |
| C7 | `renewal_due` → `renewed`, `expanded` | all | account entry of `renewal_due`; its next row is `renewed` or `expanded`; §3.2 "Churned counts as not converted" | R1 |
| TP | trial sign-up → `closed_won` | self_serve | §4.3 "self-serve (SMB) trial sign-ups (Lead)": an `smb` contact whose `"" → lead` row has a `sign_up` event of that contact at the same `at` (chosen here); converts when a `new` opportunity with its `contact_id` reaches `closed_won` within 90 days of the sign-up (§4.3) | |

Dimensions of an entity (chosen here): `segment` and `region` of its account; `channel` of its
contact (C1–C4, TP), of the opportunity's `contact_id` (C5, C6), or, for an opportunity without
one (expansion) and for C7, of the `contact_id` of the account's won `new` opportunity;
`segment_region` is `<segment>|<region>`.

SLAs (§3.2: "Hand-offs (H1–H3) change owner and carry an SLA"; "R1 is no hand-off … it is the
CSM's own deadline, measured like an SLA"; "H1–H3 count business days (Monday to Friday), R1
calendar days"). Population and event chosen here, from §3.2's "SLA, measured as" column:

| SLA | kind | Population (cohort = month of the entry) | Event; delay from entry to event | SLA days | Met when |
|---|---|---|---|---|---|
| H1 marketing → sdr | handoff | C2's cohort | the first activity on the contact by a rep with role `sdr`, at or after the MQL; business days | 1 | delay ≤ 1 |
| H2 sdr → ae | handoff | C4's cohort entries that have a `sql → opportunity` row (any time) | that row; business days | 3 | delay ≤ 3 |
| H3 ae → csm | handoff | C6's cohort entries whose opportunity `motion` is not `self_serve` (§3.1: no AE on self-serve) | the first activity of type `meeting` by a `csm` on that opportunity, at or after the close; business days | 5 | delay ≤ 5 |
| R1 csm → csm | deadline | C7's cohort (every `renewal_due` entry, every segment) | `created_at` of the `renewal` opportunity whose `subscription_id` is an expiring term (`term_end` = entry date + 90 days); calendar days = event date − entry date | 0 | delay = 0: §3.2 "opened on the day of Renewal due … not earlier; opened later, or not at all, is a breach" |

An entity without an event is not met, and its delay counts as infinitely late in the median
and the 90th percentile (section 9; the owner's decision of 2026-12-16).

## 9. Marts (CSV files in `dashboard/data/`)

Format as section 5. Counts and ARR are integers (`12000`, never `12000.0`); `mature`,
`sla_breach` and `still_not_activated` are `0` or `1`; rates and shares are rounded to 4
decimals, days to 2. `sla_days` is an integer (`0`, `1`, `3`, `5`). An undefined value is empty.
Row order of `funnel.csv` and `handoffs.csv` is the builder's, but fixed; `arr_bridge.csv` is in
ascending month order, `activation_risk.csv` in ascending `account_id` order and
`revenue_performance.csv` in ascending `quarter`, then `motion` order (the marts test
reads them so). Chosen here.

Cohort months: every month from `start_date`'s month to the month of `as_of − 1 day`, plus the
pooled cohort `all`. A cohort month M is **mature** when the first day of month M+1 plus
`cohort_window_days` days is on or before `as_of` (chosen here: then every entity of the cohort had
its full window, §3.3). The `all` row pools the mature months only and has `mature` = 1.

Grain: every step (C1–C7 and TP in `funnel.csv`; H1–H3 and R1 in `handoffs.csv`) × every cohort
(months and `all`) × every dimension value: `all` → `all`; `segment`, `channel`, `region` → each
value of section 4; `segment_region` → each of the 9 pairs. Every combination has a row, also with
no entities (chosen here, so that §6 "every step of 3.2 has a row per cohort" holds and the
Sheet's charts keep their shape).

`funnel.csv` columns: `step`, `cohort_month` (`YYYY-MM` or `all`), `dimension`,
`dimension_value`, `mature`, `entered`, `converted`, `conversion_rate`, `median_days`,
`p90_days`, `open_arr`, `won_arr`, `lost_arr`. Its `TP` rows are §6's "trial → paid by channel".

- `entered`: cohort entities; `converted`: of those, converted (section 8); `conversion_rate` =
  converted ÷ entered (§3.3).
- `median_days`, `p90_days`: §3.3 "Time in stage: median and 90th percentile of exit time −
  entry time, in days": over every cohort entity with a recorded exit from the `from` stage,
  converted or not and with no window; days as timestamps (seconds ÷ 86,400). The exit is the
  entity's next row out of that stage: C1 `lead → mql`; C2 `mql → sql`; C3 the `mql →
  closed_won` of its opportunity; C4 the `sql → opportunity` of its opportunity; C5
  `opportunity → closed_won` or `closed_lost`; C6 the account's next row from `closed_won`
  (`onboarded`, or `renewal_due` when not activated); C7 `renewal_due → renewed`, `expanded` or
  `churned`; TP the `closed_won` of the contact's `new` opportunity. Entities without such a row
  (a Lead that timed out, an ended trial, an open opportunity) are left out.
- ARR (§3.3 "Revenue", columns chosen here). C1, C3, C4 and TP: the `new` opportunities whose
  `contact_id` is a cohort entity; C2, where a contact can have more than one entry (section 8):
  each entry gets the `new` opportunities of its contact created at or after the entry and before
  that contact's next C2 entry, so no opportunity is counted twice (chosen here); C5, C6: the cohort opportunity itself; each summed by
  `outcome` into `open_arr`, `won_arr`, `lost_arr`. C7: the `arr` of the account's terms ending
  on the expiring `term_end` into `lost_arr` if churned, into `open_arr` if no outcome yet; the
  `arr` of the term of the won renewal opportunity into `won_arr` if renewed or expanded (an
  add-on starting the same day is no renewal). ARR is not limited to the window.
- When the cohort is not mature, `entered` and the ARR columns are filled and `converted`,
  `conversion_rate`, `median_days`, `p90_days` are empty. When mature, `converted` is filled
  (0 when nobody entered); `conversion_rate` is empty when `entered` is 0; the days are empty when
  no entity has a recorded exit.

`handoffs.csv` columns: `sla`, `step`, `cohort_month`, `dimension`, `dimension_value`, `mature`,
`sla_days`, `day_unit`, `population`, `met`, `met_share`, `median_delay_days`, `p90_delay_days`,
`sla_breach`.

- `step` is the SLA's step (H1 C2, H2 C4, H3 C6, R1 C7); `day_unit` is `business` or `calendar`
  (section 8). `population` and `met` as section 8; `met_share` = met ÷ population (§3.3 "share
  that met its SLA"); the median and 90th percentile are over the whole population, in
  `day_unit` days, where an entity without an event counts as infinitely late (the owner's
  decision of 2026-12-16; for R1, not opened at all is a breach, §3.2). With the interpolation of
  section 10, a percentile is infinite when its position falls on an infinite delay or between a
  finite and an infinite one; an infinite percentile is written empty (chosen here: a CSV number
  cannot hold it).
- `sla_breach`: §3.2 "set when the row's median delay exceeds the SLA": `1` when the median delay
  (infinite delays included, as above) is above `sla_days`, so also when the median is infinite;
  otherwise `0`; empty when the population is empty. Example (the fixture's H3 `mid_market|emea`):
  delays 5 and none: the median of (5, ∞) is ∞ > 5, breach 1, although the one event is on time.
- `population` is always filled. When the cohort is not mature, `met`, `met_share`,
  `median_delay_days`, `p90_delay_days` and `sla_breach` are empty. When mature, `met` is filled
  (0 when the population is 0); `met_share` and `sla_breach` are empty when the population is 0;
  the delays are empty when the population is 0 or the percentile is infinite.

`renewal_timing.csv` columns: `cohort_month`, `dimension`, `dimension_value`, `mature`,
`renewals_due`, `opened`, `opened_90`, `opened_60`, `opened_30`, `share_90`, `share_60`,
`share_30`, `median_days_before_end` (§3.3 "Renewal timing: for each renewal opportunity, term
end − its `created_at`, in calendar days, so the tiers of milestone 4 (90, 60 and 30 days) can be
measured"; columns chosen here).

- Grain as `funnel.csv`'s C7 rows: cohort = month of the `renewal_due` entry; the dimensions of
  C7. `renewals_due` = C7's `entered`; `opened` = of those, the ones with a renewal opportunity
  (section 8, R1's event); days before end = `term_end` − the opportunity's `created_at` date;
  `opened_N` = the opened ones with days before end ≥ N; `share_N` = `opened_N` ÷ `renewals_due`;
  `median_days_before_end` over the opened ones.
- When the cohort is not mature only `renewals_due` is filled; when mature the counts are filled
  (0 when nobody is due), the shares are empty when `renewals_due` is 0, the median when `opened`
  is 0.

`arr_bridge.csv` columns: `month`, `start_arr`, `new_arr`, `new_path1_arr`, `expansion_arr`,
`expansion_path1_arr`, `expansion_path2_arr`, `contraction_arr`, `churn_arr`, `end_arr`, `nrr`,
`grr`, `path1_signals`, `path2_signals`. One row per month of the range above, no `all` row and no
dimensions (chosen here: the dashboard's bridge is company-wide).

- ARR of an account on date d = sum of `arr` of its paid subscriptions with `term_start` ≤ d <
  `term_end`; a free plan is left out (§3.1 "the ARR bridge leaves it out"). `start_arr` of month
  M = the sum at the last day of M−1; `end_arr` at the last day of M (§3.3).
- The design's definitions, applied literally with no netting per account (the owner's decision
  of 2026-12-16), each over the paid subscriptions whose `term_start` (or, for churn, `term_end`)
  falls in M, that is after the last day of M−1 and on or before the last day of M:
  - `new_arr`: the `arr` of terms of won `new` opportunities (an account's first paid term);
    `new_path1_arr`: the part of it from accounts that had a free plan (§3.3 "A free account's
    first purchase is new ARR, tagged path 1 in its own column").
  - `expansion_path1_arr`: the full `arr` of the add-on subscriptions of won `expansion`
    opportunities (§3.3 "path 1 is the ARR of won expansion opportunities").
  - `expansion_path2_arr`: for each term of a won `renewal` opportunity whose `arr` is larger
    than the `arr` of the account's terms ending on its `term_start` (base term and add-ons):
    the difference (§3.3 "path 2 is the ARR increase of Expanded renewals").
    `expansion_arr` = path 1 + path 2.
  - `contraction_arr`: for each such renewal term whose `arr` is at most that of the terms it
    replaces: the difference (0 when equal: Renewed, §3.1).
  - `churn_arr`: the `arr` of the terms ending in M that no renewal term follows (Churned).
  - So, as every change of ARR is one of these, start + new + expansion − contraction − churn =
    end for every month (§3.3, §6). One account can add expansion and contraction in the same
    month (the fixture's `acc_000005` in 2026-03: contraction 3,000 and path-1 expansion 4,000,
    not a net expansion of 1,000).
- `path1_signals`, `path2_signals`: the number of `signal_usage_growth` and
  `signal_renewal_usage` events in M (§3.4 "the marts show them"; chosen here).
- `nrr` = (start + expansion − contraction − churn) ÷ start, `grr` = (start − contraction −
  churn) ÷ start (§3.3); empty when start is 0.

`activation_risk.csv` columns: `account_id`, `segment`, `channel`, `region`, `term_start`,
`current_arr`, `activated_at`, `still_not_activated` (§3.3 "Risk: won but not activated … as a
count and the ARR of their current subscription, with the list of accounts still not
activated"; columns chosen here).

- One row per account whose first paid term (that of its won `new` opportunity) started at least
  30 days before `as_of` and that had fewer than 3 `key_action` events in [`term_start`,
  `term_start` + 30 days). Count = rows; ARR = sum of `current_arr`.
- `current_arr`: the account's ARR on `as_of − 1 day` (0 when churned). `activated_at`: the time
  of its third `key_action` at or after `term_start`, if any (§3.1 "A later activation is
  recorded"); else empty. `still_not_activated` = 1 when `activated_at` is empty. A row stays when
  the account activates later (§3.1 "the flag stays counted for that term").

`revenue_performance.csv` columns: `quarter`, `motion`, `complete`, `mature`, `leads`,
`lead_mql_rate`, `mqls`, `mql_sql_rate`, `sqls`, `sql_opp_rate`, `opportunities`, `win_rate`,
`trials`, `trial_paid_rate`, `won`, `won_self_serve`, `won_sales`, `new_arr`, `avg_deal_arr`,
`median_cycle_days`, `start_arr`, `expansion_midterm_arr`, `expansion_renewal_arr`, `contraction_arr`, `churn_arr`,
`end_arr`, `nrr`, `grr`, `flags` (§3.3, the owner's decision of 2026-12-19: the funnel of new
customers next to the flywheel of the customer base, per quarter; added after the other marts,
so this section is its contract and `tests/test_revenue_performance.py` and the dbt unit test in
`src/warehouse/models/marts/_marts.yml` check it, not role C's tests).

- One row per calendar quarter (`YYYY-Qn`) that has a month in the range above × `motion`:
  `sales` (accounts of segment `mid_market` or `enterprise`) or `self_serve` (`smb`; a free smb
  account that sales converts stays here). `complete` = 1 when all three months are in the range;
  `mature` = 1 when they are and all three are mature.
- Funnel volumes count the cohort entries of section 8 whose cohort month lies in the quarter,
  by the entity's segment: `leads` C1, `mqls` C2 + C3, `sqls` C4, `opportunities` C5 entries of
  `new` opportunities only (expansion belongs to the flywheel), `trials` TP. Each rate is its
  step's converted ÷ entered over those entries (C1, C2, C4, C5 of `new` opportunities, TP),
  filled only when `mature` = 1 and entered > 0.
- `won`: the won `new` opportunities whose paid term starts in the quarter (a new term starts on
  its close date); `won_self_serve` those with motion `self_serve`, `won_sales` the rest;
  `new_arr` their `arr`; `avg_deal_arr` = `new_arr` ÷ `won`, rounded half up, empty when `won`
  is 0; `median_cycle_days` the median of their `closed_at` date − `created_at` date in days
  (the sales cycle; 0 for a self-serve purchase), empty when `won` is 0.
- `start_arr` … `churn_arr` and `end_arr`: the definitions of `arr_bridge.csv` per motion over
  the quarter (start on the day before its first month, end on its last day);
  `expansion_midterm_arr` is path 1, `expansion_renewal_arr` path 2. So start + new + expansion −
  contraction − churn = end in every row, and both motions add up to `arr_bridge.csv` summed over
  the quarter. `nrr` and `grr` as there, over the quarter; empty when start is 0.
- `flags`: for a mature row, a token per rate more than 3 standard errors √(p(1−p)/n) outside
  its benchmark, n = the step's entries, joined by a space; empty when none.
  `lead_mql_low`/`_high` against 36–44 %, `mql_sql_low`/`_high` against 26–51 % (sales only),
  `trial_paid_low`/`_high` against 18.2 % (benchmarks: First Page Sage, read 2026-12-18; the
  rule: the p-chart, NIST/SEMATECH e-Handbook of Statistical Methods 6.3.3.2).

## 10. Calculation rules

- Percentiles (median = 50th, 90th): linear interpolation between closest ranks, as DuckDB's
  `quantile_cont`, Excel's `PERCENTILE.INC` and numpy's default: for n sorted values, position
  p·(n−1) from 0. Chosen here. With infinite values (missing SLA events, section 9): when the
  position is a whole number the result is that rank's value; otherwise, when the higher of the
  two ranks is infinite, the result is infinite (`_support.quantile`). How the SQL gets there
  (infinite values, or counting the missing events and placing the position) is the builder's
  choice.
- Business days (H1–H3, §3.2 "Monday to Friday"): no holidays, on UTC dates. The delay from
  timestamp a to b is the number of Monday–Friday dates after a's date up to and including b's
  date; 0 when b's date is on or before a's date (Friday → Monday = 1; same day = 0). No holiday
  list (chosen here): it keeps the data free of a country.
- Calendar days (R1, §3.2): b's date − a's date.
- Time zone: UTC for every timestamp, date and month. Chosen here.
- As-of date and maturity: section 3.1 and section 9.
- Window: inclusive, `exit − entry ≤ cohort_window_days` days (C7's renewal at exactly 90 days
  converts). Chosen here.
- Monthly new, expansion, contraction, churn ARR: section 9, `arr_bridge.csv`.

## 11. Planted problems: the answer key and "the largest gap"

`[answer_key]` in `config/engine.toml` (§4.3 "the 'answer key' is a config section the tests
read"), with the defaults the tests require:

| Key | Default | Source |
|---|---|---|
| `tolerance_relative` | `0.05` | §6 "counts and volumes within ±5 % relative" |
| `tolerance_points` | `0.05` | §6 "rates and shares within ±5 percentage points" |
| `tolerance_days` | `0.5` | §6 "medians in days within ±0.5 days" |
| `trial_ratio_tolerance_relative` | `0.2` | §6 "the ratio of planted problem 2 within ±20 % relative of one third (0.267 to 0.400)" |
| `h1_segment` | `"mid_market"` | §4.3 problem 1 |
| `h1_region` | one region of section 4 | §4.3 "one region"; the builder picks |
| `h1_median_business_days` | `4` | §4.3 |
| `h1_sla_business_days` | `1`, equal to H1's `sla_days` in `lifecycle.toml` | §3.2, §4.3 |
| `trial_channel` | one channel of section 4 other than `outbound` and `product` | §4.3 "one channel"; `outbound` has no trials (§2), `product` contacts are no trial sign-ups |
| `trial_rate_ratio` | one third (`0.333333…`, within 1e-6) | §4.3 |
| `not_activated_share` | `0.15` | §3.3 (the key's place chosen here, so the tests can read it) |
| `path1_buy_share` | `0.25` | §3.4 "design parameter: 25 % within 90 days" |
| `path2_expanded_share` | `0.5` | §3.4 "design parameter: 50 %" |

Measures, each on mature cohorts only:

- Problem 1, size (chosen here): the median H1 delay of the sales-path MQLs whose account is
  `h1_segment` in `h1_region` is within `tolerance_days` of `h1_median_business_days`. Lower
  conversion with delay (§4.3): over every C2 entry of a mature month (section 8: each contact's
  first MQL on the sales path, and every edge-2 MQL), an entry without an SDR touch counted as
  infinitely late, C2's conversion rate is lower for delay > SLA than for delay ≤ SLA; and inside
  the problem-1 slice it is lower for delay > `h1_median_business_days` than for delay < it; both
  with the direction margin below. Conversion counts from each C2 entry: the first SQL at or after
  it, within the window.
- Problem 1, cost (§4.3 "the conversion view shows the cost in pipeline ARR"; measure chosen
  here): in `funnel.csv`, rows `step = C2`, `cohort_month = all`, `dimension = segment_region`,
  values of `h1_segment` with `entered` > 0: the planted row has the lowest (open + won + lost
  ARR) ÷ `entered`, up to the noise margin below.
- Problem 1, largest gap (chosen here): in `handoffs.csv`, rows `sla = H1`, `cohort_month = all`,
  `dimension = segment_region`, with a median and a `population` of at least 225: the row
  `<h1_segment>|<h1_region>` has the strictly largest `median_delay_days − sla_days`, and its
  `sla_breach` is 1.
- Problem 2, size (§4.3, §6): with TP's rate per channel (section 8), `trial_channel`'s rate ÷
  the pooled rate of all other channels (their converted ÷ their entered) is within
  `trial_ratio_tolerance_relative` × `trial_rate_ratio` of `trial_rate_ratio`.
- Problem 2, volume (§4.3 "its number of trial sign-ups is at least the mean of the other
  channels'"): `trial_channel`'s TP `entered` ≥ m − 3·√m, where m is the mean `entered` of the
  other channels with at least one trial sign-up (chosen here: a channel with none, such as
  `outbound`, is left out; the margin as below).
- Problem 2, drop-out at C1 (§4.3 "rarely reach activation" and "next to the steps C1 and C3
  where the trials drop out"; measure chosen here): among smb trial sign-ups of mature cohorts,
  `trial_channel`'s share reaching MQL within the window is below every other channel's, with the
  direction margin below.
- Both problems follow the config: the generator test runs `generate` once more with a copy of
  `config/engine.toml` whose `h1_region` is the next region of section 4 and whose
  `trial_channel` is another trial channel; the problem-1 slice of the new region then has its
  median within `tolerance_days` of 4 and a larger median than the old region, and the new
  channel passes every problem-2 check. So both keys are read from the config, not built in.
- Problem 2, largest gap (chosen here): in `funnel.csv`, rows `step = TP`, `cohort_month = all`,
  `dimension = channel`, `entered` > 0: the row `trial_channel` has the strictly largest gap
  (`all`-row `conversion_rate` − its `conversion_rate`), that is the lowest rate, and every other
  channel's rate is above it with the gap margin below.

Noise margins (final review M3; all chosen here). A check that compares two noisy numbers gets a
margin, so that a generator that does what this contract asks fails it by sampling noise in at
most about 0.13 % to 0.3 % of seeds (3 standard deviations), and fails with "data too small"
instead of a wrong verdict when the data cannot tell the groups apart.

Combined chance of a false failure, an upper bound (the union bound: the chance that at least one
check fails is at most the sum of each check's chance), under the normal approximation, for a
generator that meets every size this contract asks for:

- two-sided checks, at most 0.27 % each: 3 segment shares, the not-activated share, the path-1
  and path-2 shares, the problem-1 median twice (committed and moved config), the problem-2 ratio
  twice: 10 × 0.27 % = 2.7 %;
- one-sided checks, at most 0.135 % each: 2 C2 direction checks, 8 trial drop-out checks (4 other
  channels, committed and moved config), 2 problem-2 volume checks, 4 trial-to-paid gaps, 2
  pipeline-ARR rows (the other `h1_segment` regions), 8 other slices in the problem-1 largest gap
  (each fails only if its median lies above its true value by more than `tolerance_days`), and
  the moved config's old-region median below the new region's (it fails only if the old region's
  median lies above its true value by more than `tolerance_days`; the new region's side is the
  moved median check above): 27 × 0.135 % = 3.645 %;
- the dashboard's median, ratio, volume and not-activated checks read the same shared data as
  the generator's and fail together with them, so they add nothing.

Total at most 2.7 % + 3.645 % = 6.345 % for one seed. The data is fixed by the seed, so this chance
is taken once (chosen here): the builder picks `seed` in `config/engine.toml` once, before the
first full test run, and records the choice in `HANDOFF.md`. Changing the seed later so that a
failing check passes is not allowed; a check that fails at the recorded seed goes to the owner,
with the numbers, to decide.

| Check | Margin | Why |
|---|---|---|
| Problem-2 volume (generator and dashboard) | planted ≥ m − 3·√m | a count near m varies by about √m (Poisson); a planted channel set exactly at the mean passes |
| Direction: C2 conversion, delay ≤ SLA against > SLA; in the slice, below against above the median; trial Lead → MQL share, each other channel against the planted one | with p₁, p₀ the two rates over n₁, n₀ entities and SE = √(p₁(1−p₁)/n₁ + p₀(1−p₀)/n₀): 3·SE ≤ 0.10 (else "data too small"), and p₁ − p₀ ≥ 0.10 − 3·SE | the design gives no size for these effects; the generator plants a difference of at least 10 points in each (chosen here); then the observed difference falls below 0.10 − 3·SE only by noise. Data needed: n ≥ 9·(p₁(1−p₁) + p₀(1−p₀)) / 0.01 per group, at most 450 (both rates 0.5) |
| Problem-2 largest gap, each other channel against the planted one | 3·SE ≤ `tolerance_points` (else "data too small"), and p_other − p_planted ≥ `tolerance_points` − 3·SE | the generator keeps every other trial channel's TP rate at least 5 points above the planted one's (chosen here; at the ratio of one third this holds when the others' rate is 7.5 % or more). Data needed with p 0.15 and 0.05: 9 × (0.1275 + 0.0475) / 0.0025 = 630 sign-ups per channel |
| Problem-1 largest gap | only rows with `population` ≥ 225 are compared | with 225 MQLs a median is within `tolerance_days` of its true value (the problem-1 median assumption below); the generator keeps every other slice's true median at least 2 × `tolerance_days` (1 business day) below the planted one's (chosen here), so the strict comparison fails only by noise |
| Problem-1 cost (pipeline ARR per MQL) | no other row may lie below the planted row by more than 3·SE, with SE = √(SE_planted² + SE_other²) and each SE = the sample standard deviation of the per-MQL ARR (the ARR of the contact's `new` opportunities, each C2 entry of a mature month as in section 8, from the raw data) ÷ √n | the design gives no size for the ARR cost, and per-MQL ARR is mostly 0 with a few large values, so a pinned size would need thousands of MQLs per region; the cost follows from the direction check above, and this check only refuses a planted row that is clearly not the lowest |

Volumes: each check must hold at 3 standard deviations, so that a correct generator fails it by
sampling noise in about 0.3 % of seeds or less. For a share p checked within t points over n
entities, 3·√(p(1−p)/n) ≤ t gives n ≥ 9·p(1−p)/t² (`_support.min_sample`):

| Check | p, t | Minimum n, calculated |
|---|---|---|
| won but not activated (3.3) | 0.15, 0.05 | 9 × 0.15 × 0.85 / 0.0025 = 459 won accounts past 30 days |
| path 1 buys (3.4) | 0.25, 0.05 | 9 × 0.25 × 0.75 / 0.0025 = 675 signals with 90 days before `as_of` |
| path 2 Expanded (3.4) | 0.5, 0.05 | 9 × 0.5 × 0.5 / 0.0025 = 900 path-2 signals with an outcome |
| segment share (4.2) | each `[segment_mix]` value, 0.05 | 9 × p(1−p) / 0.0025 accounts, at most 900 (p = 0.5) |
| problem-1 median (4.3) | see below | 225 MQLs in the slice: `min_sample(0.5, 0.10)` = 9 × 0.25 / 0.01 |
| problem-2 ratio (4.3) | see below | no fixed number: 3 × the relative SD from the observed counts ≤ 0.2 |
| direction checks, gaps | the margins above | from the observed counts, as in the margins table |

- Problem-1 median, assumption (the design fixes no delay distribution): the sample median of
  integer delays equals 4 when the share of delays ≤ 3 stays below 0.5 and the share ≤ 4 above
  it. Assuming the generator puts each of those cumulative shares at least 10 points from 0.5,
  3·√(0.25/n) ≤ 0.10 gives n ≥ 225. The direction checks need their own sizes (margins table).
- Problem-2 ratio: the ratio r = p₁/p₀ (planted rate over the others' pooled rate) has relative
  standard deviation √((1−p₁)/(n₁p₁) + (1−p₀)/(n₀p₀)) (delta method); 3 × that ≤ 0.2 (§6) needs
  it ≤ 0.0667, so the sum ≤ 0.004444. Assumption (the design's baseline rates are design
  parameters of the config, §4.2, not given in the design): p₀ = 15 % and so p₁ = 5 %, with the
  four other trial channels together n₀ = 4·n₁ (the planted volume at their mean). Then
  0.95/(0.05·n₁) + 0.85/(0.15·4·n₁) = (19 + 1.417)/n₁ ≤ 0.004444, so n₁ ≥ 4,594: about 4,600
  planted and 18,400 other sign-ups. This is guidance for the builder's `[volumes]`, not a test:
  the test checks only 3 × the relative standard deviation from the observed counts ≤ 0.2, so
  the bound holds whatever the configured rates (the owner's decision of 2026-12-16: no fixed
  minimum volumes).

Volumes and segment mix: the count of accounts and of contacts within `tolerance_relative` of
`[volumes]`; each segment's share of accounts within `tolerance_points` of `[segment_mix]`.

Speed (the owner's decision of 2026-12-16; numbers chosen here): one test run generates the full
dataset of the committed config once and builds it once (`_support.shared_pipeline`, a
temporary folder removed when the tests end), and the generator, dashboard and run tests share
it. Other full generates happen only where another input is the point: the moved config
(generator test) and the clean-clone `run` (run test, which also builds once). In total: 3 full
generates and 2 full builds, plus 3 small generates (a tenth of the volumes) for the determinism
checks and the marts and warehouse builds of the small fixture. `generate` at the configured
volumes takes at most about 30 s and `build` at most about 2 minutes.

## 12. Determinism

Same seed and config → byte-identical raw CSVs (§4.2); another seed → at least one raw CSV
differs; the generator test checks both on a copy of the config with a tenth of the volumes
(section 3.1). A second pass writes byte-identical CSVs, raw and mart; the DuckDB file may
differ (chosen here for "identical outputs", §6): the run test compares `run` in a clean clone
with the shared generate + build into a temporary folder, so the output also may not depend on
the folder. The committed `dashboard/data/*.csv` equal what generate + build (the same as
`python3 -m engine run`) write with the committed config (§6, `dashboard`); the dashboard test
uses generate + build because `run` is built last.

## 13. The marts fixture (`tests/acceptance/fixtures/`)

`engine.toml`: `start_date` 2025-01-01, `as_of` 2026-07-01, window 90; so cohort months run
2025-01 to 2026-06, and 2025-01 to 2026-03 are mature. `raw/` holds the nine CSVs of section 5:
9 accounts, 25 contacts (14 of them users added to accounts, without transitions), 8 reps, 63
transitions, 66 product events, 14 opportunities, 12 subscriptions, 11 invoices and 16
activities. Each expected number, with its calculation, is in `test_marts.py` (the module
docstring for the times, comments next to each expected row for the rest); `README.md` in this
folder says how to read them. `build` reads `config/lifecycle.toml` for the SLAs.

| Covers | Records |
|---|---|
| C1 | `con_000001`–`con_000006` (2025-01: 6 enter, 5 convert), `con_000007` (2025-02), `con_000010` (2025-05), `con_000009` (2025-09, converts in 2.0 days), `con_000008` (2026-04, not mature); `con_000011` enters at MQL (edge 2), so not in C1; `con_000002` enters Lead again on 2025-10-01 and is not counted twice (section 8) |
| C2, H1 | `con_000001` (delay 1, met; ignores an earlier AE call), `con_000002` (delay 3, missed; ignores an SDR e-mail before the MQL), `con_000005` (delay 0), `con_000010` (MQL on Saturday 2025-05-17, touch Tuesday 05-20: delay 2, missed; the (a, b] rule of section 10 gives 2, a [a, b) count would give 1 and a met SLA), `con_000011` (an `smb` contact on the sales path by the free account's signal; delay 1), `con_000009` (MQL Thursday 2025-09-04, SDR call Friday: delay 1), `con_000004` (MQL again on Monday 2025-03-17 by the free account's signal, edge 2, after its trial's MQL in C3: a C2 entry; no SDR activity, so its H1 delay is infinite and the H1 2025-03 and `smb|apac` medians are infinite), `con_000008` (not mature) |
| C3, TP | `con_000003` (paid_social, buys 13.5 days after its sign-up, inside the 14-day trial), `con_000004` (paid_social, does not buy; its account falls back to a free plan), `con_000007` (organic_search, buys); `con_000006` (`smb`, no `sign_up` event: in C1, not in TP) |
| C4, H2 | `con_000001` (2 business days), `con_000002` (5, missed), `con_000005` (3, met at the limit), `con_000010` (3, Wednesday to Monday), `con_000011` (2, Friday to Tuesday), `con_000008` (not mature); `con_000009` reaches SQL but gets no opportunity: in C4 (not converted), outside H2's population |
| C5 | `opp_000001` and `opp_000004` won, `opp_000002` lost, `opp_000011` won after 91.0 days, so not converted (the window's edge; its ARR still counts as won), `opp_000012` (the free account's purchase), `opp_000013` and `opp_000014` (path-1 expansions, edge 7, no contact: channel of the account's first contact), `opp_000002` lost after 44.83 days and `opp_000011` after 91.0 days (both counted in time in stage, not converted), `opp_000006` open (not mature) |
| C6, H3, activation | `opp_000003` and `opp_000005` (self-serve, onboarded at the third key action, not in H3), `opp_000001` (kickoff in 5 business days; an AE meeting after 1 day does not count, only a CSM's), `opp_000004` (won but not activated: edge 11; key actions only after 30 days, so activated later; only a CSM e-mail, so no H3 event: its delay is infinite, which makes the H3 `mid_market|emea` median infinite and `sla_breach` 1 although `opp_000001` alone is on time), `opp_000012` (won but not activated, still open, though it had 3 key actions on its free plan before the term; kickoff in 4 business days); time in stage counts both not-activated exits to `renewal_due` (274.58 and 274.63 days), `opp_000011` (onboarded in 9.0 days; kickoff in 4 business days); `opp_000013` is an expansion: not in C6 |
| C7, R1 | `acc_000003` churned (due Saturday 2025-10-25, opened Monday: 2 calendar days, 1 business day), `acc_000007` renewed with contraction, base plus add-on 9,000 to 7,500 (opened 6 days late), `acc_000001` expanded, path 2 (due Sunday 2025-11-16 and opened that Sunday: met), `acc_000005` renewed with contraction (opened 46 days late, 44 days before the term end: renewal timing between 30 and 60 days), `acc_000004` and `acc_000009` (`renewal_due` 2026-04-02 and 2026-06-03, not mature: C7 `open_arr` 4,800 and 18,000) |
| ARR bridge | 2025-01 new 3,000; 2025-02 new 30,000; 2025-03 new 12,000 (a term starting on the month's last day); 2025-03 and 2025-06 a path-1 signal of a free account each; 2025-07 new 4,800, all path 1 (the free account buys); 2025-08 expansion 3,000, path 1 (`opp_000013`); 2025-09 new 18,000 (a term starting on the 1st: in September's new ARR, not in its start ARR); 2025-11 a path-2 signal; 2026-01 churn 3,000; 2026-02 expansion 6,000, path 2, and a contraction of 1,500 (`acc_000007`'s base plus add-on, 9,000, renewed at 7,500); 2026-03 the contracted renewal of `acc_000005` (12,000 to 9,000) and its path-1 add-on of 4,000 on the same day: contraction 3,000 and expansion 4,000, all path 1, no netting; GRR = (72,300 − 3,000) ÷ 72,300 = 0.958506 |
| Won but not activated | `acc_000005` (activated later, 2025-06-12; ARR now 9,000 + 4,000) and `acc_000004` (still not activated; 4,800): count 2, ARR 17,800 |
| Signals (3.4) | `acc_000004` free: 3 active users and a join request before its first signal of 2025-03-17 (the edge-2 case of `con_000004`), and 91 days later 3 active users and a join request before its signal of 2025-06-16; `acc_000007` paid: 5 active users against 3 thirty days earlier (2025-08-04); `acc_000005` paid: the same (2026-03-02); `acc_000001` path 2: 5 active users above 90 % of 5 seats at its Renewal due; the other renewals have no active users |
| Renewal timing | days before the term end: `acc_000003` 88, `acc_000007` 84, `acc_000001` 90, `acc_000005` 44 |
| Dimensions | every checked step has entities in at least two values: C5 and C7 by channel and region, H2 and H3 by channel and `segment_region` (`acc_000009`/`con_000010` is `mid_market` in `apac`, channel `events`; `con_000011` is `smb` in `apac`, channel `product`) |
| Closed-lost → new Lead | `con_000009` at `acc_000002` after `opp_000002` was lost; `con_000002`, the lost opportunity's own contact, enters Lead again (counted once) |
| Window boundary | every C7 renewal lands at exactly 90.0 days (00:00 to 00:00, UTC) and converts |

## 14. Outside check (v1.1)

What `test_outside.py` relies on. Source: §6, "v1.1 Outside-data check" (here "§6 v1.1"), unless a
line says otherwise. Sections 5 to 10 above hold for this source too, except where this section
differs.

**Command and files**

- The tests run once `src/engine/outside.py` exists (chosen here, as the other modules of section 1).
- `python3 -m engine outside [--data D] [--config C] [--out O]`, defaults `outside_data/leadforge`,
  `config/leadforge.toml`, `.` (§6 v1.1). Exit codes as section 2.
- It leaves `<out>/data/warehouse.duckdb` with the schemas of section 6 (chosen here: the same place
  as `build`, so the tests can read the mapped tables). The tests read `staging.stg_<entity>` for
  all nine entities, with the columns of section 5, and `marts.funnel`.
- Under `<out>/dashboard/` it writes only `outside/coverage.csv` and `outside/results.csv` (§6 v1.1
  "writes only two tables"). In the repository `dashboard/outside/` holds the same two files, tracked
  by git and equal byte for byte; `dashboard/data/` keeps exactly its six CSVs, unchanged by a run.

**Mapped tables** (§6 v1.1, "Mapping"; the tests compare all rows)

- `accounts`: `account_id`, `segment`, `region`, `employees` empty, `created_at` from the dataset.
- `contacts`: `contact_id` = `lead_id`, the lead's `account_id`, `persona`, `channel`; `first_name`,
  `last_name` and `email` empty. `created_at` = `lead_created_at` (section 5: it equals the contact's
  first entry transition).
- `reps`: `rep_id`; `role`, `team`, `region` = `unknown`.
- `opportunities`: every column of section 5. `account_id` = the lead's account; `contact_id` =
  `lead_id` (section 5: the contact whose SQL created it); `subscription_id` empty (section 5: only
  a `renewal` has one); `opportunity_type` `new`; `motion` `sales_assisted` for `mid_market`,
  `sales_led` for `enterprise` (§2); `arr` = `estimated_acv`; `lost_reason` empty (an exception to
  section 5, which wants it for `lost`); `owner_rep_id` = the lead's rep (chosen here: §6 v1.1 says
  so for the stage changes, and a deal has no other rep).
- `subscriptions`: `account_id` and `opportunity_id` through `customers`; `seats` empty; `arr` = the
  opportunity's; `term_start` = `subscription_start_at`; `term_end` one year later, 29 February to
  28 February (section 5, "Terms").
- `stage_transitions`: the rows of the mapping table and no others: 5,000 entries at `mql`, 4,636
  `mql → sql`, 4,636 `sql → opportunity`, 1,044 `opportunity → closed_won`, 1,168 `opportunity →
  closed_lost`, 5 `mql → closed_won` (each counted from the dataset's files): 16,489. `entity_type` is the
  entity of `to_stage` (section 7), so `mql → closed_won` belongs to the opportunity. `from_stage`
  of an entry is NULL or an empty text (chosen here: both read as "entry"). `transition_id` is only
  checked to be unique and filled (chosen here: the design names no format).
- `product_events`, `invoices`, `activities`: no rows.
- A date of the dataset becomes 00:00:00 UTC of that day (chosen here: the dataset has no times, and
  section 10 counts in UTC).
- Not checked, because the mapping table does not name them: `accounts.name` and `industry`,
  `subscriptions.plan` and `status` (chosen here).
- Every non-empty `*_id` resolves (section 5). Every edge is in `config/lifecycle.toml`, and each
  entity's rows form a chain (section 7); rows of one entity at the same time are taken in the order
  of their stage number (chosen here: some deals close on the day they open, and dates carry no
  order within a day).
- No timestamp or date is on or after `as_of` 2024-05-01, except `term_end` (section 5). Accounts
  may be older than `start_date` (chosen here: the dataset's accounts date from 2022 on, and §6 v1.1
  only limits the end). No text column holds an `@`, and neither do the two result files.
- `marts.funnel` has a C2 row with its `entered` for each channel that occurs, `inbound_marketing`
  included (§6 v1.1 "A channel the engine does not know gets its own row in the marts").

**`coverage.csv`**: columns `step`, `name`, `covered`, `reason`; 14 rows, `step` one of `C1`–`C7`,
`H1`–`H3`, `R1`, `TP`, `arr_bridge`, `new_arr`. `covered` is `yes` for C2 and `new_arr`, `partly` for
C5, `no` for the rest. `name` and `reason` are filled; their words are free (chosen here).

**`results.csv`**: columns `metric`, `period`, `dimension`, `dimension_value`, `entered`,
`converted`, `value`; 24 rows.

- `mql_to_sql` and `opportunity_to_won`, `period` `2024-01`: one row for `all` (`dimension_value`
  `all`, as section 9) and one per value that occurs of `segment` (2), `region` (2) and `channel`
  (3): 16 rows. `entered`, `converted` and the 90-day window as section 8, C2 and C5; `value` =
  converted ÷ entered, 4 decimals (section 9).
- The 5 deals won without an SQL never enter `opportunity` (§6 v1.1: they go `mql` to `closed_won`),
  so they are not in `opportunity_to_won` (section 8: C5 is entered by edge 6 or 7). They do count
  in the four metrics below, which count won deals (section 9, `won`).
- `won_deals`, `new_arr`, `avg_deal_arr`, `median_cycle_days`, `period` `2024-Q1` and `2024-Q2`,
  `dimension` and `dimension_value` `all`: 8 rows, `entered` and `converted` empty. Definitions of
  section 9, `revenue_performance.csv`: a won deal belongs to the quarter its term starts in;
  `avg_deal_arr` is rounded half up to whole dollars; the median cycle is `closed_at` date −
  `created_at` date in days.
- The step of a metric (chosen here, for "uncovered steps never have a result"): `mql_to_sql` C2,
  `opportunity_to_won` C5, the other four `new_arr`. Every covered step has a result, and no `value`
  is empty.
- Counts, ARR and the average are whole numbers without a decimal point (section 9); rates and the
  median are compared as numbers, so `44` and `44.0` are equal (chosen here: the byte comparison
  with the committed file already fixes the text).

Both files: rows sorted by their columns in order, compared as text (§6 v1.1; "as text" chosen
here, so `C7` < `H1` < `R1` < `TP` < `arr_bridge`).

**Broken input**: in a copy of the dataset, one open deal's `lead_id` points to no lead. The command
exits 1 (section 2) without a Python traceback, and its output names `opportunities` (chosen here: a
crash also exits 1, and an open deal has no customer or subscription, so only a check of the key
itself catches it).
