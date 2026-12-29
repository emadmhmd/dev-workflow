# AGENTS.md — {{PROJECT_NAME}} ({{PROJECT_CODE}})

Canonical instructions for every AI coding agent working in this repository (Claude Code, Codex,
Cursor, Gemini CLI, GitHub Copilot, OpenCode, …). Tool-specific files (CLAUDE.md, GEMINI.md, …)
only point here.

## Project
{{ONE_PARAGRAPH_PRODUCT_SUMMARY}}

## Stack
{{STACK_SUMMARY}}  — full architecture: `docs/04-tech-specs/sad.md`.

## Commands (from `docs/01-methodology/runbook.md`)
| Purpose | Command |
|---|---|
| Install | `{{CMD_INSTALL}}` |
| Run (dev) | `{{CMD_RUN}}` |
| Lint | `{{CMD_LINT}}` |
| Format | `{{CMD_FORMAT}}` |
| Type-check | `{{CMD_TYPECHECK}}` |
| Unit tests | `{{CMD_TEST_UNIT}}` |
| Integration tests | `{{CMD_TEST_INTEGRATION}}` |
| E2E tests | `{{CMD_TEST_E2E}}` |
| Build | `{{CMD_BUILD}}` |

## How we work — spec-driven + test-driven workflow
This project uses the **dev-workflow** (kit in `.wf/`, methodology in
`docs/01-methodology/methodology.md`). Rules every agent must follow:

1. **No code without a spec.** Code for a Work Item (WI) is written only when its status is
   `Specified` or later and its spec folder `docs/specs/<WI-ID>/` exists.
2. **Tests first.** Write failing tests from `test-cases.md` before implementation (Red → Green → Refactor).
   Never weaken, skip or delete a test to make it pass.
3. **Small context.** For a WI, load `docs/specs/<WI-ID>/context.md` and only the docs it lists.
4. **Single source of truth.** `docs/03-product/implementation-plan.md` is plan + tracker.
   Change statuses only with `python .wf/scripts/wf.py set-status|task-status|sync`.
5. **Fixed docs** (`docs/01-methodology/*`, `docs/04-tech-specs/sad.md`, `nfrd.md`, conventions rules)
   change only through an accepted ADR (`docs/04-tech-specs/adr/`).
6. **No new dependency without an ADR.**
7. **Separation of duties.** Whoever implemented a WI never reviews it; reviews run in a fresh context.
8. **Traceability.** Use the IDs in `.wf/rules/id-scheme.md`; commits look like
   `feat(auth): login form [WI-03.T02]`; tests carry their `TC-` ID.
9. **Human in the loop.** Nothing becomes `Done` without recorded human approval.
10. **Close-out.** Every workflow command ends with `.wf/rules/close-out.md`.
11. **Human-invoked, never agent-chained (assistant rule).** The `wf-*` skills are invoked BY
    the human (or by the orchestrator following an explicit human instruction) — one step per
    invocation. NEVER auto-trigger the next workflow step: the moment `wf-wi-implement` chains
    into `wf-wi-review` which chains into review prep, the human is managing an assembly line
    instead of engineering. Each skill ENDS by *suggesting* the next command — it does not run it.
12. **Decisions leave a why.** Any non-obvious choice made on the human's behalf is recorded:
    `python .wf/scripts/decisions.py record --wi <WI> --question "<q>" --options "a|b" --chosen <c>
    --rationale "<why>" --by <skill>`. When the **human** made the choice, also in answer to your question,
    add `--human` and put their name in `--by`. Run `wf-status` to see the brief: what was decided, and
    which agent-made decisions NEEDS YOU. The workflow assists; it does not replace.

## Workflow commands
Commands are Agent Skills named `wf-*`. If your tool supports skills they are invoked as
`/wf-…` or `$wf-…`. If it does not, when the user says e.g. "wf-wi-plan WI-03", open
`.agents/skills/wf-wi-plan/SKILL.md` (or the installed skill of that name) and follow it exactly.

| Step | Command | Purpose |
|---|---|---|
| 0 | `wf-setup` | Initialise the workflow inside a cloned boilerplate |
| 1 | `wf-project-plan` | Overview, FRD, SDD, design direction |
| 2 | `wf-impl-plan` | Implementation plan (= tracker) |
| 3 | `wf-wi-plan <WI>` | Spec folder; DoR |
| 4 | `wf-wi-implement <WI>` | TDD implementation |
| 5 | `wf-wi-review <WI>` | Multi-dimension review → findings.md |
| 6 | `wf-wi-fix <WI>` | Fix open findings |
| 7 | `wf-wi-rejudge <WI>` | Verify fixes (same findings.md) |
| 8 | `wf-wi-human-review <WI>` | Human review pack; add `--done` after filling it in |
| 9 | `wf-wi-finalize <WI>` | DoD, merge, docs, lessons |
| 10 | `wf-project-review` | Release audit, Go / No-Go |
| – | `wf-status`, `wf-adr`, `wf-tracker` | Status, decision record, xlsx tracker on demand |

## Conventions
`docs/04-tech-specs/conventions/` — fe.md, be.md, db.md, api.md, git.md (read the *Lessons* sections).

## Critical lessons
<!-- wf-wi-finalize appends critical, recurring lessons here -->
