"""One Work Item from baseline to Done with the documented commands only: no --force and no evidence
file written by the test (7.30). Every negative case starts from the same passing state."""
import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_plugin as plugin  # noqa: E402

PY = sys.executable
WI = "WI-02"
FULL = "WI-02-auth-login"


def dims(**changed):
    """--dim arguments for a complete review of a WI without UI; R6=None leaves R6 out."""
    done = {f"R{i}": "no findings, evidence/login.png" for i in range(1, 9)}
    done.update(R4="N/A: no UI surface", R5="N/A: no UI surface")
    done.update(changed)
    return [x for k, v in done.items() if v is not None for x in ("--dim", f"{k}={v}")]


# A real, tiny test runner: runs test_* functions, writes JUnit XML and coverage.py-style JSON.
RUNNER = '''
import ast, importlib.util, json, pathlib, sys, traceback
from xml.sax.saxutils import quoteattr
root = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(root / "api")); sys.dont_write_bytecode = True
hits = {}
def tracer(frame, event, arg):
    f = pathlib.Path(frame.f_code.co_filename)
    if f.parent != root / "api":
        return None
    if event == "line":
        hits.setdefault(f.name, set()).add(frame.f_lineno)
    return tracer
sys.settrace(tracer)
cases, failed = [], 0
for p in sorted((root / "api").glob("test_*.py")):
    spec = importlib.util.spec_from_file_location(p.stem, p); m = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(m)
    except Exception:
        failed += 1; traceback.print_exc(); continue
    for name, fn in vars(m).items():
        if name.startswith("test_"):
            try:
                fn(); cases.append(f"<testcase name={quoteattr(fn.__doc__ or name)}/>")
            except Exception as e:
                failed += 1; cases.append(f"<testcase name={quoteattr(fn.__doc__ or name)}><failure/></testcase>")
sys.settrace(None)
(root / "reports").mkdir(exist_ok=True)
(root / "reports/junit.xml").write_text("<testsuite>" + "".join(cases) + "</testsuite>")
files = {}
for p in sorted((root / "api").glob("*.py")):
    if p.name.startswith("test_"):
        continue
    lines = {n.lineno for n in ast.walk(ast.parse(p.read_text())) if isinstance(n, ast.stmt)}
    files[f"api/{p.name}"] = {"summary": {"covered_lines": len(lines & hits.get(p.name, set())), "num_statements": len(lines)}}
(root / "reports/coverage.json").write_text(json.dumps({"files": files}))
sys.exit(1 if failed else 0)
'''
CODE = '''def login(user, password):
    if user == "ana" and password == "secret":
        return "token"
    return None


def locked(attempts):
    return attempts >= 5
'''
TESTS = '''from login import locked, login


def test_ok():
    "TC-WI02-001 valid login"
    assert login("ana", "secret") == "token"


def test_bad():
    "TC-WI02-002 wrong password or user"
    assert login("ana", "no") is None
    assert login("bob", "secret") is None


def test_lock():
    "TC-WI02-003 locks at five attempts"
    assert locked(5) is True
    assert locked(4) is False
'''


class Lifecycle(plugin.Project):
    def git(self, *args, ok=True):
        r = subprocess.run(["git", "-c", "user.name=QA", "-c", "user.email=qa@example.org", *args], cwd=self.tmp,
                           capture_output=True, text=True, encoding="utf-8")
        if ok:
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r

    def commit(self, msg):
        self.git("add", "-A")
        self.git("commit", "-m", msg)

    def tool(self, script, *args, ok=True):
        r = subprocess.run([PY, str(self.tmp / ".wf/scripts" / script), *args], cwd=self.tmp, capture_output=True,
                           text=True, encoding="utf-8")
        if ok:
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r

    def write(self, rel, text):
        p = self.tmp / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def config(self, **sections):
        p = self.tmp / ".wf/config.json"
        cfg = json.loads(p.read_text(encoding="utf-8"))
        for k, v in sections.items():
            cfg[k].update(v)
        p.write_text(json.dumps(cfg, indent=2), encoding="utf-8")

    def setUp(self):
        super().setUp()
        self.d = self.tmp / "docs/specs" / FULL
        run = f'"{PY}" run_tests.py'
        self.config(paths={"client": "web", "server": "api", "test_globs": ["api/**/{test_*,*_test}.py"]},
                    commands={"test_unit": run, "coverage": run})
        self.write("run_tests.py", RUNNER)
        self.write(".gitignore", "reports/\n.wf/state/\n*.lock\n")
        # old, untested code: the project as a whole is far below the 80% threshold
        self.write("api/legacy.py", "def old(x):\n" + "    x = x + 1\n" * 60 + "    return x\n")
        self.git("init", "-b", "main")
        self.wf("scaffold-spec", WI)
        self.write(f"docs/specs/{FULL}/context.md", "# Context\n## Load\n- prd.md\n## Do NOT load\n- brainstorm\n")
        self.write(f"docs/specs/{FULL}/prd.md",
                   "# PRD\n## Acceptance criteria\n| AC ID | Given | When | Then | FR |\n|---|---|---|---|---|\n"
                   "| AC-WI02-01 | g | w | t | FR-AUTH-001 |\n| AC-WI02-02 | g | w | t | FR-AUTH-002 |\n"
                   "## Attribute validation\nemail\n## Threat model\nx\n## Dependency assumptions\nnone\n## Risks\nx\n")
        self.write(f"docs/specs/{FULL}/tasks.md", "WI-02.T01 FR-AUTH-001\nWI-02.T02 FR-AUTH-002\n")
        self.write(f"docs/specs/{FULL}/test-cases.md",
                   "| TC ID | Title | Type | Level | Task | AC / FR | Automated in |\n|---|---|---|---|---|---|---|\n"
                   "| TC-WI02-001 | ok | positive | unit | WI-02.T01 | AC-WI02-01 FR-AUTH-001 | |\n"
                   "| TC-WI02-002 | bad | negative | unit | WI-02.T02 | AC-WI02-02 FR-AUTH-002 | |\n"
                   "| TC-WI02-003 | lock | boundary | unit | WI-02.T02 | AC-WI02-02 FR-AUTH-002 | |\n"
                   "| TC-WI02-004 | looks right | positive | manual | WI-02.T01 | AC-WI02-01 FR-AUTH-001 | |\n")
        self.wf("set-status", WI, "Specified", "--by", "wf-wi-plan")
        self.commit("docs: specify")

    def implement(self, code=CODE, tests=TESTS):
        self.git("switch", "-c", f"wi/{FULL}")
        self.wf("set-status", WI, "In Progress", "--by", "wf-wi-implement")
        self.write("api/login.py", code)
        self.write("api/test_login.py", tests)
        for t in ("WI-02.T01", "WI-02.T02"):
            self.wf("task-status", t, "Done")
        self.wf("set-status", WI, "Implemented", "--by", "wf-wi-implement")
        self.commit("feat: login")

    def collect_all(self):
        self.tool("results.py", "collect", "--wi", WI)
        self.write(f"docs/specs/{FULL}/evidence/login.png", "png")
        self.tool("results.py", "record-manual", "--wi", WI, "--tc", "TC-WI02-004", "--result", "pass",
                  "--expected", "form shows", "--actual", "form shows", "--artifact", "evidence/login.png")

    def review(self):
        self.wf("set-status", WI, "In Review", "--by", "wf-wi-review")
        self.tool("evidence.py", "budget")
        self.tool("evidence.py", "record-baseline", "--wi", WI)  # short ID on purpose
        self.collect_all()
        self.tool("evidence.py", "record-review", "--wi", WI, "--implementer", "backend-dev@s1",
                  "--reviewer", "backend-reviewer@s2", "--verdict", "Verified", *dims())
        self.wf("set-status", WI, "Verified", "--by", "wf-wi-review")
        self.commit("docs: review")

    def fill_pack(self, answer="checks the pair in one place"):
        text = (plugin.KIT / "templates/human-review.tmpl.md").read_text(encoding="utf-8").replace("{{N}}", "02")
        (self.d / "human-review.md").write_text(re.sub(r"\*A:\*", f"*A:* {answer}", text), encoding="utf-8")

    def approve(self):
        self.fill_pack()
        self.tool("evidence.py", "record-approval", "--wi", WI, "--reviewer", "Jane Doe", "--decision", "approve")
        self.wf("set-status", WI, "Human Approved", "--by", "wf-wi-human-review")
        self.commit("docs: approve")

    def mutate(self):
        return self.tool("evidence.py", "mutation-run", "--wi", WI, "--command", f'"{PY}" run_tests.py')

    def ready(self, **kw):
        self.implement(**kw)
        self.review()
        self.approve()
        self.mutate()
        self.commit("docs: evidence")

    def gate(self):
        r = self.wf("gate", "dod", WI, ok=False)
        return r.returncode, r.stdout + r.stderr

    def assertGateFails(self, *expected):
        code, out = self.gate()
        self.assertNotEqual(code, 0, out)
        for e in expected:
            self.assertIn(e, out)

    # ------------------------------------------------------------------ the documented path

    def test_reaches_done_and_merges(self):
        self.ready()
        code, out = self.gate()
        self.assertEqual(code, 0, out)
        self.write("CHANGELOG.md", "# Changelog\n- login\n")
        self.write("docs/04-tech-specs/sdd.md", "as built\n")
        self.commit("docs: finalize")  # wf-wi-finalize step 6 must not invalidate the evidence
        self.wf("set-status", WI, "Done", "--by", "wf-wi-finalize", "--note", "DoD passed")
        self.commit("chore(wf): done")
        self.git("switch", "main")
        self.git("merge", "--squash", f"wi/{FULL}")
        self.git("commit", "-m", "feat: login")
        self.assertIn("| Must | Done |", self.plan.read_text(encoding="utf-8"))
        self.assertNotIn("forced", self.plan.read_text(encoding="utf-8"))
        self.assertEqual(self.tool("results.py", "validate", "--wi", WI).returncode, 0)  # still true after the squash

    def test_short_and_full_id_share_one_record(self):
        self.implement()
        self.tool("evidence.py", "record-baseline", "--wi", WI)
        self.tool("evidence.py", "mutation-run", "--wi", FULL, "--command", f'"{PY}" run_tests.py')
        data = json.loads((self.tmp / ".wf/evidence/results.json").read_text(encoding="utf-8"))
        self.assertEqual(list(data), [FULL])
        self.assertLessEqual({"baseline", "mutation"}, set(data[FULL]))
        r = self.tool("evidence.py", "record-baseline", "--wi", "WI-99", ok=False)
        self.assertNotEqual(r.returncode, 0)

    # ------------------------------------------------------------------ evidence that must be refused

    def test_code_changed_after_approval(self):
        self.ready()
        self.write("api/login.py", CODE.replace(">= 5", ">= 50"))
        self.assertGateFails("uncommitted changes", "review.json is out of date")
        self.commit("feat: sneak")
        self.assertGateFails("review.json is out of date", "human-review.md approval is out of date",
                             "results.json is out of date", "mutation record is out of date")

    def test_weakened_test(self):
        self.ready()
        self.write("api/test_login.py", TESTS.replace("assert locked(4) is False", "pass"))
        self.commit("test: weaken")
        self.assertGateFails("without an authorisation: api/test_login.py")

    def test_low_coverage_of_changed_files(self):
        self.ready(code=CODE + "\n\ndef reset(user):\n    a = user\n    b = a\n    c = b\n    d = c\n    return d\n")
        self.assertGateFails("coverage of changed code")

    def test_changed_file_missing_from_coverage(self):
        self.config(paths={"client": "web"})
        self.write("web/view.ts", "")
        self.commit("chore: web")
        self.implement()
        self.write("web/view.ts", "export const on = (a: number) => a === 1;\n")
        self.commit("feat: view")
        self.review()
        r = self.tool("results.py", "validate", "--wi", WI, ok=False)
        self.assertIn("missing from the coverage report", r.stdout)

    def test_overall_coverage_may_not_drop(self):
        self.tool("results.py", "baseline")
        cfg = json.loads((self.tmp / ".wf/config.json").read_text(encoding="utf-8"))
        self.assertLess(cfg["quality"]["coverage_baseline"], 80)
        self.commit("chore: baseline")
        self.implement()
        self.review()
        self.tool("results.py", "validate", "--wi", WI)  # changed files are covered, the project is still below 80%
        self.config(quality={"coverage_baseline": 95})
        self.commit("chore: raise")
        self.collect_all()
        r = self.tool("results.py", "validate", "--wi", WI, ok=False)
        self.assertIn("overall coverage fell", r.stdout)

    def test_blank_comprehension_answer(self):
        self.implement()
        self.review()
        self.fill_pack(answer="")
        r = self.tool("evidence.py", "record-approval", "--wi", WI, "--reviewer", "Jane", "--decision", "approve", ok=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("not answered", r.stderr)

    def test_no_approval_for_unreviewed_code(self):
        self.implement()
        self.review()
        self.write("api/login.py", CODE + "\n# later\n")
        self.commit("feat: after review")
        self.fill_pack()
        r = self.tool("evidence.py", "record-approval", "--wi", WI, "--reviewer", "Jane", "--decision", "approve", ok=False)
        self.assertIn("review.json is out of date", r.stderr)

    def test_missing_and_empty_baseline(self):
        self.ready()
        p = self.tmp / ".wf/evidence/results.json"
        data = json.loads(p.read_text(encoding="utf-8"))
        data[FULL]["baseline"] = {}
        p.write_text(json.dumps(data), encoding="utf-8")
        self.assertGateFails("baseline for WI-02-auth-login is empty")
        del data[FULL]["baseline"]
        p.write_text(json.dumps(data), encoding="utf-8")
        self.assertGateFails("no test baseline")

    def test_old_report_is_not_a_new_result(self):
        self.implement()
        self.tool("results.py", "collect", "--wi", WI)
        self.config(commands={"test_unit": f'"{PY}" -c "pass"', "coverage": f'"{PY}" -c "pass"'})
        self.commit("chore: broken reporter")
        r = self.tool("results.py", "collect", "--wi", WI, ok=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("no JUnit report was written", r.stdout)

    def test_manual_evidence_goes_stale_with_the_code(self):
        self.implement()
        self.review()
        self.write("api/login.py", CODE + "\n# refactor\n")
        self.commit("refactor: login")
        self.tool("results.py", "collect", "--wi", WI)
        r = self.tool("results.py", "validate", "--wi", WI, ok=False)
        self.assertIn("TC-WI02-004 manual evidence is out of date", r.stdout)
        self.assertNotIn("results.json is out of date", r.stdout)

    # ------------------------------------------------------------------ verdicts need evidence (7.39, 7.41)

    def record(self, *args, verdict="Verified", ok=True):
        return self.tool("evidence.py", "record-review", "--wi", WI, "--implementer", "backend-dev@s1",
                         "--reviewer", "backend-reviewer@s2", "--verdict", verdict, *args, ok=ok)

    def assertRefused(self, r, *expected):
        self.assertNotEqual(r.returncode, 0, r.stdout)
        for e in expected:
            self.assertIn(e, r.stderr)

    def finding(self, severity):
        self.write("f.json", json.dumps({"severity": severity, "dimension": "R3", "source": "Review", "title": "x"}))
        self.wf("add-finding", "--wi", WI, "--json", "f.json")
        (self.tmp / "f.json").unlink()

    def test_verified_needs_every_dimension(self):
        self.implement()
        self.assertRefused(self.record(ok=False), "R1 (automated quality)", "R8 (light security)")
        self.assertRefused(self.record(*dims(R4=None, R5=None, R6=None), ok=False), "R4", "R5", "R6 (manual-style testing)")
        for bad in (dims(R6="not run"), dims(R6="skipped: no time"), dims(R6=""), dims(R6="N/A: no time"),
                    dims(R4="N/A"), dims(R9="x"), [*dims(), "--dim", "R1=again"]):
            self.assertNotEqual(self.record(*bad, ok=False).returncode, 0, bad)
        self.assertFalse((self.d / "review.json").exists())
        self.record(verdict="Changes Requested")  # stopping early is fine, claiming Verified is not
        self.record(*dims())

    def test_verified_needs_no_open_blocker_or_major(self):
        self.implement()
        self.wf("set-status", WI, "In Review", "--by", "t")
        self.finding("Minor")
        self.record(*dims())
        self.finding("Major")
        self.assertRefused(self.record(*dims(), ok=False), "RV-WI02-002 (Major) is Open")
        self.assertRefused(self.wf("set-status", WI, "Verified", "--by", "t", ok=False), "RV-WI02-002 (Major) is Open")
        self.wf("update-finding", "RV-WI02-002", "--status", "Fixed", "--by", "Fix-1")  # claimed, not verified
        self.assertRefused(self.record(*dims(), ok=False), "is Fixed")
        self.wf("update-finding", "RV-WI02-002", "--status", "Resolved", "--by", "Rejudge-1")
        self.wf("set-status", WI, "Verified", "--by", "t")

    def test_rejudge_keeps_untouched_dimensions_but_not_missing_ones(self):
        self.implement()
        fixer = ("--fixer", "backend-dev@s3")
        self.record(*dims(R6=None), verdict="Changes Requested")
        self.assertRefused(self.record(*fixer, "--dim", "R1=pass", ok=False), "R6 (manual-style testing)")
        self.record(*fixer, "--dim", "R1=pass", "--dim", "R6=all TCs pass")
        self.assertRefused(self.record("--dim", "R1=pass", ok=False), "R2")  # a full review reuses nothing

    def test_reopening_a_review(self):
        self.implement()
        self.review()
        self.assertRefused(self.wf("set-status", WI, "In Review", "--by", "t", ok=False), "--why")
        self.wf("set-status", WI, "In Review", "--by", "t", "--why", "R6 was not run")
        self.assertIn("[reopened: R6 was not run]", self.plan.read_text(encoding="utf-8"))
        self.assertRefused(self.wf("set-status", WI, "Verified", "--by", "t", ok=False), "was reopened")
        self.assertRefused(self.record("--fixer", "backend-dev@s3", "--dim", "R6=pass", ok=False), "R1")
        self.record(*dims())
        self.wf("set-status", WI, "Verified", "--by", "t")

    # ------------------------------------------------------------------ wf-wi-human-review --done (7.46)

    def test_check_approval_lists_every_gap_and_records_nothing(self):
        self.implement()
        self.review()
        check = ("check-approval", "--wi", WI)
        self.assertIn("without --done first", self.tool("evidence.py", *check, ok=False).stderr)
        self.fill_pack(answer="")
        self.finding("Minor")
        self.wf("update-finding", "RV-WI02-001", "--status", "Won't Fix?", "--by", "Fix-1")
        p = self.d / "human-review.md"
        before = p.read_text(encoding="utf-8")
        r = self.tool("evidence.py", *check, ok=False)
        self.assertEqual(r.returncode, 1)
        for x in ("Decision is 'Pending'", "Reviewer is empty", "Q-WI02-1 not answered", "Q-WI02-3 not answered",
                  "RV-WI02-001: write approve or reject"):
            self.assertIn(x, r.stdout)
        self.assertEqual(p.read_text(encoding="utf-8"), before)

        self.fill_pack()
        text = p.read_text(encoding="utf-8").replace("**Reviewer:** {{name}}", "**Reviewer:** Emad")
        head = "| Finding | Reason given | Your decision (approve / reject) |\n|---|---|---|\n"
        self.assertIn(head, text)
        text = text.replace(head, head + "| RV-WI02-001 | later | approve |\n")
        p.write_text(text.replace("Decision:** Pending", "Decision:** Approve"), encoding="utf-8")
        r = self.tool("evidence.py", *check)
        self.assertIn("decision: approve", r.stdout)
        self.assertIn("reviewer: Emad", r.stdout)

        for typed in ("Request changes", "Change Requests", "changes requested"):
            p.write_text(text.replace("Decision:** Pending", f"Decision:** {typed}"), encoding="utf-8")
            r = self.tool("evidence.py", *check, ok=False)
            self.assertIn("decision: request-changes", r.stdout)
            self.assertIn("Notes is empty", r.stdout)
        p.write_text(p.read_text(encoding="utf-8").replace("**Notes:**", "**Notes:** fix the label\n  and the colour"),
                     encoding="utf-8")
        self.assertIn("notes: fix the label and the colour", self.tool("evidence.py", *check).stdout)

    # ------------------------------------------------------------------ fix loop, budget, mutation

    def test_fix_loop_tamper_rules(self):
        self.implement()
        self.tool("evidence.py", "record-baseline", "--wi", WI)
        self.write("api/test_regression.py", "def test_r():\n    'TC-WI02-002 regression'\n")
        self.tool("evidence.py", "tamper-check", "--wi", WI)  # a new regression test is fine
        self.write("api/test_login.py", TESTS + "\n# fixed\n")
        allow = ("allow-tamper", "--wi", WI, "--path", "api\\test_login.py", "--finding", "RV-WI02-001")
        self.assertNotEqual(self.tool("evidence.py", "tamper-check", "--wi", WI, ok=False).returncode, 0)
        self.tool("evidence.py", "record-baseline", "--wi", WI)  # running it again must not launder the change
        self.assertNotEqual(self.tool("evidence.py", "tamper-check", "--wi", WI, ok=False).returncode, 0)
        self.tool("evidence.py", *allow)
        self.tool("evidence.py", "tamper-check", "--wi", WI)
        self.write("api/test_login.py", "# weakened later\n")
        self.assertNotEqual(self.tool("evidence.py", "tamper-check", "--wi", WI, ok=False).returncode, 0)
        self.write("api/test_regression.py", "# weakened, and baselined by the second record-baseline\n")
        self.assertIn("test_regression", self.tool("evidence.py", "tamper-check", "--wi", WI, ok=False).stdout)

    def test_budget_counts_only_source(self):
        self.config(quality={"review_budget_max_lines": 20})
        self.commit("chore: budget")
        self.implement()
        self.write("api/test_big.py", "x = 1\n" * 500)
        self.write("web/package-lock.json", "{}\n" * 500)
        self.write("docs/notes.md", "n\n" * 500)
        self.commit("test: many")
        r = self.tool("evidence.py", "budget")  # limit comes from config
        self.assertIn("8 source lines (max 20)", r.stdout)
        self.write("api/big.py", "x = 1\n" * 30)
        self.commit("feat: big")
        self.assertIn("OVER", self.tool("evidence.py", "budget", ok=False).stdout)
        self.config(git={"main_branch": "nope"})
        self.assertNotEqual(self.tool("evidence.py", "budget", ok=False).returncode, 0)

    def test_mutation_only_touches_this_wi_and_respects_the_limit(self):
        self.implement()
        before = (self.tmp / "api/login.py").read_bytes()
        self.write("count.py", "import pathlib,subprocess,sys\np=pathlib.Path('reports/n');p.parent.mkdir(exist_ok=True)\n"
                               "p.write_text(str(int(p.read_text() or 0)+1 if p.exists() else 1))\n"
                               "sys.exit(subprocess.call([sys.executable,'run_tests.py']))\n")
        self.commit("chore: counter")
        self.tool("evidence.py", "mutation-run", "--wi", WI, "--command", f'"{PY}" count.py', "--mutants", "3")
        self.assertEqual((self.tmp / "reports/n").read_text(), "4")  # 3 mutants + 1 check that the tests pass
        rec = json.loads((self.tmp / ".wf/evidence/results.json").read_text(encoding="utf-8"))[FULL]["mutation"]
        self.assertEqual((rec["mutants"], rec["score"]), (3, 1.0))
        self.assertEqual((self.tmp / "api/login.py").read_bytes(), before)

    # ------------------------------------------------------------------ findings raised by the gate (7.10)

    def test_gate_raises_findings_and_the_fix_loop_ends_in_done(self):
        self.config(quality={"mutation_threshold": 90})
        self.commit("chore: threshold")
        self.ready(tests=TESTS.replace("assert locked(5) is True", "locked(5)").replace("assert locked(4) is False", "locked(4)"))
        r = self.wf("gate", "dod", WI, "--raise-findings", ok=False)
        self.assertNotEqual(r.returncode, 0)
        findings = (self.d / "findings.md").read_text(encoding="utf-8")
        self.assertIn("| Finalize | Open |", findings)
        self.assertIn("api/login.py:", findings)
        self.assertIn("**Status:** Changes Requested", self.plan.read_text(encoding="utf-8"))
        self.commit("docs: DoD findings")
        # wf-wi-fix: a new test, no authorisation needed
        self.write("api/test_lock.py", "from login import locked\n\n\ndef test_l():\n    'RV-WI02-001 TC-WI02-003'\n"
                                       "    assert locked(5) is True and locked(4) is False\n")
        self.wf("update-finding", "RV-WI02-001", "--status", "Fixed", "--by", "Fix-1")
        self.wf("set-status", WI, "Fixed", "--by", "wf-wi-fix")
        self.commit("fix: assert the lock")
        # wf-wi-rejudge
        self.collect_all()
        self.tool("evidence.py", "record-baseline", "--wi", WI)
        self.wf("update-finding", "RV-WI02-001", "--status", "Resolved", "--by", "Rejudge-1")
        self.tool("evidence.py", "record-review", "--wi", WI, "--implementer", "backend-dev@s1", "--reviewer",
                  "backend-reviewer@s4", "--fixer", "backend-dev@s3", "--verdict", "Verified", "--dim", "R1=all suites pass")
        self.wf("set-status", WI, "Verified", "--by", "wf-wi-rejudge")
        self.commit("docs: rejudge")
        self.approve()
        self.mutate()
        self.wf("set-status", WI, "Done", "--by", "wf-wi-finalize")

    def test_tampering_becomes_a_finding_but_budget_does_not(self):
        self.ready()
        self.write("api/test_login.py", "# gone\n")
        self.config(quality={"review_budget_max_lines": 1})
        self.commit("test: tamper")
        r = self.wf("gate", "dod", WI, "--raise-findings", ok=False)
        self.assertIn("split the WI", r.stdout)
        findings = (self.d / "findings.md").read_text(encoding="utf-8")
        self.assertIn("without an authorisation", findings)
        self.assertNotIn("budget", findings)

    def test_doctor_reports_dead_test_patterns(self):
        self.implement()
        self.config(paths={"test_globs": ["nowhere/**/*.spec.ts"]})
        self.assertIn("test_globs matches no file", self.wf("doctor", ok=False).stdout)


class SetupHelpers(plugin.Project):
    def test_placeholders_and_register(self):
        d = self.tmp / "docs/04-tech-specs"
        d.mkdir(parents=True, exist_ok=True)
        (d / "nfrd.md").write_text("API p95 {{ms}} for {{project}}\n", encoding="utf-8")
        (d / "sad.md").write_text("Agreed.\n", encoding="utf-8")
        reg = self.tmp / "docs/00-registers/doc-register.md"
        reg.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(plugin.KIT / "templates/doc-register.tmpl.md", reg)
        out = self.wf("placeholders", "--update-register").stdout
        self.assertIn("1: {{ms}}", out)
        self.assertIn("2 unresolved placeholder(s) in 1 doc(s)", out)
        text = reg.read_text(encoding="utf-8")
        self.assertRegex(text, r"nfrd\.md \|[^\n]*\| Draft \|")
        self.assertRegex(text, r"sad\.md \|[^\n]*\| Active \|")
        self.assertIn("{{ms}}", (d / "nfrd.md").read_text(encoding="utf-8"))

    def test_dor_needs_copy_for_every_marked_state(self):
        self.wf("scaffold-spec", "WI-02")
        p = self.tmp / "docs/specs/WI-02-auth-login/prd.md"
        text = p.read_text(encoding="utf-8")
        table = "| Screen | Empty | Loading | Error | Success | Permission-denied | Notes |\n|---|---|---|---|---|---|---|\n"
        copy = "| Screen | State | Heading / message | Action label |\n|---|---|---|---|\n"
        self.assertIn(table, text)
        self.assertIn(copy, text)
        self.assertNotIn("§ Copy", self.wf("gate", "dor", "WI-02", ok=False).stdout)  # no screens yet
        text = text.replace(table, table + "| Login | — | yes | yes | n/a | — | |\n")
        p.write_text(text.replace(copy, copy + "| Login | Loading | Signing you in… | |\n"), encoding="utf-8")
        out = self.wf("gate", "dor", "WI-02", ok=False).stdout
        self.assertIn("no wording for 'Login' / error", out)
        self.assertNotIn("'Login' / loading", out)
        self.assertNotIn("'Login' / success", out)

    def test_upgrade_check(self):
        def git(*args):
            r = subprocess.run(["git", "-c", "user.name=QA", "-c", "user.email=qa@example.org", *args], cwd=self.tmp,
                               capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

        def check():
            r = subprocess.run([PY, str(plugin.KIT / "scripts/wf.py"), "upgrade-check"], cwd=self.tmp,
                               capture_output=True, text=True, encoding="utf-8")
            return r.returncode, r.stdout + r.stderr

        cfg = self.tmp / ".wf/config.json"
        new = (plugin.KIT / "VERSION").read_text(encoding="utf-8").strip()
        original = cfg.read_text(encoding="utf-8")
        cfg.write_text(original.replace(f'"kit_version": "{new}"', '"kit_version": "1.1.0"'), encoding="utf-8")
        shutil.rmtree(self.tmp / ".wf/scripts")  # an old project doesn't have the new script
        agents = (plugin.KIT / "templates/agents-md.tmpl.md").read_text(encoding="utf-8")
        (self.tmp / "AGENTS.md").write_text(agents.replace("add `--human`", "OLD RULE"), encoding="utf-8")
        git("init", "-b", "main"); git("add", "-A"); git("commit", "-m", "x")
        code, out = check()
        self.assertEqual(code, 0, out)
        self.assertIn(f"kit in this project: 1.1.0; kit to install: {new}", out)
        self.assertRegex(out, r"(?m)^-.*OLD RULE")
        self.assertRegex(out, r"(?m)^\+.*add `--human`")

        # the status is only on the WI's own branch
        git("switch", "-c", "wi/WI-02-auth-login")
        self.plan.write_text(self.plan.read_text(encoding="utf-8").replace(
            "**Status:** Planned · **Branch:** wi/WI-02-auth-login", "**Status:** Human Approved · **Branch:** wi/WI-02-auth-login"),
            encoding="utf-8")
        git("commit", "-am", "approved")
        self.assertIn("switch to 'main' first", check()[1])
        git("switch", "main")
        code, out = check()
        self.assertEqual(code, 1)
        self.assertIn("WAIT WI-02-auth-login is Human Approved", out)
        self.assertIn("1 reason(s)", out)
        git("branch", "-D", "wi/WI-02-auth-login")

        cfg.write_text(original.replace(f'"kit_version": "{new}"', '"kit_version": "99.0.0"'), encoding="utf-8")
        code, out = check()
        self.assertEqual(code, 1)
        self.assertIn("uncommitted change", out)
        self.assertIn("update the plugin instead", out)

    def test_every_skill_names_the_kit_version(self):
        new = (plugin.KIT / "VERSION").read_text(encoding="utf-8").strip()
        for f in plugin.ROOT.glob("skills/*/SKILL.md"):
            text = f.read_text(encoding="utf-8")
            self.assertIn(f"  version: {new}\n", text, f)
            if f.parent.name != "wf-setup":
                self.assertIn(f"belongs to kit {new}.", text, f)

    def test_upgrade_config(self):
        p = self.tmp / ".wf/config.json"
        old = {"kit_version": "1.0.0", "project": {"name": "N", "code": "N"}, "commands": {"lint": "mylint"},
               "paths": {"client": "web", "server": "api", "test_globs": ["src/**/*.spec.ts"]},
               "quality": {"coverage_threshold": 70}}
        p.write_text(json.dumps(old), encoding="utf-8")
        (self.tmp / "api").mkdir()
        (self.tmp / "api/a.spec.ts").write_text("x", encoding="utf-8")
        out = self.wf("upgrade-config").stdout
        new = (plugin.KIT / "VERSION").read_text(encoding="utf-8").strip()
        self.assertIn(f"kit 1.0.0 → {new}", out)
        self.assertIn("WARNING test_globs pattern matches no file: src/**/*.spec.ts", out)
        cfg = json.loads(p.read_text(encoding="utf-8"))
        self.assertEqual((cfg["quality"]["coverage_threshold"], cfg["quality"]["coverage_scope"]), (70, "changed"))
        self.assertEqual((cfg["commands"]["lint"], cfg["paths"]["test_globs"]), ("mylint", ["src/**/*.spec.ts"]))
        self.wf("upgrade-config", "--fix-test-globs")
        self.assertEqual(json.loads(p.read_text(encoding="utf-8"))["paths"]["test_globs"], ["api/**/*.spec.*"])


class Units(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(plugin.KIT / "scripts"))
        import evidence, mutation, results
        cls.ev, cls.mu, cls.rs = evidence, mutation, results

    def test_brace_patterns(self):
        m = self.ev.matcher(["server/test/**/*.{test,spec}.ts", "client/tests/**/*.{test,spec}.{ts,tsx}"])
        self.assertTrue(m("server/test/unit/a.spec.ts") and m("server/test/a.test.ts") and m("client/tests/x/b.spec.tsx"))
        self.assertFalse(m("server/src/a.ts") or m("client/tests/b.spec.js"))

    def test_mutants_skip_strings_types_and_jsx(self):
        ts = ('import a from "x";\nconst s = "a === b";\nconst f = (x: Array<string>) => x;\n'
              'type T = { a: true };\nif (a > b && c !== d) return 1; // a === b\nconst j = <p className="a">hi</p>;\n')
        got = self.mu.mutants(ts, ".tsx")
        self.assertEqual({i for i, _ in got}, {4})
        self.assertIn("if (!(a > b && c !== d)) return 1; // a === b\n", [x for _, x in got])
        self.assertFalse(any("!!=" in x or "return not" in x for _, x in got))

    def test_coverage_counts_only_changed_lines(self):
        import tempfile
        d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, d, True)
        git = lambda *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=d, check=True, capture_output=True)
        (d / "server").mkdir()
        (d / "server/a.ts").write_text("old 1\nold 2\nold 3\nold 4\n")
        git("init", "-b", "main"); git("add", "-A"); git("commit", "-m", "x"); git("switch", "-c", "wi/x")
        (d / "server/a.ts").write_text("old 1\nold 2\nold 3\nold 4\nnew 5\nnew 6\n")
        git("commit", "-am", "y")
        report = d / "lcov.info"
        report.write_text("SF:server/a.ts\nDA:1,0\nDA:2,0\nDA:3,0\nDA:4,0\nDA:5,1\nDA:6,0\nend_of_record\n")
        cov, hits = self.rs.read_coverage(d, [report]), self.rs.read_line_hits(d, [report])
        rec = self.rs.coverage_record(d, {}, cov, hits)
        self.assertEqual((rec["overall"], rec["changed"]["overall"]), (16.67, 50.0))
        self.assertEqual(self.rs.coverage_record(d, {}, cov)["changed"]["overall"], 16.67)

    def test_worst_junit_result_wins(self):
        import tempfile
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, True)
        (d / "a.xml").write_text('<t><testcase name="TC-1"><failure/></testcase></t>')
        (d / "b.xml").write_text('<t><testcase name="TC-1"/></t>')
        self.assertEqual(self.rs._junit_cases(["a.xml", "b.xml"], d)["TC-1"]["status"], "fail")

    def test_reads_istanbul_and_lcov(self):
        import tempfile
        d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, d, True)
        for f in ("server/src/a.ts", "client/src/b.ts"):
            (d / f).parent.mkdir(parents=True)
            (d / f).write_text("x")
        (d / "server/coverage").mkdir(); (d / "client/coverage").mkdir()
        s, l = d / "server/coverage/coverage-summary.json", d / "client/coverage/lcov.info"
        s.write_text(json.dumps({"total": {}, str(d / "server/src/a.ts"): {"lines": {"covered": 3, "total": 4}}}))
        l.write_text("SF:src/b.ts\nDA:1,2\nDA:2,0\nend_of_record\n")
        self.assertEqual(self.rs.read_coverage(d, [s, l]), {"server/src/a.ts": (3, 4), "client/src/b.ts": (1, 2)})


if __name__ == "__main__":
    unittest.main()
