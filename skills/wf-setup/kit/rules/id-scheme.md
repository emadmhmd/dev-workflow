# ID & naming scheme (traceability)

| Artifact | Format | Example |
|---|---|---|
| Project code | 3–5 uppercase letters | `CRM` |
| Module | uppercase short name | `AUTH`, `BILL`, `USER` |
| Functional requirement | `FR-<MOD>-<nnn>` | `FR-AUTH-001` |
| Non-functional requirement | `NFR-<CAT>-<nnn>` (SEC, PERF, A11Y, SEO, REL, OPS, PRIV, I18N) | `NFR-SEC-004` |
| Business rule | `BR-<MOD>-<nnn>` | `BR-BILL-002` |
| Role | `ROLE-<NAME>` | `ROLE-ADMIN` |
| Work Item | `WI-<nn>-<kebab-slug>` | `WI-03-auth-login` |
| Task / user story | `WI-<nn>.T<nn>` | `WI-03.T02` |
| Acceptance criterion | `AC-WI<nn>-<nn>` | `AC-WI03-04` |
| Test case | `TC-WI<nn>-<nnn>` | `TC-WI03-014` |
| E2E (automation) case | `E2E-<nnn>` | `E2E-007` |
| Review finding | `RV-WI<nn>-<nnn>` | `RV-WI03-005` |
| Project review finding | `PR-<nnn>` | `PR-012` |
| ADR | `ADR-<nnnn>-<kebab-slug>` | `ADR-0007-jwt-refresh-strategy` |
| Intake (first plan or scope update) | `IN-<nnn>-<kebab-slug>` | `IN-002-loyalty-points` |
| Git branch | `wi/<WI-ID>` | `wi/WI-03-auth-login` |
| Commit | Conventional Commits + ID | `feat(auth): login form [WI-03.T02]` |

- Get the next free number with `python .wf/scripts/wf.py next-id <kind> [--wi WI-03] [--module AUTH]`
  (kinds: `adr wi fr nfr task ac tc e2e rv pr in`). Never reuse or renumber an ID.
- Spec folder: `docs/specs/<WI-ID>/` (no numeric prefix).
- Tests reference the TC they automate in the test name or a comment, e.g.
  `it('rejects wrong password [TC-WI03-004]', ...)` — `wf.py trace --code` relies on it.

**Traceability chain** (verified at plan, review and finalize):
`FR-AUTH-001` → `WI-03` → `WI-03.T02` → `AC-WI03-02` → `TC-WI03-014` → test file → code → `RV-WI03-005`.
