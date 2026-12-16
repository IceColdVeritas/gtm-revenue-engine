# Charter

On the lean track it was filled with `docs/architecture.md` and approved by the owner's merge on
2026-12-16. It changes only through a pull request the owner merges. Agents read the anchors it names but never
edit them.

Lean track (`HANDOFF.md`, "Owner approvals", 2026-12-16): `docs/architecture.md` holds the
design, and this charter points to it instead of repeating it (the owner's decision, 2026-12-16).

## Goal

`docs/architecture.md`, section 1.

## Done when

The two measures of `docs/architecture.md`, section 1, hold for v1, and rules.md P7: all automated
tests pass, the owner has seen it work live, and no defect is open.

## Users

Hiring managers for GTM Engineering, RevOps and Marketing Automation roles, reading the public
repository and its dashboard (`docs/architecture.md`, sections 1 and 7).

## Non-goals

`docs/architecture.md`, section 1.

## Hard constraints

- Synthetic data only: no real personal or company data in the repository, ever.
- Free tools only (Principles, below).

## Principles

The owner's principles (rules.md) apply. Stricter rules for this project, and any looser one: a
looser rule stands only here, as the owner's decision, paraphrased, with the date (rules.md).

- No spending beyond the owner's existing Claude subscription: only free tools, free tiers or
  self-hosted software, no paid service, plan or API (stricter than P2). The owner relies on a
  free tool stack. The owner's decision, 2026-12-16.
- No reviewer from another vendor in Phases 3 and 7 (looser than P9): all reviews run on Claude in
  a fresh context. The owner chose this over the default other-vendor reviewer, a paid API. The
  owner's decision, 2026-12-16.

## Size

M: v1 has six modules (`docs/architecture.md`, section 6). On the lean track one fresh-context
review per milestone stands in for the size's reviewer count (`HANDOFF.md`, "Owner approvals").

## Budget and usual effort

Money: none beyond the owner's Claude subscription (Principles). Usage: the subscription's limits;
no figure per milestone is measured yet.

## Anchors

What agents read but never edit:

- the owner's principles (`frameworks/principles/rules.md` of agent-build-framework);
- `docs/architecture.md`, once the owner has merged it; it changes only when the owner asks;
- the acceptance tests under `tests/acceptance/`, once role C has written them.

## Artifact plan

Every framework at the commit `AGENTS.md` names, unless its row names another.

| Framework | Commit, if another | Phases | Used for building, or at runtime |
|---|---|---|---|
| agent-build-framework (`rules.md`, `current-setup.md`) | - | the lean track's steps | building |

## Sources

- The owner's brief and answers in the sessions of 2026-12-16; `docs/architecture.md`.
