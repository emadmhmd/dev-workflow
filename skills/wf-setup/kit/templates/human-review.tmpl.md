# Human Review — {{WI_ID}} — {{TITLE}}
> Prepared: {{DATE}} · Branch: wi/{{WI_ID}} · Review rounds: {{N}}
>
> **For the reviewer:** fill in § 6 (your decisions), § 8 (your answers) and § 9 (decision, name, notes), save,
> then run `wf-wi-human-review {{WI_ID}} --done`.

## 1. What was built
{{One paragraph.}}

## 2. Acceptance criteria
| AC | Given / When / Then (short) | Evidence | ✔ |
|---|---|---|---|

## 3. How to run it
```
{{commands from runbook}}
```

## 4. Demo script (click-path)
1. …

## 5. Screenshots
| Screen / state | Path |
|---|---|

## 6. Items needing your decision
### Won't Fix proposals
| Finding | Reason given | Your decision (approve / reject) |
|---|---|---|
### Open Minor / Nit findings (will become backlog at finalize unless you say otherwise)
| Finding | Title |
|---|---|

## 7. ADRs made in this WI
| ADR | Title |
|---|---|

## 8. Comprehension (answer before approving — P11 means understanding, not clicking)
- **Q-WI{{N}}-1:** Why was this built this way — the core mechanism in one sentence?
  - *A:*
- **Q-WI{{N}}-2:** Name one alternative that was considered and rejected.
  - *A:*
- **Q-WI{{N}}-3:** What does this change touch that could break elsewhere (risk surface)?
  - *A:*

## 9. Verdict
<!-- Decision: write Approve or Request changes. Date and Revision are filled in when it is recorded. -->
- **Decision:** Pending
- **Reviewer:** {{name}}
- **Date:** {{date}}
- **Revision:** {{filled by record-approval}}
- **Notes:**
- **New findings raised:** {{RV IDs}}
