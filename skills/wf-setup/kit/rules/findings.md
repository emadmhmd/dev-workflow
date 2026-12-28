# Findings — one file per Work Item (CR3)

All findings for a WI live in **one file**: `docs/specs/<WI-ID>/findings.md`
(template: `.wf/templates/findings.tmpl.md`). Review, every rejudge round and the human review all
append to it. There are no separate review-report or per-round rejudge-report files.

## Structure
1. **Summary table** — one row per finding (machine-readable; `wf.py sync` counts it):
   `| ID | Severity | Dimension | Source | Status | Location | Title | Links |`
2. **Rounds log** — one row per review/rejudge/human round:
   `| Round | Date | Type | By | Verdict | Open B/M/m after |`
3. **Details** — one `### <ID> — <title>` section per finding, appended to over time.

## Column values
- **Source** (who raised it): `Review`, `Rejudge-1`, `Rejudge-2`, `Rejudge-3`, …, `Human`, `Finalize`
  (raised by the DoD gate for changed tests or a low mutation score).
- **Dimension**: `R1`…`R8` (see `wf-wi-review`) or `HUMAN`.
- **Status**: `Open` → `Fixed` (fixer claims fixed) → `Resolved` (verified by rejudge);
  `Open`/`Fixed` → `Won't Fix?` (fixer disputes; needs human) → `Won't Fix` (human approved);
  `Minor`/`Nit` at finalize → `Backlog` (moved to the plan's *Backlog* section).
  `Open` and `Fixed` block `Verified`; `Won't Fix?` does not block `Verified` but must be decided
  by the human (and blocks the DoD).
  A rejudge that finds a fix *Partially* or *Not Resolved* sets the status back to `Open` and
  writes the verdict in the details.
- **Links**: TC / FR / AC IDs, comma-separated.

## Detail section format
```
### RV-WI03-005 — Login accepts expired refresh token
- **Severity:** Blocker · **Dimension:** R8 · **Source:** Review · **Status:** Open
- **Location:** server/src/auth/refresh.ts:42
- **Evidence:** <command output / screenshot path / request-response>
- **Expected vs actual:** <...>
- **Suggested fix:** <smallest effective fix>
- **Links:** TC-WI03-011, FR-AUTH-002
- **History:**
  - 2026-12-16 Review — raised
  - 2026-12-17 Fix-1 — <what changed, commit sha, test added>
  - 2026-12-17 Rejudge-1 — Resolved | Partially: <why> | Not Resolved: <why>
```
Never delete a finding or rewrite its history; only append.
