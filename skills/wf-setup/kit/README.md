# .wf — dev-workflow kit (v1.1.0)

This folder makes the project's spec-driven + test-driven workflow **self-contained and portable**:
anyone who clones the repo, with any AI coding tool, has everything needed. Commit it.

| Path | What |
|---|---|
| `config.json` | Project name/code, paths, run/test commands, quality gates, git policy |
| `rules/` | Shared rules every `wf-*` command follows (preamble, close-out, lifecycle, findings, …) |
| `roles/` | Tool-agnostic sub-agent roles (doc-writer, tester, devs, reviewers, ui-judge, pen-tester) |
| `templates/` | Every document template |
| `checklists/` | DoR, DoD, code/UI/a11y/security checklists |
| `scripts/wf.py` | Deterministic helper (statuses, IDs, validation, traceability, gates, findings, xlsx) |
| `scripts/evidence.py`, `results.py` | Proof records for the DoD gate — see `rules/evidence.md` |
| `scripts/decisions.py` | Decision log and the human's recurring choices |
| `scripts/delivery.py` | Checks a release record (`wf-project-review`) |
| `state/` | Runtime state (git-ignored) |
| `MCP-SETUP.md` | How to configure Context7 + Playwright MCP in each AI tool |

Quick reference: `python .wf/scripts/wf.py --help`. Methodology: `docs/01-methodology/methodology.md`.
Upgrade: run `wf-setup --upgrade` with a newer plugin/skills version.
