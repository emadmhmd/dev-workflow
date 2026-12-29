# Evidence files (quality-gate proof records)

`gate dod` doesn't trust status claims. It reads proof files and checks that they belong to the code
that is here now. **Write them with the commands below, never by hand.** `<WI>` is the short or the
full ID; both write the same record.

## When is a record still valid?
Each record names the commit it was made at. It stays valid while the **code** is the same as in that
commit, so committing records and docs doesn't invalidate it. These paths are not code: `docs/`,
`.wf/evidence/`, `.wf/state/`, `CHANGELOG.md`, `AGENTS.md`. Anything else that changes, including a
test or `.wf/config.json`, makes the record out of date: run the command again. Commit the code before
recording; the commands refuse uncommitted changes.

## `docs/specs/<WI>/review.json` — independent review (P6)
```
python .wf/scripts/evidence.py record-review --wi <WI> --implementer "backend-dev@<session>" \
  --reviewer "backend-reviewer@<session>" --verdict "Verified" [--fixer "backend-dev@<session>"] \
  --dim R1="check + collect pass" --dim R2="…" --dim R3="…" --dim R4="N/A: no UI" --dim R5="N/A: no UI" \
  --dim R6="…" --dim R7="…" --dim R8="…"
```
Each `--dim` says what was run and where the evidence is. A dimension that was not run is left out, never
described as done; `Verified` is refused until all eight have a result and no Blocker/Major is open. Only R4,
R5 (no UI) and R7 (no E2E suite) can be `N/A: <why>`. A rejudge (`--fixer`) keeps the results of dimensions
it didn't run again; a full review starts from nothing.

The gate rejects the record when reviewer = implementer, reviewer = fixer, the verdict is Changes Requested, or
the review was reopened.
Name who really did the work; the names are the evidence.

## `docs/specs/<WI>/human-review.md` — human approval (P11)
```
python .wf/scripts/evidence.py check-approval --wi <WI>     # reads the pack, lists every gap, records nothing
python .wf/scripts/evidence.py record-approval --wi <WI> --reviewer "<real name>" \
  --decision approve|request-changes --notes "<their words>"
```
Fills § Verdict, including the revision. Only after the human's explicit answer. An approval is
refused while a comprehension question (`Q-WI…`) has no answer.

## `docs/specs/<WI>/results.json` — executed tests (never tested ≠ passed)
```
python .wf/scripts/results.py collect --wi <WI>        # runs the suites + coverage, writes the record
python .wf/scripts/results.py record-manual --wi <WI> --tc <TC> --result pass|fail \
  --expected "…" --actual "…" --artifact evidence/<file>
python .wf/scripts/results.py validate --wi <WI>
```
- `collect` runs `test_unit`, `test_integration`, `test_e2e` and `coverage` from the config. It accepts
  only JUnit and coverage files written by that run, and copies the JUnit files to `evidence/junit/`.
- Every non-manual TC must appear as a passing test whose name contains the TC ID. Skipped or flaky
  tests are findings, not verifications.
- Every manual TC needs expected, actual and an existing file under the spec folder. After a code
  change, manual TCs are tested again.
- JUnit files are found by common names (`junit*.xml`, `*-junit.xml`, `reports/**/*.xml`), coverage by
  `coverage-summary.json` (Istanbul), `coverage.json` (coverage.py) or `lcov.info`. Anywhere else: set
  `paths.junit_reports` / `paths.coverage_reports`. All test output must be git-ignored.

### Coverage
With `quality.coverage_scope: "changed"` (default), `quality.coverage_threshold` applies to the source
lines this WI changed (to whole changed files when the report is only a summary), and overall coverage may not fall below `quality.coverage_baseline` (stored by
`results.py baseline`; `null` = not checked). A changed file that is missing from the report fails;
list files that need no tests in `paths.coverage_ignore`. `"overall"` applies the threshold to the
whole project instead.

TDD provenance (`"tdd": {"TC-…": {"red": "evidence/…log", "green": "…"}}`) is checked when present;
`quality.require_tdd_evidence: true` makes it mandatory.

## `.wf/evidence/results.json` — test baseline and mutation score
```
python .wf/scripts/evidence.py record-baseline --wi <WI>
python .wf/scripts/evidence.py allow-tamper --wi <WI> --path <test> --finding <RV-ID> --note "<why>"
python .wf/scripts/evidence.py mutation-run --wi <WI> --command "<fast unit test command>"
```
- **Baseline:** freezes every test file at review start. Running it again only adds new files. New
  tests are always allowed; a changed or deleted one needs `allow-tamper`, which covers that exact
  version only. No baseline, or an empty one, fails the gate. After a re-specification, start over with
  `--reset --why "<reason>"`.
- **Mutation:** changes up to 12 lines this WI wrote, one at a time, and expects the tests to fail.
  The tests must pass first. A WI without such lines is recorded as not applicable.

## Review budget
`evidence.py budget` counts the source lines this branch changed, against
`quality.review_budget_max_lines`. Tests are shown but not counted. Docs, evidence, lock files and
generated files (plus `paths.budget_ignore`) are ignored.

## Forced overrides
`set-status --force` skips the gate, needs `--why "<reason>"` and is written into the plan History as
`[forced: <reason>]`. Only with the user's explicit agreement (`lifecycle.md`).
