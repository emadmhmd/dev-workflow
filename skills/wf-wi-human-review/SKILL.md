---
name: wf-wi-human-review
description: Step 8 of the dev-workflow. Prepares a human review pack for a Verified Work Item — what was built, acceptance-criteria checklist with evidence, run commands, click-path demo script, screenshots, open minor findings, Won't Fix decisions and ADRs — then records the human's Approve / Request-changes verdict. Use when the user says "wf-wi-human-review WI-nn".
metadata:
  version: 1.2.0
  usage: "wf-wi-human-review <WI-ID>"
---

# wf-wi-human-review — Step 8: human approval (P11)

**Entry status:** `Verified`. No sub-agents; this skill prepares material for the human and records
their decision. Read: `.wf/rules/wi-preamble.md` (run it), `.wf/rules/findings.md`.

## Procedure
1. **Preamble** (branch `wi/<WI>`).
2. **Review pack** → `docs/specs/<WI>/human-review.md` from `.wf/templates/human-review.tmpl.md`:
   - what was built (1 paragraph, user language);
   - AC checklist with the evidence of each (test names, R6 results);
   - how to run it (runbook commands, URL, seed users per role);
   - a **demo script** — numbered click-path covering every AC, incl. one negative path;
   - screenshots via Playwright MCP (or a Playwright script) of each screen/state → `docs/specs/<WI>/evidence/human/`;
   - open Minor/Nit findings (they become backlog at finalize unless the human says otherwise);
   - `Won't Fix?` findings with the fixer's justification and the rejudge opinion;
   - ADRs made in this WI.
3. **Ask for the verdict** (one message, clear options):
   - **Comprehension first**: the human answers the § 8 questions (Q-WI-n: core mechanism,
     rejected alternative, risk surface) IN THEIR OWN WORDS before any Approve. An approver who
     cannot state the mechanism was never a reviewer — record their answers in the pack.
   - **Approve** — plus a decision per `Won't Fix?` item (approve → `Won't Fix`; reject → `Open`)
     and optionally which Minor findings must be fixed now. Each Won't Fix verdict is a judgment
     sample: `python .wf/scripts/decisions.py wont-fix --wi <WI> --finding <ID> --verdict
     <approved|rejected> --note "<their words>"` (the kit learns the human's bar over time).
   - **Request changes** — the human's notes; for each, agree the severity with them.
   Never assume approval; wait for the human's explicit answer.
4. **Record**
   - Copy the human's own answers into § 8, then `python .wf/scripts/evidence.py record-approval --wi <WI>
     --reviewer "<their name>" --decision approve|request-changes --notes "<their words>"`. It fills
     § Verdict with the date and the reviewed revision; never type a hash, and never answer § 8 for them.
     If it refuses because `review.json` is missing or out of date, the code was not reviewed as it is now:
     stop and tell the user to have it reviewed again.
     `set-status "Human Approved"` needs this record.
   - `Won't Fix?` decisions → `wf.py update-finding <ID> --status "Won't Fix"|Open --by Human --note "…"`.
   - Each change request → `wf.py add-finding` with `"source": "Human"`, `"dimension": "HUMAN"`.
   - `wf.py add-round --wi <WI> --type Human --by "<reviewer>" --verdict "<Approve|Request changes>"`.
   - Approve **and** no open Blocker/Major → `wf.py set-status <WI> "Human Approved" --by wf-wi-human-review`.
     Otherwise → `wf.py set-status <WI> "Changes Requested" --by wf-wi-human-review --note "<summary>"`.
5. **Close-Out**. Next: `wf-wi-finalize <WI>` or `wf-wi-fix <WI>`.
