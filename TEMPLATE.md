# TEMPLATE.md: for the agent that sets up a project from this template, or changes it

This repository is the starting point of every new project under the owner's build architecture
(agent-build-framework, `START_HERE.md` step 5). It is a GitHub template repository: a new
project's repository is a copy of it. `<name>` below is the new repository's name, which the owner
approved. Read this file before `AGENTS.md`.

## Set up a new project

Do this after the owner approved the new repository and its name. That approval also covers
removing `TEMPLATE.md` from the copy (README.md tells the owner so).

1. Create the repository and clone it next to the others:
   `cd ~/Documents/claude-ds && gh repo create IceColdVeritas/<name> --private --template IceColdVeritas/agent-project-template --clone`.
   GitHub puts the template's files on `main` as one root commit; CI's `main-guard` passes it.
2. In the clone `~/Documents/claude-ds/<name>`:
   - set the repository's own git identity (the global one is a work account):
     `git config user.name "$(git -C ~/Documents/claude-ds/doc-ai config user.name)"` and
     `git config user.email "$(git -C ~/Documents/claude-ds/doc-ai config user.email)"`;
   - `git config core.hooksPath tools/githooks`;
   - `./tools/run_all.sh` passes. It needs Ruff at the version `ruff.toml` requires: when `ruff
     --version` fails or shows an older one, ask the owner to run `brew install ruff` or `brew
     upgrade ruff`, and wait.
3. Ask the owner, in one message, which model plays each role, and for B also the model from
   another vendor than A for Phases 3 and 7. Offer the default routing of the framework's
   `frameworks/principles/current-setup.md`.
4. On a new branch `setup`, change:
   - `AGENTS.md`: delete the paragraph about `agent-project-template`. Fill every `<placeholder>`:
     - the framework commit: `git -C ~/Documents/claude-ds/agent-build-framework fetch`, then
       `git -C ~/Documents/claude-ds/agent-build-framework rev-parse --short origin/main`;
     - what the project is: "Draft; see `docs/charter.md`.";
     - the roles table: the owner's answer and today's date;
     - what the design decides later (the project's own commands, its local state, its language
       and dependency rule, an E specialist or a runtime model): "none yet".
   - `tools/check_pr.py` stays as it is: the code and prompts stay in `src/` and `prompts/` until
     a design moves them (`AGENTS.md`, "Layout").
   - `docs/doc_map.json`: remove the entry that names `TEMPLATE.md`.
   - `HANDOFF.md`: fill every `<placeholder>`. State: the repository was set up from
     agent-project-template, and nothing is built yet. Next task: Phase 0 of the framework's
     checklist. Open items: "none", or what the owner left open. Owner approvals: today's date,
     the repository and its name, and the role → model map. Current phase: Phase 0, with what its
     "Load" line names.
   - `README.md`: replace it with the project's name and one sentence on what it is. User
     documentation comes once the work is final (rules.md P7).
   - Delete `TEMPLATE.md`.
   - `.claude/settings.json` stays as it is: `"allowedMcpServers": []`, so sessions here load no
     connector. In Phase 0 the charter names the project's connectors, and the same pull request
     lists their `serverUrl`s in `allowedMcpServers`, copied from the server list that the
     framework's `frameworks/principles/current-setup.md`, "Connectors", names, run from `~`
     (never guessed). Only this file holds the URLs, so they cannot drift apart from a second
     copy. They load from the next session on. Reason: that same section.

   `tests/test_repository.py` then checks that no `<placeholder>` is left in `AGENTS.md` and
   `HANDOFF.md`, and that `TEMPLATE.md` is gone from the doc map.
5. Open the setup pull request by `AGENTS.md`, "Opening a pull request". It changes
   `docs/doc_map.json`, so it needs the independent review, with its row in `docs/LESSONS.md`:
   the project's first row, C1. `AGENTS.md` and the other documents get no cold read
   (`AGENTS.md`, "How we work").
6. Tell the owner the repository's address and the pull request, as `AGENTS.md`, "Talking to the
   owner", says. The owner merges it.

The rows T1, T2, … in `docs/LESSONS.md` stay: they explain the checks the project starts with.

## Change the template itself

The rules of `AGENTS.md` hold here too, with these differences:

- Keep every `<placeholder>`. The documents stay generic: they name roles, never a model or a
  model vendor (`tests/test_repository.py` fails otherwise). A vendor's word in a file or folder
  name (`CLAUDE.md`, `~/.claude`, `claude-ds`) may stand. GitHub, `gh` and the owner's Mac are
  named on purpose: they are the approved hosting and the owner's machine.
- The skeletons (`HANDOFF.md`, `docs/charter.md`, `docs/backlog.md`, `docs/designs/README.md`, and
  `docs/LESSONS.md` up to its table) may be improved, but never hold the template's own state.
  That lives in "Open items" below. A template pull request that leaves `HANDOFF.md` as it is says
  so under `## Handoff unchanged`.
- Each review and cold read of a template change gets a row numbered T1, T2, … in
  `docs/LESSONS.md`, in the order the rows are added.
- The checks in `tools/` and their tests were copied from docs-agent (`IceColdVeritas/doc-ai`)
  and changed here since (T1). A pull request that changes one says under `## doc-ai` whether
  doc-ai needs the same change; the owner decides.
- The owner merges every template pull request.
- "Open items" below follows `AGENTS.md`'s rule for `HANDOFF.md`: an item is removed once nothing
  in it is left to do or verify.
- Projects made earlier keep their copy. A fix one of them needs is its own pull request in that
  project.

## Open items

- Automerge: the template's projects have the owner merge every pull request, since `rules.md`
  P10 line 5 forbids an agent to merge its own and cannot be lifted. doc-ai's `automerge` label
  (owner's approval, 2026-11-05) contradicts that line. The owner decides whether `rules.md`
  changes; until then the template's `automerge` job only acts on a label no agent adds. Open
  since 2026-11-09.
