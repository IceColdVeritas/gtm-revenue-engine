# HANDOFF.md

The current state and the next task, for the next agent. It changes in the same commit as the
change it describes (`AGENTS.md`, "How we work"). A hand-over between two harnesses uses the
framework's manifest with checksums instead (its checklist, "Orchestration & parallel work").

## State

The repository was set up from agent-project-template on 2026-12-16. Nothing is built yet; no
live runs.

## Next task

Phase 0 of the framework's checklist: write `docs/charter.md` (goal, done when, users, non-goals,
constraints, size, budget, anchors, artifact plan, connectors), sort ideas in `docs/backlog.md`,
and bring them to the owner for G0. Done when the owner approves G0.

## Open items

Only what is still to do or verify; an item is removed once nothing in it is left.

- Re-check the framework's `current-setup.md` (models checked 2026-11-05, tools 2026-11-09) in
  Phase 0, before any tool is chosen, and confirm the role → model map chosen from it at setup;
  agent, since 2026-12-16.

## Owner approvals

Newest first, only added: each gate the owner approved, each phase the owner let the project skip,
each exception the owner granted, each change of a role's model, each new tool or dependency, each
`ruff.toml` change the owner decided, and each deletion the owner approved.

- 2026-12-16: no reviewer from another vendor in Phases 3 and 7 (exception to P9), and no
  spending beyond the Claude subscription; recorded in `docs/charter.md`, "Principles".
- 2026-12-16: role → model map: A, B, C and D Claude Opus 5.5, all through the owner's Claude
  subscription (D instead of the default low-cost vendor, so P9's move to A's model after failed
  attempts has no effect); E and runtime none yet; `AGENTS.md`.
- 2026-12-16: new private repository `IceColdVeritas/gtm-revenue-engine` from
  agent-project-template, which covers deleting `TEMPLATE.md` from the copy.

## Current phase

Phase 0 (Goal & principles). Load: the checklist, `rules.md` and `current-setup.md` of
agent-build-framework at the commit `AGENTS.md` names.
