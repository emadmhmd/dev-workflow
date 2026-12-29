---
name: wf-tracker
description: Generates the spreadsheet view of the implementation plan on demand — implementation-tracker.xlsx with Dashboard, Work Items (with milestone dates), Tasks, Findings and History sheets — from the single Markdown plan. Use when the user says "wf-tracker" or asks for the tracker as Excel/xlsx.
metadata:
  version: 1.2.0
  usage: "wf-tracker [--out <path>]"
---

# wf-tracker — xlsx on demand (D4)

> **Kit check:** this skill belongs to kit 1.2.0. If `.wf/VERSION` differs, tell the user and stop before changing
> anything: an older project needs `wf-setup --upgrade`, an older plugin needs a plugin update. If a WI is between
> `In Review` and `Human Approved`, they may finish it first; then use the commands as the project's own `.wf/rules/`
> describe them.

The Markdown plan is the only source of truth; the xlsx is a generated, read-only view.

1. `python .wf/scripts/wf.py sync --all` then `python .wf/scripts/wf.py validate --quiet`
   (report errors but still generate).
2. `python .wf/scripts/wf.py tracker [--out <path>]` (default
   `docs/03-product/implementation-tracker.xlsx`, git-ignored).
   If it reports that `openpyxl` is missing, ask the user before running
   `python -m pip install openpyxl` (or suggest a virtual environment), then retry.
3. Print the output path and a 3-line summary (WIs done %, open B/M/m, blocked WIs).
   Remind the user not to edit the xlsx — changes belong in `implementation-plan.md`.
