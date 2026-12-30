---
name: wf-wi-review
description: Step 5 of the dev-workflow. Reviews an Implemented Work Item in fresh contexts across eight dimensions — automated quality, spec conformance, code quality, UI/UX, non-functional (a11y/SEO/perf), manual-style test execution, E2E regression and light security — writing every finding to the WI's single findings.md (Source = Review) and setting Verified or Changes Requested. Use when the user says "wf-wi-review WI-nn".
metadata:
  version: 1.3.0
  usage: "wf-wi-review <WI-ID> [--models \"…\"]"
---

# wf-wi-review — Step 5: multi-dimension review

> **Kit check:** this skill belongs to kit 1.3.0. If `.wf/VERSION` differs, tell the user and stop before changing
> anything: an older project needs `wf-setup --upgrade`, an older plugin needs a plugin update. If a WI is between
> `In Review` and `Human Approved`, they may finish it first; then use the commands as the project's own `.wf/rules/`
> describe them.

**Entry status:** `Implemented` (or `In Review` to resume). After fixes use `wf-wi-rejudge`, not this.
Read: `.wf/rules/wi-preamble.md` (run it), `.wf/rules/delegation.md`, `.wf/rules/severity.md`,
`.wf/rules/findings.md`, `.wf/rules/evidence.md`. Roles (all **fresh context, read-only on source**): `backend-reviewer`,
`frontend-reviewer`, `ui-judge`, `tester`, `pen-tester`.

Separation of duties (P6): if this session implemented the WI and your platform has no sub-agents,
stop and tell the user to run this command in a **new session** (or produce the reviewer prompts per
`delegation.md` fallback). With sub-agents, start the roles: this command is the user's request for them.

Reopened or repeated review → run **every** dimension again; never reuse an earlier round's reading.

## Procedure
1. **Preamble**; `wf.py set-status <WI> "In Review" --by wf-wi-review`.
   Ensure `docs/specs/<WI>/findings.md` exists (`wf.py add-round` / `add-finding` create it from the
   template). Compute the diff: `git diff <main>...wi/<WI>` (+ untracked files).
   **Review budget**: `python .wf/scripts/evidence.py budget` — if the source lines exceed
   `quality.review_budget_max_lines`, STOP: split the WI instead of reviewing a giant diff.
   **Test baseline**: `python .wf/scripts/evidence.py record-baseline --wi <WI>` — freezes every test
   file NOW; the DoD gate fails if one changes later without an authorisation. If the WI was
   re-specified and implemented again since an earlier review, add `--reset --why "<reason>"`.
2. **Run the dimensions** — in parallel where write sets allow (all reviewers only append findings
   through `wf.py add-finding`, which is lock-safe). Every finding uses `"source": "Review"`.

| # | Dimension | Who | What |
|---|---|---|---|
| R1 | Automated quality | orchestrator | `wf.py check`, `commands.static_analysis`, `commands.dependency_audit`, then `python .wf/scripts/results.py collect --wi <WI>` (runs all suites + coverage and records them) and `results.py validate --wi <WI>`. Each failure = finding (build/test failure → Blocker). Exception: a dependency advisory that an `Accepted` ADR already covers (same advisory, same package, severity not higher) → name the ADR in the R1 result, no finding. Any other advisory is a finding. |
| R2 | Spec conformance | BE + FE reviewer | Every AC met; API matches contract; traceability (`wf.py trace <WI> --code`); scope creep. |
| R3 | Code quality | BE + FE reviewer | Conventions (+ Lessons), SAD boundaries, naming, duplication, error handling, logging, test quality, smell baseline. |
| R4 | UI/UX | ui-judge | Design-direction fidelity, hierarchy, spacing, typography, states, responsiveness, copy; trivial polish allowed (logged). |
| R5 | Non-functional | ui-judge + tester | a11y (axe, keyboard, contrast), SEO basics, perf budgets (Lighthouse/bundle, query counts). |
| R6 | Manual-style testing | tester | Execute **all** TCs via Playwright MCP (browser) and API/CLI calls; note pass/fail + evidence in `test-cases.md` (*Last result*). For every TC with level `manual`, also run `results.py record-manual` (`.wf/rules/evidence.md`) — the DoD gate reads that record, not the note. |
| R7 | Automation regression | tester | Full `e2e/` suite (all WIs' happy paths) — already run by `collect` in R1; analyse its result. |
| R8 | Light security | pen-tester | Threat-model mitigations, authz on every new endpoint, validation, secrets, headers, OWASP quick pass on the changed surface. |

   No UI in this WI → R4/R5 recorded as "N/A — no UI surface". Brief each role per `delegation.md`
   (spec folder + diff only). Finding JSON for `add-finding`:
   `{"severity","dimension","source":"Review","location","title","evidence","expected_vs_actual","suggested_fix","links":[...]}`.
3. **Consolidate** — read `findings.md`; merge duplicates (keep the earliest ID, mark the other
   `Resolved` with note "duplicate of …"); check each severity against `severity.md` (adjust with a
   History note if inflated/deflated). Fill the *Review dimensions run* and *Automated quality* tables.
4. **Verdict** — first list any dimension that was not run. One missing → run it; if you can't, stop, tell the
   user what blocks it and leave the status `In Review`. Then: open Blocker or Major → `Changes Requested`;
   else → `Verified`.
   Record it: `python .wf/scripts/evidence.py record-review --wi <WI> --implementer "<role@session that built it>"
   --reviewer "<role@session that ran this review>" --verdict "<verdict>"
   --dim R1="<what ran + evidence>" … --dim R8="…"` (writes `review.json`; no UI → `--dim R4="N/A: <why>"`). Take the
   implementer from the mission log or the commits; if you can't tell who it was, ask — never invent a name.
   `wf.py add-round --wi <WI> --type Review --by wf-wi-review --verdict "<verdict> @<short HEAD sha>"`
   then `wf.py set-status <WI> "<verdict>" --by wf-wi-review --note "B<n> M<n> m<n>"`.
5. **Close-Out**. Next: `wf-wi-fix <WI>` (Changes Requested) or `wf-wi-human-review <WI>` (Verified).
