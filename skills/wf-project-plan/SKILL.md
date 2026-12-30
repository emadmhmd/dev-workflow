---
name: wf-project-plan
description: Step 1 of the dev-workflow. Turns the raw inputs in docs/02-brainstorm into the project's product and technical plan — Project Overview, FRD (FRs with IDs and MoSCoW, roles matrix, attribute validation catalogue, glossary), SDD (ERD, flows, state machines) and Design Direction — through a relentless, batched questionnaire. Later runs detect new files in the inbox and update only the scope they affect. Use after wf-setup, for a scope change (new or changed features, new inputs in docs/02-brainstorm), or when the user says "wf-project-plan".
metadata:
  version: 1.3.0
  usage: "wf-project-plan [\"<Project Name>\"]"
---

# wf-project-plan — Step 1: product + technical planning

> **Kit check:** this skill belongs to kit 1.3.0. If `.wf/VERSION` differs, tell the user and stop before changing
> anything: an older project needs `wf-setup --upgrade`, an older plugin needs a plugin update. If a WI is between
> `In Review` and `Human Approved`, they may finish it first; then use the commands as the project's own `.wf/rules/`
> describe them.

Read first: `.wf/rules/conventions-for-agents.md`, `.wf/rules/id-scheme.md`,
`.wf/rules/docs-policy.md`, `.wf/rules/lifecycle.md` § Scope changes. Roles used: `doc-writer` (writing) — see `.wf/rules/delegation.md`
(mission setup: `python .wf/scripts/wf.py mission start wf-project-plan --models "..."`).
The questionnaire runs in the **main session** (it needs the user).

## Procedure

### 1. Ingest
**Resume first.** If a record `docs/02-brainstorm/archive/IN-*/intake.md` has the status `Draft`, an earlier run
stopped: continue that record and its files, and check which document changes it already made. Never start a second one.

**Choose the mode** and tell the user which one it is. Look for real FR rows in `frd.md`, not for the file:

| FRD | New files in the inbox | Mode |
|---|---|---|
| No FR rows | Yes or no | First plan: continue with this procedure |
| Has FR rows | Yes | Scope update: use *Scope update* below |
| Has FR rows | No | Ask the user to describe the change and treat the answer as the input, or stop |

**The inbox** is every file in `docs/02-brainstorm/` outside `archive/`, READMEs excepted:

| Folder | Holds | Treat it as |
|---|---|---|
| `docs/02-brainstorm/` | Notes, requirements, sheets, diagrams, designs of this product | Source for scope. A design marked final is followed, a draft is a starting point; ask when it isn't marked |
| `brand/` | The product's own logo, colours, fonts, brand guide | Rules, followed exactly |
| `ui-inspiration/` | Screenshots and links of other websites | Ideas, used only where the user agrees |

- Create a missing folder (`brand/`, `ui-inspiration/`, `archive/`); an upgraded project doesn't have them yet.
- **Existing project, once:** the FRD has FR rows but `archive/` has no record → ask which files are new. Move the
  others to `archive/IN-001-initial/` with a record marked `Planned` (`Pending plan` if there is no implementation plan yet).
- **List the files** and let the user exclude any. Excluded files stay where they are and are not used.
- **Open the record:** `python .wf/scripts/wf.py next-id in` → `archive/IN-<nnn>-<slug>/intake.md` from
  `.wf/templates/intake.tmpl.md` (first plan: slug `initial`), status `Draft`, with the source files. Move nothing yet.
- Note the urgency a file states (`Priority: High`, `Normal` or `Low`; none = Normal). It says when to build, not how
  necessary it is, so it never sets the MoSCoW priority. If two files disagree, ask.
- Never read `archive/` as input.

Then read the listed files (notes, sheets, diagrams, screenshots) plus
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
- **UI/UX (§ G)** is always asked in a first plan when the product has a UI. Only confirm what the `brand/` files already
  answer. Go through `ui-inspiration/` with question 25.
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

### 5. Design samples (skip only if the product has no UI or the user declines)
A brand or design system doesn't skip this step: it fixes what the brand decides, and the samples show choices for the rest.

**Brand first.** Copy the files of `docs/02-brainstorm/brand/` to `docs/03-product/brand/`, so the samples can link to
them. Every sample uses the same logo, brand colours and brand fonts. If a brand colour fails the contrast check, tell
the user and suggest a fix; never change it silently. Where the brand says nothing (no fonts, say), let the samples
differ there too.

**Inspiration.** Use only what the user said they like (question 25). Take patterns such as layout, navigation and
hierarchy, never another site's logo, images, text or exact design. Brand wins over inspiration.

Words like "clean" mean something different to everyone, so let the user choose from what they see:
1. Copy `.wf/templates/design-samples.tmpl.html` to `docs/03-product/design-samples.html` and fill `SAMPLES`
   with **2–3 candidates that really differ** in layout, type, colour, density and shape (in layout, density and shape
   when the brand fixes the rest). Name the inspiration behind each in `inspiredBy`. Base them on the answers to
   § G; use the product's own words, not placeholder text. Respect fixed brand assets in every candidate.
2. Open it in a browser and fix every contrast value the page marks as too low.
3. Show it to the user: the rendered page, or screenshots if their tool can't open it. Ask which one, and
   what to change or mix. Repeat until they pick; two rounds are normal.
4. Record the choice: `python .wf/scripts/decisions.py record --wi PROJECT --question "Design direction"
   --options "<names>" --chosen "<pick>" --rationale "<their words>" --by wf-project-plan --human`.
Leave the final candidate in the file and delete the others.

### 6. Write the deliverables (doc-writer, from templates)
- `docs/03-product/project-overview.md` — problem, goals + KPIs, roles summary, scope / out of scope,
  the block for the project type (MVP boundary, what the POC tests, or phases), assumptions, constraints, risks.
- `docs/03-product/frd.md` — glossary, modules, FRs `FR-<MOD>-nnn` with MoSCoW, **roles matrix**
  (role × capability CRUD), **attribute validation catalogue** (entity.field → type, required,
  rules, default, message), business rules `BR-…`, user journeys, open questions.
- `docs/04-tech-specs/sdd.md` — context diagram, ERD (Mermaid), key sequence flows, state machines,
  API overview, integration map, cross-cutting design.
- `docs/03-product/design-direction.md` — filled from the chosen sample (its real fonts, colours, spacing and
  radius), not from adjectives: surface modes, personality/tone, typography, colour tokens,
  spacing/layout, components & states, motion, a11y target, anti-patterns, references, and the brand rules with the
  paths in `docs/03-product/brand/`. References lists each inspiration and what the user wants from it.
- Update `AGENTS.md` § Project/Stack with a one-paragraph summary.

### 7. Review pass (self-check, then show the user)
- FRD vs brainstorm: nothing dropped silently (list anything intentionally excluded).
- FRD vs SDD: every entity in the ERD is in the validation catalogue and vice versa; every role in
  journeys is in the roles matrix.
- Every FR is testable and has a priority. No placeholders remain.
Present a short summary (modules, FR count by priority, roles, entities, open assumptions) and ask
for approval or corrections.

### 8. Archive and Close-Out
Only after the approval in step 7:
1. Complete the record: requirements with their urgency, notes, who approved.
2. Move the listed files into the record's folder, keeping subfolders (`ui-inspiration/…`); use `git mv` for tracked
   files. Exception: `brand/` files belong in `docs/03-product/brand/`; copy any that step 5 didn't, check
   the copies, then remove the originals.
   README files and excluded files stay.
3. Update every link to a moved file (FRD *Source* column, `design-direction.md` § References).
4. Set the record's status to `Pending plan`. The documents and the moved files go into one commit.
5. `.wf/rules/close-out.md`. Next command: `wf-impl-plan` (`wf-impl-plan --replan` if an implementation plan exists).

## Scope update
Runs instead of steps 2–7 when the FRD already has FR rows. Everything the new input doesn't touch stays word for word.

1. **Read what exists first:** project overview, FRD, SDD, design direction, implementation plan. Compare the new input
   with it: what is new, changed, removed or in conflict.
2. **Ask only what the change leaves open** (rounds as in step 2): missing details of new or changed features, conflicts
   with the current scope, urgency conflicts. Never repeat the first questionnaire: not the project type, goals,
   existing roles and flows, or the design direction.
3. **UI:** new screens follow the existing `design-direction.md`. Ask UI/UX questions only when new `ui-inspiration/` or
   `brand/` files arrived, or the user wants a new look. New inspiration applies to new or changed screens only.
   Changing the look of the whole product, or replacing brand files, needs an explicit yes, because finished WIs were
   built on the current one; then run step 5.
4. **Show the impact and wait for approval** before editing any document: FRs new / changed / removed with MoSCoW and
   urgency, roles, entities, business rules, and each affected WI with its status and the action from
   `.wf/rules/lifecycle.md` § Scope changes. Write the approved table into the record.
5. **Constitution check** (step 4) for the change only.
6. **Update in place** (doc-writer): new FRs get `python .wf/scripts/wf.py next-id fr --module <MOD>`; never renumber or
   delete one. A removed FR keeps its row with priority `Won't` and the reason. Update the SDD, roles matrix, validation
   catalogue and project overview where the change touches them, and bump their version lines. Don't touch the
   implementation plan: `wf-impl-plan --replan` does that from the record.
7. **Review pass** (step 7) for the changed parts. Show the user what changed in each document and ask for approval.
8. Continue with step 8.
