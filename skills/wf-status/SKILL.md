---
name: wf-status
description: Shows the dev-workflow tracker summary — Work Items by status, progress, open findings, blockers, the active mission, and the next recommended command. Use when the user says "wf-status" or asks where the project stands / what to do next.
metadata:
  version: 1.3.0
  usage: "wf-status [WI-ID]"
---

# wf-status — where are we, what next?

> **Kit check:** this skill belongs to kit 1.3.0. If `.wf/VERSION` differs, tell the user, then continue: an older project needs `wf-setup --upgrade`, an older plugin needs a plugin update. If a WI is between
> `In Review` and `Human Approved`, they may finish it first; then use the commands as the project's own `.wf/rules/`
> describe them.

1. If `.wf/config.json` is missing → say the workflow is not initialised; suggest `wf-setup`.
2. Run `python .wf/scripts/wf.py status` (and `wf.py show <WI>` if a WI was given).
3. Run `python .wf/scripts/wf.py mission show` and `git branch --show-current` (if git).
4. Run `python .wf/scripts/wf.py validate --quiet`; mention any errors.
5. The `Inbox` and `Intake` lines of `status` are scope changes that still need a command: name the files (from
   `docs/02-brainstorm/`, without `archive/`) or the record, and the command. They don't outrank a WI in flight.
6. Answer in ≤ 15 lines: overall progress, in-flight WIs and their next command, blocked WIs with
   reasons, specified WIs still waiting on dependencies, and **one recommended next command**.
   Do not change any file. (No Close-Out needed — read-only.)
