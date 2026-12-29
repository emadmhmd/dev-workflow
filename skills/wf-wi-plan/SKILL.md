---
name: wf-wi-plan
description: Step 3 of the dev-workflow. Specifies one Work Item end to end — context pack, PRD (acceptance criteria, validation, API contract, data, UI states, NFRs, light threat model), tasks and test cases — then checks the Definition of Ready and sets the WI to Specified. WIs can be specified ahead of their dependencies. Use when the user says "wf-wi-plan WI-nn" or wants to spec the next work item.
metadata:
  version: 1.2.0
  usage: "wf-wi-plan <WI-ID>"
---

# wf-wi-plan — Step 3: specify a Work Item

> **Kit check:** this skill belongs to kit 1.2.0. If `.wf/VERSION` differs, tell the user and stop before changing
> anything: an older project needs `wf-setup --upgrade`, an older plugin needs a plugin update. If a WI is between
> `In Review` and `Human Approved`, they may finish it first; then use the commands as the project's own `.wf/rules/`
> describe them.

**Entry status:** `Planned` (or `Specified` to revise; or `Changes Requested`/`Blocked` when a
review escalated a spec gap — then revise only the affected parts and keep IDs).
Dependencies do **not** need to be Done (CR1) — you may plan ahead.

Read: `.wf/rules/wi-preamble.md` (run it), `.wf/rules/conventions-for-agents.md`,
`.wf/rules/id-scheme.md`, `.wf/rules/delegation.md`. Roles: `doc-writer` (PRD, tasks, context),
`tester` (test cases).

## Procedure — Specify → Clarify → Plan → Tasks → Test → Analyze
1. **Preamble** (`wi-preamble.md`). Specs are committed on the main branch.
   Run `python .wf/scripts/wf.py scaffold-spec <WI>` to create the spec files from templates.
2. **Context pack** → `docs/specs/<WI>/context.md`: only the FRD sections (FRs, roles rows,
   validation rows), SDD parts, conventions files, related ADRs, existing code paths and
   dependency-WI contracts this WI needs (≤ ~5 docs), plus an explicit **Do NOT load** list.
   Then load only those.
3. **Dependencies (CR1).** For each WI in *Depends on*: if Done → read its as-built contract
   (SDD/API spec/code); if specified but not Done → read its PRD contract; if only Planned → write
   the interface you assume in PRD § *Dependency assumptions* (marked "verify at implement start").
4. **Specify (PRD)** — doc-writer fills `prd.md` from the template: goal, scope / out-of-scope, user
   stories, **acceptance criteria** `AC-WInn-nn` in Given/When/Then (every FR ≥ 1 AC), attribute
   validation (every input), business rules, roles & permissions, error handling, **UI** (states:
   empty, loading, error, success, permission-denied; UX notes — see step 4a), **API contract**,
   data & migrations, **NFRs** from the NFRD (perf budget, a11y, SEO, logging, i18n, privacy),
   **light threat model** (STRIDE on new surfaces: assets, entry points, threats, mitigations),
   risks, traceability matrix.
   4a. **Shape the UI (if any)** against `design-direction.md`: job & audience, primary action,
   hierarchy, layout & responsiveness, realistic content ranges (min/typical/max), states and
   transitions. Intent, not CSS. Do not invent a new visual direction. Then write the **Copy** table in § 9:
   the actual wording for every state marked `yes`, on every screen (headline or message, and the button or
   link label). An empty state says what will appear here and how to start; an error says what happened and
   what to do next. The DoR gate fails when a marked state has no copy.
5. **Clarify** — list ambiguities. Ask the user ≤ 5 questions with recommended answers, or record
   each as an assumption with owner + default in PRD § Open questions.
6. **Plan & tasks** — `tasks.md`: per task the approach (layers, files, patterns), order, TC IDs it
   makes pass, done criteria. Keep the task list in sync with the plan's task table (add/rename via
      the plan; new task IDs from `wf.py next-id task --wi <WI>`). If an approach is non-trivial, score
      options with `docs/01-methodology/compare-approach.md`, present the top 2–3 with tradeoffs to
      the human BEFORE writing the spec around one, and record the outcome:
      `python .wf/scripts/decisions.py record --wi <WI> --question "<the fork>" --options "a|b|c"
      --chosen <pick> --rationale "<tradeoff in one line>" --by "<their name>" --human`.
      Then the ADR (assistant rule: the human picks at forks; you document, they decide).
7. **Test cases** — tester fills `test-cases.md`: positive, negative, edge, boundary, security
   (authz per role, IDOR, injection, rate limit), a11y, UI states; each with ID `TC-WInn-nnn`, linked
   AC/FR/task, level (exactly `unit`, `integration`, `e2e` or `manual`; the DoR gate refuses others), preconditions, steps,
   data, expected.
   *Expected* is a specific value or behaviour a test can pin down ("returns 401 with code
   `ACCOUNT_LOCKED`", "total is 107.50"), never just "no error" or "status 200": the mutation check at
   finalize breaks the code on purpose and fails the WI if no test notices. For each limit or comparison
   in the rules, add a case on both sides of it (4 attempts and 5).
   Happy paths → `docs/03-product/automation-test-cases.md` as `E2E-nnn` (`wf.py next-id e2e`).
8. **Analyze (consistency)** — `python .wf/scripts/wf.py trace <WI>` must report 0 gaps: every FR →
   task → AC → TC; no task without FR; no conflict with SAD/NFRD/conventions (else ADR).
9. **DoR gate** — `python .wf/scripts/wf.py gate dor <WI>` (automated) + every judgement item of
   `.wf/checklists/dor.md`. Pass → `wf.py set-status <WI> Specified --by wf-wi-plan --note "DoR passed"`.
   Fail → list the gaps; status unchanged.
10. **Close-Out** (`.wf/rules/close-out.md`); commit `docs(<module>): specify <WI> [<WI>]`.
    Next: `wf-wi-implement <WI>` if all dependencies are Done, otherwise `wf-wi-plan <next WI>`
    or work on the dependencies first.
