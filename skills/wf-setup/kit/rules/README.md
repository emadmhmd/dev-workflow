# .wf/rules — shared workflow rules

Every `wf-*` skill reads the rules it needs from here. They are tool-agnostic: any AI
coding agent (Claude Code, Codex, Cursor, Gemini CLI, Copilot, OpenCode, ...) can follow them.

| File | Read by | Purpose |
|---|---|---|
| `conventions-for-agents.md` | every skill | How to run scripts, ask questions, write files |
| `wi-preamble.md` | every WI skill | Start-of-run checks for a Work Item |
| `close-out.md` | every skill | End-of-run steps (ADRs, docs, registers, tracker, summary) |
| `delegation.md` | skills that use sub-agents | How to delegate to roles on any platform + model selection |
| `id-scheme.md` | all | IDs and naming (traceability) |
| `lifecycle.md` | all | WI statuses, allowed transitions, gates |
| `severity.md` | review / fix / rejudge / human review | Severity scale and review-loop rules |
| `findings.md` | review / fix / rejudge / human review / finalize | The single findings file per WI |
| `evidence.md` | review / fix / rejudge / human review / finalize | Proof records: how to write them, when they are valid |
| `docs-policy.md` | all | Fixed vs variable docs, ADR rule, registers |
