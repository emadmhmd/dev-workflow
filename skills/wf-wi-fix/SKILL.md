---
name: wf-wi-fix
description: Step 6 of the dev-workflow. Fixes the open findings of a Work Item in severity order — reproduce, capture with a failing test, fix the root cause, go green — updating each finding in the WI's findings.md, then runs the full self-check and sets the WI to Fixed. Use when the user says "wf-wi-fix WI-nn" or after a review/rejudge requested changes.
metadata:
  version: 1.3.0
  usage: "wf-wi-fix <WI-ID> [--include-minor] [--models \"…\"]"
---

# wf-wi-fix — Step 6: fix findings

> **Kit check:** this skill belongs to kit 1.3.0. If `.wf/VERSION` differs, tell the user and stop before changing
> anything: an older project needs `wf-setup --upgrade`, an older plugin needs a plugin update. If a WI is between
> `In Review` and `Human Approved`, they may finish it first; then use the commands as the project's own `.wf/rules/`
> describe them.

**Entry status:** `Changes Requested`.
Read: `.wf/rules/wi-preamble.md` (run it), `.wf/rules/findings.md`, `.wf/rules/severity.md`,
`.wf/rules/delegation.md`. Roles: `backend-dev`, `frontend-dev`, `tester`.

## Procedure
1. **Preamble** (branch `wi/<WI>`). Fix round **N** = number of `Rejudge-*` rounds in findings.md + 1;
   label fixes `Fix-N`.
2. **Load open findings** from `findings.md` with status `Open`: Blocker → Major → (Minor/Nit only with
   `--include-minor`). Also read human-raised findings (Source = Human).
3. **For each finding** (delegate to the owning developer; tester for test gaps):
   a. **Reproduce** using the evidence. Cannot reproduce → note it; do not mark Fixed blindly.
   b. **Capture**: write/adjust a test that fails because of the defect (reference the finding ID and
      TC ID in the test name/comment).
   c. **Fix the root cause**, not the symptom; check sibling code for the same defect.
   d. Test green → commit `fix(<module>): <summary> [RV-WInn-nnn]` →
      `wf.py update-finding <ID> --status Fixed --by Fix-N --note "<what changed>, test <name>, <sha>"`.
      **Debug journal** (method, not flailing): `python .wf/scripts/evidence.py record-fix --wi <WI>
      --finding <ID> --hypothesis "<what you believed was wrong>" --test "<the failing test that
      proved it>" --result "<outcome>"` — every fix is hypothesis → test → result.
   e. **Disputed** (finding wrong or not worth it) → `wf.py update-finding <ID> --status "Won't Fix?"
      --by Fix-N --note "<justification>"` — the human decides at human review.
   f. **New tests are always allowed. Changing an existing one is authorized, never silent**: after the
      change, run `python .wf/scripts/evidence.py allow-tamper --wi <WI> --path <test file> --finding <ID>
      --note "<why the test itself had to change>"`. It covers that version of the file only; run it
      again after another change, or the DoD gate fails.
4. **Self-check** — `python .wf/scripts/wf.py check`, E2E suite, `wf.py trace <WI> --code`. All green.
   Never weaken or delete a test to get there.
5. `wf.py set-status <WI> Fixed --by wf-wi-fix --note "Fix-N: <n> fixed, <n> disputed"`.
6. **Close-Out**. Next: `wf-wi-rejudge <WI>` — in a fresh session/context (never the fixer).
