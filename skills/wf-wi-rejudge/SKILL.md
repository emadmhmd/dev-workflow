---
name: wf-wi-rejudge
description: Step 7 of the dev-workflow. Re-reviews a Fixed Work Item in a fresh context — verifies every fixed or disputed finding, checks the fix diff for regressions, re-runs automated checks and full test suites, records results and any new findings in the same findings.md (Source = Rejudge-N), and decides Verified, Changes Requested, or Blocked after the maximum rounds. Use when the user says "wf-wi-rejudge WI-nn".
metadata:
  version: 1.2.0
  usage: "wf-wi-rejudge <WI-ID> [--models \"…\"]"
---

# wf-wi-rejudge — Step 7: verify fixes (same findings file — CR3)

> **Kit check:** this skill belongs to kit 1.2.0. If `.wf/VERSION` differs, tell the user and stop before changing
> anything: an older project needs `wf-setup --upgrade`, an older plugin needs a plugin update. If a WI is between
> `In Review` and `Human Approved`, they may finish it first; then use the commands as the project's own `.wf/rules/`
> describe them.

**Entry status:** `Fixed`.
Read: `.wf/rules/wi-preamble.md` (run it), `.wf/rules/findings.md`, `.wf/rules/severity.md`,
`.wf/rules/delegation.md`, `.wf/rules/evidence.md`. Roles: the reviewers relevant to the fixed findings
(`backend-reviewer`, `frontend-reviewer`, `ui-judge`, `pen-tester`, `tester`) — **fresh context,
never the fixer**; this command is the user's request to start them. No new report file: everything goes into `docs/specs/<WI>/findings.md`.

## Procedure
1. **Preamble**. Round **N** = number of existing `Rejudge-*` rounds + 1. Max rounds =
   `.wf/config.json → quality.max_review_rounds` (default 3).
2. **Fix diff** — `git diff <sha of the last round>..HEAD` (the sha is in the previous round's
   verdict `@<sha>`); fall back to commits tagged `[RV-WInn-…]`.
3. **Verify each finding** with status `Fixed` (and review the justification of `Won't Fix?` ones):
   - Resolved → `wf.py update-finding <ID> --status Resolved --by Rejudge-N --note "<evidence>"`
   - Partially / Not Resolved → `--status Open --by Rejudge-N --note "Partially|Not Resolved: <why>"`
   - `Won't Fix?` → leave the status (human decides); add your opinion with
     `--status "Won't Fix?" --by Rejudge-N --note "<agree/disagree + why>"`.
4. **Regression check** — review the fix diff only; run `wf.py check`, then
   `python .wf/scripts/results.py collect --wi <WI>` (all suites + coverage; the old record is out of date
   because code changed) and `evidence.py record-baseline --wi <WI>` (adds the new regression tests); execute the
   `manual` TCs again and record each with `results.py record-manual`;
   re-run R1 automated checks (an advisory covered by an `Accepted` ADR is no finding, as in `wf-wi-review`); re-run R4/R5 only if fixes touched UI and R8 only if they
   touched security surfaces. New issues → `wf.py add-finding` with `"source": "Rejudge-N"`.
5. **Verdict** (open = `Open` or `Fixed`) — record it with `evidence.py record-review --wi <WI> --implementer "…"
   --reviewer "<this reviewer>" --fixer "<who fixed>" --verdict "Verified|Changes Requested" --dim R1="…" …`
   with one `--dim` per dimension this round ran (the others keep the review's result; one that was never run
   must run now). `Blocked` is recorded as Changes Requested:
   - no open Blocker/Major → `Verified`;
   - open Blocker/Major and N < max → `Changes Requested`;
   - open Blocker/Major and N ≥ max → `Blocked`; escalate to the user with a root-cause summary
     (usually a spec gap → re-run `wf-wi-plan <WI>` for that part).
   `wf.py add-round --wi <WI> --type Rejudge-N --by wf-wi-rejudge --verdict "<verdict> @<short HEAD sha>"`
   then `wf.py set-status <WI> "<verdict>" --by wf-wi-rejudge --note "round N: B<n> M<n> m<n>"`.
6. **Close-Out**. Next: `wf-wi-human-review`, `wf-wi-fix`, or the escalation action.
