---
name: wf-project-plan
description: Step 1 of the dev-workflow. Turns the raw inputs in docs/02-brainstorm into the project's product and technical plan — Project Overview, FRD (FRs with IDs and MoSCoW, roles matrix, attribute validation catalogue, glossary), SDD (ERD, flows, state machines) and Design Direction — through a relentless, batched questionnaire. Use after wf-setup or when the user says "wf-project-plan".
metadata:
  version: 1.1.0
  usage: "wf-project-plan \"<Project Name>\""
---

# wf-project-plan — Step 1: product + technical planning

Read first: `.wf/rules/conventions-for-agents.md`, `.wf/rules/id-scheme.md`,
`.wf/rules/docs-policy.md`. Roles used: `doc-writer` (writing) — see `.wf/rules/delegation.md`
(mission setup: `python .wf/scripts/wf.py mission start wf-project-plan --models "..."`).
The questionnaire runs in the **main session** (it needs the user).

## Procedure

### 1. Ingest
Read everything in `docs/02-brainstorm/` (notes, sheets, diagrams, screenshots) plus
`docs/04-tech-specs/sad.md`, `nfrd.md` and the conventions index. Build a **gap list** against the
deliverables below, grouped by the areas in `.wf/templates/questionnaire.md`, each gap tagged
Must / Should / Could.

### 2. Grill (questionnaire)
- **Project type first.** Ask question 0 on its own: MVP, POC or full build, with a recommendation from the
  brainstorm. Everything about scope follows from it: never ask a full build what can wait for v2, or a POC
  for a release plan.
- Map the open decisions as a **design tree**; the **frontier** is every decision whose
  prerequisites are settled. Ask the frontier in rounds of **≤ 5 numbered questions**,
  highest impact first, each with your **recommended answer** (word it so "yes" accepts):
  ```
  ❓ Q1 — <title>: <question, options if useful>
  ➡️ Recommended: <answer>
  ```
- Facts you can look up are your job; decisions are the user's. Never ask what the brainstorm
  already answers — confirm inferences instead.
- After each round recompute the frontier. Stop when no Must-level gap remains (Should/Could gaps
  become recorded assumptions with an owner).
- **Sharpen language as you go:** when a term is fuzzy or overloaded ("account" = Customer or User?)
  propose one canonical term and record it in the FRD glossary immediately. Stress-test
  relationships with concrete edge-case scenarios.

### 3. Challenge (devil's advocate)
One round from questionnaire § H: contradictions, roles missing from flows or the matrix, risky
assumptions, and the scope question for this project type. Confirm the **scope** explicitly: the MVP boundary, what
the POC tests and how it is judged, or the full scope with its phases.

### 4. Constitution check
Confirm SAD, NFRD and conventions apply as-is. Every deviation → ADR (`wf-adr` flow) + a
*Project Overrides* row in the doc register. Record project-specific NFR additions as ADRs too.
**POC:** offer to relax what a throwaway build doesn't need (coverage and mutation thresholds, performance
budgets, SEO, hardening) as **one** ADR that lists each relaxation, plus the matching `quality` values in
`.wf/config.json`. Never relax authentication, authorization, secret handling or the protection of real
personal data. State in the ADR that the code must not go to production without a new decision.

### 5. Write the deliverables (doc-writer, from templates)
- `docs/03-product/project-overview.md` — problem, goals + KPIs, roles summary, scope / out of scope,
  the block for the project type (MVP boundary, what the POC tests, or phases), assumptions, constraints, risks.
- `docs/03-product/frd.md` — glossary, modules, FRs `FR-<MOD>-nnn` with MoSCoW, **roles matrix**
  (role × capability CRUD), **attribute validation catalogue** (entity.field → type, required,
  rules, default, message), business rules `BR-…`, user journeys, open questions.
- `docs/04-tech-specs/sdd.md` — context diagram, ERD (Mermaid), key sequence flows, state machines,
  API overview, integration map, cross-cutting design.
- `docs/03-product/design-direction.md` — surface modes, personality/tone, typography, colour tokens,
  spacing/layout, components & states, motion, a11y target, anti-patterns, references.
- Update `AGENTS.md` § Project/Stack with a one-paragraph summary.

### 6. Review pass (self-check, then show the user)
- FRD vs brainstorm: nothing dropped silently (list anything intentionally excluded).
- FRD vs SDD: every entity in the ERD is in the validation catalogue and vice versa; every role in
  journeys is in the roles matrix.
- Every FR is testable and has a priority. No placeholders remain.
Present a short summary (modules, FR count by priority, roles, entities, open assumptions) and ask
for approval or corrections.

### 7. Close-Out
`.wf/rules/close-out.md`. Next command: `wf-impl-plan`.
