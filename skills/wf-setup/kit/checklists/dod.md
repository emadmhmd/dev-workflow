# Definition of Done (wf-wi-finalize)

Automated part: `python .wf/scripts/wf.py gate dod <WI>`. How each record is made: `.wf/rules/evidence.md`.

- [ ] All tasks `Done`; every TC mapped to an automated test (`wf.py trace <WI> --code`) or recorded as manual evidence
- [ ] Unit + integration tests pass; coverage of the changed code ≥ threshold (`quality.coverage_threshold`, from NFRD) and overall coverage not below `quality.coverage_baseline`
- [ ] Lint, format, type-check, static analysis clean
- [ ] No open Blocker/Major findings; Minor/Nit either Resolved or moved to Backlog tasks
- [ ] E2E happy paths for this WI in `e2e/` and passing (full suite green)
- [ ] Human approval recorded in `human-review.md` **with comprehension answers** (Q-WI-n questions)
- [ ] Test tamper-check clean: a baseline exists and no test in it changed without a finding ID (`evidence.py tamper-check --wi <WI>`)
- [ ] Mutation score ≥ `quality.mutation_threshold` (`evidence.py mutation-run`) — tests fail when this WI's code is broken
- [ ] Review budget respected: source lines ≤ `quality.review_budget_max_lines` (`evidence.py budget`)
- [ ] Docs updated: SDD/API spec as-built, doc-register, code-register, CHANGELOG, automation-test-cases; ADRs recorded
- [ ] Tracker updated; branch merged into main (direct merge)
