# Changelog

## Unreleased

## 1.3.0 — 2026-12-30
**Upgrading a project:** run `wf-setup --upgrade`. Finish Work Items between `In Review` and `Human Approved` first. Plans
stay valid. The first `wf-project-plan` afterwards asks which files in `docs/02-brainstorm/` are new and archives the rest;
until then `wf-status` counts them as waiting.

- `docs/02-brainstorm/` is the inbox for new inputs, at the start and for every scope change. `wf-project-plan` archives
  what it planned in `archive/IN-nnn-<slug>/` with a record, `intake.md`. `next-id in`, `wf.py status` and `validate` know
  the records; an uncovered FR is only a warning while its record is `Pending plan` (7.57).
- `wf-project-plan` on a project that has FRs updates the scope: it asks only about the change, shows the affected FRs
  and Work Items for approval and leaves the rest untouched. A stopped run continues where it was (7.58).
- `wf-impl-plan --replan` works from the records and orders `Planned` Work Items by an optional **Urgency** (High, Normal,
  Low). `lifecycle.md` says what happens to a Work Item in each status. The plan template has the `## Backlog` section (7.59).
- `brand/` holds the product's own logo, colours and fonts, fixed in every design sample; `ui-inspiration/` holds
  screenshots of other websites, with a new question about what to take from each. Design samples now differ in page
  layout and also appear when a brand exists (7.60).
- `wf-setup` creates the new folders and `wf-status` reports waiting files and open records (7.61).

## 1.2.0 — 2026-12-29
**Upgrading a project:** run `wf-setup --upgrade`. Finish Work Items between `In Review` and `Human Approved` on
the old kit first; otherwise review and approve them again, because `review.json` now needs a result per
dimension. `Done` ones are not affected. The upgrade shows the changes for `AGENTS.md` (rule 12) and asks before applying them.

- `record-review` takes one `--dim` per review dimension and refuses `Verified` when one is missing or a
  Blocker/Major is open. `set-status` refuses `Verified` and `Human Approved` without valid records (7.39).
- Running a skill is the user's request for its sub-agents and local commits; the review roles are never
  done inline (7.40).
- A `Verified` WI can be reopened with `--why`; the old verdict then stops counting. `--force` is refused without
  `--why`, and only the user can ask for it (7.41).
- The DoR gate refuses a test case level other than `unit`, `integration`, `e2e` or `manual` (7.42).
- `wf-wi-human-review <WI> --done` reads the pack after you filled it in, lists every gap at once and records
  it after one "yes". An existing pack is no longer rebuilt over your answers, and the change is explained before
  the questions (7.46).
- Upgrades are checked first: `wf.py upgrade-check` stops on uncommitted changes, another branch or a WI in review,
  including on its own branch, and shows what changed for `AGENTS.md`. Every skill compares its version with the
  project's (7.56).
- A dependency advisory already accepted in an ADR is not raised again by later reviews (7.48).
- The skills record the human's choices with `--human` and their name (7.44).

## 1.1.0 — 2026-12-28
**Upgrading a project:** run `wf-setup --upgrade`. It reports the old and new version and any test pattern
that matches no file. Work Items between `In Review` and `Human Approved` need their evidence recorded
again; `Done` ones are not affected. The tests must write JUnit XML and coverage files
(`.wf/rules/evidence.md`).

### The skills write the evidence themselves
- `wf-wi-review` and `wf-wi-rejudge` record `review.json` (7.11); manual test cases are recorded for the
  gate, not only noted in `test-cases.md` (7.13); `wf-wi-human-review` records the approval with its
  revision (7.12).
- `gate dod --raise-findings` turns changed tests and a low mutation score into findings
  (Source = Finalize) and moves the WI to `Changes Requested`, so `wf-wi-fix` can start (7.10).

### Planning
- `wf-impl-plan` sizes Work Items to 60–70% of the review budget (7.14).
- `wf-wi-plan` and `wf-wi-implement` ask for exact expected values and warn before tests are frozen (7.15).
- `wf-project-plan` asks whether it is an MVP, a POC or a full build and scopes accordingly (7.16), and lets the
  user choose the design from rendered samples (7.19).
- The PRD plans the wording of every UI state; the DoR gate fails when a state has none (7.18).

### Setup and upgrade
- `wf-setup` asks which license to use when the file is a placeholder (7.17), prepares services, env files
  and browsers or lists what is missing (7.21), and names the exact `AGENTS.md` headings to copy (7.23).
- `wf.py placeholders` lists unresolved `{{...}}` in docs, and `--update-register` marks those docs
  `Draft` (7.22, 7.31).
- `wf.py upgrade-config` adds new config keys and reports known-bad values (7.37).
- The evidence guide is now part of every project (`.wf/rules/evidence.md`); `delivery.py` is used by
  `wf-project-review` after a deploy. Removed `intake.py`, which no skill used (7.36).

### A Work Item can reach `Done` without `--force`
- Evidence is tied to the reviewed code instead of one commit: committing records and docs, or
  squash-merging, no longer invalidates it; any change to code, tests or config does. `wf-wi-finalize`
  now sets `Done` on the branch, before the merge (7.24).
- New commands write the records: `evidence.py record-review`, `evidence.py record-approval`,
  `results.py collect`, `results.py record-manual` (7.29).
- `evidence.py` accepts short and full WI IDs and rejects unknown ones (7.25).
- `test_globs` support braces; a missing or empty baseline fails the gate; `doctor` reports patterns
  that match nothing (7.26).
- Comprehension answers are checked wherever they stand in the pack, and each must be filled (7.27).
- `results.py` reads the config and reports from the project root, so the coverage threshold is really
  enforced (7.32). It applies to the lines a WI changed; overall coverage may not fall below
  `quality.coverage_baseline` (7.33).
- New tests are no longer reported as tampering; `allow-tamper` covers one version of a file (7.34).
- The review budget counts source lines only and reads its limit from the config (7.35).
- Mutation testing changes only lines the WI wrote, produces code that parses, and stays within the
  requested number (7.28).
- `tests/test_lifecycle.py` runs a Work Item from baseline to a merged `Done` (7.30).

### Earlier
- Fixed: `evidence.py` and `wf.py gate dod` restored to include the engineering-evidence layer
  (mutation score, test tamper-check, review budget, debug journal, comprehension questions)
  that PR #3 added — a conflicting merge (`8ffc58c1`, reconciling it against PR #1's independently
  created `evidence.py` of the same name) had silently kept the older file and dropped PR #3's
  implementation, even though the PR's own checklist/config/SKILL.md changes had merged fine. Six
  tests in `tests/test_evidence.py` were failing against `main` as a result; the suite is 64/64
  green again. `wf.py gate dod` now actually runs the tamper/budget/mutation-threshold checks that
  `checklists/dod.md` and `config.tmpl.json` already described.
- Added: `.github/workflows/tests.yml` runs `pytest tests/` on every push and PR to `main`, so a
  regression like the one above fails a check instead of merging silently.
- ZCode plugin: `.zcode-plugin/plugin.json` (the same 14 skills, 8 sub-agents and 3 hooks), with
  `hooks/zcode-hooks.json` + `hooks/run-hook.cmd` so the hooks also run when ZCode starts them with
  cmd.exe on Windows, and `mcp/npx-launcher.cjs` so the MCP servers start without a shell.
- Claude Code hooks moved from `hooks/hooks.json` to `hooks/claude-hooks.json` (declared in
  `.claude-plugin/plugin.json`), because ZCode loads `hooks/hooks.json` automatically as well.
- Evidence-backed quality gates (PR #1): `run_checks` fails when nothing executed or an unknown
  check name is given; the `dod` gate requires revision-bound `review.json` + `results.json`
  evidence via a strict human-approval parser (`evidence.py`, `results.py`); `set-status` to
  Specified/Done re-runs its gates, and `--force` now requires `--why`.
- Adaptive intake, mission recovery, delivery evidence (PR #2): risk/impact-based routing
  (`intake.py`) across quick/bug/hotfix/refactor/migration/feature; one active mission per
  workspace with checkpoints and budget warnings (`wf.py mission`); `delivery.py` validates
  `release.json` (role-separated acceptance, tested rollback, post-deploy smoke checks).
- Assistant-mode layer (PR #4): a decision ledger (`.wf/evidence/decisions.jsonl`) recording every
  non-obvious choice's rationale; `wf-status` opens with a brief (active mission, recent decisions,
  "NEEDS YOU" items); a human-learning log detects repeated same-question/same-answer patterns and
  proposes — never auto-writes — promoting them to a convention.

## 1.0.0 — 2026-12-16
First release, built from design spec v0.1 plus the review answers (D1–D8) and change requests (CR1–CR4).
- 14 skills (`wf-setup` … `wf-project-review`, `wf-status`, `wf-adr`, `wf-tracker`) in Agent Skills format.
- Portable project kit (`.wf/`): rules, 8 roles, 22 templates, 7 checklists, fixed-doc starters, methodology.
- `wf.py` helper: show, status, validate, trace, gate, check, next-id, set-status, task-status, sync,
  scaffold-spec, add-finding, update-finding, add-round, mission, tracker (xlsx), agents, vendor, githooks, doctor.
- Claude Code plugin: 8 sub-agents (`model: inherit`), hooks (fixed-doc guard, format/lint on edit,
  checks on Stop during implement/fix), Context7 + Playwright MCP.
- `install.py` for Codex, Cursor, Gemini CLI, Copilot, OpenCode and the shared `~/.agents/skills`.
