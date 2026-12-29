# Common Close-Out (end of every skill)

Run every step; write "none" in the summary for steps with nothing to do.

1. **ADRs.** Collect decisions made in this run that are (a) hard to reverse, (b) surprising
   without context, or (c) a real trade-off between alternatives — or that deviate from a fixed
   doc (always an ADR). For each: `python .wf/scripts/wf.py next-id adr` → write
   `docs/04-tech-specs/adr/ADR-nnnn-<slug>.md` from `.wf/templates/adr.tmpl.md` → add a row to
   `docs/00-registers/decision-log.md`. Easy-to-reverse, obvious choices are NOT ADRs.
2. **Docs.** Update every doc this run made stale (SDD, API contract, FRD, design-direction,
   runbook overrides, `automation-test-cases.md`). Bump the doc's version line.
3. **Registers.** Update `docs/00-registers/doc-register.md` (path, version, status, updated, owner
   skill) for every doc created/changed; update `docs/00-registers/code-register.md` if code
   modules/components were added, moved or removed.
4. **Tracker.** Statuses only through the script:
   `python .wf/scripts/wf.py set-status <WI-ID> "<Status>" --by <skill> --note "<why>"`,
   `python .wf/scripts/wf.py task-status <TASK-ID> <Status>`, then
   `python .wf/scripts/wf.py sync <WI-ID>` (recomputes progress + open findings counts) and
   `python .wf/scripts/wf.py validate`.
   The xlsx tracker is NOT regenerated automatically — the user runs `wf-tracker` on demand.
5. **Commit.** If git is available, commit the run's docs/code with a Conventional Commit that
   carries the WI/task ID, e.g. `docs(wf): specify WI-03 [WI-03]`. Running the skill is the user's request for
   these local commits: make them without asking, evidence files included. Never push unless the user asks.
6. **End mission.** `python .wf/scripts/wf.py mission end`.
7. **Summary.** Print ≤ 12 lines: what changed (files), status before → after, open findings
   (B/M/m), ADRs created, anything skipped and why, and the **next recommended command**.
