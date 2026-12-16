# LESSONS.md

Every finding and what now stops it (`AGENTS.md`, "Lessons"): L1, L2, … for findings, C1, C2, …
for reviews and cold reads, in the order they are added. Rows are only added. The template's own
rows T1–T9 were removed with its checks (owner, 2026-12-16); they stay in git history.

| ID | Date | What happened | Cause | Fix and where it lives | Check that catches it |
|---|---|---|---|---|---|
| C1 | 2026-12-16 | Independent review of the setup pull request (a new subagent with none of the building context; it read the diff and the repository and ran the checks). No blocker; it found no input the doc-map change wrongly passes or fails. 1) major, fixed: "free tools only" contradicted the roles running on the owner's Claude subscription; 2) major, fixed: the charter and HANDOFF gave reasons the owner had not stated ("no budget"); 3) minor, fixed: "Roles and models" still required an other-vendor reviewer; 4) minor, recorded: the agent wrote the looser rule; the owner's merge of this pull request writes it, as the PR says; 5) minor, fixed: only D named the subscription, and P9's move to A's model has no effect; 6) minor, fixed: the re-check item ignored the role map already chosen; 7) minor, fixed: deleting `TEMPLATE.md` had no approval line; 8) minor, deliberate: the README sentence restates the owner's own description in the session; 9) minor, fixed: three added lines over 100 characters | The setup texts were filled from the owner's answers without reading them against each other and against the template's rules | 1), 2) `docs/charter.md`, "Principles"; 3) `AGENTS.md`, "Roles and models"; 5), 7) `HANDOFF.md`, "Owner approvals"; 6) `HANDOFF.md`, "Open items"; 9) the three files | None automated: pins in the texts. The fixes are not reviewed again |
