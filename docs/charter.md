# Charter

Written in Phase 0 of the framework's checklist and approved by the owner at G0. After G0 it
changes only through a pull request the owner merges. Agents read the anchors it names but never
edit them.

## Goal

<What is true when this works, for whom, and how it is measured.>

## Done when

<Measurable conditions. Done means: all automated tests pass, the owner has seen it work live in
the real use case, and no defect is open (rules.md P7).>

## Users

<Who uses it, and how.>

## Non-goals

- <What this project will not do.>

## Hard constraints

- <Limits that hold whatever the design: data, platforms, time, legal.>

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

<S (up to 3 modules), M (4–8) or L (more, or the project handles money or other people's
personal data).> Size sets the number of reviewers.

## Budget and usual effort

<The budget in money, and where it applies in usage limits (tokens, plan limits), for the project
and per phase; the usual effort per phase (rules.md P2).>

## Anchors

What agents read but never edit:

- the owner's principles (`frameworks/principles/rules.md` of agent-build-framework);
- <the acceptance tests, the held-out tests, the approved spec, once they exist>.

## Artifact plan

Every framework at the commit `AGENTS.md` names, unless its row names another.

| Framework | Commit, if another | Phases | Used for building, or at runtime |
|---|---|---|---|
| <name> | <commit or "-"> | <phases> | <building or runtime> |

## Sources

- <Where each fact above comes from.>
