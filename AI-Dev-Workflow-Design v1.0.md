# AI-Assisted Software Development Workflow — Design Specification

> Version 0.1 (draft for review) · Status: **Awaiting approval before build**
> Purpose: a complete, reusable, spec-driven + test-driven workflow, packaged as a private Claude Code plugin (skills + sub-agents + templates + hooks), with no dependency on external skills — only on MCP servers.

---

## Table of Contents

1. [Principles](#1-principles)
2. [Workflow at a Glance](#2-workflow-at-a-glance)
3. [Project Structure](#3-project-structure)
4. [Fixed vs Variable Documents](#4-fixed-vs-variable-documents)
5. [ID & Naming Scheme (Traceability)](#5-id--naming-scheme-traceability)
6. [Status Lifecycle & Quality Gates](#6-status-lifecycle--quality-gates)
7. [Implementation Plan (= Plan + Tracker)](#7-implementation-plan--plan--tracker)
8. [Skills — Detailed Specification](#8-skills--detailed-specification)
9. [Review Loop Rules](#9-review-loop-rules)
10. [Sub-Agents](#10-sub-agents)
11. [Templates](#11-templates)
12. [Hooks, MCPs & Automation](#12-hooks-mcps--automation)
13. [Plugin Packaging](#13-plugin-packaging)
14. [Adapting External Skills](#14-adapting-external-skills)
15. [Testing the Workflow](#15-testing-the-workflow)
16. [Open Decisions](#16-open-decisions)

---

## 1. Principles

| # | Principle | What it means in practice |
|---|---|---|
| P1 | **Spec-Driven** | No code is written for a Work Item (WI) until its spec folder passes the Definition of Ready. |
| P2 | **Test-Driven** | Tests are written from the spec's test cases *before* implementation (Red → Green → Refactor). |
| P3 | **Secure & Non-Functional by Design** | Every PRD has a threat model section and an NFR section derived from the fixed NFRD. |
| P4 | **Small Working Memory** | Each WI is scoped to one module/feature and ships a `context.md` listing exactly what to load. No agent loads the whole `docs/`. |
| P5 | **Any-Agent Implementable** | A WI spec must be complete enough that a mid-level agent can implement it without asking questions. |
| P6 | **Separation of Duties** | The agent that reviews is never the agent (or context) that implemented. |
| P7 | **Single Source of Truth** | One `implementation-plan.md` is plan + tracker. Everything else is generated from it. |
| P8 | **Traceability** | Every requirement → WI → task → test case → code → finding is linked by ID. |
| P9 | **Docs Never Drift** | Every skill ends with the same *Close-Out* step: ADRs, doc updates, Doc Register, tracker. |
| P10 | **Continuous Improvement** | Recurring review findings are promoted into Conventions at Finalize. |
| P11 | **Human in the Loop** | Nothing is marked *Done* without explicit human approval. |

---

## 2. Workflow at a Glance

```
PROJECT LEVEL (once per project)
  [0] /wf-setup  ──►  [1] /wf-project-plan  ──►  [2] /wf-impl-plan
                                                        │
WORK ITEM LEVEL (repeat per WI, in plan order)          ▼
  [3] /wf-wi-plan ──► DoR gate ──► [4] /wf-wi-implement ──► [5] /wf-wi-review
                                                                  │
                         ┌──── findings Blocker/Major? ───────────┤
                         ▼ yes                                    │ no
                  [6] /wf-wi-fix ──► [7] /wf-wi-rejudge ──────────┤
                         ▲               │ still open (≤3 rounds) │
                         └───────────────┘   >3 rounds → escalate │
                                                                  ▼
                                   [8] /wf-wi-human-review (you approve / reject)
                                                                  │
                                                                  ▼
                                   [9] /wf-wi-finalize ──► DoD gate ──► Done
                                                                  │
PROJECT LEVEL (before release)                                    ▼
  [10] /wf-project-review  (heavy audit + readiness check + runbook dry-run)

Utility: /wf-status  (show tracker, next WI, blockers)   /wf-adr  (record a decision any time)
```

| # | Skill | Level | Main Output | Status after |
|---|---|---|---|---|
| 0 | `/wf-setup` | Project | Scaffolded repo from boilerplate | — |
| 1 | `/wf-project-plan` | Project | Overview, FRD, SDD, Design Direction, AGENTS.md | — |
| 2 | `/wf-impl-plan` | Project | `implementation-plan.md` (+ xlsx view) | All WIs `Planned` |
| 3 | `/wf-wi-plan` | WI | Spec folder (PRD, test cases, context pack, tasks) | `Specified` |
| 4 | `/wf-wi-implement` | WI | Source code + tests | `Implemented` |
| 5 | `/wf-wi-review` | WI | `review-report.md` | `In Review` → `Changes Requested` or `Verified` |
| 6 | `/wf-wi-fix` | WI | Fixes mapped to finding IDs | `Fixed` |
| 7 | `/wf-wi-rejudge` | WI | `findings.md (updated, same file).md` | `Verified` or `Changes Requested` |
| 8 | `/wf-wi-human-review` | WI | `human-review.md` checklist + your verdict | `Human Approved` |
| 9 | `/wf-wi-finalize` | WI | Commit/PR, changelog, docs, lessons | `Done` |
| 10 | `/wf-project-review` | Project | `project-review-report.md` | Release ready / not |

---

## 3. Project Structure

```
<project-root>/
├── client/                         # Frontend (from boilerplate)
├── server/                         # Backend (from boilerplate)
├── e2e/                            # Playwright automation suite (happy paths)
├── docker-compose.yml, Dockerfile(s), .env.example, Makefile ...
├── AGENTS.md                       # Canonical agent instructions (tool-agnostic)
├── CLAUDE.md                       # One line: @AGENTS.md (+ Claude-only notes)
├── CHANGELOG.md
└── docs/
    ├── 00-registers/
    │   ├── doc-register.md         # Index of every doc: path, owner, version, status
    │   ├── code-register.md        # Modules/components → path → owner WI
    │   └── decision-log.md         # One-line index of all ADRs
    ├── 01-methodology/             # FIXED (from boilerplate)
    │   ├── methodology.md          # This workflow
    │   ├── runbook.md              # Run/build/test/deploy commands
    │   ├── compare-approach.md     # Decision factors for choosing solutions
    │   └── readiness-check.md      # DoR / DoD / Release checklists
    ├── 02-brainstorm/              # Inbox for new inputs: notes, sheets, diagrams
    │   ├── brand/                  # Own logo, colours, fonts (rules)
    │   ├── ui-inspiration/         # Screenshots of other websites (ideas)
    │   └── archive/IN-001-initial/ # Inputs already planned + intake.md
    ├── 03-product/
    │   ├── project-overview.md
    │   ├── frd.md                  # Functional reqs, roles matrix, attribute validation
    │   ├── design-direction.md     # UI/UX direction, tokens, tone, references
    │   ├── brand/                  # Permanent home of the brand files
    │   ├── implementation-plan.md  # PLAN + TRACKER (single source of truth)
    │   ├── implementation-tracker.xlsx  # GENERATED view — never edited by hand
    │   └── automation-test-cases.md     # Aggregated happy-path E2E scenarios
    ├── 04-tech-specs/
    │   ├── sad.md                  # FIXED: stack, layers, boundaries, versions, API style
    │   ├── nfrd.md                 # FIXED: security, perf, a11y, SEO, compliance
    │   ├── conventions/            # FIXED (+ lessons appended): fe.md, be.md, db.md, git.md, api.md
    │   ├── sdd.md                  # VARIABLE: ERD, UML, data flows for this project
    │   └── adr/
    │       └── ADR-0001-<slug>.md
    ├── specs/
    │   └── WI-03-auth-login/       # One folder per Work Item
    │       ├── context.md          # Context pack: what to load (and what NOT to)
    │       ├── prd.md
    │       ├── tasks.md
    │       ├── test-cases.md
    │       ├── threat-model.md     # (light) — may be a PRD section for small WIs
    │       ├── review-report.md
    │       ├── findings.md (same file).md
    │       └── human-review.md
    └── 06-reviews/
        └── project-review-<date>.md
```

---

## 4. Fixed vs Variable Documents

| Document | Type | Source | Changed by |
|---|---|---|---|
| Doc Register | Fixed structure, auto-updated rows | Boilerplate | Every skill's Close-Out |
| Runbook | Fixed | Boilerplate | Only via ADR |
| Compare Approach | Fixed | Boilerplate | Rarely, manually |
| Readiness Check | Fixed | Boilerplate | Rarely, manually |
| Methodology | Fixed | Plugin | Plugin version bump |
| SAD | Fixed | Boilerplate | Only via ADR (deviation recorded) |
| NFRD | Fixed | Boilerplate | Project-specific additions via ADR |
| Conventions | Fixed + appended lessons | Boilerplate | `/wf-wi-finalize` (lessons section only) |
| Project Overview, FRD, SDD, Design Direction | Variable | Template | `/wf-project-plan`, updates by later skills |
| Implementation Plan | Variable | Template | `/wf-impl-plan`, status by every WI skill |
| Spec folders | Variable | Templates | WI skills |
| ADRs | Variable | Template | Any skill (Close-Out) or `/wf-adr` |

**Rule:** a project never silently deviates from a fixed doc. Deviation = ADR with status `Accepted` + a "Project Overrides" note in the doc register.

---

## 5. ID & Naming Scheme (Traceability)

| Artifact | Format | Example |
|---|---|---|
| Project code | 3–5 uppercase letters | `CRM` |
| Module | Uppercase short name | `AUTH`, `BILL`, `USER` |
| Functional requirement | `FR-<MOD>-<nnn>` | `FR-AUTH-001` |
| Non-functional requirement | `NFR-<CAT>-<nnn>` | `NFR-SEC-004` |
| Role | `ROLE-<name>` | `ROLE-ADMIN` |
| Sprint / Work Item | `WI-<nn>-<kebab-slug>` | `WI-03-auth-login` |
| Task / User story | `WI-<nn>.T<nn>` | `WI-03.T02` |
| Test case | `TC-WI<nn>-<nnn>` | `TC-WI03-014` |
| E2E (automation) case | `E2E-<nnn>` | `E2E-007` |
| Review finding | `RV-WI<nn>-<nnn>` | `RV-WI03-005` |
| Project review finding | `PR-<nnn>` | `PR-012` |
| ADR | `ADR-<nnnn>-<kebab-slug>` | `ADR-0007-jwt-refresh-strategy` |
| Git branch | `wi/<WI-ID>` | `wi/WI-03-auth-login` |
| Commit | Conventional Commits + WI | `feat(auth): login form [WI-03.T02]` |

**Traceability chain** (verified at Review and Finalize):
`FR-AUTH-001` → `WI-03` → `WI-03.T02` → `TC-WI03-014` → test file → code → `RV-WI03-005` (if any)

Every PRD contains a **traceability matrix**: FR → Task → TC.

---

## 6. Status Lifecycle & Quality Gates

### 6.1 Work Item statuses

```
Planned ─► Specified ─► In Progress ─► Implemented ─► In Review ─┬─► Verified ─► Human Approved ─► Done
                                                                  │      ▲
                                                                  ▼      │
                                                       Changes Requested ─► Fixed ─(rejudge)┘
Any state ─► Blocked (with reason + blocking WI/issue)
Human Review rejected ─► Changes Requested
```

| Status | Set by | Meaning |
|---|---|---|
| Planned | `/wf-impl-plan` | In backlog, ordered, not specified |
| Specified | `/wf-wi-plan` | Spec folder complete, **DoR passed** |
| In Progress | `/wf-wi-implement` (start) | Being built |
| Implemented | `/wf-wi-implement` (end) | Code + tests green locally |
| In Review | `/wf-wi-review` (start) | Under review |
| Changes Requested | review / rejudge / human | Open Blocker or Major findings |
| Fixed | `/wf-wi-fix` | Fixes applied, awaiting rejudge |
| Verified | review / rejudge | No open Blocker/Major |
| Human Approved | `/wf-wi-human-review` | You signed off |
| Done | `/wf-wi-finalize` | **DoD passed**, merged, docs updated |
| Blocked | any | Cannot proceed |

### 6.2 Gates

**Definition of Ready (checked at end of `/wf-wi-plan`, re-checked at start of `/wf-wi-implement`):**

- [ ] All dependency WIs are `Done`
- [ ] PRD complete: scope, out-of-scope, user stories, acceptance criteria (Given/When/Then)
- [ ] Attribute validation table complete for every input/field
- [ ] API contract defined (endpoints, request/response, errors, auth)
- [ ] Data changes defined (entities, migrations)
- [ ] UI states defined (empty, loading, error, success, permission-denied) if UI
- [ ] Test cases cover positive, negative, edge, security, a11y
- [ ] NFR + light threat model section filled
- [ ] Risks + mitigations listed
- [ ] `context.md` lists required docs
- [ ] No open questions (or each has an owner + default assumption)

**Definition of Done (checked by `/wf-wi-finalize`):**
- [ ] All tasks complete; all TCs mapped to automated tests or marked manual-verified
- [ ] Unit + integration tests pass; coverage ≥ threshold from NFRD
- [ ] Lint, format, type-check, static analysis clean
- [ ] No open Blocker/Major findings; Minor findings either fixed or logged as backlog items
- [ ] E2E happy paths for this WI added to `e2e/` and passing
- [ ] Human approval recorded
- [ ] Docs updated (SDD, API spec, Doc Register, CHANGELOG), ADRs recorded
- [ ] Tracker updated; branch merged/PR opened

**Release Readiness (checked by `/wf-project-review`):** from `readiness-check.md` — Business, Technical, Functional, Non-Functional, Security, Operations (runbook dry-run, backups, monitoring, rollback).

---

## 7. Implementation Plan (= Plan + Tracker)

One file: `docs/03-product/implementation-plan.md`. Agents read/write it; a script generates `implementation-tracker.xlsx` (and optionally an HTML dashboard) for humans.

### 7.1 Ordering algorithm (used by `/wf-impl-plan`)

1. **Backlog:** derive tasks/user stories from every FR in the FRD (each FR → ≥1 task). Add enabling tasks (scaffolding, auth, CI, seed data).
2. **Relate:** tag each task with its module and the FRs it serves.
3. **Dependencies:** build a dependency graph (data → API → UI; shared/core → features). Reject cycles.
4. **Completeness:** prefer vertical slices — each WI delivers something testable end-to-end.
5. **Priority:** MoSCoW from FRD; Must-haves first within dependency constraints.
6. **Group into WIs:** topological order, then cluster by module so a WI touches **one module (max two)**. Target size: 3–8 tasks, implementable in one focused session.
7. **Validate:** no WI depends on a later WI; every FR is covered; each WI has a context budget (list of docs it needs ≤ ~5).

### 7.2 File format

```markdown
---
project: CRM
version: 3
updated: 2026-12-16
---
# Implementation Plan — CRM

## Summary
| WI | Title | Module | Depends on | Priority | Status | Progress |
|---|---|---|---|---|---|---|
| WI-01-foundation | Foundation & auth scaffold | CORE | — | Must | Done | 6/6 |
| WI-02-user-mgmt | User management | USER | WI-01 | Must | In Review | 5/5 |
| WI-03-auth-login | Login & sessions | AUTH | WI-01, WI-02 | Must | Specified | 0/4 |

## WI-03-auth-login — Login & sessions
- **Goal:** Users can sign in, stay signed in, and sign out securely.
- **Module:** AUTH · **Priority:** Must · **Depends on:** WI-01, WI-02
- **FRs:** FR-AUTH-001, FR-AUTH-002, FR-AUTH-003
- **Spec:** docs/specs/WI-03-auth-login/  
- **Status:** Specified · **Branch:** wi/WI-03-auth-login
- **Review rounds:** 0 · **Open findings:** B0 / M0 / m0

| Task | Title | Type | FRs | Status |
|---|---|---|---|---|
| WI-03.T01 | Session & refresh token model | BE | FR-AUTH-002 | Planned |
| WI-03.T02 | Login API + rate limiting | BE | FR-AUTH-001 | Planned |
| WI-03.T03 | Login page | FE | FR-AUTH-001 | Planned |
| WI-03.T04 | Logout & session expiry | FE+BE | FR-AUTH-003 | Planned |

### History
| Date | From → To | By | Note |
|---|---|---|---|
| 2026-12-16 | Planned → Specified | /wf-wi-plan | DoR passed |
```

### 7.3 Generated tracker (`implementation-tracker.xlsx`) 

Sheets: **Dashboard** (counts per status, % done, blockers), **Work Items**, **Tasks**, **Findings**, **History**. Columns for workflow milestones: *Planned, Specified, Implemented, Reviewed, Human Reviewed, Done* (dates). Regenerated by `scripts/build-tracker.py` at the Close-Out of every skill.

---

## 8. Skills — Detailed Specification

### 8.0 Common Close-Out (appended to every skill)

1. **ADRs:** collect every decision made in this run that is non-obvious, hard to reverse, or deviates from a fixed doc → write `ADR-nnnn` from template, add to `decision-log.md`.
2. **Docs:** update affected docs (SDD, API spec, FRD, design-direction, runbook-overrides).
3. **Registers:** update `doc-register.md` (and `code-register.md` if code changed).
4. **Tracker:** update statuses + history in `implementation-plan.md`; regenerate xlsx.
5. **Summary:** print a short run summary: what changed, status, next recommended command.

### 8.1 Common WI Preamble (start of every WI skill)

1. Parse `WI-ID`; load its block from `implementation-plan.md`.
2. Verify the expected entry status (e.g., `/wf-wi-implement` requires `Specified`). If wrong → stop and say which command to run.
3. Load `docs/specs/<WI-ID>/context.md` and **only** the docs it lists.
4. Check out / create branch `wi/<WI-ID>`.

---

### 8.2 `/wf-setup` — Step 0

| | |
|---|---|
| **Trigger** | Starting a brand-new project |
| **Call** | `/wf-setup <project-name> [project-code]` |
| **Inputs** | Boilerplate path/repo, project name, code |
| **Outputs** | Scaffolded repo, fixed docs copied, AGENTS.md/CLAUDE.md, empty variable docs from templates, git init |
| **Agents** | Doc |

**Procedure**
1. Copy boilerplate (client, server, root files, `docs/` fixed set).
2. Replace placeholders (`{{PROJECT_NAME}}`, `{{PROJECT_CODE}}`, ports, DB name).
3. Create empty variable docs from templates; create `02-brainstorm/` and ask user to drop inputs there.
4. Generate `AGENTS.md` (stack summary, commands from runbook, conventions links, workflow rules) and `CLAUDE.md` (`@AGENTS.md`).
5. Run runbook smoke check: install, build, test, lint → must pass on empty project.
6. Initial commit. Close-Out.

---

### 8.3 `/wf-project-plan` — Step 1

| | |
|---|---|
| **Trigger** | New project needs product + technical planning |
| **Call** | `/wf-project-plan "<Project Name>"` + files in `02-brainstorm/` |
| **Outputs** | `project-overview.md`, `frd.md`, `sdd.md`, `design-direction.md`, ADRs, updated `AGENTS.md` |
| **Agents** | Doc (writing), main session (questionnaire) |

**Procedure**
1. **Ingest:** choose the mode (first plan, or scope update when the FRD has FRs), read the new files in `02-brainstorm/` (never `archive/`); produce a gap list. A scope update asks only about the change and updates only the affected parts.
2. **Questionnaire (grill phase):** ask in batches of ≤5 questions, highest-impact first. Areas: vision & goals, users & roles, core flows, data & entities, integrations, constraints, NFR specifics beyond NFRD (scale, locales, compliance), design direction (brand, tone, references, density, accessibility level). Each question offers a recommended default. Stop when no Must-level gap remains.
3. **Challenge:** play devil's advocate on scope — flag contradictions, missing roles, risky assumptions; confirm MVP boundary.
4. **Constitution check:** confirm SAD/NFRD/Conventions apply as-is; any deviation → ADR.
5. **Write deliverables:**
   - *Project Overview:* problem, goals, KPIs, scope/out-of-scope, MVP, assumptions, risks.
   - *FRD:* modules, FRs with IDs + MoSCoW, **Roles Matrix** (role × capability CRUD), **attribute validation catalogue** (entity.field → type, required, rules, messages), business rules, user journeys.
   - *SDD:* ERD (Mermaid), key sequence/data-flow diagrams, state machines, integration map.
   - *Design Direction:* personality, typography, color, spacing, components, motion, a11y target, anti-patterns, reference screens.
6. **Review pass:** self-check FRD vs brainstorm (nothing dropped) and FRD vs SDD (every entity used).
7. Archive the planned files in `archive/IN-nnn-<slug>/` with `intake.md` (`Pending plan`); brand files move to `03-product/brand/`. Close-Out.

---

### 8.4 `/wf-impl-plan` — Step 2

| | |
|---|---|
| **Trigger** | FRD + SDD approved; need an execution plan |
| **Call** | `/wf-impl-plan` (or `/wf-impl-plan --replan` after scope change) |
| **Outputs** | `implementation-plan.md`, `implementation-tracker.xlsx`, dependency graph (Mermaid) |
| **Agents** | Doc |

**Procedure:** algorithm in §7.1. Present the WI list + dependency graph for user approval before writing. `--replan` preserves IDs and statuses of existing WIs, only adds/reorders `Planned` ones, and logs the change in History. It reads the `Pending plan` intake records, orders by urgency (High, Normal, Low) and marks them `Planned`. Close-Out.

---

### 8.5 `/wf-wi-plan WI-ID` — Step 3

| | |
|---|---|
| **Trigger** | Next `Planned` WI whose dependencies are `Done`  |
| **Call** | `/wf-wi-plan WI-03` |
| **Outputs** | Spec folder: `context.md`, `prd.md`, `tasks.md`, `test-cases.md`, threat model; ADRs; E2E cases appended |
| **Agents** | Doc (PRD, tasks), Tester (test cases) |

**Procedure** (Specify → Clarify → Plan → Tasks → Test → Analyze)
1. Preamble.
2. **Context pack:** write `context.md` — relevant FRD sections, SDD parts, conventions files, related ADRs, existing code paths to touch, and explicit "do NOT load" list.
3. **Specify (PRD):** goal, scope, out-of-scope, user stories, **acceptance criteria (Given/When/Then)**, attribute validation table, business rules, roles/permissions for this WI, error & exception handling, UI states + UX notes (shape against design-direction), API contract, data/migration changes, NFR section (perf budgets, a11y, SEO, logging, i18n), **light threat model** (STRIDE on new surfaces: assets, entry points, threats, mitigations), risks + mitigation, traceability matrix.
4. **Clarify:** list ambiguities; ask user (≤5 questions) or record default assumptions.
5. **Plan & Tasks:** technical approach per task (files, layers, patterns), task order, per-task done criteria → `tasks.md`. If approach is non-trivial, use `compare-approach.md` factors and record ADR.
6. **Test cases (Tester agent):** positive, negative, edge, boundary, security (authz, injection, rate limit), a11y; each with ID, preconditions, steps, data, expected; level (unit/integration/E2E/manual). Happy paths → `automation-test-cases.md` as `E2E-nnn`.
7. **Analyze (consistency check):** every FR → task → TC; every AC → TC; no task without FR; no conflict with SAD/NFRD/conventions.
8. **DoR gate** (§6.2). Pass → status `Specified`. Fail → list gaps.
9. Close-Out.

---

### 8.6 `/wf-wi-implement WI-ID` — Step 4

| | |
|---|---|
| **Trigger** | WI is `Specified` |
| **Call** | `/wf-wi-implement WI-03` |
| **Outputs** | Code + tests on branch `wi/WI-03-...` |
| **Agents** | Tester (tests first), Backend, Frontend |

**Procedure**
1. Preamble + DoR re-check. Status → `In Progress`.
2. **Red:** Tester writes unit/integration tests for every TC of level unit/integration; confirms they fail for the right reason.
3. **Green:** per task in order — Backend agent then Frontend agent (or in parallel when tasks are independent). Follow conventions; use **Context7 MCP** for current library docs; no new dependency without ADR.
4. **Refactor:** clean up, keep tests green.
5. **E2E:** implement this WI's `E2E-nnn` Playwright specs.
6. **Self-check:** lint, format, type-check, full test suite, build. Must be green.
7. Commit per task (Conventional Commits with task ID). Status → `Implemented`.
8. Close-Out.

---

### 8.7 `/wf-wi-review WI-ID` — Step 5

| | |
|---|---|
| **Trigger** | WI is `Implemented` (or `Fixed` → use rejudge instead) |
| **Call** | `/wf-wi-review WI-03` |
| **Outputs** | `review-report.md` with findings `RV-WI03-nnn` |
| **Agents** | Backend Reviewer, Frontend Reviewer, UI Judge, Tester, Pen Tester (light) — all fresh contexts |

**Review dimensions (run in parallel where possible)**

| # | Dimension | Agent | Checks |
|---|---|---|---|
| R1 | Automated quality | main | Lint, format, types, static analysis (e.g., Semgrep), dependency audit, coverage |
| R2 | Spec conformance | BE/FE Reviewer | Every AC met; traceability complete; API matches contract |
| R3 | Code quality | BE/FE Reviewer | Conventions, architecture boundaries (SAD), naming, duplication, error handling, logging, tests quality |
| R4 | UI/UX | UI Judge | Design-direction fidelity, hierarchy, spacing, typography, states, responsiveness, micro-copy; *polish* minor visual issues directly (logged) |
| R5 | Non-functional | UI Judge + Tester | a11y (axe + keyboard + contrast), SEO basics, perf budgets (Lighthouse/bundle size, query counts) |
| R6 | Manual-style testing | Tester | Execute all TCs via Playwright MCP (browser) and CLI/API calls; record pass/fail with evidence |
| R7 | Automation regression | Tester | Run full `e2e/` suite (all WIs' happy paths) |
| R8 | Light security | Pen Tester | Threat-model mitigations verified; authz on every new endpoint; input validation; secrets; headers; OWASP Top-10 quick pass on changed surface |

**Finding format:** ID, severity, dimension, location (file:line / screen), evidence, expected vs actual, suggested fix, linked TC/FR.
**Verdict:** open Blocker or Major → `Changes Requested`; else → `Verified`. Close-Out.

---

### 8.8 `/wf-wi-fix WI-ID` — Step 6

| | |
|---|---|
| **Trigger** | WI is `Changes Requested` |
| **Call** | `/wf-wi-fix WI-03 [--include-minor]` |
| **Outputs** | Fixes; `review-report.md` updated with fix notes per finding |
| **Agents** | Backend, Frontend, Tester |

**Procedure**
1. Preamble; load open findings (Blocker → Major → Minor if flagged).
2. For each finding: reproduce → write/adjust a failing test that captures it → fix → test green. Root-cause, not symptom.
3. If a finding is disputed, mark `Won't Fix` with justification (needs human confirmation at Human Review).
4. Full self-check (lint, types, all tests, build). Status → `Fixed`. Close-Out.

---

### 8.9 `/wf-wi-rejudge WI-ID` — Step 7

| | |
|---|---|
| **Trigger** | WI is `Fixed` |
| **Call** | `/wf-wi-rejudge WI-03` |
| **Outputs** | `findings.md (updated, same file).md` |
| **Agents** | Reviewers (fresh context, never the fixer) |

**Procedure**
1. Verify each previously open finding: `Resolved` / `Not Resolved` / `Partially`.
2. **Regression check:** review the fix diff only; run full unit+integration+E2E suite; re-run R1 automated checks; re-run R4/R8 only if fixes touched UI/security surfaces.
3. New issues introduced by fixes → new findings.
4. Verdict per §9 rules. Increment review round. Close-Out.

---

### 8.10 `/wf-wi-human-review WI-ID` — Step 8  

| | |
|---|---|
| **Trigger** | WI is `Verified` |
| **Call** | `/wf-wi-human-review WI-03` |
| **Outputs** | `human-review.md`; status `Human Approved` or `Changes Requested` |
| **Agents** | none (prepares material for you) |

**Procedure**
1. Generate a **review pack**: what was built (1 paragraph), AC checklist, how to run it (commands), a **demo script** (click-path), screenshots from Playwright, open Minor findings, `Won't Fix` items needing your decision, ADRs made.
2. Ask you for verdict: **Approve** / **Request changes** (your notes become findings `RV-…` with severity you choose).
3. Record verdict, date, notes. Close-Out.

---

### 8.11 `/wf-wi-finalize WI-ID` — Step 9

| | |
|---|---|
| **Trigger** | WI is `Human Approved` |
| **Call** | `/wf-wi-finalize WI-03` |
| **Outputs** | Merge/PR, CHANGELOG, updated docs, lessons, status `Done` |
| **Agents** | Doc |

**Procedure**
1. DoD gate (§6.2).
2. Update: SDD/API docs to match as-built, code-register, CHANGELOG entry, automation-test-cases.
3. Remaining Minor findings → new backlog tasks in plan (not lost).
4. **Lessons:** findings that recurred (same category ≥2 WIs) → append rule to `conventions/*.md` "Lessons" section + AGENTS.md if critical.
5. Squash/merge or open PR (per git convention). Status → `Done`. Suggest next WI. Close-Out.

---

### 8.12 `/wf-project-review` — Step 10

| | |
|---|---|
| **Trigger** | Before release / milestone |
| **Call** | `/wf-project-revie [--scope full|security|perf]` |
| **Outputs** | `docs/06-reviews/project-review-<date>.md`, findings `PR-nnn`, readiness verdict |
| **Agents** | All reviewers + Pen Tester (full) |

**Same dimensions as WI review, but whole-system and heavier:**
- **Security (full):** threat model for the whole system, OWASP Top-10 + API Top-10, authz matrix test (every role × every endpoint vs FRD roles matrix), session/token handling, secrets & config, dependency CVEs, container/Docker hardening, security headers/CSP, rate limiting, logging of security events, data protection.
- **Performance:** load smoke test, slow queries, N+1, bundle sizes, Core Web Vitals.
- **a11y / SEO:** full-site audit.
- **Architecture:** boundary violations, dead code, duplication across modules, ADR consistency.
- **Docs:** every doc in register is current; runbook **dry-run** (fresh clone → build → test → run → deploy to staging).
- **Readiness Check:** fill all sections of `readiness-check.md` → **Go / No-Go**.

---

### 8.13 Utility skills

| Skill | Purpose |
|---|---|
| `/wf-status` | Show tracker summary, current WI, blockers, next recommended command |
| `/wf-adr "<title>"` | Record an ADR at any time from template |
| `/wf-tracker` | Regenerate xlsx/HTML tracker from the plan |

---

## 9. Review Loop Rules

| Severity | Definition | Blocks progress? |
|---|---|---|
| **Blocker** | Broken AC, security vulnerability, data loss, crash, build/test failure | Yes |
| **Major** | Wrong behavior in edge case, convention/architecture violation, missing test for an AC, a11y WCAG A/AA failure, NFR budget miss | Yes |
| **Minor** | Code smell, small UI inconsistency, non-critical perf | No — fix or log as backlog |
| **Nit** | Style/preference | No |

- Exit to Human Review only when **Blocker = 0 and Major = 0**.
- **Max 3** Fix → Rejudge rounds. On round 3 failure → status `Blocked`, escalate to you with a root-cause summary (likely spec gap → re-run `/wf-wi-plan` for that part).
- Reviewer agents run in **fresh context**; they receive the spec folder + diff, not the implementer's reasoning.
- A finding may be closed only by: Resolved (verified by rejudge), or Won't Fix (approved by human).

---

## 10. Sub-Agents

> The **Orchestrator is the main Claude Code session** executing the skills (sub-agents cannot spawn sub-agents). The skills are the orchestration logic.

| Agent | Role | Writes code? | Key inputs | Key outputs | Suggested model |
|---|---|---|---|---|---|
| `doc-writer` | All documentation, PRDs, plans, ADRs, registers | No (docs only) | Templates, brainstorm, specs | Docs | Opus/Sonnet |
| `tester` | Write test cases; write + run unit/integration/E2E tests; Playwright execution | Tests only | PRD, test-cases.md | Test code, test results | Sonnet |
| `frontend-dev` | Implement client tasks | Yes (client/) | context pack, tasks, design-direction, FE conventions | Code | Sonnet/Opus |
| `backend-dev` | Implement server tasks | Yes (server/) | context pack, tasks, API contract, BE/DB conventions | Code | Sonnet/Opus |
| `frontend-reviewer` | Review client code vs spec + conventions | No (read-only) | Spec, diff | Findings | Opus |
| `backend-reviewer` | Review server code vs spec + SAD + conventions | No (read-only) | Spec, diff | Findings | Opus |
| `ui-judge` | UI/UX + a11y + SEO judgement; light polish | Only trivial CSS/copy polish (logged) | Design direction, screenshots, running app | Findings, polish diffs | Opus |
| `pen-tester` | Light (WI) and full (project) security testing | No (read-only + test scripts) | Threat model, NFRD security, endpoints | Security findings | Opus |

**Each agent file defines:** description (when to delegate), allowed tools (reviewers are read-only + Bash for running checks), the docs it must always read (conventions/NFRD slices), output format (finding schema / report template), and hard rules (e.g., "never modify tests to make them pass").

---

## 11. Templates

All shipped in `templates/` inside the plugin and referenced by skills.

| Template | Used by |
|---|---|
| `agents-md.tmpl.md`, `claude-md.tmpl.md` | setup, project-plan |
| `doc-register.tmpl.md`, `code-register.tmpl.md`, `decision-log.tmpl.md` | setup |
| `project-overview.tmpl.md` | project-plan |
| `frd.tmpl.md` (incl. roles matrix + validation catalogue) | project-plan |
| `sdd.tmpl.md` (Mermaid ERD/sequence placeholders) | project-plan |
| `design-direction.tmpl.md` | project-plan |
| `questionnaire.md` (question bank by area) | project-plan |
| `implementation-plan.tmpl.md` | impl-plan |
| `context-pack.tmpl.md` | wi-plan |
| `prd.tmpl.md` | wi-plan |
| `tasks.tmpl.md` | wi-plan |
| `test-cases.tmpl.md`, `automation-test-cases.tmpl.md` | wi-plan |
| `threat-model.tmpl.md` | wi-plan, project-review |
| `adr.tmpl.md` (MADR-style) | all |
| `review-report.tmpl.md`, `rejudge-report.tmpl.md` | wi-review, wi-rejudge |
| `human-review.tmpl.md` | wi-human-review |
| `project-review.tmpl.md` | project-review |
| `changelog-entry.tmpl.md` | wi-finalize |

Plus **checklists**: `dor.md`, `dod.md`, `code-review-checklist.md`, `ui-review-checklist.md`, `a11y-checklist.md`, `security-light-checklist.md`, `security-full-checklist.md`.

---

## 12. Hooks, MCPs & Automation

**Hooks (Claude Code):**
| Hook | Action |
|---|---|
| PostToolUse on Edit/Write in `client/` or `server/` | Run formatter + linter on changed file |
| PostToolUse on Edit/Write in `docs/03-product/implementation-plan.md` | Regenerate tracker xlsx |
| PreToolUse on Edit in `docs/01-methodology/` or `docs/04-tech-specs/{sad,nfrd}.md` | Warn: fixed doc — requires ADR |
| Stop (end of turn) during implement/fix | Run type-check + unit tests; report failures |

**MCP servers used:**
| MCP | Used for |
|---|---|
| Context7 | Current library/framework documentation during implement/fix |
| Playwright | Manual-style test execution, screenshots, UI judging, a11y scans |
| (optional) GitHub | PRs, issues at finalize |
| (optional) DB MCP | Inspect schema/data during review |

**Scripts (in plugin `scripts/`):** `build-tracker.py` (md → xlsx/html), `check-traceability.py` (FR↔Task↔TC coverage), `validate-plan.py` (no forward dependencies, no cycles, IDs unique), `new-id.py` (next ADR/WI/TC id).

---

## 13. Plugin Packaging

```
dev-workflow-plugin/
├── .claude-plugin/plugin.json
├── README.md
├── skills/
│   ├── wf-setup/SKILL.md
│   ├── wf-project-plan/SKILL.md      (+ references/questionnaire.md)
│   ├── wf-impl-plan/SKILL.md
│   ├── wf-wi-plan/SKILL.md
│   ├── wf-wi-implement/SKILL.md
│   ├── wf-wi-review/SKILL.md         (+ references/review-dimensions.md)
│   ├── wf-wi-fix/SKILL.md
│   ├── wf-wi-rejudge/SKILL.md
│   ├── wf-wi-human-review/SKILL.md
│   ├── wf-wi-finalize/SKILL.md
│   ├── wf-project-review/SKILL.md    (+ references/security-full.md)
│   ├── wf-status/SKILL.md
│   ├── wf-adr/SKILL.md
│   └── _shared/                      (close-out.md, wi-preamble.md, id-scheme.md, severity.md)
├── agents/
│   ├── doc-writer.md  tester.md  frontend-dev.md  backend-dev.md
│   └── frontend-reviewer.md  backend-reviewer.md  ui-judge.md  pen-tester.md
├── templates/        (see §11)
├── checklists/       (see §11)
├── hooks/hooks.json
├── scripts/          (see §12)
└── .mcp.json         (Context7, Playwright)
```

- Installed once; available in every project.
- Versioned (semver). Methodology doc in each project records the plugin version used.
- `AGENTS.md` keeps the workflow rules usable from other tools (Codex, Cursor) even without the plugin.

---

## 14. Adapting External Skills

External skills are **read, distilled, and rewritten** into our skills — never called at runtime. Check each source's license and keep attribution in `README.md` where required.

| Source | Content we take | Lands in |
|---|---|---|
| Spec Kit — constitution | Project principles / non-negotiables | `/wf-project-plan` step 4, AGENTS.md |
| Spec Kit — specify, clarify | Spec structure, ambiguity hunting | `/wf-wi-plan` steps 3–4 |
| Spec Kit — plan, tasks, analyze | Technical plan, task breakdown, consistency check | `/wf-wi-plan` steps 5, 7 |
| Grill With Docs | Relentless requirement questioning | `/wf-project-plan` steps 2–3, `/wf-wi-plan` step 4 |
| Impeccable — init/document | Design context capture | `/wf-project-plan` design direction |
| Impeccable — shape | UX shaping of a feature | `/wf-wi-plan` UI section |
| Impeccable — polish/audit | UI critique + polish | `ui-judge` agent, `/wf-wi-review` R4 |
| Matt's code-review | Review method + checklist | reviewer agents, `code-review-checklist.md` |
| Cloudflare security audit | Audit method, checklist | `pen-tester` agent; light vs full checklists |

---

## 15. Testing the Workflow

| Level | What | How |
|---|---|---|
| T1 Static | Every SKILL.md/agent has valid frontmatter, references existing templates/scripts; IDs consistent | Lint script over plugin |
| T2 Scripts | `build-tracker`, `validate-plan`, `check-traceability` | Unit tests with sample plans (valid, cycle, forward-dependency, missing FR) |
| T3 Templates | Every template renders with sample data; no orphan placeholders | Render test |
| T4 End-to-end dry run | Run full workflow on a **sample project** (e.g., "Notes app with auth + roles", 3 WIs) from `/wf-setup` to `/wf-project-review` | Execute every skill; record friction |
| T5 Loop test | Inject deliberate bugs in WI-02 → confirm Review catches, Fix fixes, Rejudge verifies, round-limit escalates | Scripted scenario |
| T6 Any-agent test | Give WI-03 spec folder to a fresh, smaller-model agent → can it implement without questions? | Count questions/blocks |

Exit criteria: T1–T3 pass; T4 completes with no skill needing manual workaround; T5 behaves per §9; T6 needs ≤1 clarification.

---

## 16. Open Decisions

| # | Decision | Recommendation |
|---|---|---|
| D1 | AI tools to support | Claude Code primary; AGENTS.md keeps it portable |
| D2 | Boilerplates & fixed docs location | You provide folder/repo; plugin `wf-setup` points to it |
| D3 | External skills source | You provide downloaded folders for distillation |
| D4 | Tracker format | **Approved:** Markdown canonical + generated xlsx |
| D5 | Delivery location | Folder on your computer or GitHub repo |
| D6 | Git flow | Branch per WI, PR at finalize (vs direct merge) |
| D7 | Coverage threshold & perf budgets | Taken from your NFRD |
| D8 | Model per agent | As suggested in §10, adjustable |

## 17. Answer Open Decisions and my chnage requetes
D1: Yes
D2: Can we release this version of workflow withour fixed boilerplates url and we make it next release but for now we can jusr run `wf-setup` coomand inside Cloned version of boilerplate  
D3: We already download them, you can find them in C:\Users\emadm\.agents\skills
D4: Make it just one Markdown and provide command to generate the XLSX version ondemand
D5: The puprose to make it as git repo but i don't need this hsuele so consider it but i will make the git repo later and push them
D6: For now we can make it as direct merge 
D7: Yes, mainly from them
D8: For now, I need to select it by myself before each mission 
CR1: for DOR, i need to change 'All dependency WIs are Done' this point so i can plan the working items ahead with any blcoking, but we can make such check when we implement the working item that all dependancies are done
CR2: I think, it's typo here "Spec:  docs/specs/WI-03-auth-login/" that you write specs, and that is the folder that conatins all specs, so we don't need to add 05
CR3: for rejusge, i don't need to generate new file findings.md (updated, same file).md, i need one file for all findings came form review and rejudge as single source of findings per spec, but we can give flag for each finding represnt the source, for example review, rejudge 1, rejudge 2, 
CR4: I need this workflow to work with all AI agent, Platforms, tools, and also i need it to be protable so i can share it with my team

