---
name: wf-adr
description: Records an Architecture Decision Record at any time — allocates the next ADR number, writes it from the template, adds it to the decision log, and records a Project Override when the decision deviates from a fixed document. Use when the user says "wf-adr \"<title>\"" or a hard-to-reverse decision needs recording.
metadata:
  version: 1.3.0
  usage: "wf-adr \"<title>\" [--status Proposed|Accepted] [--supersedes ADR-nnnn]"
---

# wf-adr — record a decision

> **Kit check:** this skill belongs to kit 1.3.0. If `.wf/VERSION` differs, tell the user and stop before changing
> anything: an older project needs `wf-setup --upgrade`, an older plugin needs a plugin update. If a WI is between
> `In Review` and `Human Approved`, they may finish it first; then use the commands as the project's own `.wf/rules/`
> describe them.

Read `.wf/rules/docs-policy.md` (ADR bar: hard to reverse, surprising without context, real
trade-off — or any deviation from a fixed doc).

1. If the decision does not meet the bar, say so and offer to skip it (easy-to-reverse, obvious choices
   are not ADRs). The user may insist.
2. `python .wf/scripts/wf.py next-id adr` → `ADR-nnnn`; slug from the title (kebab-case).
3. Ask only for what is missing (≤ 3 questions): context, decision, alternatives considered.
4. Write `docs/04-tech-specs/adr/ADR-nnnn-<slug>.md` from `.wf/templates/adr.tmpl.md` — keep it
   short; include *Considered options* / *Consequences* only when they add value. Accepting a dependency risk: list
   each advisory ID with its package and severity, so later reviews can recognise it.
5. Add a row to `docs/00-registers/decision-log.md`. If it supersedes an ADR, mark the old one
   `Superseded by ADR-nnnn` (both files + log).
6. If it deviates from a fixed doc (SAD, NFRD, runbook, conventions rules, methodology), add a row to
   § *Project Overrides* in `docs/00-registers/doc-register.md` and set status per the user (deviations
   take effect only when `Accepted`).
7. Record who decided: `python .wf/scripts/decisions.py record --wi <WI|PROJECT> --question "<title>"
   --options "a|b" --chosen "<pick>" --rationale "<why>" --by "<their name>" --human`. Leave out `--human` (and
   use `--by wf-adr`) only when no person chose.
8. Commit `docs(adr): ADR-nnnn <title>`; print the path.
