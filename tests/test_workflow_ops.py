"""Tests for PR2: mission runtime, delivery lifecycle.

Runs the real CLIs in a temp project (fixture copied from tests/fixtures/sample).
"""
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KIT = ROOT / "skills" / "wf-setup" / "kit"

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_plugin as plugin  # noqa: E402

PY = sys.executable


def run(cwd, *args):
    return subprocess.run([PY, *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8")


class Missions(plugin.Project):
    def test_second_start_refused(self):
        self.wf("mission", "start", "wf-wi-implement", "WI-02")
        r = self.wf("mission", "start", "wf-wi-review", "WI-03", ok=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("still active", r.stderr + r.stdout)

    def test_force_abandons_logged(self):
        self.wf("mission", "start", "wf-wi-implement", "WI-02")
        self.wf("mission", "start", "wf-wi-review", "WI-03", "--force")
        events = (self.tmp / ".wf" / "state" / "missions.jsonl").read_text(encoding="utf-8")
        self.assertIn("abandoned", events)
        active = json.loads((self.tmp / ".wf" / "state" / "active.json").read_text(encoding="utf-8"))
        self.assertEqual(active["skill"], "wf-wi-review")

    def test_checkpoints_and_recover(self):
        self.wf("mission", "start", "wf-wi-implement", "WI-02", "--owner", "mohamed", "--budget", "2")
        self.wf("mission", "checkpoint", "--label", "tests-written", "--status", "ok")
        self.wf("mission", "checkpoint", "--label", "impl-api", "--status", "failed", "--detail", "429 rate limit")
        r = self.wf("mission", "recover")
        self.assertIn("tests-written [ok]", r.stdout)
        self.assertIn("429 rate limit", r.stdout)
        self.assertIn("resume AFTER 'tests-written'", r.stdout)

    def test_budget_warning(self):
        self.wf("mission", "start", "wf-wi-implement", "WI-02", "--budget", "1")
        self.wf("mission", "checkpoint", "--label", "a")
        r = self.wf("mission", "checkpoint", "--label", "b")
        self.assertIn("budget exceeded", r.stdout)

    def test_mission_ids_increment(self):
        self.wf("mission", "start", "wf-wi-implement", "WI-02")
        self.wf("mission", "end")
        self.wf("mission", "start", "wf-wi-review", "WI-03")
        active = json.loads((self.tmp / ".wf" / "state" / "active.json").read_text(encoding="utf-8"))
        self.assertEqual(active["mission"], "M-002")


class Delivery(unittest.TestCase):
    def setUp(self):
        import shutil, tempfile
        self.tmp = Path(tempfile.mkdtemp(prefix="wf-delivery-"))
        subprocess.check_call(["git", "init", "-b", "main"], cwd=self.tmp,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        (self.tmp / "app.py").write_text("print('v1')\n", encoding="utf-8")
        subprocess.check_call(["git", "add", "-A"], cwd=self.tmp)
        subprocess.check_call(["git", "-c", "user.name=QA", "-c", "user.email=qa@example.org",
                               "commit", "-m", "v1"], cwd=self.tmp,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.tmp, text=True).strip()

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _release(self, **over):
        rel = {
            "candidate": self.sha,
            "pipeline": {"id": 42, "status": "success", "commit": self.sha, "url": "https://ci/42"},
            "acceptance": {
                "qa": {"by": "sara", "date": "2026-01-01", "verdict": "pass"},
                "product": {"by": "omar", "date": "2026-01-01", "verdict": "pass"},
                "uat": {"by": "layla", "date": "2026-01-01", "verdict": "pass"},
            },
            "merge": {"policy": "protected", "approvals": 2},
            "deploy": {"authorized_by": "reza", "target": "production", "deployed_revision": self.sha,
                       "rollback": {"method": "redeploy prev tag", "tested": True}},
            "smoke": {"health": "https://app/health", "status": "pass",
                      "checks": ["health", "login", "db"]},
            "feedback": {"incidents": [], "lessons": []},
        }
        rel.update(over)
        p = self.tmp / "release.json"
        p.write_text(json.dumps(rel), encoding="utf-8")
        return p

    def _validate(self, path):
        return run(self.tmp, str(KIT / "scripts" / "delivery.py"), str(path))

    def test_valid_release_passes(self):
        p = self._release()
        subprocess.check_call(["git", "add", "-A"], cwd=self.tmp,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.check_call(["git", "-c", "user.name=QA", "-c", "user.email=qa@example.org",
                               "commit", "-m", "evidence"], cwd=self.tmp,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        # candidate must still point at a valid commit: re-resolve after the evidence commit
        sha2 = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.tmp, text=True).strip()
        rel = json.loads(p.read_text())
        rel["candidate"] = sha2
        rel["pipeline"]["commit"] = sha2
        rel["deploy"]["deployed_revision"] = sha2
        p.write_text(json.dumps(rel), encoding="utf-8")
        r = self._validate(p)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Go", r.stdout)

    def test_same_acceptance_person_rejected(self):
        p = self._release()
        rel = json.loads(p.read_text())
        rel["acceptance"]["product"]["by"] = "sara"
        p.write_text(json.dumps(rel), encoding="utf-8")
        r = self._validate(p)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("separation of duties", r.stdout)

    def test_deployed_revision_mismatch(self):
        p = self._release()
        rel = json.loads(p.read_text())
        rel["deploy"]["deployed_revision"] = "0" * 40
        p.write_text(json.dumps(rel), encoding="utf-8")
        r = self._validate(p)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("what shipped is not what was validated", r.stdout)

    def test_untested_rollback_rejected(self):
        p = self._release()
        rel = json.loads(p.read_text())
        rel["deploy"]["rollback"]["tested"] = False
        p.write_text(json.dumps(rel), encoding="utf-8")
        r = self._validate(p)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("rollback", r.stdout)

    def test_incident_without_regression_test(self):
        p = self._release()
        rel = json.loads(p.read_text())
        rel["feedback"]["incidents"] = [{"title": "outage", "date": "2026-01-02"}]
        p.write_text(json.dumps(rel), encoding="utf-8")
        r = self._validate(p)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("regression_test", r.stdout)


if __name__ == "__main__":
    unittest.main()
