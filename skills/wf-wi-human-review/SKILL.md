---
name: wf-wi-human-review
description: Step 8 of the dev-workflow. Prepares a human review pack for a Verified Work Item — what was built, acceptance-criteria checklist with evidence, run commands, click-path demo script, screenshots, open minor findings, Won't Fix decisions and ADRs — then records the human's Approve / Request-changes verdict. With --done it reads the pack the human filled in, lists every gap at once and records it after one confirmation. Use when the user says "wf-wi-human-review WI-nn", or that they finished editing human-review.md.
metadata:
  version: 1.3.0
  usage: "wf-wi-human-review <WI-ID> [--done]"
---

# wf-wi-human-review — Step 8: human approval (P11)

> **Kit check:** this skill belongs to kit 1.3.0. If `.wf/VERSION` differs, tell the user and stop before changing
> anything: an older project needs `wf-setup --upgrade`, an older plugin needs a plugin update. If a WI is between
> `In Review` and `Human Approved`, they may finish it first; then use the commands as the project's own `.wf/rules/`
> describe them.

**Entry status:** `Verified`. No sub-agents; this skill prepares material for the human and records
their decision. Read: `.wf/rules/wi-preamble.md` (run it), `.wf/rules/findings.md`.

## Which part to run
- `<WI>` and no `human-review.md` → steps 1–3: prepare the pack.
- `<WI> --done`, or the user says they finished editing the file → step 1, then 4–6: check and record it.
- `<WI>` and the pack already exists → **never rebuild it over the human's text**. If they have written in
  § 6, § 8 or § 9, suggest `--done`. If the code was reviewed again since, refresh §§ 1–5 and 7 only and say so.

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
3. **Explain, then hand over** — in the chat, in plain words and ≤ 15 lines: how the change works, which
   alternatives the ADRs and the PRD name, and what it touches that could break. Then ask the human to fill in the
   file and run `wf-wi-human-review <WI> --done`; answering in the chat is fine too (you copy their words in). They need to provide:
   - **Comprehension first**: the human answers the § 8 questions (Q-WI-n: core mechanism,
     rejected alternative, risk surface) IN THEIR OWN WORDS before any Approve. An approver who
     cannot state the mechanism was never a reviewer — record their answers in the pack.
   - **Approve** — plus a decision per `Won't Fix?` item (approve → `Won't Fix`; reject → `Open`)
     and optionally which Minor findings must be fixed now. Each Won't Fix verdict is a judgment
     sample: `python .wf/scripts/decisions.py wont-fix --wi <WI> --finding <ID> --verdict
     <approved|rejected> --note "<their words>"` (the kit learns the human's bar over time).
   - **Request changes** — the human's notes on what has to change.
   Never assume approval. Go to Close-Out; the status stays `Verified`.
4. **Check everything in one pass** (`--done`) — read the file from disk again, then run
   `python .wf/scripts/evidence.py check-approval --wi <WI>`. Add what a script can't see: an answer that is only
   the pointer you gave or doesn't fit the change, or notes that contradict the decision or an ADR. Send **one**
   message with every problem, quoting their text and saying what is needed. Don't fix their text, don't write
   an answer for them, and don't hold back a problem for the next round. A brief answer is their call: mention it
   once, then accept it.
5. **Confirm** — no problems left → show what will be recorded: decision, name, notes, the § 8 answers, each Won't
   Fix decision and, for change requests, each finding with a proposed severity. Ask for one "yes". `Decision: Approve`
   in the file and running `--done` are not that yes. Record nothing before it.
6. **Record**
   - Answers given in the chat: copy them into § 8 word for word. Then `python .wf/scripts/evidence.py record-approval --wi <WI>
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
7. **Close-Out**. Next: `wf-wi-finalize <WI>` or `wf-wi-fix <WI>`.
