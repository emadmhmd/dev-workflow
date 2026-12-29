---
name: wf-status
description: Shows the dev-workflow tracker summary — Work Items by status, progress, open findings, blockers, the active mission, and the next recommended command. Use when the user says "wf-status" or asks where the project stands / what to do next.
metadata:
  version: 1.2.0
  usage: "wf-status [WI-ID]"
---

# wf-status — where are we, what next?

1. If `.wf/config.json` is missing → say the workflow is not initialised; suggest `wf-setup`.
2. Run `python .wf/scripts/wf.py status` (and `wf.py show <WI>` if a WI was given).
3. Run `python .wf/scripts/wf.py mission show` and `git branch --show-current` (if git).
4. Run `python .wf/scripts/wf.py validate --quiet`; mention any errors.
5. Answer in ≤ 15 lines: overall progress, in-flight WIs and their next command, blocked WIs with
   reasons, specified WIs still waiting on dependencies, and **one recommended next command**.
   Do not change any file. (No Close-Out needed — read-only.)
