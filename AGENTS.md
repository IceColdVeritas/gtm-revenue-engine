# AGENTS.md: rules for every coding agent in this repository

`CLAUDE.md` is a symlink to this file. Read it, then `HANDOFF.md` (the current state and the next
task) and `docs/architecture.md` (the approved design, an anchor) before changing anything. The
owner keeps this file lean on purpose (owner, 2026-12-16): add a rule only when a finding needs it.

## Rules this file builds on

- The owner's principles, `frameworks/principles/rules.md` of agent-build-framework at commit
  `cd505ea`, read with `git -C ~/Documents/claude-ds/agent-build-framework show cd505ea:<path>`,
  never from the clone's working tree. Tools and models: its `current-setup.md` at that commit.
- The owner's rules for every session, `~/.claude/CLAUDE.md`, whether or not the harness loads it.
- A looser rule stands only in `docs/charter.md`, "Principles", as the owner's decision,
  paraphrased, with the date. Agents paraphrase the owner everywhere and never quote the owner.

## Roles and models

All roles run on the owner's Claude subscription; reviews run in a fresh context and none comes
from another vendor (`docs/charter.md`, "Principles"). A change of model adds a line to
`HANDOFF.md`, "Owner approvals".

| Role | Job | Model | Since |
|---|---|---|---|
| A architect | design, plans, hard fixes | Claude Opus 5.5 | 2026-12-16 |
| B reviewers | independent reviews and cold reads; read only | Claude Opus 5.5, fresh context | 2026-12-16 |
| C test author | acceptance tests, from the design only | Claude Opus 5.5 | 2026-12-16 |
| D builder | builds each module against its tests | Claude Opus 5.5 | 2026-12-16 |
| E specialist | the modules the design marks | none yet | 2026-12-16 |
| Runtime | the product's own model (the agents of milestones 2–4) | none yet | 2026-12-16 |

## Layout

The product's layout is `docs/architecture.md`, section 7. Besides it:

| Path | What |
|---|---|
| `tools/` | `run_all.sh` (Ruff, then all tests), `precommit_scan.py` with `scrub.py` and `secret_allowance.json` (secret scan), `check_main_push.py` (main-guard), `githooks/pre-push` |
| `tests/` | every test; `tests/acceptance/` holds role C's acceptance tests; `test_precommit_scan.py` (with `scanutil.py`), `test_check_main_push.py` and `test_guards.py` test the guards |
| `.github/workflows/tests.yml` | CI: secret scan, Ruff and all tests on every pull request and push to `main`; main-guard on every push to `main` |
| `docs/` | `answer.md`, `architecture.md`, `charter.md`, `backlog.md`, `LESSONS.md`, `releases.md` |
| `HANDOFF.md` | state, next task, open items, owner approvals |
| `.claude/settings.json` | `allowedMcpServers`: the connectors the charter names, the only ones a session here loads; changing it is the owner's decision |

## Commands

```bash
PYTHON=.venv/bin/python ./tools/run_all.sh # Ruff, then all tests; before every commit
python3 tools/precommit_scan.py            # secret scan; before every commit
git config core.hooksPath tools/githooks   # once per clone; run_all.sh refuses to run without it
python3.11 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt  # once per clone
```

The engine's pinned dependencies (DuckDB, dbt Core, dbt-duckdb) live in `requirements.txt` and
in the project's `.venv/` (git-ignored); the tests run with that interpreter, CI installs the same
file. On the owner's Mac `python3.11` is `/opt/homebrew/opt/python@3.11/bin/python3.11`.

There is no `python` command on the owner's Mac; use `python3`. Ruff's settings live only in
`ruff.toml`; CI installs the version it requires. Fix every finding in the code, never with
`# noqa`, and never run `ruff format`. A Ruff missing or too old: ask the owner to run
`brew install ruff` (or `brew upgrade ruff`). Changing `ruff.toml` beyond adding a rule that finds
bugs is the owner's decision. No test checks the three rules above (one settings file, no
`# noqa`, CI's version equal to `ruff.toml`'s): a reviewer looks for them.

## Guards

- **Secrets.** `.env` and the other credential files `.gitignore` lists, keys, tokens, session
  logs (`*.jsonl`) and run output (`runs/`) never enter git; the secret scan fails on a tracked
  file that `.gitignore` names, and on a secret in any other. The owner creates every account and enters every key; agents never read them.
- **`main`.** Never commit or push to `main`; only a merged pull request changes it. The pre-push
  hook refuses a push to `main`, and main-guard fails when a push to `main` was forced or brings a
  commit that no pull request merged into `main` contains. When it fails, change nothing and tell the owner.

## How we work

- One branch per task, from an updated `main` (`git switch main && git pull`). The owner merges
  every pull request; an agent never merges its own. Two agents never edit the same files on
  parallel branches.
- A change that alters behaviour comes with a test, written by the agent that makes it. The
  acceptance tests are written by role C from `docs/architecture.md` only; once written they are
  anchors that no other role edits unless the owner asks.
- `HANDOFF.md` changes in the same commit as the change it describes, and holds only what the next
  agent needs.
- No new dependency or tool without the owner's decision. Approved: Python 3.11 and SQL; DuckDB,
  dbt Core and dbt-duckdb, pinned; TypeScript from milestone 2 (`docs/architecture.md`, section 8).
- The agent writes all the code (owner, 2026-12-17; this replaces the owner writing a piece of each
  build pull request). Each build pull request explains its 3–5 key lines in plain words, and the
  owner can run its commands to see the result.

## Reviews

A reviewer (role B) is a new subagent or session with none of the building context. It only reads
and reports; it rates each point blocker, major or minor. Blockers and majors are fixed (with a
test, or pinned in the text) or recorded as deliberate with the reason; one whose fix would change
the approved design goes to the owner. The pull request body lists every point and its outcome,
and `docs/LESSONS.md` gets one row per review.

- **Per pull request:** an independent review of the final diff when it changes `tools/`,
  `.github/`, `ruff.toml`, `.gitignore`, `tests/acceptance/` or a test of the guards. Its job: for
  each new or changed check, find an input it should fail but passes, or should pass but fails.
- **Per milestone** (lean track, `HANDOFF.md`, "Owner approvals"): the pull request that releases
  a milestone adds its line to `docs/releases.md` and gets an independent review of the whole diff
  since the last release (for v1: since the repository's first commit), covering code, tests,
  config, committed data and dependency pins, plus a read of every current document (`AGENTS.md`,
  `HANDOFF.md`, `docs/`) against the code for statements no longer true; and a cold read of
  `README.md` and of every prompt the milestone added or changed, which lists every decision the
  text leaves to its reader. The release pull request also proposes, from `docs/LESSONS.md`, at
  most three changes to how the project works, for the owner to decide. A milestone is released before the repository goes
  public or the next milestone starts. No automated check holds this rule.
- A task file for a role session gets a cold read before it goes out.

## Pull requests

Before `gh pr create`: commit everything; `./tools/run_all.sh` and the secret scan pass. Check
every document that describes a changed file (`AGENTS.md`, `HANDOFF.md`, `README.md`, the files
under `docs/`) and change each statement the change made untrue. Write the body to a file outside
the repository (the session's scratch folder, otherwise `$TMPDIR`): a summary, the review's points
and outcomes when there was one, which documents were checked and still hold, and the tests run.

- Stage files by name after reading `git status`; never add a whole folder (`git add -A src`
  committed dbt output, LESSONS C16).
- Before pushing to a branch, check that its pull request is still open (`gh pr view --json
  state`); after a merge, new work goes on a new branch from `main` (LESSONS C18).

## Lessons

`docs/LESSONS.md` gets a row for each review, each correction by the owner of work that was wrong
against what was agreed, each wrong or failed live run caused by the project, each CI failure the
local checks had passed (a flaky check included), and each mistake that reached a pushed branch or
`main`: what happened, its cause, the fix and the check that would now catch it. Fix the cause
where it lives (code plus a test, a prompt, a text); a fix is done only when a check would have
failed on the incident, and where none is possible yet, `HANDOFF.md` keeps it as an open item. A decision of the owner is no lesson: it
goes into `HANDOFF.md`, "Owner approvals", the charter or the document it changes.

## Talking to the owner

Short numbered steps with the exact command, the folder and full paths. When a pull request is
ready or something failed that the agent cannot fix: tell the owner in the chat and with
`osascript -e 'display notification "<what happened>" with title "gtm-revenue-engine"'`.
