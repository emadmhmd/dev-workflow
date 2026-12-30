# Methodology — AI-Assisted Spec-Driven + Test-Driven Workflow
> Kit version 1.3.0 · Fixed document (changes only via kit upgrade) · Source: dev-workflow plugin

This is the workflow every human and AI agent follows in this project. Rules live in `.wf/rules/`,
roles in `.wf/roles/`, templates in `.wf/templates/`, checklists in `.wf/checklists/`, and the
deterministic helper in `.wf/scripts/wf.py`.

## 1. Principles
| # | Principle | In practice |
|---|---|---|
| P1 | Spec-Driven | No code for a Work Item (WI) until its spec folder passes the Definition of Ready. |
| P2 | Test-Driven | Tests are written from the spec's test cases before implementation (Red → Green → Refactor). |
| P3 | Secure & non-functional by design | Every PRD has an NFR section and a light threat model derived from the NFRD. |
| P4 | Small working memory | Each WI ships a `context.md` listing exactly what to load. No agent loads all of `docs/`. |
| P5 | Any-agent implementable | A spec is complete enough that a mid-level agent implements it without questions. |
| P6 | Separation of duties | The reviewer is never the implementer's agent or context. |
| P7 | Single source of truth | One `implementation-plan.md` is plan + tracker; the xlsx is generated on demand. |
| P8 | Traceability | FR → WI → task → AC → TC → test → code → finding, linked by ID. |
| P9 | Docs never drift | Every command ends with the same Close-Out (ADRs, docs, registers, tracker). |
| P10 | Continuous improvement | Recurring findings become *Lessons* in conventions at finalize. |
| P11 | Human in the loop | Nothing is `Done` without explicit human approval. |
| P12 | Portable | Works with any AI coding tool: Agent Skills + AGENTS.md + `.wf/` kit committed in the repo. |

## 2. Workflow at a glance
```
PROJECT LEVEL (once)
  [0] wf-setup ──► [1] wf-project-plan ──► [2] wf-impl-plan
WORK ITEM LEVEL (per WI; specs may be written ahead — CR1)
  [3] wf-wi-plan ─► DoR ─► [4] wf-wi-implement (dependency gate) ─► [5] wf-wi-review
        ┌──── open Blocker/Major? ──────────────────────────────────────┤
        ▼ yes                                                           │ no
  [6] wf-wi-fix ─► [7] wf-wi-rejudge ── still open (≤ max rounds) ─► [6] │
                         │ > max rounds → Blocked, escalate             │
                         └──────────────── clean ───────────────────────┤
                                                                         ▼
                                              [8] wf-wi-human-review (approve / reject)
                                                                         ▼
                                              [9] wf-wi-finalize ─► DoD ─► Done (direct merge)
PROJECT LEVEL (before release)
  [10] wf-project-review (heavy audit + readiness + runbook dry-run) ─► Go / No-Go
Utilities: wf-status · wf-adr · wf-tracker (xlsx on demand)
```

| # | Command | Level | Main output | Status after |
|---|---|---|---|---|
| 0 | `wf-setup` | Project | Workflow initialised inside the cloned boilerplate | — |
| 1 | `wf-project-plan` | Project | Overview, FRD, SDD, Design Direction, AGENTS.md | — |
| 2 | `wf-impl-plan` | Project | `implementation-plan.md` | all WIs `Planned` |
| 3 | `wf-wi-plan` | WI | Spec folder (context, PRD, tasks, test cases) | `Specified` |
| 4 | `wf-wi-implement` | WI | Code + tests on `wi/<WI-ID>` | `Implemented` |
| 5 | `wf-wi-review` | WI | `findings.md` (Source = Review) | `Changes Requested` / `Verified` |
| 6 | `wf-wi-fix` | WI | Fixes mapped to finding IDs | `Fixed` |
| 7 | `wf-wi-rejudge` | WI | Same `findings.md` (Source = Rejudge-N) | `Verified` / `Changes Requested` / `Blocked` |
| 8 | `wf-wi-human-review` | WI | `human-review.md` + verdict | `Human Approved` / `Changes Requested` |
| 9 | `wf-wi-finalize` | WI | Merge to main, CHANGELOG, docs, lessons | `Done` |
| 10 | `wf-project-review` | Project | `docs/reviews/project-review-<date>.md` | Go / No-Go |

## 3. Project structure
```
<project-root>/
├── client/ server/ e2e/ …            # from the boilerplate
├── AGENTS.md                         # canonical agent instructions (all tools)
├── CLAUDE.md                         # "@AGENTS.md" (+ Claude-only notes)
├── CHANGELOG.md
├── .wf/                              # workflow kit (committed): config, rules, roles, templates, checklists, scripts
├── .agents/skills/wf-*/              # (optional) vendored skills so any teammate/tool has the commands
└── docs/
    ├── 00-registers/   doc-register.md · code-register.md · decision-log.md
    ├── 01-methodology/ methodology.md · runbook.md · compare-approach.md · readiness-check.md   (FIXED)
    ├── 02-brainstorm/  inbox for new inputs · brand/ · ui-inspiration/ · archive/IN-<nnn>-<slug>/ (already planned)
    ├── 03-product/     project-overview.md · frd.md · design-direction.md · implementation-plan.md · automation-test-cases.md · brand/
    │                   (implementation-tracker.xlsx — generated on demand, git-ignored)
    ├── 04-tech-specs/  sad.md · nfrd.md · conventions/ (FIXED) · sdd.md · adr/
    ├── specs/<WI-ID>/  context.md · prd.md · tasks.md · test-cases.md · findings.md · human-review.md · evidence/
    └── reviews/        project-review-<date>.md · threat-model-<date>.md
```

## 4. Documents
Fixed vs variable documents and the ADR rule: `.wf/rules/docs-policy.md`.

**Scope changes.** Drop the new inputs in `docs/02-brainstorm/`, run `wf-project-plan` (updates the documents, archives
the inputs), then `wf-impl-plan --replan` (updates the plan). Rules: `.wf/rules/lifecycle.md` § Scope changes.

## 5. IDs & traceability
`.wf/rules/id-scheme.md`.

## 6. Status lifecycle & gates
`.wf/rules/lifecycle.md` (statuses, allowed transitions, DoR, dependency gate, DoD).
**Change in v1.0 (CR1):** the DoR no longer requires dependency WIs to be `Done`; WIs can be specified
ahead. The dependency check moved to the start of `wf-wi-implement`.

## 7. Implementation plan (= plan + tracker)
One Markdown file, `docs/03-product/implementation-plan.md` (format in its template). Agents change
statuses only via `wf.py set-status | task-status | sync`. The xlsx view is produced on demand with
`wf-tracker` (D4) — it is never regenerated automatically.

Ordering algorithm used by `wf-impl-plan`:
1. **Backlog** — every FR → ≥ 1 task; add enabling tasks (scaffolding, auth, CI, seed data).
2. **Relate** — tag tasks with module and FRs.
3. **Dependencies** — data → API → UI; shared/core → features; reject cycles.
4. **Vertical slices** — each WI delivers something testable end to end.
5. **Priority** — MoSCoW; Must first within dependency constraints.
6. **Group** — topological order, cluster by module (one module, max two); 3–8 tasks per WI.
7. **Validate** — no WI depends on a later WI; every FR covered; context budget ≤ ~5 docs
   (`wf.py validate` checks the mechanical parts).

## 8. Findings (CR3)
One file per WI — `docs/specs/<WI-ID>/findings.md` — collects review, every rejudge round and the
human review. Each finding carries a **Source** flag (`Review`, `Rejudge-1`, `Rejudge-2`, …, `Human`).
Rules: `.wf/rules/findings.md`; severity and loop limits: `.wf/rules/severity.md`.

## 9. Roles (sub-agents)
`.wf/roles/*.md`, delegation on any platform and per-mission model choice (D8): `.wf/rules/delegation.md`.

| Role | Writes code? |
|---|---|
| doc-writer | No (docs) |
| tester | Tests only |
| frontend-dev / backend-dev | Yes (client / server) |
| frontend-reviewer / backend-reviewer | No (findings) |
| ui-judge | Only trivial logged polish |
| pen-tester | No (findings + local scratch scripts) |

## 10. Review dimensions
| # | Dimension | Role |
|---|---|---|
| R1 | Automated quality: lint, format, types, static analysis, dependency audit, coverage | orchestrator |
| R2 | Spec conformance | FE/BE reviewer |
| R3 | Code quality & standards | FE/BE reviewer |
| R4 | UI/UX fidelity | ui-judge |
| R5 | Non-functional: a11y, SEO, performance | ui-judge + tester |
| R6 | Manual-style test execution (browser + API) | tester |
| R7 | Automation regression (full `e2e/`) | tester |
| R8 | Light security | pen-tester |

## 11. Git (D6)
Branch per WI (`wi/<WI-ID>`), Conventional Commits with task IDs, **direct merge** into the main branch at
finalize (squash by default — `config.json → git`). Nothing is pushed unless the user asks.

## 12. Portability (CR4)
- Commands are **Agent Skills** (`SKILL.md`), the open format read by Claude Code, Codex, Cursor,
  Gemini CLI, GitHub Copilot, OpenCode and others.
- All rules/roles/templates/scripts live in `.wf/` inside the repo, so a teammate who clones the repo
  has the full workflow even without installing anything; `AGENTS.md` tells any agent how to run it.
- Claude Code gets extras via the plugin (sub-agents, hooks, MCP config); every extra has a
  tool-agnostic equivalent (`.wf/roles`, `wf.py githooks`, `.wf/MCP-SETUP.md`).

## 13. MCP servers
| MCP | Used for | Fallback when absent |
|---|---|---|
| Context7 | Current library/framework docs during implement/fix | Official docs on the web |
| Playwright | Manual-style test execution, screenshots, UI judging, a11y scans | Playwright CLI scripts |
| GitHub (optional) | Issues/PRs | `gh` CLI |
| DB (optional) | Inspect schema/data in review | DB CLI |
Setup per tool: `.wf/MCP-SETUP.md`.
