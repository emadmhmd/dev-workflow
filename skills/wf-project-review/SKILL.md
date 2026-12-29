---
name: wf-project-review
description: Step 10 of the dev-workflow. Heavy whole-system review before a release or milestone — full security audit (threat model, OWASP Top-10 + API Top-10, authz matrix of every role × endpoint), performance, accessibility/SEO, architecture, docs currency and a runbook dry-run from a fresh clone — ending in a filled readiness check and a Go / No-Go verdict. Use when the user says "wf-project-review" or asks whether the project is release-ready.
metadata:
  version: 1.2.0
  usage: "wf-project-review [--scope full|security|perf] [--models \"…\"]"
---

# wf-project-review — Step 10: release readiness

> **Kit check:** this skill belongs to kit 1.2.0. If `.wf/VERSION` differs, tell the user and stop before changing
> anything: an older project needs `wf-setup --upgrade`, an older plugin needs a plugin update. If a WI is between
> `In Review` and `Human Approved`, they may finish it first; then use the commands as the project's own `.wf/rules/`
> describe them.

No WI; run on the main branch at a clean commit. Read: `.wf/rules/conventions-for-agents.md`,
`.wf/rules/delegation.md`, `.wf/rules/severity.md`, `docs/01-methodology/readiness-check.md`.
Roles (fresh contexts): `pen-tester` (full mode), `backend-reviewer`, `frontend-reviewer`,
`ui-judge`, `tester`. Mission: `wf.py mission start wf-project-review --models "…"`.
Scope: `full` (default) runs everything; `security` runs §2 + §7; `perf` runs §3 + §7.

Output: `docs/reviews/project-review-<date>.md` from `.wf/templates/project-review.tmpl.md`;
findings `PR-nnn` (`wf.py next-id pr --count N`) written into that report.

## Procedure
1. **Baseline** — `wf.py status` (all release WIs Done?), `wf.py validate`, `wf.py check`, full E2E
   suite, coverage, `commands.static_analysis`, `commands.dependency_audit`. Record commit sha.
2. **Security (full)** — pen-tester full mode with `.wf/checklists/security-full-checklist.md`:
   system threat model → `docs/reviews/threat-model-<date>.md` (template `threat-model.tmpl.md`);
   OWASP Top-10 + API Top-10; **authz matrix test** — every role × every endpoint vs the FRD roles
   matrix, incl. unauthenticated and cross-tenant; session/token lifecycle; secrets & config;
   dependency CVEs; container/Docker hardening; headers/CSP; rate limiting; security-event logging;
   data protection. Local/dev environment and dummy users only.
3. **Performance** — load smoke test on key endpoints vs NFRD budgets, slow queries / N+1, bundle
   sizes, Core Web Vitals on key pages (Lighthouse via Playwright where available).
4. **Accessibility & SEO** — ui-judge full-site audit with `a11y-checklist.md` (axe on every route,
   keyboard walk of core journeys) and SEO basics on public pages.
5. **Architecture** — reviewers: SAD boundary violations, dead code, duplication across modules,
   ADR consistency (code still matches Accepted ADRs; superseded ones marked).
6. **Docs** — every doc in `doc-register.md` current (version/date vs last change); CHANGELOG complete.
   **Runbook dry-run**: fresh clone into a temp directory → install → build → test → run → deploy to
   staging only if the runbook defines it and the user confirms. Log each step's result.
7. **Readiness check** — fill every section of `readiness-check.md` (✔ / ✘ / N/A + evidence) into the
   report. Verdict **GO** only if open Blocker = 0, Major = 0 (or each Major accepted by the human with
   an ADR) and every readiness section passes; otherwise **NO-GO** with the blocking list.
8. Present the verdict and the top issues to the user. For NO-GO, propose fix WIs (`wf-impl-plan
   --replan`) or backlog rows.
9. **After a deploy** (only when the user says the release was deployed; never deploy yourself) — write
   `docs/reviews/release.json` with the user (format: header of `.wf/scripts/delivery.py`): candidate
   revision, pipeline run, QA / product / UAT acceptance by three different people, authorizer, tested
   rollback, smoke checks. Ask for facts you don't have; never fill in a person or a result yourself. Then
   `python .wf/scripts/delivery.py docs/reviews/release.json` must print `PASS`. Report each problem it lists.
10. **Close-Out** (doc-register rows for the report and threat model).
