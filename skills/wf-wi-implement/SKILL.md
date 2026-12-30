---
name: wf-wi-implement
description: Step 4 of the dev-workflow. Implements a Specified Work Item test-first — checks that all dependency WIs are Done, has the tester write failing tests from the test cases, then backend/frontend developers make them pass task by task, refactor, add E2E specs, and run the full self-check — committing per task. Use when the user says "wf-wi-implement WI-nn".
metadata:
  version: 1.3.0
  usage: "wf-wi-implement <WI-ID> [--models \"tester=…,backend-dev=…,frontend-dev=…\"]"
---

# wf-wi-implement — Step 4: TDD implementation

> **Kit check:** this skill belongs to kit 1.3.0. If `.wf/VERSION` differs, tell the user and stop before changing
> anything: an older project needs `wf-setup --upgrade`, an older plugin needs a plugin update. If a WI is between
> `In Review` and `Human Approved`, they may finish it first; then use the commands as the project's own `.wf/rules/`
> describe them.

**Entry status:** `Specified` (or `In Progress` to resume).
Read: `.wf/rules/wi-preamble.md` (run it), `.wf/rules/delegation.md`,
`.wf/rules/conventions-for-agents.md`. Roles: `tester`, `backend-dev`, `frontend-dev`.

## Procedure
1. **Preamble** — includes mission/model selection and branch `wi/<WI>` (create from main).
2. **Dependency gate (CR1)** — every WI in *Depends on* must be `Done` (`wf.py show <WI>` prints the
   unmet list). If not → stop, list them with status, suggest the next command; status stays
   `Specified`. Compare each dependency's as-built contract with PRD § *Dependency assumptions*;
   if they differ → stop and update the spec first (`wf-wi-plan <WI>` revision).
3. **DoR re-check** — `python .wf/scripts/wf.py gate dor <WI>` still passes (the spec may have been
   edited since). Then `wf.py set-status <WI> "In Progress" --by wf-wi-implement`.
4. **Red** — tester writes unit/integration tests for every TC with level unit/integration, TC ID in
   each test name/comment, and confirms each fails **for the right reason**. Assert the exact *Expected*
   value from the test case, on both sides of every limit; a test that only checks "no error" fails the
   **mutation score** (`quality.mutation_threshold`) at finalize. Commit
   `test(<module>): failing tests for <WI> [<WI>]`.
5. **Green** — per task in `tasks.md` order: delegate to `backend-dev` then `frontend-dev` (parallel
   only when the API contract is fixed and write sets are disjoint). Each developer: follows
   conventions, looks up library APIs with Context7 MCP (or official docs), adds **no dependency
   without an ADR**, runs its checks, commits `feat(<module>): <summary> [WI-nn.Tnn]`.
   After each task: `wf.py task-status <TASK> Done`.
6. **Refactor** — remove duplication/smells introduced by this WI; tests stay green.
7. **E2E** — tester implements this WI's `E2E-nnn` happy paths as Playwright specs in `e2e/`
   (TC/E2E IDs in test titles); update their status in `automation-test-cases.md` to Automated.
8. **Self-check** — `python .wf/scripts/wf.py check` (lint, typecheck, unit, integration, build) plus
   the E2E suite (`commands.test_e2e`) and `wf.py trace <WI> --code`. All must be green; fix and
   re-run (never by weakening tests). If something cannot be made green, set `Blocked` with the reason.
9. `wf.py set-status <WI> Implemented --by wf-wi-implement --note "<checks summary>"`.
10. **Last chance for test changes** — `wf-wi-review` starts by freezing every test file (the **test
    baseline**). From then on, changing an existing test needs a finding and `evidence.py allow-tamper`. Read the
    WI's tests once more and make any intended change now.
11. **Close-Out** (update code-register with new modules/components). Next: `wf-wi-review <WI>` —
    ideally in a **new session** so the review context is fresh.
