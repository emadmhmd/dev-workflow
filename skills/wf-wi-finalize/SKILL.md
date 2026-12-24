---
name: wf-wi-finalize
description: Step 9 of the dev-workflow. Closes a Human Approved Work Item — runs the Definition of Done gate, updates SDD/API docs to as-built, registers and CHANGELOG, moves remaining minor findings to the plan backlog, promotes recurring findings into convention Lessons, direct-merges the WI branch into main and marks the WI Done. Use when the user says "wf-wi-finalize WI-nn".
metadata:
  version: 1.0.0
  usage: "wf-wi-finalize <WI-ID>"
---

# wf-wi-finalize — Step 9: Definition of Done, merge, lessons

**Entry status:** `Human Approved`.
Read: `.wf/rules/wi-preamble.md` (run it), `.wf/rules/docs-policy.md`, `.wf/rules/findings.md`,
`.wf/checklists/dod.md`. Role: `doc-writer` (docs).

## Procedure
1. **Preamble** (branch `wi/<WI>`).
2. **Backlog the leftovers first** — every `Open` Minor/Nit finding the human did not require now:
   add a row to the plan's `## Backlog` section (create it at the end of the plan if missing):
   `| <finding ID> | <WI> | <module> | <severity> | <title> |` (header
   `| Item | From WI | Module | Severity | Title |`), then
   `wf.py update-finding <ID> --status Backlog --by wf-wi-finalize --note "moved to plan backlog"`.
3. **DoD gate** — `python .wf/scripts/wf.py gate dod <WI> --run` (tasks, findings, human approval,
   TC → test mapping, lint/types/tests/build, **+ evidence checks: test tamper, review budget,
   mutation score**) + coverage (`commands.coverage` ≥
   `quality.coverage_threshold`) + E2E suite green + the judgement items in `dod.md`.
   Before it: run `python .wf/scripts/evidence.py mutation-run --wi <WI> --command "<unit test cmd>"`
   (only if `quality.mutation_threshold` is set) — tests must FAIL on deliberately broken code.
   Any failure → stop, report, status unchanged (suggest `wf-wi-fix` or the specific action).
4. **Docs to as-built** (doc-writer): SDD (ERD, flows) and the API contract match the code;
   code-register rows for new/changed modules; `automation-test-cases.md` statuses → Passing;
   `CHANGELOG.md` entry from `.wf/templates/changelog-entry.tmpl.md`; doc-register rows.
5. **Lessons (P10)** — compare this WI's findings with findings of earlier Done WIs
   (`docs/specs/*/findings.md`). A category of issue that occurred in **≥ 2 WIs** → append a lesson
   to the matching `docs/04-tech-specs/conventions/<fe|be|db|api|git>.md` § *Lessons*
   (`- **L-nn** (<date>, from RV-… in WI-…, WI-…): <rule>. Check: <how to verify>.`). Critical ones
   (security, data loss) also go to `AGENTS.md` § Critical lessons. Lessons are the only allowed
   edit to conventions without an ADR.
   **Human patterns (assistant rule):** run `python .wf/scripts/decisions.py patterns` — when the
   human has made the same call ≥ `quality.human_pattern_threshold` times (default 3), PROPOSE
   to a convention lesson (wording: "the human consistently chooses X for Y —
   confirm to promote"). The kit accumulates the engineer's judgment; it never auto-writes it.
6. **Commit on the branch** — `docs(<module>): finalize <WI> [<WI>]`.
7. **Direct merge (D6)** into `git.main_branch`:
   `git switch <main>` → `git merge --squash wi/<WI>` (or `--no-ff` if `git.squash` is false) →
   commit `feat(<module>): <WI title> [<WI>]` → `git branch -D wi/<WI>` (squash) or `-d`.
   Merge conflict → stop and ask the user; do not resolve blindly. Push only if `git.push` is true or
   the user asks.
8. `wf.py set-status <WI> Done --by wf-wi-finalize --note "DoD passed; merged <sha>"` → `wf.py sync <WI>`
   → commit `chore(wf): <WI> done [<WI>]` on main.
9. **Close-Out**. Suggest the next WI (`wf.py status`), or `wf-project-review` when the milestone's
   WIs are all Done.
