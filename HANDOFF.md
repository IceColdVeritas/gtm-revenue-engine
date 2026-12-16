# HANDOFF.md

The current state and the next task, for the next agent. It changes in the same commit as the
change it describes (`AGENTS.md`, "How we work"). A hand-over between two harnesses uses the
framework's manifest with checksums instead (its checklist, "Orchestration & parallel work").

## State

The repository was set up from agent-project-template on 2026-12-16. Nothing is built yet; no
live runs.

## Next task

Write `docs/architecture.md` (lean track, below): goal and the two success measures, lifecycle
stage definitions, data model, tool stack with each free tier's limits checked, milestones
(v1 RevOps foundation; then inbound engine, scoring and nurture, retention) and non-goals. Done
when the owner approves it in a merged pull request.

## Open items

Only what is still to do or verify; an item is removed once nothing in it is left.

- Re-check the framework's `current-setup.md` (models checked 2026-11-05, tools 2026-11-09)
  while writing `docs/architecture.md`, before any tool is chosen, and confirm the role → model
  map chosen from it at setup; agent, since 2026-12-16.
- Trim `AGENTS.md` and `REVIEWED` in `tools/check_pr.py` to the lean track (one review per
  milestone instead of per pull request), in its own pull request before the first build;
  agent, since 2026-12-16.

## Owner approvals

Newest first, only added: each gate the owner approved, each phase the owner let the project skip,
each exception the owner granted, each change of a role's model, each new tool or dependency, each
`ruff.toml` change the owner decided, and each deletion the owner approved.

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

Lean track, step 1: the architecture document. Load: `rules.md` of agent-build-framework at the
commit `AGENTS.md` names, and its `current-setup.md` when a model or tool is chosen.
