"""Tests for the dev-workflow plugin (design §15 T1–T3 + hooks). Run: python -m unittest discover -s tests -v"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KIT = ROOT / "skills" / "wf-setup" / "kit"
FIXTURE = ROOT / "tests" / "fixtures" / "sample"
PY = sys.executable


def frontmatter(text):
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        return None
    out = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.startswith(" "):
            k, v = line.split(":", 1)
            out[k.strip()] = v.strip()
    return out


class T1Static(unittest.TestCase):
    def test_manifests_are_valid_json(self):
        for p in (".claude-plugin/plugin.json", ".claude-plugin/marketplace.json", ".zcode-plugin/plugin.json", ".mcp.json",
                  "hooks/claude-hooks.json", "hooks/zcode-hooks.json",
                  "skills/wf-setup/kit/templates/config.tmpl.json"):
            json.loads((ROOT / p).read_text(encoding="utf-8"))

    def test_skills_have_valid_frontmatter(self):
        skills = sorted((ROOT / "skills").glob("*/SKILL.md"))
        self.assertEqual(len(skills), 14)
        for s in skills:
            fm = frontmatter(s.read_text(encoding="utf-8"))
            self.assertIsNotNone(fm, s)
            self.assertEqual(fm.get("name"), s.parent.name, s)
            self.assertTrue(re.fullmatch(r"[a-z0-9-]{1,64}", fm["name"]))
            self.assertTrue(20 < len(fm.get("description", "")) <= 1024, s)

    def test_agents_match_roles(self):
        roles = {p.stem for p in (KIT / "roles").glob("*.md")}
        agents = {p.stem for p in (ROOT / "agents").glob("*.md")}
        self.assertEqual(roles, agents)
        for a in (ROOT / "agents").glob("*.md"):
            fm = frontmatter(a.read_text(encoding="utf-8"))
            self.assertEqual(fm["name"], a.stem)
            self.assertEqual(fm["model"], "inherit")  # D8: user picks model per mission

    def test_referenced_kit_files_exist(self):
        files = list((ROOT / "skills").rglob("*.md")) + list((ROOT / "agents").glob("*.md"))
        missing = set()
        for f in files:
            for ref in re.findall(r"\.wf/((?:rules|roles|templates|checklists|scripts)/[A-Za-z0-9_.\-]+)", f.read_text(encoding="utf-8")):
                if "<" in ref:
                    continue
                if not (KIT / ref).exists():
                    missing.add(f"{f.relative_to(ROOT)} -> .wf/{ref}")
        self.assertEqual(sorted(missing), [])

    def test_versions_agree(self):
        v = (KIT / "VERSION").read_text(encoding="utf-8").strip()
        for p in (".claude-plugin/plugin.json", ".zcode-plugin/plugin.json"):
            self.assertEqual(json.loads((ROOT / p).read_text(encoding="utf-8"))["version"], v, p)
        self.assertEqual(json.loads((ROOT / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))["plugins"][0]["version"], v)
        self.assertEqual(json.loads((KIT / "templates/config.tmpl.json").read_text(encoding="utf-8"))["kit_version"], v)
        for s in (ROOT / "skills").glob("*/SKILL.md"):
            self.assertIn(f"\n  version: {v}\n", s.read_text(encoding="utf-8"), s)
        for p in ("README.md", "docs/methodology.md"):
            self.assertIn(v, (KIT / p).read_text(encoding="utf-8")[:200], p)

    def test_every_kit_script_is_used(self):
        text = "".join(p.read_text(encoding="utf-8") for p in (ROOT / "skills").glob("*/SKILL.md"))
        code = "".join(p.read_text(encoding="utf-8") for p in (KIT / "scripts").glob("*.py"))
        for p in (KIT / "scripts").glob("*.py"):
            self.assertTrue(p.name in text or f"import {p.stem}" in code, f"nothing uses {p.name}")

    def test_agents_template_headings_named_by_setup_exist(self):
        setup = (ROOT / "skills/wf-setup/SKILL.md").read_text(encoding="utf-8")
        tmpl = (KIT / "templates/agents-md.tmpl.md").read_text(encoding="utf-8").splitlines()
        for h in ("## How we work — spec-driven + test-driven workflow", "## Workflow commands"):
            self.assertIn(f"`{h}`", setup)
            self.assertEqual(tmpl.count(h), 1)

    def test_no_obsolete_names(self):
        # CR2: specs folder is docs/specs; CR3: no rejudge-report files; D4: no auto tracker regeneration hook
        for f in list(ROOT.rglob("*.md")) + [ROOT / "hooks/claude-hooks.json", ROOT / "hooks/zcode-hooks.json"]:
            if "tests" in f.parts:
                continue
            t = f.read_text(encoding="utf-8")
            self.assertNotIn("05-specs", t, f)
            self.assertNotIn("rejudge-report-r", t, f)

    def test_zcode_manifest_declares_the_same_components(self):
        # ZCode loads hooks only from the path in the manifest and adds .mcp.json; the launcher makes both work on Windows
        m = json.loads((ROOT / ".zcode-plugin/plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(m["name"], "dev-workflow")
        servers = m["mcpServers"]
        self.assertEqual(sorted(servers), ["context7", "playwright"])
        for p in (m["skills"], m["agents"], m["hooks"], *[s["args"][0] for s in servers.values()]):
            self.assertTrue((ROOT / p.replace("${CLAUDE_PLUGIN_ROOT}/", "")).exists(), p)
        claude = json.loads((ROOT / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))["hooks"]
        zh = json.loads((ROOT / m["hooks"]).read_text(encoding="utf-8"))["hooks"]
        ch = json.loads((ROOT / claude).read_text(encoding="utf-8"))["hooks"]
        self.assertEqual(sorted(zh), ["PostToolUse", "PreToolUse", "Stop"])
        for event, groups in zh.items():
            self.assertEqual([g.get("matcher") for g in groups], [g.get("matcher") for g in ch[event]])
        self.assertFalse((ROOT / "hooks/hooks.json").exists())  # both hosts auto-load it: never ship two hook sets


def run(cwd, *args, stdin=None):
    return subprocess.run([PY, ".wf/scripts/wf.py", *args], cwd=cwd, capture_output=True, text=True, input=stdin, encoding="utf-8")


class Project(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="wf-"))
        shutil.copytree(FIXTURE / "docs", self.tmp / "docs")
        (self.tmp / ".wf").mkdir()
        for d in ("scripts", "templates", "roles", "rules", "checklists"):
            shutil.copytree(KIT / d, self.tmp / ".wf" / d)
        cfg = (KIT / "templates/config.tmpl.json").read_text(encoding="utf-8")
        (self.tmp / ".wf/config.json").write_text(cfg.replace("{{PROJECT_NAME}}", "Notes").replace("{{PROJECT_CODE}}", "NOTE"), encoding="utf-8")
        self.plan = self.tmp / "docs/03-product/implementation-plan.md"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def wf(self, *args, stdin=None, ok=True):
        r = run(self.tmp, *args, stdin=stdin)
        if ok:
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r


class T2Scripts(Project):
    def test_valid_plan(self):
        self.assertIn("0 error", self.wf("validate").stdout)

    def test_cycle_and_forward_dependency(self):
        t = self.plan.read_text(encoding="utf-8").replace("**Depends on:** —", "**Depends on:** WI-03")
        self.plan.write_text(t, encoding="utf-8")
        r = self.wf("validate", ok=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("forward dependency", r.stdout)
        self.assertIn("cycle", r.stdout)

    def test_missing_fr_coverage(self):
        frd = self.tmp / "docs/03-product/frd.md"
        frd.write_text(frd.read_text(encoding="utf-8") + "| FR-NOTE-003 | NOTE | share | Must | x |\n", encoding="utf-8")
        r = self.wf("validate", ok=False)
        self.assertIn("FR-NOTE-003 (FRD) is not covered", r.stdout)
        self.assertNotIn("FR-NOTE-002", r.stdout)  # Won't FRs need no coverage

    def test_duplicate_ids_and_bad_task(self):
        t = self.plan.read_text(encoding="utf-8").replace("| WI-03.T01 |", "| WI-02.T01 |")
        self.plan.write_text(t, encoding="utf-8")
        self.assertIn("must look like WI-03.Tnn", self.wf("validate", ok=False).stdout)

    def test_cr1_specify_ahead_but_implement_needs_deps_done(self):
        # Specified now requires a DoR-passing spec (PR: evidence-enforced transitions),
        # but per CR1 you can still specify AHEAD of dependencies being Done.
        self.wf("scaffold-spec", "WI-03")
        d = self.tmp / "docs/specs/WI-03-notes-crud"
        (d / "context.md").write_text("# Context\n## Load\n- prd.md\n## Do NOT load\n- brainstorm\n", encoding="utf-8")
        (d / "prd.md").write_text(
            "# PRD\n## Acceptance criteria\n| AC ID | Given | When | Then | FR |\n|---|---|---|---|---|\n"
            "| AC-WI03-01 | g | w | t | FR-NOTE-001 |\n"
            "## Attribute validation\ntitle\n## Threat model\nx\n## Dependency assumptions\nWI-02 contract assumed\n## Risks\nx\n",
            encoding="utf-8")
        (d / "tasks.md").write_text("WI-03.T01 FR-NOTE-001\n", encoding="utf-8")
        (d / "test-cases.md").write_text(
            "| TC ID | Title | Type | Level | Task | AC / FR | Automated in |\n|---|---|---|---|---|---|---|\n"
            "| TC-WI03-001 | ok | positive | unit | WI-03.T01 | AC-WI03-01 FR-NOTE-001 | |\n"
            "| TC-WI03-002 | bad | negative | unit | WI-03.T01 | AC-WI03-01 FR-NOTE-001 | |\n",
            encoding="utf-8")
        self.wf("set-status", "WI-03", "Specified", "--by", "t")  # deps NOT Done — allowed (CR1)
        r = self.wf("set-status", "WI-03", "In Progress", "--by", "t", ok=False)
        self.assertIn("dependency gate failed", r.stderr)
        self.assertIn("WI-02", r.stderr)

    def test_transitions_and_history(self):
        r = self.wf("set-status", "WI-02", "Done", "--by", "t", ok=False)
        self.assertIn("not allowed", r.stderr)
        self.wf("set-status", "WI-02", "Blocked", "--by", "t", "--note", "idp")
        self.wf("set-status", "WI-02", "Planned", "--by", "t")  # back to previous without --force
        text = self.plan.read_text(encoding="utf-8")
        self.assertIn("| Planned → Blocked | t | idp |", text)
        self.assertIn("| WI-02-auth-login | Login | AUTH | WI-01 | Must | Planned |", text)
        self.assertIn("0 error", self.wf("validate").stdout)

    def test_single_findings_file_cr3(self):
        f = [{"severity": "Major", "dimension": "R2", "source": "Review", "title": "a|b", "links": ["TC-WI02-001"]},
             {"severity": "Minor", "dimension": "R3", "source": "Review", "title": "smell"}]
        ids = self.wf("add-finding", "--wi", "WI-02", "--json", "-", stdin=json.dumps(f)).stdout.split()
        self.assertEqual(ids, ["RV-WI02-001", "RV-WI02-002"])
        self.wf("add-round", "--wi", "WI-02", "--type", "Review", "--by", "r", "--verdict", "Changes Requested")
        self.wf("update-finding", "RV-WI02-001", "--status", "Fixed", "--by", "Fix-1")
        self.wf("update-finding", "RV-WI02-001", "--status", "Resolved", "--by", "Rejudge-1")
        new = self.wf("add-finding", "--wi", "WI-02", "--json", "-",
                      stdin=json.dumps({"severity": "Blocker", "dimension": "R6", "source": "Rejudge-1", "title": "regression"})).stdout.split()
        self.assertEqual(new, ["RV-WI02-003"])
        self.wf("add-round", "--wi", "WI-02", "--type", "Rejudge-1", "--by", "r", "--verdict", "Changes Requested")
        spec = self.tmp / "docs/specs/WI-02-auth-login"
        self.assertEqual(sorted(p.name for p in spec.iterdir()), ["findings.md"])  # one file, no rejudge reports
        text = (spec / "findings.md").read_text(encoding="utf-8")
        self.assertIn("| RV-WI02-003 | Blocker | R6 | Rejudge-1 | Open |", text)
        self.assertIn("Rejudge-1 — Resolved", text)
        self.wf("sync", "WI-02")
        plan = self.plan.read_text(encoding="utf-8")
        self.assertIn("**Review rounds:** 2 · **Open findings:** B1 / M0 / m1", plan)
        bad = self.wf("add-finding", "--wi", "WI-02", "--json", "-", stdin=json.dumps({"severity": "Huge", "title": "x"}), ok=False)
        self.assertNotEqual(bad.returncode, 0)

    def test_wont_fix_pending_does_not_block_verified_but_blocks_dod(self):
        self.wf("add-finding", "--wi", "WI-02", "--json", "-", stdin=json.dumps({"severity": "Major", "title": "x"}))
        self.wf("update-finding", "RV-WI02-001", "--status", "Won't Fix?", "--by", "Fix-1")
        self.wf("sync", "WI-02")
        self.assertIn("B0 / M0 / m0", self.plan.read_text(encoding="utf-8"))

    def test_next_ids(self):
        self.assertEqual(self.wf("next-id", "wi").stdout.split(), ["WI-04"])
        self.assertEqual(self.wf("next-id", "task", "--wi", "WI-02").stdout.split(), ["WI-02.T03"])
        self.assertEqual(self.wf("next-id", "fr", "--module", "AUTH").stdout.split(), ["FR-AUTH-003"])
        self.assertEqual(self.wf("next-id", "adr", "--count", "2").stdout.split(), ["ADR-0001", "ADR-0002"])
        self.assertEqual(self.wf("next-id", "e2e").stdout.split(), ["E2E-001"])

    def test_task_status_updates_progress(self):
        self.wf("task-status", "WI-02.T01", "Done")
        self.assertIn("| Must | Planned | 1/2 |", self.plan.read_text(encoding="utf-8"))

    def test_status_recommends_next(self):
        self.assertIn("Next recommended: wf-wi-plan WI-02-auth-login", self.wf("status").stdout)

    def test_mission_state(self):
        self.wf("mission", "start", "wf-wi-implement", "WI-02", "--models", "tester=sonnet,backend-dev=opus")
        st = json.loads((self.tmp / ".wf/state/active.json").read_text(encoding="utf-8"))
        self.assertEqual(st["models"], {"tester": "sonnet", "backend-dev": "opus"})
        self.wf("mission", "end")
        self.assertFalse((self.tmp / ".wf/state/active.json").exists())

    def test_tracker(self):
        try:
            import openpyxl  # noqa: F401
        except ImportError:
            self.skipTest("openpyxl not installed")
        self.wf("tracker")
        from openpyxl import load_workbook
        wb = load_workbook(self.tmp / "docs/03-product/implementation-tracker.xlsx")
        self.assertEqual(wb.sheetnames, ["Dashboard", "Work Items", "Tasks", "Findings", "History"])
        self.assertEqual(wb["Work Items"].max_row, 4)

    def test_agents_export(self):
        self.wf("agents", "--tool", "all")
        self.assertEqual(len(list((self.tmp / ".claude/agents").glob("*.md"))), 8)
        self.assertEqual(len(list((self.tmp / ".github/agents").glob("*.agent.md"))), 8)
        self.assertEqual(len(list((self.tmp / ".opencode/agent").glob("*.md"))), 8)

    def test_vendor_skills(self):
        self.wf("vendor", "--source", str(ROOT / "skills"), "--targets", "agents")
        self.assertEqual(len(list((self.tmp / ".agents/skills").glob("wf-*/SKILL.md"))), 14)

    def test_check_runs_commands(self):
        cfg = json.loads((self.tmp / ".wf/config.json").read_text(encoding="utf-8"))
        cfg["commands"]["lint"] = f'"{PY}" -c "pass"'
        cfg["commands"]["test_unit"] = f'"{PY}" -c "import sys; sys.exit(3)"'
        (self.tmp / ".wf/config.json").write_text(json.dumps(cfg), encoding="utf-8")
        r = self.wf("check", ok=False)
        self.assertIn("PASS lint", r.stdout)
        self.assertIn("FAIL test_unit", r.stdout)


class ScopeUpdate(Project):
    FR = "| FR-NOTE-003 | NOTE | share | Must | x |\n"

    def add_fr(self):
        frd = self.tmp / "docs/03-product/frd.md"
        frd.write_text(frd.read_text(encoding="utf-8") + self.FR, encoding="utf-8")

    def record(self, name, status, frs=()):
        text = (KIT / "templates/intake.tmpl.md").read_text(encoding="utf-8").replace("**Status:** Draft", f"**Status:** {status}")
        head = "| FR | Change (new, changed, removed) | Urgency (High, Normal, Low) | Summary |\n|---|---|---|---|\n"
        self.assertIn(head, text)
        text = text.replace(head, head + "".join(f"| {fr} | {ch} | High | s |\n" for fr, ch in frs))
        d = self.tmp / "docs/02-brainstorm/archive" / name
        d.mkdir(parents=True, exist_ok=True)
        (d / "intake.md").write_text(text, encoding="utf-8")

    def drop(self, *names):
        for n in names:
            p = self.tmp / "docs/02-brainstorm" / n
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("{{x}}", encoding="utf-8")

    def test_next_intake_id(self):
        self.assertEqual(self.wf("next-id", "in").stdout.split(), ["IN-001"])
        self.record("IN-002-loyalty", "Planned")
        self.assertEqual(self.wf("next-id", "in").stdout.split(), ["IN-003"])

    def test_status_shows_inbox_and_open_records(self):
        self.assertNotRegex(self.wf("status").stdout, "Inbox|Intake")
        self.drop("README.md", "brand/README.md", "archive/IN-001-initial/old.md", ".gitkeep")
        self.assertNotIn("Inbox", self.wf("status").stdout)
        self.drop("notes.md", "brand/logo.svg", "ui-inspiration/like-menu.png")
        self.record("IN-001-initial", "Planned")
        self.record("IN-002-loyalty", "Pending plan")
        self.record("IN-003-export", "Draft")
        out = self.wf("status").stdout
        self.assertIn("Inbox: 3 file(s)", out)
        self.assertNotIn("IN-001", out)
        self.assertIn("IN-002-loyalty is Pending plan — next: wf-impl-plan --replan", out)
        self.assertIn("IN-003-export is Draft — next: wf-project-plan", out)
        self.assertIn("Next recommended: wf-wi-plan WI-02-auth-login", out)

    def test_uncovered_fr_is_a_warning_only_while_its_record_is_pending(self):
        self.add_fr()
        self.record("IN-002-share", "Pending plan", [("FR-NOTE-003", "new")])
        self.assertIn("WARN  FR-NOTE-003 (FRD) waits in IN-002-share", self.wf("validate").stdout)
        for status, change in (("Planned", "new"), ("Draft", "new"), ("Pending plan", "removed")):
            self.record("IN-002-share", status, [("FR-NOTE-003", change)])
            self.assertIn("ERROR FR-NOTE-003 (FRD) is not covered", self.wf("validate", ok=False).stdout)

    def test_pending_record_does_not_hide_another_fr(self):
        self.add_fr()
        self.record("IN-002-share", "Pending plan", [("FR-NOTE-004", "new")])
        self.assertIn("ERROR FR-NOTE-003", self.wf("validate", ok=False).stdout)

    def test_urgency_is_optional_and_checked(self):
        old = self.plan.read_text(encoding="utf-8")
        for value, good in (("High", True), ("Normal", True), ("Low", True), ("Urgent", False)):
            self.plan.write_text(old.replace("**Module:** AUTH ·", f"**Module:** AUTH · **Urgency:** {value} ·"), encoding="utf-8")
            r = self.wf("validate", ok=good)
            self.assertEqual("invalid urgency 'Urgent'" in r.stdout, not good)

    def test_backlog_section_does_not_change_the_work_items(self):
        before = self.wf("status").stdout
        tmpl = (KIT / "templates/implementation-plan.tmpl.md").read_text(encoding="utf-8")
        backlog = tmpl[tmpl.index("## Backlog"):]
        self.plan.write_text(self.plan.read_text(encoding="utf-8") + "\n" + backlog.rstrip() + "\n| Dark mode | CORE | IN-001 | later |\n", encoding="utf-8")
        self.assertEqual(self.wf("status").stdout, before)
        self.wf("validate")
        self.wf("set-status", "WI-03", "Blocked", "--by", "t", "--note", "n")
        self.assertIn("| Dark mode | CORE | IN-001 | later |", self.plan.read_text(encoding="utf-8"))

    def test_raw_inputs_are_not_open_placeholders(self):
        self.drop("notes.md", "archive/IN-001-initial/old.md")
        self.assertNotIn("02-brainstorm", self.wf("placeholders").stdout)


class T3Templates(Project):
    def test_scaffold_fills_wi_placeholders(self):
        self.wf("scaffold-spec", "WI-02")
        d = self.tmp / "docs/specs/WI-02-auth-login"
        prd = (d / "prd.md").read_text(encoding="utf-8")
        self.assertIn("WI-02-auth-login — Login", prd)
        self.assertIn("FR-AUTH-001, FR-AUTH-002", prd)
        for f in d.iterdir():
            for ph in ("{{WI_ID}}", "{{TITLE}}", "{{MODULE}}", "{{FR_IDS}}"):
                self.assertNotIn(ph, f.read_text(encoding="utf-8"), f)

    def test_dor_gate_fails_on_empty_spec_then_passes_when_complete(self):
        self.wf("scaffold-spec", "WI-02")
        self.assertNotEqual(self.wf("gate", "dor", "WI-02", ok=False).returncode, 0)
        d = self.tmp / "docs/specs/WI-02-auth-login"
        (d / "context.md").write_text("# Context\n## Load\n- prd.md\n## Do NOT load\n- brainstorm\n", encoding="utf-8")
        (d / "prd.md").write_text("# PRD\n## Acceptance criteria\n| AC ID | Given | When | Then | FR |\n|---|---|---|---|---|\n"
                                  "| AC-WI02-01 | g | w | t | FR-AUTH-001 |\n| AC-WI02-02 | g | w | t | FR-AUTH-002 |\n"
                                  "## Attribute validation\nemail\n## Threat model\nx\n## Dependency assumptions\nnone\n## Risks\nx\n", encoding="utf-8")
        (d / "tasks.md").write_text("WI-02.T01 FR-AUTH-001\nWI-02.T02 FR-AUTH-002\n", encoding="utf-8")
        (d / "test-cases.md").write_text("| TC ID | Title | Type | Level | Task | AC / FR | Automated in |\n|---|---|---|---|---|---|---|\n"
                                         "| TC-WI02-001 | ok | positive | unit | WI-02.T01 | AC-WI02-01 FR-AUTH-001 | |\n"
                                         "| TC-WI02-002 | bad | negative | unit | WI-02.T02 | AC-WI02-02 FR-AUTH-002 | |\n", encoding="utf-8")
        r = self.wf("gate", "dor", "WI-02")
        self.assertIn("PASS", r.stdout)
        self.wf("set-status", "WI-02", "Specified", "--by", "wf-wi-plan", "--note", "DoR passed")
        # --code trace: TCs must be referenced by test files
        self.assertNotEqual(self.wf("trace", "WI-02", "--code", ok=False).returncode, 0)
        (self.tmp / "server").mkdir()
        (self.tmp / "server/login.test.ts").write_text("it('ok [TC-WI02-001]')\nit('bad [TC-WI02-002]')\n", encoding="utf-8")
        self.wf("trace", "WI-02", "--code")


class Hooks(Project):
    def hook(self, mode, payload, *extra):
        env = dict(os.environ, CLAUDE_PROJECT_DIR=str(self.tmp))
        return subprocess.run([PY, str(ROOT / "hooks/wf_hook.py"), mode, *extra], input=json.dumps(payload), capture_output=True,
                              text=True, env=env)

    def test_fixed_doc_edit_asks(self):
        r = self.hook("pre", {"tool_input": {"file_path": "docs/04-tech-specs/nfrd.md"}})
        self.assertEqual(json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"], "ask")
        self.assertEqual(self.hook("pre", {"tool_input": {"file_path": "docs/03-product/frd.md"}}).stdout, "")

    def test_stop_hook_only_during_implement(self):
        cfg = json.loads((self.tmp / ".wf/config.json").read_text(encoding="utf-8"))
        cfg["commands"]["test_unit"] = f'"{PY}" -c "import sys; sys.exit(1)"'
        (self.tmp / ".wf/config.json").write_text(json.dumps(cfg), encoding="utf-8")
        self.assertEqual(self.hook("stop", {}).returncode, 0)  # no mission
        self.wf("mission", "start", "wf-wi-implement", "WI-02")
        self.assertEqual(self.hook("stop", {}).returncode, 2)
        self.assertEqual(self.hook("stop", {"stop_hook_active": True}).returncode, 0)

    def test_json_mode_reports_a_block_with_exit_0(self):
        # ZCode (--json): same block, as JSON on stdout, so the launcher's `||` fallback never re-runs the hook
        cfg = json.loads((self.tmp / ".wf/config.json").read_text(encoding="utf-8"))
        cfg["commands"]["test_unit"] = f'"{PY}" -c "import sys; sys.exit(1)"'
        cfg["commands"]["lint_file"] = f'"{PY}" -c "import sys; sys.exit(1)"'
        (self.tmp / ".wf/config.json").write_text(json.dumps(cfg), encoding="utf-8")
        self.wf("mission", "start", "wf-wi-implement", "WI-02")
        r = self.hook("stop", {}, "--json")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(json.loads(r.stdout)["decision"], "block")
        self.assertIn("checks failing during wf-wi-implement", json.loads(r.stdout)["reason"])
        r = self.hook("post", {"tool_input": {"file_path": "server/a.ts"}}, "--json")
        self.assertEqual((r.returncode, json.loads(r.stdout)["continue"]), (0, False))
        self.assertIn("wf: lint failed for server/a.ts", json.loads(r.stdout)["reason"])

    def test_noop_without_kit(self):
        shutil.rmtree(self.tmp / ".wf")
        self.assertEqual(self.hook("pre", {"tool_input": {"file_path": "docs/04-tech-specs/sad.md"}}).stdout, "")


if __name__ == "__main__":
    unittest.main()
