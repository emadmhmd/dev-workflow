---
name: wf-impl-plan
description: Step 2 of the dev-workflow. Builds docs/03-product/implementation-plan.md — the single Markdown plan + tracker — by deriving tasks from every FR, ordering them by dependencies and priority, and grouping them into small vertical-slice Work Items (WIs). Supports --replan after scope changes. Use after the FRD/SDD are approved or when the user says "wf-impl-plan".
metadata:
  version: 1.2.0
  usage: "wf-impl-plan [--replan]"
---

# wf-impl-plan — Step 2: implementation plan (= tracker)

> **Kit check:** this skill belongs to kit 1.2.0. If `.wf/VERSION` differs, tell the user and stop before changing
> anything: an older project needs `wf-setup --upgrade`, an older plugin needs a plugin update. If a WI is between
> `In Review` and `Human Approved`, they may finish it first; then use the commands as the project's own `.wf/rules/`
> describe them.

Read: `.wf/rules/conventions-for-agents.md`, `.wf/rules/id-scheme.md`, `.wf/rules/lifecycle.md`,
`docs/03-product/frd.md`, `docs/04-tech-specs/sdd.md`, `docs/03-product/project-overview.md` (project
type and scope), and every `docs/02-brainstorm/archive/IN-*/intake.md` with the status `Pending plan`, in number order.
The records carry the approved change and its urgency; don't read the archived files again unless a record is unclear.
Role: `doc-writer` (optional). Mission: `python .wf/scripts/wf.py mission start wf-impl-plan`.

## Procedure (new plan)
1. **Backlog** — every FR → ≥ 1 task (user story sized). Add enabling tasks: scaffolding/foundation,
   auth, CI, seed data, shared UI shell, error handling, logging.
2. **Relate** — tag each task with module, FRs, and type (BE / FE / FE+BE / DB / TEST / OPS).
3. **Dependencies** — data → API → UI; shared/core → features. Reject cycles.
4. **Vertical slices** — each WI delivers something demoable/testable end to end (schema + API + UI
   + tests). Exception: wide mechanical refactors use expand → migrate (batches) → contract WIs.
   Prefactoring that makes later slices easy goes first.
5. **Priority** — by project type: MVP → everything inside the boundary first; POC → the shortest path to an
   answer, nothing else; full build → phase by phase. Then MoSCoW from the FRD; Must first within dependency constraints; Won't FRs are not planned.
   **Urgency** from the records comes on top (`.wf/rules/lifecycle.md` § Scope changes): High WIs first with the WIs they
   depend on, Low WIs last. Write it in the WI's **Urgency** field.
6. **Group into WIs** — topological order, clustered by module (one module, max two), **3–8 tasks**,
   one focused session each. **Size against the review budget:** read `quality.review_budget_max_lines` from
   `.wf/config.json` and estimate each WI's changed *source* lines (tests, docs, lock and generated files
   don't count). Aim for 60–70% of the budget: with 400, plan for 240–280 lines, because review and fix
   rounds add more to the same branch. Estimate from similar code in the repo where there is any. Over the
   target → split by user flow, never into "backend WI" and "frontend WI". IDs `WI-nn-<kebab-slug>`, tasks `WI-nn.Tnn`.
7. **Validate** — no WI depends on a later WI; every non-Won't FR covered; each WI needs ≤ ~5 docs.
8. **Present for approval before writing**: numbered WI list (title, module, depends on, what it
   delivers end to end, FRs, task count, estimated source lines vs the budget) + Mermaid dependency graph. Ask: granularity right? blocking
   edges right? merge/split any? Iterate until approved.
9. **Write** `docs/03-product/implementation-plan.md` from `.wf/templates/implementation-plan.tmpl.md`:
   front matter, Summary table, dependency graph, then one block per WI exactly in the template's
   format (all statuses `Planned`, History row `— → Planned`). Keep the exact field labels — the
   script parses them.
10. Set each record you planned to `Planned`, then `python .wf/scripts/wf.py validate` must report 0 errors. Fix and re-run until it does.
11. Close-Out (`.wf/rules/close-out.md`). Mention that `wf-tracker` produces the xlsx view on demand.
    Next command: `wf-wi-plan <first WI>` (specs may be written ahead for several WIs — CR1).

## --replan (scope change)
- **Start from the records.** Handle every `Pending plan` record, in number order. No record → work from the change the
  user describes; if it isn't in the FRD yet, `wf-project-plan` comes first.
- **Existing WIs:** apply `.wf/rules/lifecycle.md` § Scope changes. Check the status now, it may have moved on since the
  record was approved. A `Specified` WI goes back to `Planned` first. Started and `Done` WIs are never edited: the
  change becomes a new WI. Ask only when it makes a started WI pointless.
- **Order:** by urgency as in that section; IDs stay, only the position of `Planned` WIs in the plan changes.
- Preserve IDs, statuses, tasks and History of existing WIs. Never renumber.
- Only `Planned` WIs may be reordered, merged, split (also when over the review budget) or removed (removed → keep the block with a
  History note and status `Blocked` reason "descoped", or delete only if the user confirms).
- New WIs get the next numbers (`wf.py next-id wi`); new tasks in existing `Planned` WIs get the next
  task numbers. Pull items from the plan's `## Backlog` section into WIs where they fit.
- **Present for approval before writing:** new, changed and moved WIs, the new order, and the size estimates. Nothing else
  is asked again.
- Bump `version` in front matter; add a History row "replan: <summary>" to every affected WI.
- Set each handled record to `Planned` and note the WI IDs in it.
- `validate` → 0 errors, show the diff summary to the user, Close-Out.
