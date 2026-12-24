# Changelog

## Unreleased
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
