# AGENTS.md: rules for every coding agent in this repository

`CLAUDE.md` is a symlink to this file. Read it fully before changing anything. The current state
and the next task are in `HANDOFF.md`; what went wrong before, and what now stops it, in
`docs/LESSONS.md`.

This file is for the agents that work in this repository. A role session that runs outside it
(in a folder of its own, as the framework's `frameworks/principles/current-setup.md`, "How the
roles run", says) never reads this file. The agent that starts such a session writes its task
file: its inputs, its tools, the one folder it may write to, and where its output goes. That
agent also does the git work for the output.

## The rules this file builds on

- The owner's principles, `frameworks/principles/rules.md` of agent-build-framework, and the
  framework's other files, all at commit `cd505ea`. The framework's clone is
  `~/Documents/claude-ds/agent-build-framework`. Read a file at that commit with
  `git -C ~/Documents/claude-ds/agent-build-framework show <commit>:<path>`, never from the
  clone's working tree, which may be newer. Moving to a newer commit is a pull request that says
  what changed. The charter's artifact plan uses the same commit unless a row names another.
- The owner's rules for every session: `~/.claude/CLAUDE.md` on the owner's Mac. Every agent here
  follows them, whether or not its harness loads that file.
- This file and `docs/charter.md` may make a rule stricter. A looser rule stands only in
  `docs/charter.md`, "Principles", as the owner's decision, paraphrased, with the date (`rules.md`). An agent paraphrases
  the owner everywhere, in pull requests, commits and documents, and never quotes the owner
  literally (the owner's decision, 2026-11-23). The red lines
  (`rules.md`, P10) hold whatever either says.

## What this project is

Draft; see `docs/charter.md`.

A pull request that changes the charter's goal changes this section too.

## Roles and models

The owner picks the model for each role at setup, from the framework's
`frameworks/principles/current-setup.md`, and may change it at any phase. A change edits the
role's row (a model, for B either of its models, and "Since") and adds a line to `HANDOFF.md`,
"Owner approvals". Until the design names an E specialist or a runtime model, those rows say
"none yet".

B reviewers always work in a fresh context and may come from A's vendor. In the Phase 3 review
and the Phase 7 fresh reader (sign-off, gate G7) of the framework's checklist, at least one of
the reviewers the size sets comes from another vendor than A: the second model in B's row
(`rules.md`, P9). It is one of those reviewers, not an extra one. Not in this project: the owner's
exception in `docs/charter.md`, "Principles", keeps every review on Claude.

| Role | Job | Model | Since |
|---|---|---|---|
| A architect | design, plans, hard fixes | Claude Opus 5.5 | 2026-12-16 |
| B reviewers | independent reviews and cold reads; read only | Claude Opus 5.5, fresh context; no other-vendor reviewer in Phases 3 and 7 (owner's exception, `docs/charter.md`, "Principles") | 2026-12-16 |
| C test author | acceptance tests, from the design only | Claude Opus 5.5 | 2026-12-16 |
| D builder | builds each module against its tests | Claude Opus 5.5 | 2026-12-16 |
| E specialist | the modules the design marks | none yet | 2026-12-16 |
| Runtime | the product's own model, if it has one | none yet | 2026-12-16 |

## Layout

| Path | What |
|---|---|
| `src/` | the project's code. A design that puts it elsewhere changes, in one pull request: this row, `MILESTONE` in `tools/check_pr.py`, its list in "How we work", the example paths in `tests/test_check_pr.py`, and `MAPPED_FOLDERS` in `tests/test_repository.py` with the doc map |
| `prompts/` | prompts and role texts, if the product has any. The same holds (`prompts/` is in `MILESTONE` too) |
| `tests/` | every automated test, including those of the tools |
| `tests/acceptance/` | the acceptance tests role C writes from the design; anchors once the charter names them |
| `tools/` | `run_all.sh` (Ruff, then all tests), `precommit_scan.py` with `scrub.py` (secret scan) and `secret_allowance.json`, `check_pr.py` and `check_main_push.py` (the pull request and `main` checks below), `githooks/pre-push` (refuses a push to `main`) |
| `.github/workflows/tests.yml` | CI: installs Ruff; the secret scan, the pull request check, Ruff and all tests on every pull request; the `main` check on every push to `main`; the `automerge` job |
| `.gitignore` | what git keeps out (see "Not in git") |
| `ruff.toml` | Ruff's rules and the lowest version it accepts (see "Commands") |
| `docs/charter.md` | goal, scope, size, anchors, artifact plan, budget |
| `docs/releases.md` | one line per milestone release; the pull request that adds one carries the milestone review ("How we work") |
| `docs/backlog.md` | every idea, marked core v1 or later, and the proposals the owner rejected |
| `docs/designs/` | one folder per design (its `README.md` says what goes in) |
| `docs/LESSONS.md` | every finding: its cause, its fix and the check that catches it |
| `docs/doc_map.json` | which documents describe which files (read by `tools/check_pr.py`) |
| `HANDOFF.md` | the current state, the next task and the owner's approvals |
| `.claude/settings.json` | `allowedMcpServers`: the `serverUrl`s of the connectors the charter names, the only ones a session here loads; `[]` loads none |

## Commands

```bash
./tools/run_all.sh                    # Ruff, then all tests
ruff check --fix .                    # Ruff alone; --fix applies only fixes that keep behaviour
python3 tools/precommit_scan.py       # secret scan; run it before every commit
python3 tools/check_pr.py --body-file <body> --base origin/main   # before gh pr create
git config core.hooksPath tools/githooks   # once per clone; run_all.sh refuses to run without it
```

There is no `python` command on the owner's Mac; use `python3`. The project's own commands:
none yet.

Ruff is the Python linter of every project (owner's decision, 2026-11-09): it checks the Python
files in `tools/`, the tests and any Python the project adds. It is a tool for development, never
imported by the code. Its settings live only in `ruff.toml` at the root: its rules and the lowest
version it accepts (`tests/test_lint_setup.py` fails when a `.ruff.toml`, a `pyproject.toml` or a
second `ruff.toml` takes over a folder).

- Ruff missing, or older than `required-version`: ask the owner to run `brew install ruff` (or
  `brew upgrade ruff`) and wait; commit nothing until `./tools/run_all.sh` passes. CI installs its
  own.
- A finding: fix it in the code. `ruff check --fix .` applies only fixes that keep behaviour;
  never use `--unsafe-fixes`. A fix by hand that changes behaviour (a `zip(..., strict=True)` that
  can now raise) comes with a test. Never add a `# noqa` for a rule `ruff.toml` selects, nor a
  `# ruff:` comment (the test fails on both). A finding in an anchor, or one you cannot fix
  without changing what the code must do, goes to the owner.
- The rules: adding a rule that finds bugs is yours; change `ruff.toml` and the lists in
  `tests/test_lint_setup.py` together, with the independent review. Every other change to
  `ruff.toml` (ignoring a rule, narrowing the selection, excluding a file, another setting such as
  `target-version`) is the owner's decision, recorded in `HANDOFF.md`, "Owner approvals".
- The version: CI installs exactly `required-version`. Raising it is yours, in a pull request
  that changes `ruff.toml` and the workflow together, with the independent review. When a newer
  local Ruff finds more than CI's, fix the code; when you cannot, tell the owner.
- Never run `ruff format`: it rewrites code for looks alone.

## Not in git

`.env` and the other credential files `.gitignore` lists, any token or key, session logs
(`*.jsonl`, also compressed) and run output (`runs/`). `.gitignore` keeps them out, and
`tools/precommit_scan.py` fails on a secret or a session log that gets in anyway. The project's
own local state: none yet.

## How we work

The owner decides only what matters: a change to the agreed design, spending money, deleting
data, branches or pages, secrets, accounts and settings, new dependencies, merging, and sign-off.
Agents do everything else without asking, including git.

- One branch per task, started from an updated main (`git switch main && git pull`). Never commit
  straight to `main`: only a merged pull request changes it. GitHub offers no branch protection
  for a private repository on the owner's plan, so two checks stand in for it: the pre-push hook
  refuses a push to `main` from a clone, and the `main-guard` job fails when a push to `main` was
  forced or brings a commit that no merged pull request contains. When `main-guard` fails, change
  nothing on `main` and tell the owner the commit; the owner decides.
- Every change runs `./tools/run_all.sh` before it is committed. A change that alters behaviour
  comes with a test, written by the agent that makes the change. Acceptance tests are the
  exception: role C writes them from the design only, and once the charter names them as anchors
  no other role edits them unless the owner asks. Held-out tests never enter this repository, so
  that no builder sees them; the charter says where they live.
- Independent review: the agent that builds a change never checks it alone. Before a pull request
  that changes `.gitignore`, `docs/doc_map.json`, `ruff.toml`, a file under `tools/`,
  `tests/acceptance/` or `.github/`, or a test of the tools (`tests/__init__.py`,
  `tests/scanutil.py`, `tests/test_check_main_push.py`, `tests/test_check_pr.py`,
  `tests/test_ci_workflow.py`, `tests/test_lint_setup.py`, `tests/test_precommit_scan.py`,
  `tests/test_repository.py`) is opened, a reviewer (role B) reviews its final diff. It gets the branch's diff
  against `main` and the finding or task the change answers, and one job: for each new or changed
  check (a test, a schema, the rules in `ruff.toml`, a program in `tools/`), find an input it
  should fail but passes, or should pass but fails; for other code, find a case where it gives a
  wrong result.
- Milestone review: the lean track (`HANDOFF.md`, "Owner approvals", 2026-12-16) reviews the
  product once per milestone, not per pull request. Files under `prompts/`, `src/` and `tests/`
  get no review of their own pull request, except the acceptance tests and the tests of the tools
  (above). The pull request that releases a milestone adds its
  line to `docs/releases.md` (the milestone, the date, and the commit of `main` it reviews) and
  gets two reviewers: an independent review, as above, of the whole diff from the last
  release's commit to `HEAD` (the first release: since the repository began), configuration,
  committed data and dependency pins included, and a cold
  read, as below, of `README.md` and of every prompt the milestone added or changed. A milestone
  is released before the repository's visibility changes or the next milestone starts. The pull
  request that creates `docs/releases.md` releases nothing. `tools/check_pr.py` requires both
  sections once a line is added; it cannot see the commits a review covered, nor that a release
  happened at all.
- Cold read, only for the product's own texts: before a milestone that adds or changes a prompt
  under `prompts/` is released, and before a role session's task file goes out, a reviewer
  (role B) reads it cold and lists every decision it leaves to its reader; on the lean track
  `README.md` gets one at each release too (above). Where task files live and where their cold read is recorded,
  the Phase 2 design says. Every other text (`AGENTS.md`, `CLAUDE.md`, `HANDOFF.md`, `README.md`
  between releases, the documents under `docs/`) gets none: the agent that changes one says in the
  pull request what it checked (the owner, 2026-11-23, asked whether every rule change needs a
  fresh reviewer: "dub-ai's rule everywhere"). CI also applies `main`'s lists
  (`tools/check_pr.py`), so a pull request that narrows `REVIEWED` or `COLD_READ`, or renames
  `RELEASES`, still gets the reviews `main`'s lists ask for. A prompt or task file names, for every file it mentions, who
  writes it, where, at which step and in which form; for every agent, its inputs, tools, allowed
  folders and output; and every order of steps or attempts. Each document has one reader, and
  nothing in it is addressed to anyone else.
- How a reviewer works, for both the independent review and the cold read:
  - It runs as a new session or a new subagent with none of the building session's context. A
    reviewer of another vendor than the building session runs as the framework's
    `current-setup.md`, "How the roles run", says, in a folder that holds only what it reads. A pull request that needs both gets two sessions. One reviewer per pull request; the
    charter's size sets the number of reviewers for the phase reviews of the framework's
    checklist, not here.
  - It only reads and reports. Its report is its final message; the agent that opens the pull
    request copies it into the body and `docs/LESSONS.md`.
  - What it gets leaves the owner's Mac only after `python3 tools/precommit_scan.py` passed on
    the branch, and with other people's personal data and the owner's name masked (`rules.md`,
    P6).
  - It rates each point blocker, major or minor. Each blocker and major is fixed (with a test, or
    pinned in the text) or recorded as deliberate with the reason; one whose fix would change the
    agreed design goes to the owner. A minor is fixed when that is cheap, otherwise recorded. The
    fixes are not reviewed again.
- Update `HANDOFF.md` in the same commit as the change it describes, so the next agent always
  starts from the current state. Only a PR that changes no state, task, decision or open item that
  `HANDOFF.md` records leaves it as it is, and says so under `## Handoff unchanged`. `HANDOFF.md`
  holds only what the next agent needs to act: an open item is removed once nothing in it is left
  for anyone to do or verify, and an event that changes no state, task, decision or open item is
  not written in. "Owner approvals" is the exception: its lines are only added. What was removed
  stays in git (`git log -p HANDOFF.md`).
- Two agents never edit the same files on parallel branches.
- No new dependency or tool without the owner's decision; Ruff is approved ("Commands"). The
  project's language and dependency rule: Python 3.11 and SQL; DuckDB, dbt Core and dbt-duckdb,
  pinned; TypeScript only from milestone 2 (`docs/architecture.md`, section 8). That rule covers
  what the product imports and ships, never Ruff.
  A linter for another language is the owner's decision and runs from `tools/run_all.sh`.

### Merging

The owner merges every pull request in GitHub: an agent never merges its own (`rules.md`, P10).
The `automerge` job in `.github/workflows/tests.yml` merges a pull request only when the label
`automerge` is on it when its tests pass, and agents never add that label. If the owner allows it
for this project, the permission stands in `docs/charter.md`, "Principles", as the owner's decision, paraphrased, with the date, and this section changes in the same pull request.

### Opening a pull request

Every pull request passes `tools/check_pr.py` in CI. In this order:

1. Commit every change; `./tools/run_all.sh` and `python3 tools/precommit_scan.py` pass.
2. For each document that `docs/doc_map.json` names for a changed file: change it when a
   statement in it became untrue or incomplete; otherwise list it under `## Docs unchanged` as
   "- `path`: why", the why naming the statement that still holds or saying the document states
   nothing on the change. A file in a mapped folder that no pattern of the map matches goes into
   the map in the same PR (`tests/test_repository.py` fails otherwise). Commit.
3. When the PR changes a file `REVIEWED` in `tools/check_pr.py` names (the list under "How we
   work", "Independent review"): the independent review (above), of the diff as it now stands. When it changes
   `docs/releases.md`: the milestone review, an independent review and a cold read (above). Handle
   each point as "How a reviewer works" says; a fix that makes a mapped document untrue changes
   it too (step 2). Each review and each cold read gets one row in `docs/LESSONS.md` ("Lessons and
   checks"). Commit.
4. Write the PR body to a file outside this folder: in the session's scratch folder if it has
   one, otherwise in `$TMPDIR`. It holds a summary; `## Independent review` and `## Cold read`
   with every point, its rating and its outcome (with no points, what the reader tried);
   `## Docs unchanged`; `## Handoff unchanged` when the HANDOFF rule above allows it; the tests.
5. `git fetch origin`, then `python3 tools/check_pr.py --body-file <body> --base origin/main`.
   Exit 1: each FAILED line says what is missing; fix it and run it again. Exit 2: the command,
   the doc map or git failed. After three runs that do not exit 0, stop and report the last
   output to the owner.
6. Push the branch and open the PR with the same file: `gh pr create --body-file <body>`.
7. CI reads the body that the PR event carried. When its PR check fails on the body:
   `gh pr edit --body-file <body>`, then `gh pr close` and `gh pr reopen`, which starts a new run.

## Lessons and checks

Every finding gets a row in `docs/LESSONS.md` in the same pull request as its fix, written by the
agent that opens that pull request: what happened, its cause, where the fix lives and which check
catches it. A finding is one of these, and nothing else:

- a point of a review or a cold read;
- the owner's correction of an agent's work: the owner says the work was wrong against what was
  already agreed or asked;
- a wrong or failed result of a live run caused by the project's code, prompt or setup text. A
  failure the texts already expect (for example a sign-in they say expires) is not one;
- a CI failure that the local checks had passed, caused by the project's code, checks or setup.
  Rerun it once: a failure that passes on the rerun with no outside cause is a flaky check and is
  one; a failure with an outside cause (the runner, GitHub) is not;
- an agent's mistake that gave, or would have given, a wrong result or broke a rule, once it
  reached a pushed branch, `main`, a copy the product runs from (a deployed prompt or workflow)
  or the owner. A mistake fixed before the push, and a wording fix that changes no meaning, is not
  one; nor is a mistake that a review point already records (it has that row).

(The owner, 2026-11-23, when a project gave the owner's own edits LESSONS rows and `HANDOFF.md`
notes: "If the rules reward completeness then change the rules. Because it was never my
intention that it gets misinterpreted like that. If we leave it like that it'll bloat the
project.") Everything else gets no row, above all the owner's own choices and edits: data
deleted, a question answered, a change of mind, a decision taken. A decision goes, as the
owner's decision, paraphrased, with the date: an approval of the kinds its header lists into `HANDOFF.md`, "Owner
approvals"; a looser rule only into `docs/charter.md`, "Principles"; a rejected proposal into
`docs/backlog.md`, "Rejected"; anything else into the document whose statement it changes. The
agent decides what is a finding once the cause is known (until then, an open item in
`HANDOFF.md`) and says so in the pull request; the owner may overrule it. Each independent
review and each
cold read gets one row of its own: "What happened" holds all its points as "1) … 2) …", each with
its rating and outcome, and the other columns use the same numbers. IDs: L1, L2, … for findings,
and C1, C2, … for reviews and cold reads, in the order the rows are added. Dates are YYYY-MM-DD.
Rows are only added, never shortened.

1. Fix the cause where it lives: a bug in code goes into the code plus a test; a point a text left
   open is pinned in that text; a mistake an agent makes goes into its prompt; what no text can
   hold goes into an automated check.
2. No fix without a check. A fix is done only when a check would have failed on the original
   incident: a test, a schema, a linter or a review program. A sentence in a prompt is not a
   check. Where no check is possible yet, the row says so and `HANDOFF.md` keeps it as an open
   item.
3. A lesson about how the product runs becomes code where a program can hold it, otherwise a rule
   in the prompt of the role concerned, and in both cases a check.
4. Retrospective, which is also the framework's improvement loop 1: in the pull request that asks
   for a gate's approval (G0–G7), and after every 5 live runs if the product has them
   (`HANDOFF.md`, "State", counts them), add one under "Retrospectives" in `docs/LESSONS.md`,
   headed with the date and the gate or run. It holds the findings per cause since the last one,
   what came back, which checks caught what, the owner approvals and manual steps since the last
   one (read from `git log -p HANDOFF.md` since the last retrospective, which keeps the items
   removed since), proposed allowlist entries, one connection that would remove a manual step, and at most
   three structural changes for the owner to decide. With it, a reviewer
   (role B) reads every current document against the code and lists every statement that is no
   longer true. The current documents are `AGENTS.md`, `HANDOFF.md`, `README.md`, every file
   under `docs/` except `docs/LESSONS.md`, and every document `docs/doc_map.json` names. Each
   statement is fixed in the retrospective's pull request; one whose fix would change the agreed
   design goes to the owner. A change to the framework itself waits for improvement loop 2, a
   pull request to agent-build-framework at the end of a milestone.

## Talking to the owner

Short, numbered steps. Name the exact command, the folder to run it in, and the full path of every
file the owner must open, send or fetch. No long explanations between steps.

A gate is ready, or something failed that you cannot fix within these rules: tell the owner in the
chat and with a desktop notification,
`osascript -e 'display notification "<what happened>" with title "<project>"'`.
