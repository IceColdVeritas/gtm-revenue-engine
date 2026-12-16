# agent-project-template

The starting point of every new project under your build architecture (agent-build-framework).
Each new project's repository starts as a copy of this one, so it begins with:

- `AGENTS.md`: the rules every agent in the project reads (`CLAUDE.md` points to it);
- `HANDOFF.md`, `docs/charter.md`, `docs/backlog.md` and `docs/LESSONS.md`: where things stand and
  what comes next, the goal and scope, the ideas, and the lessons learned;
- automatic checks that keep the rules: no password or key can be committed, every change shows
  its review, and nothing reaches `main` except through a pull request you merge.

## Start a project

1. Open a new session of your coding agent in the folder `~/Documents/claude-ds` and describe
   your idea. Point it to `~/Documents/claude-ds/agent-build-framework/START_HERE.md`.
2. When the agent asks, approve the new repository and its name. That approval also lets the
   agent remove `TEMPLATE.md` (the setup instructions) from the copy.
3. Answer its question: which model plays each role.
4. The agent sends you a link to the setup pull request. Open it, read the summary, then click
   "Merge pull request" and "Confirm merge".

## Change the template

Ask an agent to change it. It opens a pull request here, which you merge the same way. Projects
made earlier keep their copy; a fix one of them needs comes to it as its own pull request.
