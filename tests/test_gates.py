"""Test Evidence Enforcement (PR1: fake approval, gate bypass, skip-as-pass, force audit).

Runs against the real wf.py CLI in a temp project, mirroring test_plugin.Project.
"""
import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_plugin as plugin  # noqa: E402


DIMS = {f"R{i}": {"result": "run", "evidence": "checked"} for i in range(1, 9)}


class EvidenceGates(plugin.Project):
    def setUp(self):
        super().setUp()
        self.assertTrue(Path(self.tmp).is_dir())
        # make the fixture a real git repo so revision-bound checks apply
        def git(*args):
            subprocess.check_call(["git", *args], cwd=self.tmp)
        git("init", "-b", "main")
        git("-c", "user.name=QA", "-c", "user.email=qa@example.org", "add", "-A")
        git("-c", "user.name=QA", "-c", "user.email=qa@example.org", "commit", "-m", "fixture")
        self.sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.tmp, text=True).strip()

    def _full_spec(self):
        """Scaffold WI-02 to a DoD-ready state with valid evidence files."""
        self.wf("scaffold-spec", "WI-02")
        d = self.tmp / "docs" / "specs" / "WI-02-auth-login"
        (d / "context.md").write_text("# Context\n## Load\n- prd.md\n## Do NOT load\n- brainstorm\n", encoding="utf-8")
        (d / "prd.md").write_text(
            "# PRD\n## Acceptance criteria\n| AC ID | Given | When | Then | FR |\n|---|---|---|---|---|\n"
            "| AC-WI02-01 | g | w | t | FR-AUTH-001 |\n| AC-WI02-02 | g | w | t | FR-AUTH-002 |\n"
            "## Attribute validation\nemail\n## Threat model\nx\n## Dependency assumptions\nnone\n## Risks\nx\n",
            encoding="utf-8")
        (d / "tasks.md").write_text("WI-02.T01 FR-AUTH-001\nWI-02.T02 FR-AUTH-002\n", encoding="utf-8")
        (d / "test-cases.md").write_text(
            "| TC ID | Title | Type | Level | Task | AC / FR | Automated in |\n|---|---|---|---|---|---|---|\n"
            "| TC-WI02-001 | ok | positive | manual | WI-02.T01 | AC-WI02-01 FR-AUTH-001 | |\n"
            "| TC-WI02-002 | bad | negative | manual | WI-02.T02 | AC-WI02-02 FR-AUTH-002 | |\n",
            encoding="utf-8")
        for i in (1, 2):
            self.wf("task-status", f"WI-02.T0{i}", "Done")
        (d / "human-review.md").write_text(
            f"## 8. Comprehension\n- **Q-WI02-1:** why?\n  - *A:* one mechanism\n"
            f"## 9. Verdict\n- **Decision:** Approve\n- **Reviewer:** Jane\n- **Date:** 2026-01-01\n"
            f"- **Revision:** {self.sha}\n", encoding="utf-8")
        (d / "review.json").write_text(json.dumps(dict(
            implementer="dev", reviewer="qa", verdict="Verified", revision=self.sha, dimensions=DIMS)), encoding="utf-8")
        (d / "results.json").write_text(json.dumps(dict(
            revision=self.sha, coverage={"overall": 84.2}, manual_evidence={
                "TC-WI02-001": dict(result="pass", expected="x", actual="x", timestamp="2026-01-01T10:00:00", artifact="evidence/1.png"),
                "TC-WI02-002": dict(result="pass", expected="y", actual="y", timestamp="2026-01-01T10:05:00", artifact="evidence/2.png"),
            })), encoding="utf-8")
        return d

    _CHAIN = ("Specified", "In Progress", "Implemented", "In Review", "Verified", "Human Approved")

    def _walk(self, to="Human Approved"):
        for s in self._CHAIN[:self._CHAIN.index(to) + 1]:
            self.wf("set-status", "WI-02", s, "--by", "auto")

    def _refused(self, status, *expected):
        r = self.wf("set-status", "WI-02", status, "--by", "auto", ok=False)
        self.assertNotEqual(r.returncode, 0, r.stdout)
        for e in expected:
            self.assertIn(e, r.stderr)

    def test_fake_approval_rejected(self):
        # GAP-01: the unedited template ships "Approve | Request changes" and placeholders
        d = self._full_spec()
        template = (plugin.KIT / "templates" / "human-review.tmpl.md").read_text(encoding="utf-8")
        (d / "human-review.md").write_text(template, encoding="utf-8")
        self._walk("Verified")
        self._refused("Human Approved", "no single, explicit 'Decision: Approve'")
        (d / "human-review.md").unlink()
        self._refused("Human Approved", "missing human-review.md")

    def test_no_review_record_rejected(self):
        d = self._full_spec()
        (d / "review.json").unlink()
        self._walk("In Review")
        self._refused("Verified", "missing review.json")

    def test_forced_done_is_logged(self):
        self._full_spec()
        self._walk()
        self.wf("set-status", "WI-02", "Done", "--by", "t", "--force", "--why", "demo")
        self.assertIn("[forced: demo]", self.plan.read_text(encoding="utf-8"))

    def test_empty_check_suite_fails(self):
        # GAP-05: unconfigured checks must not look like success
        r = self.wf("check", ok=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("no check was executed", r.stdout)

    def test_unknown_check_name_fails(self):
        r = self.wf("check", "--only", "typo", ok=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("unknown check name", r.stdout)

    def test_forced_transition_requires_reason(self):
        # GAP-07: overrides must be audible in history
        self.wf("set-status", "WI-02", "Blocked", "--by", "t", "--note", "dep")
        for why in ([], ["--why", " "]):
            r = self.wf("set-status", "WI-02", "Specified", "--by", "t", "--force", *why, ok=False)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("--why", r.stderr)
        self.assertNotIn("forced", self.plan.read_text(encoding="utf-8"))
        self.wf("set-status", "WI-02", "Specified", "--by", "t", "--force", "--why", "demo")
        self.assertIn("[forced: demo]", self.plan.read_text(encoding="utf-8"))

    def test_reviewer_same_as_implementer_rejected(self):
        d = self._full_spec()
        (d / "review.json").write_text(json.dumps(dict(
            implementer="same", reviewer="same", verdict="Verified", revision=self.sha)), encoding="utf-8")
        self._walk("In Review")
        self._refused("Verified", "separation of duties")

    def test_approval_invalidation_after_code_change(self):
        # GAP-29: approve commit A, modify the tree → Done must fail
        d = self._full_spec()
        self._walk()
        (self.tmp / "app.py").write_text("changed after approval\n", encoding="utf-8")
        r = self.wf("set-status", "WI-02", "Done", "--by", "auto", ok=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("uncommitted changes", r.stderr + r.stdout)

    def test_dor_refuses_unknown_test_level(self):
        d = self._full_spec()
        p = d / "test-cases.md"
        text = p.read_text(encoding="utf-8")
        for bad in ("M", ""):
            p.write_text(text.replace("| positive | manual |", f"| positive | {bad} |"), encoding="utf-8")
            self._refused("Specified", f"TC-WI02-001 has level '{bad}'", "unit, integration, e2e, manual")
        p.write_text(text.replace("| positive | manual |", "| positive | Manual |"), encoding="utf-8")
        self.wf("set-status", "WI-02", "Specified", "--by", "auto")

    def test_full_evidence_reaches_done(self):
        # Happy path: complete evidence at the exact candidate revision → Done succeeds
        d = self._full_spec()
        self._walk()
        def git(*args):
            subprocess.check_call(["git", *args], cwd=self.tmp)
        git("add", "-A")
        git("-c", "user.name=QA", "-c", "user.email=qa@example.org", "commit", "-m", "candidate")
        sha2 = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.tmp, text=True).strip()
        # regenerate evidence bound to the candidate revision (uncommitted — allowed)
        (d / "review.json").write_text(json.dumps(dict(
            implementer="dev", reviewer="qa", verdict="Verified", revision=sha2, dimensions=DIMS)), encoding="utf-8")
        (d / "human-review.md").write_text(
            f"## 8. Comprehension\n- **Q-WI02-1:** why?\n  - *A:* one mechanism\n"
            f"## 9. Verdict\n- **Decision:** Approve\n- **Reviewer:** Jane\n- **Date:** 2026-01-01\n"
            f"- **Revision:** {sha2}\n", encoding="utf-8")
        (d / "evidence").mkdir(exist_ok=True)
        (d / "evidence" / "1.png").write_bytes(b"\x89PNG fake")
        (d / "evidence" / "2.png").write_bytes(b"\x89PNG fake")
        (d / "results.json").write_text(json.dumps(dict(
            revision=sha2, coverage={"overall": 84.2}, manual_evidence={
                "TC-WI02-001": dict(result="pass", expected="x", actual="x", timestamp="2026-01-01T10:00:00", artifact="evidence/1.png"),
                "TC-WI02-002": dict(result="pass", expected="y", actual="y", timestamp="2026-01-01T10:05:00", artifact="evidence/2.png"),
            })), encoding="utf-8")
        base = {"server/login.test.py": "0123456789abcdef"}
        ok = {"server/login.test.py": "deleted"}
        # engineering-evidence layer: a baseline and a passing mutation record (as 'evidence.py mutation-run' would leave),
        # so the DoD gate's mutation_threshold check (config.tmpl.json default: 70) is satisfied too
        (self.tmp / ".wf" / "evidence").mkdir(parents=True, exist_ok=True)
        (self.tmp / ".wf" / "evidence" / "results.json").write_text(json.dumps({
            "WI-02-auth-login": {"baseline": base, "tamper_ok": ok, "mutation": {
                "score": 0.9, "killed": 9, "survived": 1, "mutants": 10, "revision": sha2}}
        }), encoding="utf-8")
        r = self.wf("set-status", "WI-02", "Done", "--by", "wf-wi-finalize", ok=False)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Human Approved → Done", r.stdout)
        text = self.plan.read_text(encoding="utf-8")
        self.assertIn("| Must | Done |", text)


if __name__ == "__main__":
    unittest.main()
