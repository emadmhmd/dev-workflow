#!/usr/bin/env python3
"""wf.py — deterministic helper for the dev-workflow kit.

Standard library only (openpyxl is needed only for `tracker`). Run from the project root:

    python .wf/scripts/wf.py <command> [options]

Commands
  show <WI>                         Print a WI block from the implementation plan
  status                            Tracker summary, in-flight WIs, blockers, next command
  validate                          Validate the implementation plan (IDs, deps, cycles, FR coverage)
  trace <WI> [--code]               Traceability FR -> task -> AC -> TC (-> test code with --code)
  gate dor|dod <WI> [--run] [--raise-findings]
                                    Automated part of the Definition of Ready / Done
  check [--only a,b]                Run configured project commands (lint, typecheck, tests, build)
  next-id <kind> [--wi W] [--module M] [--cat C] [--count N]
                                    kinds: adr wi fr nfr task ac tc e2e rv pr in
  set-status <WI> <Status> --by <who> [--note txt] [--why reason] [--force]
  task-status <TASK-ID> <Status>
  sync <WI>|--all                   Recompute progress, review rounds and open findings in the plan
  scaffold-spec <WI>                Create docs/specs/<WI>/ files from templates (never overwrites)
  add-finding --wi <WI> --json <file|->       Append findings (JSON object or list); allocates RV IDs
  update-finding <RV-ID> --status <S> --by <label> [--note txt]
  add-round --wi <WI> --type <Review|Rejudge-N|Human> --by <who> --verdict <txt>
  mission start <skill> [<WI>] [--models "role=model,..."] | mission end | mission show
  tracker [--out path]              Generate the xlsx tracker from the plan (on demand)
  agents --tool claude|opencode|copilot|all [--dest dir]   Export role files as native sub-agents
  vendor --source <skills-dir> [--targets agents,claude,github] [--dest dir]
                                    Copy wf-* skills into the project so every teammate/tool has them
  githooks install                  Install a tool-agnostic git pre-commit hook
  placeholders [--update-register]  List unresolved {{...}} in docs; mark those docs Draft in the register
  upgrade-check                     Before an upgrade, run from the NEW kit: is it safe now, what changes in AGENTS.md
  upgrade-config [--fix-test-globs] Add new config keys after a kit upgrade and report known-bad values
  doctor                            Check the kit/config/docs for problems
"""
from __future__ import annotations

import argparse
import datetime as _dt
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

sys.dont_write_bytecode = True  # no __pycache__ inside the project's .wf/
sys.path.insert(0, str(Path(__file__).resolve().parent))
import evidence as _ev  # noqa: E402
import results as _results  # noqa: E402

try:  # Windows consoles: make sure arrows/em dashes print
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    sys.stderr.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
except Exception:
    pass

KIT_DIR = Path(__file__).resolve().parent.parent
TEMPLATES = KIT_DIR / "templates"

STATUSES = [
    "Planned", "Specified", "In Progress", "Implemented", "In Review", "Changes Requested",
    "Fixed", "Verified", "Human Approved", "Done", "Blocked",
]
TRANSITIONS = {
    "Planned": {"Specified", "Blocked"},
    "Specified": {"Specified", "Planned", "In Progress", "Blocked"},
    "In Progress": {"Implemented", "Blocked"},
    "Implemented": {"In Review", "In Progress", "Blocked"},
    "In Review": {"Verified", "Changes Requested", "Blocked"},
    "Changes Requested": {"Fixed", "Specified", "Blocked"},
    "Fixed": {"Verified", "Changes Requested", "Blocked"},
    "Verified": {"Human Approved", "Changes Requested", "In Review", "Blocked"},  # In Review = reopened, needs --why
    "Human Approved": {"Done", "Changes Requested", "Blocked"},
    "Done": set(),
    "Blocked": set(),
}
NEXT_COMMAND = {
    "Planned": "wf-wi-plan", "Specified": "wf-wi-implement", "In Progress": "wf-wi-implement",
    "Implemented": "wf-wi-review", "In Review": "wf-wi-review", "Changes Requested": "wf-wi-fix",
    "Fixed": "wf-wi-rejudge", "Verified": "wf-wi-human-review", "Human Approved": "wf-wi-finalize",
}
TASK_STATUSES = ["Planned", "In Progress", "Done", "Blocked", "Backlog", "Dropped"]
FINDING_STATUSES = ["Open", "Fixed", "Resolved", "Won't Fix?", "Won't Fix", "Backlog"]
OPEN_FINDING = {"Open", "Fixed"}          # block Verified
PENDING_HUMAN = {"Won't Fix?"}             # decided at human review; blocks DoD
IN_REVIEW = ("In Review", "Changes Requested", "Fixed", "Verified", "Human Approved")  # evidence is bound to the kit
TC_LEVELS = ("unit", "integration", "e2e", "manual")
URGENCIES = ["High", "Normal", "Low"]      # when to build; Priority (MoSCoW) says how necessary
SEVERITIES = ["Blocker", "Major", "Minor", "Nit"]
SOURCE_RE = re.compile(r"^(Review|Rejudge-\d+|Human|Finalize)$")
PLACEHOLDER_RE = re.compile(r"\{\{[^}]*\}\}|\bTBD\b|\bTODO\b")

FR_RE = re.compile(r"\bFR-[A-Z0-9]+-\d{3}\b")
WI_HEAD_RE = re.compile(r"^##\s+(WI-(\d+)-[A-Za-z0-9-]+)\s+[—–-]+\s+(.+?)\s*$")
FIELD_RE = re.compile(r"\*\*([^*]+?):\*\*\s*(.*?)(?=\s*·\s*\*\*|$)")


# ----------------------------------------------------------------------------- utilities
def today() -> str:
    return _dt.date.today().isoformat()


def die(msg: str, code: int = 1) -> None:
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(code)


def find_root() -> Path:
    here = Path.cwd().resolve()
    for p in [here, *here.parents]:
        if (p / ".wf" / "config.json").exists():
            return p
    return here


ROOT = find_root()


def load_config() -> dict:
    p = ROOT / ".wf" / "config.json"
    if not p.exists():
        return {"paths": {}, "commands": {}, "quality": {}, "git": {}, "project": {}}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        die(f".wf/config.json is not valid JSON: {e}")
    return {}


CFG = load_config()


def cfg_path(key: str, default: str) -> Path:
    return ROOT / CFG.get("paths", {}).get(key, default)


PLAN = cfg_path("plan", "docs/03-product/implementation-plan.md")
SPECS = cfg_path("specs", "docs/specs")
BRAINSTORM = ROOT / "docs/02-brainstorm"
FRD = cfg_path("frd", "docs/03-product/frd.md")


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8") if p.exists() else ""


def read_lines(p: Path):
    text = p.read_text(encoding="utf-8")
    nl = "\r\n" if "\r\n" in text else "\n"
    return text.splitlines(), nl, text.endswith(("\n", "\r\n"))


def write_lines(p: Path, lines, nl="\n", trailing=True) -> None:
    out = nl.join(lines) + (nl if trailing else "")
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="") as f:
        f.write(out)


@contextmanager
def file_lock(p: Path, timeout: float = 30.0):
    lock = str(p) + ".lock"
    deadline = time.time() + timeout
    fd = None
    while fd is None:
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            try:
                if time.time() - os.path.getmtime(lock) > 120:  # stale lock
                    os.remove(lock)
                    continue
            except OSError:
                pass
            if time.time() > deadline:
                die(f"timed out waiting for lock {lock}")
            time.sleep(0.1)
    try:
        yield
    finally:
        os.close(fd)
        try:
            os.remove(lock)
        except OSError:
            pass


def parse_row(line: str):
    s = line.strip()
    if not s.startswith("|"):
        return None
    s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def is_sep(cells) -> bool:
    return bool(cells) and all(re.fullmatch(r":?-{3,}:?", c.replace(" ", "")) for c in cells if c != "") and any(cells)


def find_table(lines, start: int, end: int, first_header: str | None = None):
    """Return (header_idx, header_cells, [(line_idx, cells), ...]) of the first matching table."""
    i = start
    while i < end:
        cells = parse_row(lines[i])
        if cells is not None and i + 1 < end:
            sep = parse_row(lines[i + 1])
            if sep is not None and is_sep(sep) and (first_header is None or cells[0].lower() == first_header.lower()):
                rows = []
                j = i + 2
                while j < end:
                    r = parse_row(lines[j])
                    if r is None:
                        break
                    rows.append((j, r))
                    j += 1
                return i, cells, rows
        i += 1
    return None, None, []


def fmt_row(cells) -> str:
    return "| " + " | ".join(cells) + " |"


def canon_status(s: str, allowed=STATUSES) -> str:
    for a in allowed:
        if a.lower() == s.strip().lower():
            return a
    die(f"unknown status '{s}'. Allowed: {', '.join(allowed)}")
    return s


def heading_index(lines, pattern: str, start=0, end=None):
    end = len(lines) if end is None else end
    rx = re.compile(pattern)
    for i in range(start, end):
        if rx.match(lines[i]):
            return i
    return None


# ----------------------------------------------------------------------------- plan model
class WorkItem:
    def __init__(self, wid, num, title, start, end):
        self.id, self.num, self.title, self.start, self.end = wid, int(num), title, start, end
        self.fields: dict[str, str] = {}
        self.field_lines: dict[str, int] = {}
        self.tasks: list[dict] = []
        self.history: list[dict] = []

    @property
    def status(self) -> str:
        return self.fields.get("Status", "").strip()

    @property
    def deps(self) -> list[str]:
        raw = self.fields.get("Depends on", "")
        return [d.strip() for d in re.split(r"[,\s]+", raw) if d.strip().upper().startswith("WI-")]

    @property
    def frs(self) -> list[str]:
        return FR_RE.findall(self.fields.get("FRs", ""))


class Plan:
    def __init__(self, path: Path = PLAN):
        if not path.exists():
            die(f"implementation plan not found: {path.relative_to(ROOT) if path.is_relative_to(ROOT) else path}. Run wf-impl-plan first.")
        self.path = path
        self.lines, self.nl, self.trailing = read_lines(path)
        self.parse()

    def parse(self):
        L = self.lines
        self.items: list[WorkItem] = []
        heads = [(i, WI_HEAD_RE.match(l)) for i, l in enumerate(L)]
        heads = [(i, m) for i, m in heads if m]
        for k, (i, m) in enumerate(heads):
            end = len(L)
            for j in range(i + 1, len(L)):
                if re.match(r"^##\s", L[j]) and not L[j].startswith("###"):
                    end = j
                    break
            wi = WorkItem(m.group(1), m.group(2), m.group(3), i, end)
            for j in range(i + 1, end):
                if L[j].lstrip().startswith("- **"):
                    for fm in FIELD_RE.finditer(L[j]):
                        wi.fields[fm.group(1).strip()] = fm.group(2).strip()
                        wi.field_lines[fm.group(1).strip()] = j
            _, hdr, rows = find_table(L, i + 1, end, "Task")
            if hdr:
                cols = [h.lower() for h in hdr]
                for idx, r in rows:
                    d = {cols[c]: (r[c] if c < len(r) else "") for c in range(len(cols))}
                    d["_line"] = idx
                    wi.tasks.append(d)
            h = heading_index(L, r"^###\s+History", i + 1, end)
            if h is not None:
                _, hh, hrows = find_table(L, h + 1, end)
                for idx, r in hrows:
                    wi.history.append({"date": r[0] if r else "", "change": r[1] if len(r) > 1 else "",
                                       "by": r[2] if len(r) > 2 else "", "note": r[3] if len(r) > 3 else "", "_line": idx})
            self.items.append(wi)
        sh = heading_index(L, r"^##\s+Summary\b")
        self.summary_hdr, self.summary_rows = None, []
        if sh is not None:
            end = self.items[0].start if self.items else len(L)
            hi, hdr, rows = find_table(L, sh + 1, end)
            if hdr:
                self.summary_hdr = [h.lower() for h in hdr]
                self.summary_rows = rows

    def save(self):
        self.set_frontmatter("updated", today())
        write_lines(self.path, self.lines, self.nl, self.trailing)
        self.parse()

    def set_frontmatter(self, key, value):
        if self.lines and self.lines[0].strip() == "---":
            for i in range(1, min(len(self.lines), 40)):
                if self.lines[i].strip() == "---":
                    break
                if self.lines[i].startswith(f"{key}:"):
                    self.lines[i] = f"{key}: {value}"
                    return

    def get(self, ref: str) -> WorkItem:
        ref = ref.strip()
        m = re.match(r"^(?:WI-)?(\d+)(?:-.*)?$", ref, re.I)
        cands = []
        for wi in self.items:
            if wi.id.lower() == ref.lower():
                return wi
            if m and wi.num == int(m.group(1)):
                cands.append(wi)
        if len(cands) == 1:
            return cands[0]
        close = ", ".join(w.id for w in self.items if ref.lower() in w.id.lower()) or "none"
        die(f"work item '{ref}' not found (or ambiguous). Close matches: {close}")
        raise SystemExit

    def resolve_dep(self, dep: str):
        m = re.match(r"^WI-(\d+)", dep, re.I)
        if not m:
            return None
        for wi in self.items:
            if wi.id.lower() == dep.lower() or wi.num == int(m.group(1)):
                return wi
        return None

    # --- edits
    def set_field(self, wi: WorkItem, key: str, value: str):
        if key not in wi.field_lines:
            die(f"{wi.id}: field '**{key}:**' not found in its block")
        j = wi.field_lines[key]
        rx = re.compile(r"(\*\*" + re.escape(key) + r":\*\*\s*)(.*?)(\s*·\s*\*\*|$)")
        self.lines[j] = rx.sub(lambda m: m.group(1) + value + m.group(3), self.lines[j], count=1)

    def set_summary(self, wi: WorkItem, col: str, value: str):
        if not self.summary_hdr or col.lower() not in self.summary_hdr:
            return
        c = self.summary_hdr.index(col.lower())
        for idx, r in self.summary_rows:
            if r and (r[0] == wi.id or r[0].split()[0] == wi.id):
                while len(r) <= c:
                    r.append("")
                r[c] = value
                self.lines[idx] = fmt_row(r)
                return

    def add_history(self, wi: WorkItem, change: str, by: str, note: str):
        row = fmt_row([today(), change, by, note.replace("|", "/")])
        h = heading_index(self.lines, r"^###\s+History", wi.start + 1, wi.end)
        if h is None:
            ins = wi.end
            while ins > wi.start and self.lines[ins - 1].strip() == "":
                ins -= 1
            block = ["", "### History", "| Date | From → To | By | Note |", "|---|---|---|---|", row]
            self.lines[ins:ins] = block
        else:
            hi, _, rows = find_table(self.lines, h + 1, wi.end)
            if hi is None:
                self.lines[h + 1:h + 1] = ["| Date | From → To | By | Note |", "|---|---|---|---|", row]
            else:
                last = rows[-1][0] if rows else hi + 1
                self.lines.insert(last + 1, row)
        self.parse()


# ----------------------------------------------------------------------------- findings model
def findings_path(wi_id: str) -> Path:
    return SPECS / wi_id / "findings.md"


def parse_findings(p: Path):
    if not p.exists():
        return [], []
    lines = read_lines(p)[0]
    s = heading_index(lines, r"^##\s+Summary\b")
    findings = []
    if s is not None:
        _, hdr, rows = find_table(lines, s + 1, len(lines), "ID")
        if hdr:
            cols = [h.lower() for h in hdr]
            for idx, r in rows:
                findings.append({cols[c]: (r[c] if c < len(r) else "") for c in range(len(cols))})
    rounds = []
    rh = heading_index(lines, r"^##\s+Rounds\b")
    if rh is not None:
        _, hdr, rows = find_table(lines, rh + 1, len(lines), "Round")
        for idx, r in rows:
            rounds.append(r)
    return findings, rounds


def open_counts(findings):
    c = {"Blocker": 0, "Major": 0, "Minor": 0, "Nit": 0}
    for f in findings:
        if f.get("status", "") in OPEN_FINDING and f.get("severity") in c:
            c[f["severity"]] += 1
    return c


def ensure_findings_file(wi_id: str, title: str = "") -> Path:
    p = findings_path(wi_id)
    if not p.exists():
        tpl = read(TEMPLATES / "findings.tmpl.md") or "# Findings — {{WI_ID}} — {{TITLE}}\n\n## Summary\n| ID | Severity | Dimension | Source | Status | Location | Title | Links |\n|---|---|---|---|---|---|---|---|\n\n## Rounds\n| Round | Date | Type | By | Verdict | Open B/M/m after |\n|---|---|---|---|---|---|\n\n## Details\n"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(tpl.replace("{{WI_ID}}", wi_id).replace("{{TITLE}}", title or wi_id), encoding="utf-8")
    return p


# ----------------------------------------------------------------------------- ID allocation
def _max_num(pattern: str, texts) -> int:
    rx = re.compile(pattern)
    m = 0
    for t in texts:
        for x in rx.findall(t):
            m = max(m, int(x))
    return m


def _wi_num(wi_ref: str | None) -> str:
    if not wi_ref:
        die("--wi is required for this kind")
    m = re.match(r"^(?:WI-)?(\d+)", wi_ref, re.I)
    if not m:
        die(f"bad --wi value '{wi_ref}'")
    return f"{int(m.group(1)):02d}"


def _spec_dir(wi_ref: str) -> Path:
    n = _wi_num(wi_ref)
    if SPECS.exists():
        for d in SPECS.iterdir():
            if d.is_dir() and re.match(rf"^WI-{n}-", d.name):
                return d
    return SPECS / f"WI-{n}"


def inbox_files() -> list[str]:
    """New inputs: every file in docs/02-brainstorm except archive/, READMEs and hidden files."""
    if not BRAINSTORM.exists():
        return []
    out = []
    for p in BRAINSTORM.rglob("*"):
        rel = p.relative_to(BRAINSTORM)
        if (p.is_file() and rel.parts[0] != "archive" and p.name.lower() not in ("readme.md", "thumbs.db")
                and not any(x.startswith(".") for x in rel.parts)):
            out.append(rel.as_posix())
    return sorted(out)


def intake_records() -> list[tuple[str, str, set[str]]]:
    """[(folder name, status, new and changed FRs)] for each docs/02-brainstorm/archive/IN-nnn-*/intake.md."""
    out = []
    for p in sorted((BRAINSTORM / "archive").glob("IN-*/intake.md")):
        lines = read(p).splitlines()
        status = next((m.group(1).strip() for m in (re.match(r"^- \*\*Status:\*\*(.*)$", x) for x in lines) if m), "")
        _, hdr, rows = find_table(lines, 0, len(lines), "FR")
        frs = {fr for _, r in rows if len(r) > 1 and not r[1].lower().startswith("removed") for fr in FR_RE.findall(r[0])}
        out.append((p.parent.name, status or "no status", frs))
    return out


def next_ids(kind: str, wi=None, module=None, cat=None, count=1) -> list[str]:
    kind = kind.lower()
    if kind == "adr":
        adr_dir = ROOT / "docs/04-tech-specs/adr"
        names = [p.name for p in adr_dir.glob("*.md")] if adr_dir.exists() else []
        names.append(read(ROOT / "docs/00-registers/decision-log.md"))
        n = _max_num(r"ADR-(\d{4})", names)
        return [f"ADR-{n + i:04d}" for i in range(1, count + 1)]
    if kind == "wi":
        n = _max_num(r"WI-(\d+)-", [read(PLAN)])
        return [f"WI-{n + i:02d}" for i in range(1, count + 1)]
    if kind == "fr":
        if not module:
            die("--module is required for fr")
        n = _max_num(rf"FR-{re.escape(module.upper())}-(\d{{3}})", [read(FRD)])
        return [f"FR-{module.upper()}-{n + i:03d}" for i in range(1, count + 1)]
    if kind == "nfr":
        if not cat:
            die("--cat is required for nfr (SEC, PERF, A11Y, SEO, REL, OPS, PRIV, I18N)")
        n = _max_num(rf"NFR-{re.escape(cat.upper())}-(\d{{3}})", [read(ROOT / "docs/04-tech-specs/nfrd.md")])
        return [f"NFR-{cat.upper()}-{n + i:03d}" for i in range(1, count + 1)]
    if kind == "task":
        w = _wi_num(wi)
        n = _max_num(rf"WI-{w}\.T(\d+)", [read(PLAN), read(_spec_dir(wi) / "tasks.md")])
        return [f"WI-{w}.T{n + i:02d}" for i in range(1, count + 1)]
    if kind == "ac":
        w = _wi_num(wi)
        n = _max_num(rf"AC-WI{w}-(\d+)", [read(_spec_dir(wi) / "prd.md")])
        return [f"AC-WI{w}-{n + i:02d}" for i in range(1, count + 1)]
    if kind == "tc":
        w = _wi_num(wi)
        n = _max_num(rf"TC-WI{w}-(\d{{3}})", [read(_spec_dir(wi) / "test-cases.md")])
        return [f"TC-WI{w}-{n + i:03d}" for i in range(1, count + 1)]
    if kind == "e2e":
        texts = [read(ROOT / "docs/03-product/automation-test-cases.md")]
        if SPECS.exists():
            texts += [read(p) for p in SPECS.glob("*/test-cases.md")]
        n = _max_num(r"E2E-(\d{3})", texts)
        return [f"E2E-{n + i:03d}" for i in range(1, count + 1)]
    if kind == "rv":
        w = _wi_num(wi)
        d = _spec_dir(wi)
        n = _max_num(rf"RV-WI{w}-(\d{{3}})", [read(d / "findings.md"), read(d / "human-review.md")])
        return [f"RV-WI{w}-{n + i:03d}" for i in range(1, count + 1)]
    if kind == "pr":
        rv = ROOT / "docs/reviews"
        texts = [read(p) for p in rv.glob("*.md")] if rv.exists() else []
        n = _max_num(r"\bPR-(\d{3})\b", texts)
        return [f"PR-{n + i:03d}" for i in range(1, count + 1)]
    if kind == "in":
        archive = BRAINSTORM / "archive"
        n = _max_num(r"^IN-(\d{3})", [p.name for p in archive.iterdir()] if archive.exists() else [])
        return [f"IN-{n + i:03d}" for i in range(1, count + 1)]
    die(f"unknown id kind '{kind}'")
    return []


# ----------------------------------------------------------------------------- commands
def cmd_show(a):
    plan = Plan()
    wi = plan.get(a.wi)
    print("\n".join(plan.lines[wi.start:wi.end]).rstrip())
    unmet = [d for d in wi.deps if (plan.resolve_dep(d) is None or plan.resolve_dep(d).status != "Done")]
    print(f"\n# dependencies not Done: {', '.join(unmet) if unmet else 'none'}")
    print(f"# spec folder: {(SPECS / wi.id).relative_to(ROOT).as_posix()} ({'exists' if (SPECS / wi.id).exists() else 'missing'})")


def cmd_status(a):
    try:
        import decisions as _dec
        for line in _dec.brief(ROOT):
            print(line)
        print()
    except Exception:
        pass
    waiting = inbox_files()
    if waiting:
        print(f"Inbox: {len(waiting)} file(s) in docs/02-brainstorm not planned yet — next: wf-project-plan")
    for name, status, _ in intake_records():
        if status != "Planned":
            cmd = "wf-project-plan" if status != "Pending plan" else "wf-impl-plan --replan" if PLAN.exists() else "wf-impl-plan"
            print(f"Intake: {name} is {status} — next: {cmd}")
    plan = Plan()
    counts = {s: 0 for s in STATUSES}
    for wi in plan.items:
        counts[wi.status] = counts.get(wi.status, 0) + 1
    total = len(plan.items) or 1
    done = counts.get("Done", 0)
    tasks = [t for wi in plan.items for t in wi.tasks]
    tdone = sum(1 for t in tasks if t.get("status") == "Done")
    print(f"Project: {CFG.get('project', {}).get('name', '?')}  |  WIs: {len(plan.items)}  Done: {done} ({done * 100 // total}%)  |  Tasks: {tdone}/{len(tasks)}")
    print("By status: " + ", ".join(f"{k} {v}" for k, v in counts.items() if v))
    print("\n| WI | Status | Progress | Open B/M/m | Next |")
    print("|---|---|---|---|---|")
    nxt = []
    for wi in plan.items:
        oc = open_counts(parse_findings(findings_path(wi.id))[0])
        prog = f"{sum(1 for t in wi.tasks if t.get('status') == 'Done')}/{len(wi.tasks)}"
        cmd = NEXT_COMMAND.get(wi.status, "")
        if wi.status == "Specified":
            unmet = [d for d in wi.deps if (plan.resolve_dep(d) is None or plan.resolve_dep(d).status != "Done")]
            if unmet:
                cmd = f"(waiting on {', '.join(unmet)})"
        print(f"| {wi.id} | {wi.status} | {prog} | {oc['Blocker']}/{oc['Major']}/{oc['Minor']} | {cmd} |")
        if cmd and not cmd.startswith("("):
            nxt.append((wi, cmd))
    blocked = [wi for wi in plan.items if wi.status == "Blocked"]
    if blocked:
        print("\nBlocked:")
        for wi in blocked:
            note = wi.history[-1]["note"] if wi.history else ""
            print(f"  - {wi.id}: {note}")
    inflight = [x for x in nxt if x[0].status not in ("Planned", "Specified")]
    rec = inflight[0] if inflight else (nxt[0] if nxt else None)
    if rec:
        print(f"\nNext recommended: {rec[1]} {rec[0].id}")
    elif plan.items and done == len(plan.items):
        print("\nAll WIs Done. Next recommended: wf-project-review")


def validate_plan(plan: Plan, quiet=False):
    errors, warns = [], []
    ids = [wi.id for wi in plan.items]
    nums = [wi.num for wi in plan.items]
    for x in set(ids):
        if ids.count(x) > 1:
            errors.append(f"duplicate WI id {x}")
    for n in set(nums):
        if nums.count(n) > 1:
            errors.append(f"duplicate WI number {n:02d}")
    if not (plan.lines and plan.lines[0].strip() == "---"):
        warns.append("plan has no YAML front matter (project/version/updated)")
    if plan.summary_hdr is None:
        errors.append("missing '## Summary' table")
    summary_ids = {r[0] for _, r in plan.summary_rows if r}
    for wi in plan.items:
        if wi.id not in summary_ids:
            errors.append(f"{wi.id}: missing from Summary table")
        if wi.status not in STATUSES:
            errors.append(f"{wi.id}: invalid status '{wi.status}'")
        for key in ("Goal", "Module", "Priority", "Depends on", "FRs", "Status"):
            if key not in wi.fields:
                errors.append(f"{wi.id}: missing field **{key}:**")
        if wi.fields.get("Urgency", "Normal") not in URGENCIES:
            errors.append(f"{wi.id}: invalid urgency '{wi.fields['Urgency']}' (use {', '.join(URGENCIES)})")
        if plan.summary_hdr and "status" in plan.summary_hdr:
            c = plan.summary_hdr.index("status")
            for _, r in plan.summary_rows:
                if r and r[0] == wi.id and len(r) > c and r[c] != wi.status:
                    errors.append(f"{wi.id}: Summary status '{r[c]}' != block status '{wi.status}'")
        seen = set()
        for t in wi.tasks:
            tid = t.get("task", "")
            if not re.fullmatch(rf"WI-{wi.num:02d}\.T\d{{2,}}", tid):
                errors.append(f"{wi.id}: task id '{tid}' must look like WI-{wi.num:02d}.Tnn")
            if tid in seen:
                errors.append(f"{wi.id}: duplicate task {tid}")
            seen.add(tid)
            if t.get("status", "") not in TASK_STATUSES:
                errors.append(f"{wi.id}: task {tid} invalid status '{t.get('status', '')}'")
            extra = set(FR_RE.findall(t.get("frs", ""))) - set(wi.frs)
            if extra:
                warns.append(f"{wi.id}: task {tid} references FRs not listed on the WI: {', '.join(sorted(extra))}")
        if not wi.tasks:
            warns.append(f"{wi.id}: has no tasks")
        elif not 1 <= len(wi.tasks) <= 8:
            warns.append(f"{wi.id}: {len(wi.tasks)} tasks (target 3–8)")
    pos = {wi.id: k for k, wi in enumerate(plan.items)}
    graph = {}
    for wi in plan.items:
        graph[wi.id] = []
        for d in wi.deps:
            dw = plan.resolve_dep(d)
            if dw is None:
                errors.append(f"{wi.id}: depends on unknown {d}")
                continue
            if dw.id == wi.id:
                errors.append(f"{wi.id}: depends on itself")
                continue
            graph[wi.id].append(dw.id)
            if pos[dw.id] > pos[wi.id]:
                errors.append(f"{wi.id}: forward dependency on later {dw.id}")
    color = {k: 0 for k in graph}

    def dfs(u, stack):
        color[u] = 1
        for v in graph[u]:
            if color[v] == 1:
                errors.append("dependency cycle: " + " -> ".join(stack + [u, v]))
            elif color[v] == 0:
                dfs(v, stack + [u])
        color[u] = 2

    for k in graph:
        if color[k] == 0:
            dfs(k, [])
    frd_text = read(FRD)
    if frd_text:
        frd_ids = set(FR_RE.findall(frd_text))
        wont = set()
        for line in frd_text.splitlines():
            if re.search(r"won'?t", line, re.I):
                wont |= set(FR_RE.findall(line))
        covered = {fr for wi in plan.items for fr in wi.frs}
        pending = {fr: name for name, status, frs in intake_records() if status == "Pending plan" for fr in frs}
        for fr in sorted(frd_ids - covered - wont):
            if fr in pending:
                warns.append(f"{fr} (FRD) waits in {pending[fr]} — run wf-impl-plan --replan")
            else:
                errors.append(f"{fr} (FRD) is not covered by any WI")
        for fr in sorted(covered - frd_ids):
            warns.append(f"{fr} referenced by the plan but not defined in the FRD")
    else:
        warns.append("FRD not found — FR coverage not checked")
    if not quiet:
        for w in warns:
            print(f"WARN  {w}")
        for e in errors:
            print(f"ERROR {e}")
        print(f"validate: {len(errors)} error(s), {len(warns)} warning(s)")
    return errors, warns


def cmd_validate(a):
    errors, _ = validate_plan(Plan(), quiet=a.quiet)
    if a.quiet and errors:
        for e in errors:
            print(f"ERROR {e}")
    sys.exit(1 if errors else 0)


def _tc_table(text: str):
    lines = text.splitlines()
    _, hdr, rows = find_table(lines, 0, len(lines), "TC ID")
    out = []
    if hdr:
        cols = [h.lower() for h in hdr]
        for _, r in rows:
            out.append({cols[c]: (r[c] if c < len(r) else "") for c in range(len(cols))})
    return out


def _test_files():
    return [ROOT / f for f in _ev.test_files(ROOT, _ev.test_globs(CFG))]


def trace(wi_ref: str, code=False, quiet=False):
    plan = Plan()
    wi = plan.get(wi_ref)
    d = SPECS / wi.id
    gaps, notes = [], []
    prd, tasks, tcs = read(d / "prd.md"), read(d / "tasks.md"), read(d / "test-cases.md")
    for name, txt in (("prd.md", prd), ("tasks.md", tasks), ("test-cases.md", tcs)):
        if not txt:
            gaps.append(f"missing {d.relative_to(ROOT).as_posix()}/{name}")
    if gaps:
        return gaps, notes
    for fr in wi.frs:
        if fr not in tasks:
            gaps.append(f"{fr} has no task in tasks.md")
        if fr not in tcs and fr not in prd.split("Traceability")[-1]:
            gaps.append(f"{fr} has no test case")
    for t in wi.tasks:
        tid = t.get("task", "")
        if t.get("status") in ("Dropped", "Backlog"):
            continue
        if tid and tid not in tasks:
            gaps.append(f"{tid} (plan) missing from tasks.md")
        if tid and tid not in tcs:
            gaps.append(f"{tid} has no test case")
    acs = sorted(set(re.findall(rf"AC-WI{wi.num:02d}-\d+", prd)))
    if not acs:
        gaps.append(f"prd.md defines no acceptance criteria (AC-WI{wi.num:02d}-nn)")
    for ac in acs:
        if ac not in tcs:
            gaps.append(f"{ac} has no test case")
    rows = _tc_table(tcs)
    if not rows:
        gaps.append("test-cases.md has no rows in its 'TC ID' summary table")
    types = {r.get("type", "").lower() for r in rows}
    for need in ("positive", "negative"):
        if not any(need in t for t in types):
            gaps.append(f"test-cases.md has no {need} test case")
    if code and rows:
        files = _test_files()
        blob = {p: p.read_text(encoding="utf-8", errors="ignore") for p in files}
        for r in rows:
            tc = r.get("tc id", "")
            lvl = r.get("level", "").lower()
            if not tc:
                continue
            if "manual" in lvl:
                notes.append(f"{tc} is manual — needs recorded evidence (results.py record-manual)")
                continue
            hits = [p for p, t in blob.items() if re.search(re.escape(tc) + r"(?!\d)", t)]
            if not hits:
                gaps.append(f"{tc} ({lvl or 'level?'}) not referenced by any test file")
    if not quiet:
        for n in notes:
            print(f"NOTE {n}")
        for g in gaps:
            print(f"GAP  {g}")
        print(f"trace {wi.id}: {len(gaps)} gap(s)")
    return gaps, notes


def cmd_trace(a):
    gaps, _ = trace(a.wi, a.code)
    sys.exit(1 if gaps else 0)


def run_checks(only=None, quiet=False) -> bool:
    """Run configured project commands. Fails when nothing was actually run
    (no configured command matched): 'never tested' is not success."""
    cmds = CFG.get("commands", {})
    order = only or ["lint", "typecheck", "test_unit", "test_integration", "build"]
    known = set(cmds) | {"lint", "typecheck", "test_unit", "test_integration", "build"}
    unknown = [x for x in order if x not in known]
    if unknown:
        print(f"FAIL unknown check name(s): {', '.join(unknown)} — expected one of: {', '.join(sorted(known))}")
        return False
    ok = True
    ran = 0
    for k in order:
        c = cmds.get(k, "")
        if not c:
            print(f"SKIP {k}: not configured in .wf/config.json")
            continue
        print(f"RUN  {k}: {c}", flush=True)
        r = subprocess.run(c, shell=True, cwd=ROOT, capture_output=quiet, text=True)
        if r.returncode != 0:
            ok = False
            print(f"FAIL {k} (exit {r.returncode})")
            if quiet:
                print((r.stdout or "")[-3000:] + (r.stderr or "")[-3000:])
        else:
            ran += 1
            print(f"PASS {k}")
    if ran == 0:
        print("FAIL no check was executed — configure commands in .wf/config.json before trusting a green gate")
        return False
    return ok


def cmd_check(a):
    only = [x.strip() for x in a.only.split(",")] if a.only else None
    sys.exit(0 if run_checks(only, a.quiet) else 1)


UI_STATES = ("empty", "loading", "error", "success", "permission-denied")
NOT_NEEDED = {"", "-", "—", "–", "no", "n/a", "na"}


def _copy_gaps(prd: str) -> list[str]:
    """Every state marked in PRD § Screens & states needs its wording in § Copy."""
    lines = prd.splitlines()
    h = heading_index(lines, r"^###\s+Screens & states\b")
    if h is None:
        return []
    _, hdr, screens = find_table(lines, h + 1, len(lines), "Screen")
    if not hdr or not screens or [c.lower() for c in hdr[:2]] == ["screen", "state"]:
        return []
    cols = {c.lower(): i for i, c in enumerate(hdr)}
    c = heading_index(lines, r"^###\s+Copy\b")
    rows = find_table(lines, c + 1, len(lines), "Screen")[2] if c is not None else []
    written = {(r[0].lower(), r[1].lower()) for _, r in rows if len(r) > 2 and r[2].lower() not in NOT_NEEDED}
    gaps = []
    for _, r in screens:
        for state in UI_STATES:
            i = cols.get(state)
            if i is not None and i < len(r) and r[i].lower() not in NOT_NEEDED and (r[0].lower(), state) not in written:
                gaps.append(f"prd.md § Copy: no wording for '{r[0]}' / {state}")
    return gaps


def cmd_gate(a):
    plan = Plan()
    wi = plan.get(a.wi)
    d = SPECS / wi.id
    problems, layer = [], []
    if a.gate == "dor":
        if wi.status not in ("Planned", "Specified"):
            problems.append(f"status is {wi.status}; DoR applies to Planned/Specified")
        for f in ("context.md", "prd.md", "tasks.md", "test-cases.md"):
            p = d / f
            if not p.exists():
                problems.append(f"missing {f}")
                continue
            for i, line in enumerate(read(p).splitlines(), 1):
                if PLACEHOLDER_RE.search(line) and not line.strip().startswith("<!--"):
                    problems.append(f"{f}:{i} unresolved placeholder: {line.strip()[:80]}")
        ctx = read(d / "context.md")
        if ctx and "do not load" not in ctx.lower():
            problems.append("context.md has no 'Do NOT load' section")
        gaps, _ = trace(wi.id, code=False, quiet=True)
        problems += [f"trace: {g}" for g in gaps]
        prd = read(d / "prd.md")
        for sec in ("Acceptance criteria", "Attribute validation", "Threat model", "Risks", "Dependency assumptions"):
            if sec.lower() not in prd.lower():
                problems.append(f"prd.md missing section '{sec}'")
        problems += _copy_gaps(prd)
        for r in _tc_table(read(d / "test-cases.md")):
            if r.get("tc id") and r.get("level", "").lower() not in TC_LEVELS:
                problems.append(f"test-cases.md: {r['tc id']} has level '{r.get('level', '')}' — "
                                f"use one of: {', '.join(TC_LEVELS)}")
        unmet = [x for x in wi.deps if (plan.resolve_dep(x) is None or plan.resolve_dep(x).status not in ("Specified", "In Progress", "Implemented", "In Review", "Changes Requested", "Fixed", "Verified", "Human Approved", "Done"))]
        if unmet and "dependency assumptions" in prd.lower():
            print(f"NOTE dependencies not yet specified: {', '.join(unmet)} — PRD § Dependency assumptions must describe their assumed contracts")
    else:  # dod
        if wi.status != "Human Approved":
            problems.append(f"status is {wi.status}; DoD requires Human Approved")
        for t in wi.tasks:
            if t.get("status") not in ("Done", "Backlog", "Dropped"):
                problems.append(f"task {t.get('task')} is {t.get('status')}")
        fnd, _ = parse_findings(findings_path(wi.id))
        for f in fnd:
            if f.get("status") in OPEN_FINDING | PENDING_HUMAN:
                problems.append(f"finding {f.get('id')} ({f.get('severity')}) is {f.get('status')}")
        gaps, _ = trace(wi.id, code=True, quiet=True)
        problems += [f"trace: {g}" for g in gaps]
        # Evidence must belong to the code that is here now (.wf/rules/evidence.md)
        if _ev.revision_of(ROOT):
            dirty = _ev.code_changes(ROOT, "HEAD", CFG)
            if dirty:
                problems.append(f"working tree has uncommitted changes ({', '.join(dirty[:5])}) — "
                                "approval is bound to committed code")
            problems += _ev.review_errors(ROOT, d, CFG)
            problems += _ev.approval_problems(ROOT, read(d / "human-review.md"), CFG)
            problems += [f"test results: {p}" for p in _results.validate(d, CFG, ROOT)]
            layer = _ev.layer_problems(ROOT, wi.id, CFG)
            problems += [msg for _, msg in layer]
        else:
            print("NOTE not a git repo — revision-bound evidence checks skipped")
        if a.run and not run_checks(None, quiet=True):
            problems.append("project checks failed (see output above)")
    for p in problems:
        print(f"FAIL {p}")
    if a.gate == "dod" and a.raise_findings:
        _raise_gate_findings(wi, layer)
    print(f"gate {a.gate.upper()} {wi.id}: {'PASS (automated part)' if not problems else f'{len(problems)} problem(s)'}")
    if not problems:
        print(f"Now complete the judgement items in .wf/checklists/{a.gate}.md")
    sys.exit(1 if problems else 0)


def _raise_gate_findings(wi: WorkItem, layer) -> None:
    """Turn tamper and mutation failures into findings that wf-wi-fix can pick up."""
    items = []
    tampered = [m.rsplit(": ", 1)[-1] for k, m in layer if k == "tamper"]
    if tampered:
        items.append({"severity": "Blocker", "dimension": "R1", "source": "Finalize", "location": tampered[0],
                      "title": "Tests changed after review without an authorisation", "evidence": ", ".join(tampered),
                      "expected_vs_actual": "Reviewed tests stay as reviewed, or each change is tied to a finding",
                      "suggested_fix": "Restore the test, or justify the change with evidence.py allow-tamper"})
    weak = [m for k, m in layer if k == "mutation"]
    if weak:
        left = _ev.load_results(ROOT).get(wi.id, {}).get("mutation", {}).get("survivors", [])
        items.append({"severity": "Major", "dimension": "R1", "source": "Finalize",
                      "location": f"{left[0]['file']}:{left[0]['line']}" if left else "",
                      "title": "Tests do not notice broken code (mutation score)",
                      "evidence": weak[0] + ". Unnoticed: " + "; ".join(
                          f"{x['file']}:{x['line']} `{x['from']}` → `{x['to']}`" for x in left[:10]),
                      "expected_vs_actual": "A test fails for each change above; none did",
                      "suggested_fix": "Add tests that assert the exact value or behaviour of these lines"})
    if any(k == "budget" for k, _ in layer):
        print("NOTE the review budget can't be fixed by wf-wi-fix — split the WI (wf-impl-plan --replan)")
    if not items:
        return
    if wi.status != "Human Approved":
        print(f"NOTE no findings raised: status is {wi.status}, not Human Approved")
        return
    ids = add_findings(wi, items)
    cmd_set_status(argparse.Namespace(wi=wi.id, status="Changes Requested", by="wf-wi-finalize", force=False, why="",
                                      note=f"DoD gate raised {', '.join(ids)}"))
    print(f"raised {', '.join(ids)} — next: wf-wi-fix {wi.id}")


def cmd_next_id(a):
    for x in next_ids(a.kind, a.wi, a.module, a.cat, a.count):
        print(x)


def _status_evidence(wi: WorkItem, new: str) -> list[str]:
    """What is missing for `Verified` or `Human Approved`. Records are bound to commits, so without git
    only the findings can be checked (as in the DoD gate)."""
    d = SPECS / wi.id
    problems = _ev.open_blocking_findings(d)
    if _ev.revision_of(ROOT):
        problems += _ev.review_errors(ROOT, d, CFG)
        if new == "Human Approved":
            problems += _ev.approval_problems(ROOT, read(d / "human-review.md"), CFG)
    return problems


def cmd_set_status(a):
    why = (a.why or "").strip()
    if a.force and not why:
        die('--force needs --why "<reason>" (it is written into the plan History)')
    with file_lock(PLAN):
        plan = Plan()
        wi = plan.get(a.wi)
        new = canon_status(a.status)
        cur = wi.status
        allowed = TRANSITIONS.get(cur, set())
        prev = None
        if cur == "Blocked":
            for h in reversed(wi.history):
                m = re.match(r"^(.+?)\s*(?:→|->)\s*Blocked$", h["change"])
                if m:
                    prev = m.group(1).strip()
                    break
            if new == prev:
                allowed = {prev}
        if new not in allowed and not a.force:
            hint = f" (return to '{prev}' to unblock)" if prev else ""
            die(f"{wi.id}: transition {cur} → {new} not allowed. Allowed: {', '.join(sorted(allowed)) or 'none'}{hint}. Use --force to override (logged).")
        if new == "In Progress" and not a.force:
            unmet = [d for d in wi.deps if (plan.resolve_dep(d) is None or plan.resolve_dep(d).status != "Done")]
            if unmet:
                die(f"{wi.id}: dependency gate failed — not Done: {', '.join(unmet)}")
        reopened = cur == "Verified" and new == "In Review"
        if reopened and not why:
            die(f'{wi.id}: reopening a review needs --why "<reason>"')
        if new in ("Verified", "Human Approved") and prev != new and not a.force:
            missing = _status_evidence(wi, new)
            if missing:
                die(f"{wi.id}: set-status {new} refused:\n" + "\n".join(f"FAIL {m}" for m in missing))
        if new in ("Specified", "Done") and not a.force:
            # Evidence-enforced transitions: never trust a status claim without a gate run.
            if new == "Specified":
                r = subprocess.run([sys.executable, str(Path(__file__).parent / "wf.py"), "gate", "dor", wi.id],
                                   cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
                if r.returncode != 0:
                    die(f"{wi.id}: set-status {new} refused — DoR gate failed for this revision:\n"
                        + "\n".join(l for l in r.stdout.splitlines() if l.startswith("FAIL")))
            elif new == "Done":
                r = subprocess.run([sys.executable, str(Path(__file__).parent / "wf.py"), "gate", "dod", wi.id],
                                   cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
                if r.returncode != 0:
                    die(f"{wi.id}: set-status {new} refused — DoD gate failed for this revision:\n"
                        + "\n".join(l for l in r.stdout.splitlines() if l.startswith("FAIL")))
        plan.set_field(wi, "Status", new)
        plan.set_summary(wi, "Status", new)
        plan.parse()
        wi = plan.get(wi.id)
        note = (a.note or "") + (f" [forced: {why}]" if a.force else f" [reopened: {why}]" if reopened else "")
        plan.add_history(wi, f"{cur} → {new}", a.by, note)
        plan.save()
    if reopened:
        _ev.reopen_review(ROOT, wi.id, why)
    print(f"{wi.id}: {cur} → {new}")


def cmd_task_status(a):
    m = re.match(r"^WI-(\d+)\.T\d+$", a.task, re.I)
    if not m:
        die("task id must look like WI-03.T02")
    new = canon_status(a.status, TASK_STATUSES)
    with file_lock(PLAN):
        plan = Plan()
        wi = plan.get(m.group(1))
        for t in wi.tasks:
            if t.get("task", "").lower() == a.task.lower():
                cells = parse_row(plan.lines[t["_line"]])
                hdr = None
                _, hdr, _ = find_table(plan.lines, wi.start + 1, wi.end, "Task")
                c = [h.lower() for h in hdr].index("status")
                old = cells[c]
                cells[c] = new
                plan.lines[t["_line"]] = fmt_row(cells)
                plan.parse()
                _sync_one(plan, plan.get(wi.id))
                plan.save()
                print(f"{a.task}: {old} → {new}")
                return
    die(f"task {a.task} not found in {wi.id}")


def _sync_one(plan: Plan, wi: WorkItem):
    done = sum(1 for t in wi.tasks if t.get("status") == "Done")
    total = sum(1 for t in wi.tasks if t.get("status") != "Dropped")
    plan.set_summary(wi, "Progress", f"{done}/{total}")
    fnd, rounds = parse_findings(findings_path(wi.id))
    oc = open_counts(fnd)
    if "Open findings" in wi.field_lines:
        plan.set_field(wi, "Open findings", f"B{oc['Blocker']} / M{oc['Major']} / m{oc['Minor']}")
    if "Review rounds" in wi.field_lines:
        n = sum(1 for r in rounds if len(r) > 2 and re.match(r"^(Review|Rejudge)", r[2]))
        plan.set_field(wi, "Review rounds", str(n))
    plan.parse()


def cmd_sync(a):
    with file_lock(PLAN):
        plan = Plan()
        targets = plan.items if a.all or not a.wi else [plan.get(a.wi)]
        for wi in list(targets):
            _sync_one(plan, plan.get(wi.id))
        plan.save()
    print(f"synced {len(targets)} work item(s)")


def cmd_scaffold_spec(a):
    plan = Plan()
    wi = plan.get(a.wi)
    d = SPECS / wi.id
    d.mkdir(parents=True, exist_ok=True)
    rep = {"{{WI_ID}}": wi.id, "{{TITLE}}": wi.title, "{{MODULE}}": wi.fields.get("Module", ""),
           "{{PRIORITY}}": wi.fields.get("Priority", ""), "{{FR_IDS}}": ", ".join(wi.frs), "{{DATE}}": today()}
    made = []
    for tpl, name in (("context-pack.tmpl.md", "context.md"), ("prd.tmpl.md", "prd.md"),
                      ("tasks.tmpl.md", "tasks.md"), ("test-cases.tmpl.md", "test-cases.md")):
        p = d / name
        if p.exists():
            continue
        t = read(TEMPLATES / tpl)
        for k, v in rep.items():
            t = t.replace(k, v)
        p.write_text(t, encoding="utf-8")
        made.append(name)
    print(f"{d.relative_to(ROOT).as_posix()}: created {', '.join(made) if made else 'nothing (all files exist)'}")


def _insert_after_table(lines, heading_rx, first_header, row):
    h = heading_index(lines, heading_rx)
    if h is None:
        die(f"heading matching {heading_rx} not found")
    hi, _, rows = find_table(lines, h + 1, len(lines), first_header)
    if hi is None:
        die(f"table '{first_header}' under {heading_rx} not found")
    last = rows[-1][0] if rows else hi + 1
    lines.insert(last + 1, row)


def cmd_add_finding(a):
    raw = sys.stdin.read() if a.json == "-" else Path(a.json).read_text(encoding="utf-8")
    data = json.loads(raw)
    print("\n".join(add_findings(Plan().get(a.wi), data if isinstance(data, list) else [data])))


def add_findings(wi: WorkItem, items: list[dict]) -> list[str]:
    p = ensure_findings_file(wi.id, wi.title)
    created = []
    with file_lock(p):
        lines, nl, tr = read_lines(p)
        w = f"{wi.num:02d}"
        n = _max_num(rf"RV-WI{w}-(\d{{3}})", ["\n".join(lines), read(SPECS / wi.id / "human-review.md")])
        for f in items:
            sev = f.get("severity", "")
            if sev not in SEVERITIES:
                die(f"severity must be one of {SEVERITIES}: {f}")
            src = f.get("source", "Review")
            if not SOURCE_RE.match(src):
                die(f"source must be Review, Rejudge-N, Human or Finalize: got '{src}'")
            status = f.get("status", "Open")
            if status not in FINDING_STATUSES:
                die(f"status must be one of {FINDING_STATUSES}")
            n += 1
            fid = f"RV-WI{w}-{n:03d}"
            title = f.get("title", "").replace("|", "/")
            loc = f.get("location", "").replace("|", "/")
            links = f.get("links", "")
            links = ", ".join(links) if isinstance(links, list) else links
            row = fmt_row([fid, sev, f.get("dimension", ""), src, status, loc, title, links])
            _insert_after_table(lines, r"^##\s+Summary\b", "ID", row)
            detail = ["", f"### {fid} — {title}",
                      f"- **Severity:** {sev} · **Dimension:** {f.get('dimension', '')} · **Source:** {src} · **Status:** {status}",
                      f"- **Location:** {loc}",
                      f"- **Evidence:** {f.get('evidence', '')}",
                      f"- **Expected vs actual:** {f.get('expected_vs_actual', f.get('expected', ''))}",
                      f"- **Suggested fix:** {f.get('suggested_fix', '')}",
                      f"- **Links:** {links}",
                      "- **History:**",
                      f"  - {today()} {src} — raised" + (f" ({f['note']})" if f.get("note") else "")]
            while lines and lines[-1].strip() == "":
                lines.pop()
            lines.extend(detail)
            created.append(fid)
        write_lines(p, lines, nl, True)
    return created


def cmd_update_finding(a):
    m = re.match(r"^RV-WI(\d+)-\d{3}$", a.id)
    if not m:
        die("finding id must look like RV-WI03-005")
    status = None
    for s in FINDING_STATUSES:
        if s.lower() == a.status.lower():
            status = s
    if not status:
        die(f"status must be one of {FINDING_STATUSES}")
    p = _spec_dir(m.group(1)) / "findings.md"
    if not p.exists():
        die(f"{p} not found")
    with file_lock(p):
        lines, nl, tr = read_lines(p)
        found = False
        for i, l in enumerate(lines):
            r = parse_row(l)
            if r and r[0] == a.id:
                old = r[4]
                r[4] = status
                lines[i] = fmt_row(r)
                found = True
                break
        if not found:
            die(f"{a.id} not in summary table")
        h = heading_index(lines, rf"^###\s+{re.escape(a.id)}\b")
        entry = f"  - {today()} {a.by} — {status}" + (f": {a.note}" if a.note else "")
        if h is not None:
            end = len(lines)
            for j in range(h + 1, len(lines)):
                if lines[j].startswith("### ") or lines[j].startswith("## "):
                    end = j
                    break
            for j in range(h + 1, end):
                lines[j] = re.sub(r"(\*\*Status:\*\*\s*)([^·\n]+)", lambda mm: mm.group(1) + status, lines[j])
            ins = end
            while ins > h + 1 and lines[ins - 1].strip() == "":
                ins -= 1
            lines.insert(ins, entry)
        write_lines(p, lines, nl, tr)
    print(f"{a.id}: {old} → {status}")


def cmd_add_round(a):
    plan = Plan()
    wi = plan.get(a.wi)
    p = ensure_findings_file(wi.id, wi.title)
    with file_lock(p):
        fnd, rounds = parse_findings(p)
        oc = open_counts(fnd)
        lines, nl, tr = read_lines(p)
        row = fmt_row([str(len(rounds) + 1), today(), a.type, a.by, a.verdict.replace("|", "/"),
                       f"{oc['Blocker']}/{oc['Major']}/{oc['Minor']}"])
        _insert_after_table(lines, r"^##\s+Rounds\b", "Round", row)
        write_lines(p, lines, nl, tr)
    print(f"round {len(rounds) + 1} ({a.type}) recorded — open B/M/m {oc['Blocker']}/{oc['Major']}/{oc['Minor']}")


def _mission_events_path():
    return ROOT / ".wf" / "state" / "missions.jsonl"


def _append_mission_event(ev: dict) -> None:
    p = _mission_events_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps(ev) + "\n")


def _mission_next_id() -> str:
    p = _mission_events_path()
    n = 0
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            try:
                n = max(n, int(json.loads(line).get("mission", "M-000")[2:]))
            except (ValueError, TypeError):
                pass
    return f"M-{n + 1:03d}"


def cmd_mission(a):
    st = ROOT / ".wf" / "state"
    f = st / "active.json"
    if a.action == "start":
        if f.exists():
            try:
                cur = json.loads(f.read_text(encoding="utf-8"))
            except Exception:
                cur = {}
            if a.force:
                _append_mission_event({"mission": cur.get("mission"), "event": "abandoned",
                                       "at": _dt.datetime.now().isoformat(timespec="seconds")})
                print(f"mission {cur.get('mission')} abandoned (logged)")
            else:
                die(f"mission {cur.get('mission')} ({cur.get('skill')} {cur.get('wi') or ''}) is still active "
                    f"since {cur.get('started')}. Run 'mission end' first, or 'mission start --force' to abandon "
                    "it (logged) — one active mission per workspace (GAP-08).")
        st.mkdir(parents=True, exist_ok=True)
        models = {}
        if a.models:
            for part in a.models.split(","):
                if "=" in part:
                    k, v = part.split("=", 1)
                    models[k.strip()] = v.strip()
        data = {"mission": _mission_next_id(), "skill": a.skill, "wi": a.wi, "owner": a.owner,
                "models": models, "budget_calls": int(a.budget or 0), "calls": 0, "checkpoints": [],
                "started": _dt.datetime.now().isoformat(timespec="seconds")}
        f.write_text(json.dumps(data, indent=2), encoding="utf-8")
        _append_mission_event({"mission": data["mission"], "event": "started", "skill": a.skill,
                               "wi": a.wi, "owner": a.owner, "at": data["started"]})
        budget = f" budget={a.budget} calls" if a.budget else ""
        print(f"mission started: {data['mission']} {a.skill} {a.wi or ''} owner={a.owner} "
              f"models={models or 'session default'}{budget}")
    elif a.action == "checkpoint":
        if not f.exists():
            die("no active mission to checkpoint — run 'mission start' first")
        data = json.loads(f.read_text(encoding="utf-8"))
        data["calls"] = int(data.get("calls", 0)) + 1
        cp = {"step": a.label, "status": a.status, "detail": a.detail or "", "call": data["calls"],
              "at": _dt.datetime.now().isoformat(timespec="seconds")}
        data.setdefault("checkpoints", []).append(cp)
        _append_mission_event({"mission": data.get("mission"), "event": "checkpoint", **cp})
        f.write_text(json.dumps(data, indent=2), encoding="utf-8")
        budget = int(data.get("budget_calls", 0) or 0)
        if budget and data["calls"] > budget:
            print(f"WARNING budget exceeded: {data['calls']}/{budget} calls — stop and re-plan (cost governance)")
        if a.status == "failed":
            print(f"checkpoint FAILED: {a.label} — recorded (retry={a.retry}). Resume with: mission recover")
        else:
            suffix = f"/{budget}" if budget else ""
            print(f"checkpoint ok: {a.label} (call {data['calls']}{suffix})")
    elif a.action == "recover":
        if not f.exists():
            die("no active mission to recover")
        data = json.loads(f.read_text(encoding="utf-8"))
        cps = data.get("checkpoints", [])
        print(f"mission {data.get('mission')} — {data.get('skill')} {data.get('wi') or ''} "
              f"(started {data.get('started')}, owner {data.get('owner')})")
        if cps:
            print("recorded steps:")
            for cp in cps:
                detail = f" — {cp['detail']}" if cp.get("detail") else ""
                print(f"  - {cp['step']} [{cp['status']}] at {cp['at']}{detail}")
            ok_steps = [cp["step"] for cp in cps if cp["status"] == "ok"]
            print(f"resume AFTER '{ok_steps[-1] if ok_steps else 'mission start'}'; gates are idempotent — "
                  "re-run them before advancing status")
            if data.get("wi"):
                print(f"  python .wf/scripts/wf.py gate dor {data['wi']}   (or: gate dod {data['wi']})")
        else:
            print("no checkpoints recorded — restart from the mission's first step")
        failed = [cp["step"] for cp in cps if cp["status"] == "failed"]
        if failed:
            print(f"open failures: {', '.join(failed)} — classify each: retry / reassign / escalate")
    elif a.action == "end":
        if f.exists():
            data = json.loads(f.read_text(encoding="utf-8"))
            _append_mission_event({"mission": data.get("mission"), "event": "ended",
                                   "at": _dt.datetime.now().isoformat(timespec="seconds")})
            f.unlink()
        print("mission ended")
    else:
        print(f.read_text(encoding="utf-8") if f.exists() else "no active mission")


def cmd_tracker(a):
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font, PatternFill
        from openpyxl.utils import get_column_letter
    except ImportError:
        die("openpyxl is required for the xlsx tracker: python -m pip install openpyxl")
    plan = Plan()
    out = Path(a.out) if a.out else cfg_path("tracker_xlsx", "docs/03-product/implementation-tracker.xlsx")
    wb = Workbook()
    head_font = Font(bold=True, color="FFFFFF")
    head_fill = PatternFill("solid", fgColor="1F3A5F")

    def sheet(ws, header, rows):
        ws.append(header)
        for r in rows:
            ws.append(r)
        for c in range(1, len(header) + 1):
            cell = ws.cell(row=1, column=c)
            cell.font, cell.fill = head_font, head_fill
            cell.alignment = Alignment(vertical="center")
            width = max(len(str(ws.cell(row=r, column=c).value or "")) for r in range(1, ws.max_row + 1))
            ws.column_dimensions[get_column_letter(c)].width = min(max(10, width + 2), 60)
        ws.freeze_panes = "A2"
        if rows:
            ws.auto_filter.ref = ws.dimensions

    def milestone(wi, status):
        for h in wi.history:
            if re.search(rf"(?:→|->)\s*{re.escape(status)}$", h["change"]):
                return h["date"]
        return ""

    all_findings, wi_rows, task_rows, hist_rows = [], [], [], []
    for wi in plan.items:
        fnd, rounds = parse_findings(findings_path(wi.id))
        oc = open_counts(fnd)
        for f in fnd:
            all_findings.append([wi.id, f.get("id"), f.get("severity"), f.get("dimension"), f.get("source"),
                                 f.get("status"), f.get("location"), f.get("title"), f.get("links")])
        done = sum(1 for t in wi.tasks if t.get("status") == "Done")
        wi_rows.append([wi.id, wi.title, wi.fields.get("Module", ""), wi.fields.get("Depends on", ""),
                        wi.fields.get("Priority", ""), wi.status, f"{done}/{len(wi.tasks)}",
                        sum(1 for r in rounds if len(r) > 2 and re.match(r"^(Review|Rejudge)", r[2])),
                        oc["Blocker"], oc["Major"], oc["Minor"],
                        milestone(wi, "Planned"), milestone(wi, "Specified"), milestone(wi, "Implemented"),
                        milestone(wi, "In Review"), milestone(wi, "Human Approved"), milestone(wi, "Done"),
                        ", ".join(wi.frs)])
        for t in wi.tasks:
            task_rows.append([wi.id, t.get("task"), t.get("title"), t.get("type"), t.get("frs"), t.get("status")])
        for h in wi.history:
            hist_rows.append([wi.id, h["date"], h["change"], h["by"], h["note"]])
    ws = wb.active
    ws.title = "Dashboard"
    total = len(plan.items) or 1
    counts = {s: sum(1 for w in plan.items if w.status == s) for s in STATUSES}
    tasks_all = [t for w in plan.items for t in w.tasks]
    dash = [["Project", CFG.get("project", {}).get("name", "")], ["Generated", today()],
            ["Work items", len(plan.items)], ["WIs done %", f"{counts['Done'] * 100 // total}%"],
            ["Tasks done", f"{sum(1 for t in tasks_all if t.get('status') == 'Done')}/{len(tasks_all)}"],
            ["Open Blocker", sum(1 for f in all_findings if f[2] == "Blocker" and f[5] in OPEN_FINDING)],
            ["Open Major", sum(1 for f in all_findings if f[2] == "Major" and f[5] in OPEN_FINDING)],
            ["Open Minor", sum(1 for f in all_findings if f[2] == "Minor" and f[5] in OPEN_FINDING)], ["", ""]]
    dash += [[f"Status: {s}", counts[s]] for s in STATUSES]
    blocked = [w for w in plan.items if w.status == "Blocked"]
    dash += [["", ""], ["Blocked WIs", ", ".join(w.id for w in blocked) or "none"]]
    sheet(ws, ["Metric", "Value"], dash)
    sheet(wb.create_sheet("Work Items"), ["WI", "Title", "Module", "Depends on", "Priority", "Status", "Progress",
                                          "Review rounds", "Open B", "Open M", "Open m", "Planned", "Specified",
                                          "Implemented", "Reviewed", "Human Reviewed", "Done", "FRs"], wi_rows)
    sheet(wb.create_sheet("Tasks"), ["WI", "Task", "Title", "Type", "FRs", "Status"], task_rows)
    sheet(wb.create_sheet("Findings"), ["WI", "ID", "Severity", "Dimension", "Source", "Status", "Location", "Title", "Links"], all_findings)
    sheet(wb.create_sheet("History"), ["WI", "Date", "Change", "By", "Note"], hist_rows)
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    print(f"tracker written: {out.relative_to(ROOT).as_posix() if out.is_relative_to(ROOT) else out}")


READ_ONLY_ROLES = {"frontend-reviewer", "backend-reviewer"}


def _roles():
    out = []
    for p in sorted((KIT_DIR / "roles").glob("*.md")):
        t = read(p)
        m = re.search(r"^description:\s*(.+)$", t, re.M)
        out.append((p.stem, m.group(1).strip() if m else p.stem))
    return out


def _agent_body(role):
    return (f"You are the **{role}** of the dev-workflow.\n\n"
            f"Before doing anything else, read `.wf/roles/{role}.md` in the project root and follow it strictly. "
            "Also obey `AGENTS.md`. Work only on the brief you were given; report back in the format your role file defines.\n")


def cmd_agents(a):
    tools = ["claude", "opencode", "copilot"] if a.tool == "all" else [a.tool]
    dest = Path(a.dest) if a.dest else ROOT
    for tool in tools:
        for role, desc in _roles():
            desc_q = desc.replace('"', "'")
            if tool == "claude":
                p = dest / ".claude/agents" / f"{role}.md"
                tl = "tools: Read, Grep, Glob, Bash\n" if role in READ_ONLY_ROLES else ""
                fm = f"---\nname: {role}\ndescription: \"{desc_q}\"\n{tl}model: inherit\n---\n"
            elif tool == "opencode":
                p = dest / ".opencode/agent" / f"{role}.md"
                fm = f"---\ndescription: \"{desc_q}\"\nmode: subagent\n---\n"
            elif tool == "copilot":
                p = dest / ".github/agents" / f"{role}.agent.md"
                fm = f"---\nname: {role}\ndescription: \"{desc_q}\"\n---\n"
            else:
                die(f"unknown tool {tool}")
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(fm + "\n" + _agent_body(role), encoding="utf-8")
        print(f"{tool}: wrote {len(_roles())} agent files")


VENDOR_TARGETS = {"agents": ".agents/skills", "claude": ".claude/skills", "github": ".github/skills"}


def cmd_vendor(a):
    src = Path(a.source).resolve()
    skills = sorted(p for p in src.iterdir() if p.is_dir() and p.name.startswith("wf-") and (p / "SKILL.md").exists())
    if not skills:
        die(f"no wf-* skills found in {src}")
    dest = Path(a.dest) if a.dest else ROOT
    for t in [x.strip() for x in a.targets.split(",") if x.strip()]:
        rel = VENDOR_TARGETS.get(t, t)
        base = dest / rel
        base.mkdir(parents=True, exist_ok=True)
        for s in skills:
            target = base / s.name
            if target.resolve() == s.resolve():
                continue
            if target.exists():
                shutil.rmtree(target)
            shutil.copytree(s, target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        print(f"{rel}: {len(skills)} skills")


PRE_COMMIT = """#!/bin/sh
# dev-workflow pre-commit hook (tool-agnostic). Installed by: python .wf/scripts/wf.py githooks install
PY=python3
"$PY" -c "import sys" >/dev/null 2>&1 || PY=python
if git diff --cached --name-only | grep -q "implementation-plan.md"; then
  "$PY" .wf/scripts/wf.py validate --quiet || { echo "wf: implementation plan invalid"; exit 1; }
fi
if git diff --cached --name-only | grep -qE "\\.env$|\\.env\\.[^e]"; then
  echo "wf: refusing to commit a .env file"; exit 1
fi
LINT=$("$PY" -c "import json;print(json.load(open('.wf/config.json')).get('commands',{}).get('lint',''))" 2>/dev/null)
if [ -n "$LINT" ]; then sh -c "$LINT" || { echo "wf: lint failed"; exit 1; }; fi
exit 0
"""


def cmd_githooks(a):
    gd = ROOT / ".git"
    if not gd.is_dir():
        die("not a git repository (no .git directory)")
    hook = gd / "hooks" / "pre-commit"
    if hook.exists() and "dev-workflow" not in read(hook):
        die(f"{hook} exists and is not ours; merge manually")
    hook.parent.mkdir(parents=True, exist_ok=True)
    with open(hook, "w", encoding="utf-8", newline="\n") as f:
        f.write(PRE_COMMIT)
    try:
        os.chmod(hook, 0o755)
    except OSError:
        pass
    print(f"installed {hook.relative_to(ROOT).as_posix()}")


def cmd_doctor(a):
    issues = []
    if not (ROOT / ".wf" / "config.json").exists():
        issues.append(".wf/config.json missing — run wf-setup")
    else:
        if "{{" in json.dumps(CFG):
            issues.append(".wf/config.json still has {{placeholders}}")
        for k in ("lint", "typecheck", "test_unit", "build"):
            if not CFG.get("commands", {}).get(k):
                issues.append(f"commands.{k} is empty in .wf/config.json")
    paths = CFG.get("paths", {})
    for p in ("AGENTS.md", "docs/00-registers/doc-register.md", "docs/01-methodology/methodology.md",
              paths.get("runbook", "docs/01-methodology/runbook.md"),
              paths.get("sad", "docs/04-tech-specs/sad.md"),
              paths.get("nfrd", "docs/04-tech-specs/nfrd.md")):
        if not (ROOT / p).exists():
            issues.append(f"missing {p}")
    globs = _ev.test_globs(CFG)
    files = _ev.project_files(ROOT, _ev.SKIP_DIRS | {"docs"})
    dead = [g for g in globs if not any(map(_ev.matcher([g]), files))]
    if len(dead) == len(globs) and any(map(_ev.matcher(_ev.DEFAULT_TEST_GLOBS[:3]), files)):
        issues.append("paths.test_globs matches no file although the project has tests — fix the patterns")
    else:
        for g in dead:
            print(f"NOTE paths.test_globs pattern matches no file yet: {g}")
    if PLAN.exists():
        errs, _ = validate_plan(Plan(), quiet=True)
        issues += [f"plan: {e}" for e in errs]
    for i in issues:
        print(f"ISSUE {i}")
    print(f"doctor: {len(issues)} issue(s); kit version {CFG.get('kit_version', '?')}")
    sys.exit(1 if issues else 0)


# ----------------------------------------------------------------------------- setup and upgrade helpers
# Filled later by wf-project-plan or by the registers themselves, so open placeholders are normal there.
PLANNED_DOCS = ["docs/00-registers/**", "docs/02-brainstorm/**", "docs/03-product/**", "docs/specs/**", "docs/reviews/**",
                "docs/04-tech-specs/sdd.md", "docs/01-methodology/methodology.md"]


def open_placeholders() -> dict[str, list[tuple[int, str]]]:
    """doc -> [(line, placeholder)] for every {{...}}, whatever its case."""
    skip = _ev.matcher(PLANNED_DOCS + (CFG.get("paths", {}).get("placeholder_ignore") or []))
    out = {}
    for f in _ev.project_files(ROOT):
        if f.startswith("docs/") and f.endswith(".md") and not skip(f):
            hits = [(i, m) for i, line in enumerate(read(ROOT / f).splitlines(), 1)
                    for m in re.findall(r"\{\{[^{}]+\}\}", line)]
            if hits:
                out[f] = hits
    return out


def cmd_placeholders(a):
    found = open_placeholders()
    for f, hits in found.items():
        print(f"{f}: {len(hits)} open")
        for i, m in hits:
            print(f"  {i}: {m}")
    print(f"{sum(map(len, found.values()))} unresolved placeholder(s) in {len(found)} doc(s)")
    if not a.update_register or not found:
        return
    reg = ROOT / "docs/00-registers/doc-register.md"
    if not reg.exists():
        die("docs/00-registers/doc-register.md not found")
    lines, nl, tr = read_lines(reg)
    _, hdr, rows = find_table(lines, 0, len(lines), "Path")
    if not hdr or "status" not in [h.lower() for h in hdr]:
        die("doc-register.md has no table with Path and Status")
    c = [h.lower() for h in hdr].index("status")
    for idx, r in rows:
        path = r[0].strip("`")
        if len(r) > c and r[c] == "Active" and any(f == path or (path.endswith("/") and f.startswith(path)) for f in found):
            r[c] = "Draft"
            lines[idx] = fmt_row(r)
            print(f"register: {path} → Draft")
    write_lines(reg, lines, nl, tr)


def _default_globs(paths: dict) -> list[str]:
    apps = [paths.get(k) for k in ("client", "server", "e2e") if paths.get(k)]
    pats = [f"{x.strip('/')}/**/{y}" for x in dict.fromkeys(apps) for y in ("*.test.*", "*.spec.*", "test_*.py")]
    files = _ev.project_files(ROOT, _ev.SKIP_DIRS | {"docs"})
    return [p for p in pats if any(map(_ev.matcher([p]), files))]


def _plan_statuses(text: str) -> dict[str, str]:
    out, cur = {}, None
    for line in text.splitlines():
        m = WI_HEAD_RE.match(line)
        if m or line.startswith("## "):
            cur = m.group(1) if m else None
        elif cur and cur not in out:
            s = re.search(r"\*\*Status:\*\*\s*([^·]+?)\s*(?:·|$)", line)
            if s:
                out[cur] = s.group(1)
    return out


def _reviews_in_flight() -> dict[str, str]:
    """WI -> status, also from the wi/ branches: main doesn't know a WI's status until it is merged."""
    here = _plan_statuses(read(PLAN))
    found = {w: s for w, s in here.items() if s in IN_REVIEW}
    prefix = (CFG.get("git", {}) or {}).get("branch_prefix") or "wi/"
    refs = _ev.git(ROOT, "for-each-ref", "--format=%(refname)", "refs/heads", "refs/remotes").splitlines()
    for ref in refs:
        name = re.sub(r"^refs/(heads|remotes/[^/]+)/", "", ref)
        wid = name[len(prefix):] if name.startswith(prefix) else ""
        if not wid or here.get(wid) == "Done":
            continue
        text = _ev.git(ROOT, "show", f"{ref}:{PLAN.relative_to(ROOT).as_posix()}")
        status = _plan_statuses(text).get(wid, "")
        if status in IN_REVIEW:
            found[wid] = status
    return found


def _version(s: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", s or "")[:3])


def _agents_diff() -> list[str]:
    """The kit's two AGENTS.md sections: what the project has now against what the new kit has."""
    def section(text, title):
        m = re.search(rf"(?ms)^## {title}\b.*?(?=^## |\Z)", text)
        return m.group(0).strip().splitlines() if m else []
    mine, new, out = read(ROOT / "AGENTS.md"), read(TEMPLATES / "agents-md.tmpl.md"), []
    for title in ("How we work", "Workflow commands"):
        out += difflib.unified_diff(section(mine, title), section(new, title), f"AGENTS.md, {title} (project)",
                                    f"AGENTS.md, {title} (new kit)", lineterm="", n=0)
    return out


def cmd_upgrade_check(a):
    """Changes nothing. Exit 1 when the upgrade should wait."""
    if not (ROOT / ".wf" / "config.json").exists():
        die(".wf/config.json missing — this project has no kit yet, run wf-setup")
    old, new = CFG.get("kit_version", "?"), read(KIT_DIR / "VERSION").strip()
    print(f"kit in this project: {old}; kit to install: {new or '?'}")
    problems = []
    if KIT_DIR == ROOT / ".wf":
        problems.append("this is the project's own copy — run upgrade-check from the new kit's scripts folder")
    elif _version(new) < _version(old):
        problems.append("the plugin is older than the project — update the plugin instead")
    elif _version(new) == _version(old):
        print("NOTE the versions are the same — an upgrade only restores the kit's own files")
    if _ev.revision_of(ROOT):
        main, branch = _ev.main_branch(CFG), _ev.git(ROOT, "branch", "--show-current")
        if branch != main:
            problems.append(f"on branch '{branch or 'detached HEAD'}' — switch to '{main}' first")
        dirty = _ev.git(ROOT, "status", "--porcelain").splitlines()
        if dirty:
            problems.append(f"{len(dirty)} uncommitted change(s) — commit them first, so the upgrade is one commit "
                            "you can revert")
    else:
        print("NOTE not a git repository — make a copy of .wf/ first, the upgrade can't be undone otherwise")
    for wid, status in sorted(_reviews_in_flight().items()):
        problems.append(f"{wid} is {status} — finish it first, or its review and approval must be repeated")
    diff = _agents_diff()
    if diff:
        print("AGENTS.md differs from the new kit (nothing changed yet; - project, + new kit):")
        print("\n".join(diff))
    for x in problems:
        print(f"WAIT {x}")
    print("upgrade-check: " + (f"{len(problems)} reason(s) to wait" if problems else "safe to upgrade"))
    sys.exit(1 if problems else 0)


def cmd_upgrade_config(a):
    p = ROOT / ".wf" / "config.json"
    if not p.exists():
        die(".wf/config.json missing — run wf-setup")
    new = json.loads(read(TEMPLATES / "config.tmpl.json"))
    old_version, added = CFG.get("kit_version", "?"), []

    def merge(dst, src, prefix=""):
        for k, v in src.items():
            if k not in dst:
                dst[k] = v
                added.append(prefix + k)
            elif isinstance(v, dict) and isinstance(dst[k], dict):
                merge(dst[k], v, f"{prefix}{k}.")

    merge(CFG, {k: v for k, v in new.items() if k != "project"})
    CFG["kit_version"] = new["kit_version"]
    print(f"kit {old_version} → {new['kit_version']}; new keys: {', '.join(added) or 'none'}")
    globs = _ev.test_globs(CFG)
    files = _ev.project_files(ROOT, _ev.SKIP_DIRS | {"docs"})
    dead = [g for g in globs if not any(map(_ev.matcher([g]), files))]
    if dead and a.fix_test_globs:
        CFG["paths"]["test_globs"] = [g for g in globs if g not in dead] or _default_globs(CFG["paths"]) or globs
        print(f"test_globs: {json.dumps(CFG['paths']['test_globs'])}")
        dead = [g for g in dead if g in CFG["paths"]["test_globs"]]
    for g in dead:
        print(f"WARNING test_globs pattern matches no file: {g} — add --fix-test-globs to replace it"
              if len(dead) == len(globs) else f"NOTE test_globs pattern matches no file yet: {g}")
    _ev._write_json(p, CFG)
    if PLAN.exists():
        busy = [w.id for w in Plan().items if w.status in IN_REVIEW]
        if busy:
            print("NOTE evidence of these WIs must be recorded again with the new kit (review.json, approval, "
                  f"results.json, baseline, mutation): {', '.join(busy)}")


# ----------------------------------------------------------------------------- CLI
def main(argv=None):
    ap = argparse.ArgumentParser(prog="wf.py", description="dev-workflow helper", formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("show"); p.add_argument("wi"); p.set_defaults(fn=cmd_show)
    p = sp.add_parser("status"); p.set_defaults(fn=cmd_status)
    p = sp.add_parser("validate"); p.add_argument("--quiet", action="store_true"); p.set_defaults(fn=cmd_validate)
    p = sp.add_parser("trace"); p.add_argument("wi"); p.add_argument("--code", action="store_true"); p.set_defaults(fn=cmd_trace)
    p = sp.add_parser("gate"); p.add_argument("gate", choices=["dor", "dod"]); p.add_argument("wi"); p.add_argument("--run", action="store_true"); p.add_argument("--raise-findings", action="store_true", help="dod: turn tamper/mutation failures into findings and set Changes Requested"); p.set_defaults(fn=cmd_gate)
    p = sp.add_parser("check"); p.add_argument("--only"); p.add_argument("--quiet", action="store_true"); p.set_defaults(fn=cmd_check)
    p = sp.add_parser("next-id"); p.add_argument("kind"); p.add_argument("--wi"); p.add_argument("--module"); p.add_argument("--cat"); p.add_argument("--count", type=int, default=1); p.set_defaults(fn=cmd_next_id)
    p = sp.add_parser("set-status"); p.add_argument("wi"); p.add_argument("status"); p.add_argument("--by", required=True); p.add_argument("--note", default=""); p.add_argument("--force", action="store_true"); p.add_argument("--why", default="", help="reason; required with --force and when reopening a Verified WI"); p.set_defaults(fn=cmd_set_status)
    p = sp.add_parser("task-status"); p.add_argument("task"); p.add_argument("status"); p.set_defaults(fn=cmd_task_status)
    p = sp.add_parser("sync"); p.add_argument("wi", nargs="?"); p.add_argument("--all", action="store_true"); p.set_defaults(fn=cmd_sync)
    p = sp.add_parser("scaffold-spec"); p.add_argument("wi"); p.set_defaults(fn=cmd_scaffold_spec)
    p = sp.add_parser("add-finding"); p.add_argument("--wi", required=True); p.add_argument("--json", required=True); p.set_defaults(fn=cmd_add_finding)
    p = sp.add_parser("update-finding"); p.add_argument("id"); p.add_argument("--status", required=True); p.add_argument("--by", required=True); p.add_argument("--note", default=""); p.set_defaults(fn=cmd_update_finding)
    p = sp.add_parser("add-round"); p.add_argument("--wi", required=True); p.add_argument("--type", required=True); p.add_argument("--by", required=True); p.add_argument("--verdict", required=True); p.set_defaults(fn=cmd_add_round)
    p = sp.add_parser("mission"); p.add_argument("action", choices=["start", "end", "show", "checkpoint", "recover"]); p.add_argument("skill", nargs="?"); p.add_argument("wi", nargs="?"); p.add_argument("--models", default=""); p.add_argument("--owner", default=os.environ.get("USERNAME") or os.environ.get("USER") or "unknown"); p.add_argument("--budget", type=int, default=0, help="max agent calls before a cost warning"); p.add_argument("--force", action="store_true"); p.add_argument("--label", default="", help="checkpoint: step name"); p.add_argument("--status", default="ok", choices=["ok", "failed"]); p.add_argument("--detail", default=""); p.add_argument("--retry", type=int, default=1); p.set_defaults(fn=cmd_mission)
    p = sp.add_parser("tracker"); p.add_argument("--out"); p.set_defaults(fn=cmd_tracker)
    p = sp.add_parser("agents"); p.add_argument("--tool", required=True, choices=["claude", "opencode", "copilot", "all"]); p.add_argument("--dest"); p.set_defaults(fn=cmd_agents)
    p = sp.add_parser("vendor"); p.add_argument("--source", required=True); p.add_argument("--targets", default="agents"); p.add_argument("--dest"); p.set_defaults(fn=cmd_vendor)
    p = sp.add_parser("githooks"); p.add_argument("action", choices=["install"]); p.set_defaults(fn=cmd_githooks)
    p = sp.add_parser("placeholders"); p.add_argument("--update-register", action="store_true"); p.set_defaults(fn=cmd_placeholders)
    p = sp.add_parser("upgrade-check"); p.set_defaults(fn=cmd_upgrade_check)
    p = sp.add_parser("upgrade-config"); p.add_argument("--fix-test-globs", action="store_true"); p.set_defaults(fn=cmd_upgrade_config)
    p = sp.add_parser("doctor"); p.set_defaults(fn=cmd_doctor)
    a = ap.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
