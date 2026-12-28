"""Tests for the engineering-evidence layer (evidence.py): mutation, tamper,
review budget, debug journal, comprehension questions. Run: python -m unittest discover -s tests"""
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KIT = ROOT / "skills" / "wf-setup" / "kit"
PY = sys.executable
EV = KIT / "scripts" / "evidence.py"


def ev(cwd, *args):
    return subprocess.run([PY, str(EV), *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8")


class EvidenceLayer(unittest.TestCase):
    def setUp(self):
        import tempfile, shutil
        self.tmp = Path(tempfile.mkdtemp(prefix="wfev-"))
        (self.tmp / "server").mkdir()
        (self.tmp / ".wf").mkdir()
        (self.tmp / ".wf/config.json").write_text(json.dumps({
            "paths": {"test_globs": ["server/**/*.test.py"]},
            "quality": {"mutation_threshold": 70, "review_budget_max_lines": 3},
            "git": {"main_branch": "main"},
        }), encoding="utf-8")
        (self.tmp / "server/calculator.py").write_text(
            "def add(a, b):\n    return a + b\n\ndef is_positive(x):\n    return x > 0\n", encoding="utf-8")
        (self.tmp / "server/calculator.test.py").write_text(
            "from calculator import add, is_positive\nassert add(1, 2) == 3\nassert is_positive(5)\n", encoding="utf-8")

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_baseline_and_tamper_detection(self):
        r = ev(self.tmp, "record-baseline", "--wi", "WI-02")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("1 test files", r.stdout)
        # change a test without justification -> FAIL
        (self.tmp / "server/calculator.test.py").write_text(
            "from calculator import add\nassert add(1, 2) == 3\n", encoding="utf-8")
        r = ev(self.tmp, "tamper-check", "--wi", "WI-02")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("calculator.test.py", r.stdout)
        # authorize via a finding -> clean
        r = ev(self.tmp, "allow-tamper", "--wi", "WI-02", "--path", "server/calculator.test.py",
               "--finding", "RV-WI02-001", "--note", "test rewritten to capture finding")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        r = ev(self.tmp, "tamper-check", "--wi", "WI-02")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_tamper_check_clean_without_baseline(self):
        r = ev(self.tmp, "tamper-check", "--wi", "WI-09")
        self.assertEqual(r.returncode, 0)  # pre-evidence project: no failure

    def test_mutation_run_catches_real_tests(self):
        cmd = f'"{PY}" server/calculator.test.py'
        r = ev(self.tmp, "mutation-run", "--wi", "WI-02", "--command", cmd)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("mutation score 1.0", r.stdout)
        # weak tests: remove the assertions -> survivors everywhere, low score
        (self.tmp / "server/calculator.test.py").write_text("from calculator import add\nprint('ok')\n", encoding="utf-8")
        ev(self.tmp, "record-baseline", "--wi", "WI-03")
        r = ev(self.tmp, "mutation-run", "--wi", "WI-03", "--command", f'"{PY}" server/calculator.test.py')
        self.assertIn("score 0.0", r.stdout)

    def test_mutation_run_needs_passing_tests(self):
        # a command that always fails would "catch" everything
        r = ev(self.tmp, "mutation-run", "--wi", "WI-02", "--command", f'"{PY}" -c "raise SystemExit(5)"')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("fails on unchanged code", r.stderr)

    def test_review_budget(self):
        subprocess.run(["git", "init", "-q"], cwd=self.tmp)
        subprocess.run(["git", "add", "-A"], cwd=self.tmp)
        subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "init"], cwd=self.tmp)
        subprocess.run(["git", "branch", "-m", "main"], cwd=self.tmp)
        subprocess.run(["git", "checkout", "-qb", "wi/WI-02"], cwd=self.tmp)
        (self.tmp / "server/big.py").write_text("x = 1\n" * 10, encoding="utf-8")
        subprocess.run(["git", "add", "-A"], cwd=self.tmp)
        subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "big"], cwd=self.tmp)
        r = ev(self.tmp, "budget", "--max-lines", "3")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("OVER", r.stdout)
        r = ev(self.tmp, "budget", "--max-lines", "100")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_debug_journal(self):
        r = ev(self.tmp, "record-fix", "--wi", "WI-02", "--finding", "RV-WI02-001",
               "--hypothesis", "off-by-one in loop bound", "--test", "assert add(0,0)==0",
               "--result", "failed before fix, passes now")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        lines = (self.tmp / ".wf/evidence/journal.jsonl").read_text(encoding="utf-8").strip().splitlines()
        entry = json.loads(lines[-1])
        self.assertEqual(entry["type"], "fix")
        self.assertEqual(entry["hypothesis"], "off-by-one in loop bound")

    def test_comprehension_questions(self):
        sys.path.insert(0, str(KIT / "scripts"))
        import evidence
        qs = [{"id": f"Q-WI02-{x}"} for x in ("1", "2", "3", "D1")]
        hr_with = "## 8. Comprehension\n- **Q-WI02-1:** x\n  - *A: because JWT*\n- **Q-WI02-2:** y\n  - *A: sessions rejected*\n- **Q-WI02-3:** z\n  - *A: token expiry*\n- **Q-WI02-D1:** w\n  - *A: stateless*\n"
        self.assertEqual(evidence.check_comprehension(hr_with, qs), [])
        self.assertNotEqual(evidence.check_comprehension("## 8. Comprehension\n(ignored)\n", qs), [])
        blank = hr_with.replace("*A: sessions rejected*", "*A:*")
        self.assertEqual(len(evidence.check_comprehension(blank)), 1)
        self.assertNotEqual(evidence.check_comprehension("no questions at all"), [])

    def test_check_dod_aggregates(self):
        subprocess.run(["git", "init", "-q"], cwd=self.tmp)
        subprocess.run(["git", "add", "-A"], cwd=self.tmp)
        subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "init"], cwd=self.tmp)
        subprocess.run(["git", "branch", "-m", "main"], cwd=self.tmp)
        # no baseline, no mutation record, threshold set -> must fail with 'no mutation record'
        r = ev(self.tmp, "check-dod", "--wi", "WI-02", "--max-lines", "3")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("no mutation record", r.stdout)
        # add a mutation record above threshold
        sys.path.insert(0, str(KIT / "scripts"))
        import evidence as ev2
        ev(self.tmp, "record-baseline", "--wi", "WI-02")
        data = ev2.load_results(self.tmp)
        data["WI-02"]["mutation"] = {"score": 0.9, "killed": 9, "survived": 1, "mutants": 10, "revision": ev2.revision_of(self.tmp)}
        ev2.save_results(self.tmp, data)
        r = ev(self.tmp, "check-dod", "--wi", "WI-02", "--max-lines", "3")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("0 problem", r.stdout)


if __name__ == "__main__":
    unittest.main()
