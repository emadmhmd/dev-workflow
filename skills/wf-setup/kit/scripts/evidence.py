#!/usr/bin/env python3
"""evidence.py — validated proof records for dev-workflow quality gates.

Standard library only. Used by wf.py (gate dor/dod, set-status) and by the wf-* skills.
File formats and rules: .wf/rules/evidence.md.

Commands (<WI> is the short or the full ID; both write the same record):
  record-review --wi W --implementer X --reviewer Y --verdict V [--fixer Z] --dim R1="…" … --dim R8="…"
                                              write review.json; Verified needs all eight dimensions
  record-approval --wi W --reviewer NAME --decision approve|request-changes [--notes T]
  check-approval --wi W                       what the human wrote in human-review.md and all that is missing
  record-baseline --wi W [--reset --why R]    freeze test files; run again to add new ones
  tamper-check --wi W                         test files changed since the baseline
  allow-tamper --wi W --path P --finding ID   authorise the file exactly as it is now
  mutation-run --wi W --command C [--mutants N]
  budget [--max-lines N]                      reviewable lines changed on this branch
  record-fix --wi W --finding ID --hypothesis H --test T --result R
  check-dod --wi W                            tamper, budget and mutation checks together

Evidence belongs to the reviewed CODE, not to one commit: a record stays valid while nothing
outside docs/, .wf/evidence/, .wf/state/, CHANGELOG.md and AGENTS.md differs from the commit it names.

Records live in docs/specs/<WI>/ (review.json, results.json, human-review.md) and .wf/evidence/
(results.json: baseline + mutation per WI; journal.jsonl: append-only journal).
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import random
import re
import subprocess
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True  # no __pycache__ inside the project's .wf/
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mutation as _mutation  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

_PLACEHOLDER = re.compile(r"\{\{|\}\}|\bTODO\b|\bTBD\b")
_DECISION = re.compile(r"^\s*-\s*\*\*Decision:\*\*\s*(Approve|Request changes)\s*$", re.M)
_QUESTION = re.compile(r"\*\*(Q-WI[^*\s:]+):?\*\*")
_WI_HEAD = re.compile(r"^##\s+(WI-(\d+)-[A-Za-z0-9-]+)\s", re.M)

DEFAULT_TEST_GLOBS = ["**/*.test.*", "**/*.spec.*", "**/test_*.py", "**/tests/**/*.*"]
SKIP_DIRS = {"node_modules", ".git", "dist", "build", ".venv", "venv", "__pycache__", ".wf", ".next", "coverage"}
# Never reviewed by a person line by line, so not part of the review budget.
GENERATED = ["**/package-lock.json", "**/npm-shrinkwrap.json", "**/yarn.lock", "**/pnpm-lock.yaml", "**/bun.lock*",
             "**/poetry.lock", "**/uv.lock", "**/Pipfile.lock", "**/packages.lock.json", "**/Cargo.lock", "**/go.sum",
             "**/composer.lock", "**/Gemfile.lock", "**/*.snap", "**/__snapshots__/**", "**/*.min.*", "**/*.map",
             "**/dist/**", "**/build/**", "**/*.generated.*", "**/generated/**"]


def die(msg: str) -> None:
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(1)


def _clean(s) -> bool:
    return bool(s) and not _PLACEHOLDER.search(str(s))


def _now() -> str:
    return _dt.datetime.now().isoformat(timespec="seconds")


# ----------------------------------------------------------------------------- project, config, IDs

def find_root(start: Path | None = None) -> Path:
    here = (start or Path.cwd()).resolve()
    for p in [here, *here.parents]:
        if (p / ".wf" / "config.json").exists():
            return p
    return here


def load_cfg(root: Path) -> dict:
    p = root / ".wf" / "config.json"
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8")) or {}
    except json.JSONDecodeError as e:
        die(f".wf/config.json is not valid JSON: {e}")
    return {}


def _paths(cfg: dict) -> dict:
    return cfg.get("paths", {}) or {}


def _quality(cfg: dict) -> dict:
    return cfg.get("quality", {}) or {}


def main_branch(cfg: dict) -> str:
    return (cfg.get("git", {}) or {}).get("main_branch") or "main"


def test_globs(cfg: dict) -> list[str]:
    return _paths(cfg).get("test_globs") or DEFAULT_TEST_GLOBS


def spec_dir(root: Path, wi_id: str, cfg: dict | None = None) -> Path:
    return root / _paths(cfg if cfg is not None else load_cfg(root)).get("specs", "docs/specs") / wi_id


def resolve_wi(root: Path, ref: str) -> str:
    """`WI-02`, `02` or the full slug -> the full ID in the plan. Unknown ID -> error."""
    ref = ref.strip()
    plan = root / _paths(load_cfg(root)).get("plan", "docs/03-product/implementation-plan.md")
    if not plan.exists():
        return ref
    ids = _WI_HEAD.findall(plan.read_text(encoding="utf-8"))
    for full, _ in ids:
        if full.lower() == ref.lower():
            return full
    m = re.fullmatch(r"(?:WI-)?(\d+)", ref, re.I)
    hits = [full for full, num in ids if m and int(num) == int(m.group(1))]
    if len(hits) != 1:
        die(f"work item '{ref}' is not in {plan.relative_to(root).as_posix()}")
    return hits[0]


# ----------------------------------------------------------------------------- file patterns

def expand_braces(pattern: str) -> list[str]:
    """`*.{test,spec}.{ts,tsx}` -> four plain patterns (pathlib has no brace support)."""
    m = re.search(r"\{([^{}]*,[^{}]*)\}", pattern)
    if not m:
        return [pattern]
    return [x for part in m.group(1).split(",")
            for x in expand_braces(pattern[:m.start()] + part.strip() + pattern[m.end():])]


def _glob_rx(pattern: str) -> str:
    pattern = re.sub(r"^\./", "", pattern.replace("\\", "/"))
    out, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out += r"(?:[^/]+/)*"; i += 3
        elif pattern.startswith("**", i):
            out += r".*"; i += 2
        elif pattern[i] == "*":
            out += r"[^/]*"; i += 1
        elif pattern[i] == "?":
            out += r"[^/]"; i += 1
        elif pattern[i] == "[" and "]" in pattern[i + 2:]:
            j = pattern.index("]", i + 2)
            out += "[" + ("^" + pattern[i + 2:j] if pattern[i + 1] == "!" else pattern[i + 1:j]) + "]"
            i = j + 1
        else:
            out += re.escape(pattern[i]); i += 1
    return out


def matcher(patterns: list[str]):
    rx = [re.compile(_glob_rx(p) + r"\Z") for g in patterns for p in expand_braces(g)]
    return lambda path: any(r.match(path) for r in rx)


def project_files(root: Path, skip=frozenset(SKIP_DIRS)) -> list[str]:
    out = []
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in skip]
        rel = Path(base).relative_to(root)
        out += [(rel / f).as_posix() for f in files]
    return sorted(out)


def test_files(root: Path, globs: list[str]) -> list[str]:
    return list(filter(matcher(globs), project_files(root, SKIP_DIRS | {"docs"})))


# ----------------------------------------------------------------------------- git: is the reviewed code still the code?

def git_run(root: Path, *args):
    return subprocess.run(["git", "-c", "core.quotepath=false", *args], cwd=str(root), capture_output=True,
                          text=True, encoding="utf-8", errors="replace")


def git(root: Path, *args) -> str:
    return git_run(root, *args).stdout.strip()


def revision_of(root: Path) -> str:
    r = git_run(root, "rev-parse", "--verify", "-q", "HEAD")
    return r.stdout.strip() if r.returncode == 0 else ""


def record_paths(cfg: dict) -> list[str]:
    docs = _paths(cfg).get("docs", "docs").strip("/")
    if docs in ("", "."):
        docs = "docs"
    # Vendored skill copies (wf.py VENDOR_TARGETS) are generated from the plugin, not project code.
    return [docs, ".wf/evidence", ".wf/state", "CHANGELOG.md", "AGENTS.md",
            ".agents/skills", ".claude/skills", ".github/skills"]


def code_changes(root: Path, revision: str, cfg: dict | None = None) -> list[str] | None:
    """Files that differ between `revision` and the working tree, ignoring records and docs: tracked
    files, plus new source files nobody committed. None when the revision is unknown to this repository."""
    if not re.fullmatch(r"[0-9a-fA-F]{7,40}|HEAD", str(revision or "")):
        return None
    if git_run(root, "rev-parse", "--verify", "-q", f"{revision}^{{commit}}").returncode != 0:
        return None
    exclude = [f":(top,exclude){p}" for p in record_paths(cfg if cfg is not None else load_cfg(root))]
    r = git_run(root, "diff", "--name-only", "-z", "--no-renames", str(revision), "--", ":(top)", *exclude)
    if r.returncode != 0:
        return None
    new = git_run(root, "ls-files", "-z", "--others", "--exclude-standard", "--full-name", "--", ":(top)", *exclude)
    return [f for f in r.stdout.split("\0") if f] + \
        [f for f in new.stdout.split("\0") if Path(f).suffix.lower() in _mutation.EXTENSIONS]


def revision_problem(root: Path, revision: str, what: str, cfg: dict | None = None) -> str | None:
    """None when `what` was recorded for the code that is here now."""
    if not revision:
        return f"{what} has no revision — record it again"
    changed = code_changes(root, revision, cfg)
    if changed is None:
        return f"{what} names revision {str(revision)[:12]!r}, which is not a commit here"
    if changed:
        more = f" and {len(changed) - 3} more" if len(changed) > 3 else ""
        return f"{what} is out of date: code changed since {str(revision)[:12]} ({', '.join(changed[:3])}{more})"
    return None


def require_clean_code(root: Path, cfg: dict) -> str:
    """HEAD, after checking that the code in the working tree is committed."""
    head = revision_of(root)
    if not head:
        die("not a git repository with a commit — evidence needs a revision")
    dirty = code_changes(root, "HEAD", cfg)
    if dirty:
        die(f"commit the code first — uncommitted changes in {', '.join(dirty[:5])}")
    return head


def merge_base(root: Path, cfg: dict) -> str | None:
    r = git_run(root, "merge-base", main_branch(cfg), "HEAD")
    return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None


def _write_json(p: Path, data) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


# ----------------------------------------------------------------------------- A. review record

DIMENSIONS = {"R1": "automated quality", "R2": "spec conformance", "R3": "code quality", "R4": "UI/UX",
              "R5": "non-functional", "R6": "manual-style testing", "R7": "E2E regression", "R8": "light security"}
MAY_BE_NA = {"R4", "R5", "R7"}  # no UI, or no E2E suite; the others apply to every change
_NA = re.compile(r"^n/?a\b[\s:.,;—–-]*(.*)$", re.I | re.S)
_NOT_RUN = re.compile(r"^(not[ -](run|done|executed|checked|tested)|skipped|pending)\b|^(none|no|-)$", re.I)


def parse_dimensions(items: list[str], revision: str) -> dict:
    """`R4=axe clean, evidence/ui/` -> run with that evidence; `R4=N/A: no UI` -> not applicable, with the reason."""
    out = {}
    for item in items:
        key, _, text = item.partition("=")
        key, text = key.strip().upper(), " ".join(text.split())
        if key not in DIMENSIONS:
            die(f"--dim must look like R1=\"<evidence>\" (R1-R8), got {item!r}")
        if key in out:
            die(f"--dim {key} is given twice")
        na = _NA.match(text)
        if na:
            if key not in MAY_BE_NA:
                die(f"{key} ({DIMENSIONS[key]}) applies to every WI and can't be N/A")
            if not _clean(na.group(1)):
                die(f"{key} is N/A without a reason — write --dim {key}=\"N/A: <why>\"")
        elif not _clean(text) or _NOT_RUN.match(text):
            die(f"{key} ({DIMENSIONS[key]}) has no evidence — run it, or leave it out and don't record Verified")
        out[key] = {"result": "n/a" if na else "run", "evidence": na.group(1) if na else text, "revision": revision}
    return out


def missing_dimensions(data: dict) -> list[str]:
    done = data.get("dimensions")
    done = done if isinstance(done, dict) else {}
    return [f"{k} ({v})" for k, v in DIMENSIONS.items() if k not in done]


def _rv_rows(text: str) -> list[list[str]]:
    """Cells of every table row that starts with a finding ID."""
    rows = [[c.strip() for c in line.strip().strip("|").split("|")] for line in text.splitlines()
            if line.startswith("|")]
    return [r for r in rows if r[0].startswith("RV-")]


def _findings(spec: Path) -> list[tuple[str, str, str]]:
    """(ID, severity, status) from the summary table of findings.md."""
    p = Path(spec) / "findings.md"
    rows = _rv_rows(p.read_text(encoding="utf-8")) if p.exists() else []
    return [(r[0], r[1], r[4]) for r in rows if len(r) > 4]


def open_blocking_findings(spec: Path) -> list[str]:
    """Blocker and Major findings that are still Open, or Fixed but not yet verified by a rejudge."""
    return [f"{i} ({sev}) is {status}" for i, sev, status in _findings(spec)
            if sev in ("Blocker", "Major") and status in ("Open", "Fixed")]


def _load_review(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def record_review(root: Path, wi_id: str, implementer: str, reviewer: str, verdict: str, fixer: str | None,
                  dims: list[str] | None = None) -> Path:
    cfg = load_cfg(root)
    head = require_clean_code(root, cfg)
    p = spec_dir(root, wi_id, cfg) / "review.json"
    # A rejudge (it names a fixer) keeps the dimensions its fixes didn't touch. A full review starts from nothing.
    old = _load_review(p) if fixer else {}
    kept = old.get("dimensions") if not old.get("reopened") else None
    data = {"implementer": implementer, "reviewer": reviewer, "fixer": fixer or None, "verdict": verdict,
            "revision": head, "recorded_at": _now(),
            "dimensions": {**(kept if isinstance(kept, dict) else {}), **parse_dimensions(dims or [], head)}}
    problems = _review_identity_errors(data)
    if verdict == "Verified":
        missing = missing_dimensions(data)
        if missing:
            problems.append("can't record Verified, review dimensions without a result: " + ", ".join(missing)
                            + " — run them and pass --dim for each")
        blocking = open_blocking_findings(p.parent)
        if blocking:
            problems.append("can't record Verified with open findings: " + ", ".join(blocking))
    if problems:
        die("; ".join(problems))
    _write_json(p, data)
    return p


def reopen_review(root: Path, wi_id: str, why: str) -> None:
    """The old verdict no longer counts, although the code is the same; the next record-review replaces it."""
    p = spec_dir(root, wi_id) / "review.json"
    data = _load_review(p)
    if data:
        data["reopened"] = {"why": why, "at": _now()}
        _write_json(p, data)


def _review_identity_errors(data: dict) -> list[str]:
    errors = []
    if data.get("verdict") not in ("Verified", "Changes Requested"):
        errors.append("review.json verdict must be Verified or Changes Requested")
    if not _clean(data.get("reviewer")) or not _clean(data.get("implementer")):
        errors.append("review.json needs non-placeholder reviewer/implementer")
    elif data["reviewer"] == data["implementer"]:
        errors.append("reviewer must differ from implementer (separation of duties)")
    if data.get("fixer") and data.get("fixer") == data.get("reviewer"):
        errors.append("rejudge reviewer must differ from the fixer")
    return errors


def review_errors(root: Path, spec: Path, cfg: dict | None = None) -> list[str]:
    """Errors for the independent-review record (P6: fresh context, never the implementer)."""
    path = Path(spec) / "review.json"
    if not path.exists():
        return ["missing review.json — review evidence required (no review ≠ review passed)"]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        return [f"review.json is not valid JSON: {e}"]
    errors = _review_identity_errors(data)
    if data.get("verdict") == "Changes Requested":
        errors.append("review.json verdict is Changes Requested — fix and rejudge first")
    if data.get("reopened"):
        errors.append("the review was reopened — review again and record a new verdict")
    missing = missing_dimensions(data)
    if missing:
        errors.append("review.json has no result for " + ", ".join(missing) + " — record the review again")
    p = revision_problem(root, data.get("revision", ""), "review.json", cfg)
    return errors + ([p] if p else [])


# ----------------------------------------------------------------------------- B. human approval + comprehension

def comprehension_answers(human_review_md: str) -> dict[str, str]:
    """question ID -> answer, or "" when it is blank or still a placeholder."""
    found = list(_QUESTION.finditer(human_review_md))
    answers: dict[str, str] = {}
    for i, m in enumerate(found):
        end = found[i + 1].start() if i + 1 < len(found) else len(human_review_md)
        block = re.split(r"(?m)^##\s", human_review_md[m.end():end])[0]
        a = re.search(r"\*{1,2}A:\*{0,2}[ \t]*(.*(?:\n(?!\s*[-*]\s|\s*$).*)*)", block)
        text = a.group(1).strip().strip("*_").strip() if a else ""
        answers[m.group(1)] = text if _clean(text) else ""
    return answers


def check_comprehension(human_review_md: str, questions: list[dict] | None = None) -> list[str]:
    """Every Q-WI question needs a non-empty answer, wherever the section sits in the pack."""
    answers = comprehension_answers(human_review_md)
    if not answers and not questions:
        return ["human-review.md has no comprehension questions (Q-WI…) — use the template's section 8"]
    ids = [q["id"] for q in questions] if questions else list(answers)
    return [f"{qid} not answered in human-review.md (comprehension section)" for qid in ids if not answers.get(qid)]


def approval_problems(root: Path, human_review_md: str, cfg: dict | None = None) -> list[str]:
    """A passing DoD needs one explicit, named, dated Approve for the code that is here now."""
    if not human_review_md:
        return ["missing human-review.md — run wf-wi-human-review"]
    problems = []
    if _DECISION.findall(human_review_md) != ["Approve"]:
        problems.append("human-review.md has no single, explicit 'Decision: Approve'")
    reviewer = re.search(r"\*\*Reviewer:\*\*[ \t]*([^·\n]*)", human_review_md)
    if not _clean(reviewer and reviewer.group(1).strip()):
        problems.append("human-review.md approval has no reviewer name")
    date = re.search(r"\*\*Date:\*\*\s*(\d{4}-\d{2}-\d{2})", human_review_md)
    if not date:
        problems.append("human-review.md approval has no date (YYYY-MM-DD)")
    elif date.group(1) > _dt.date.today().isoformat():
        problems.append(f"human-review.md approval date {date.group(1)} is in the future")
    rev = re.search(r"\*\*Revision:\*\*[ \t]*`?([0-9a-fA-F]{7,40})", human_review_md)
    p = revision_problem(root, rev.group(1) if rev else "", "human-review.md approval", cfg)
    return problems + ([p] if p else []) + check_comprehension(human_review_md)


def _pack_field(text: str, name: str) -> str:
    """Value of `- **Name:** …`, including lines the human continued it on."""
    m = re.search(rf"(?m)^\s*-\s*\*\*{name}:\*\*[ \t]*((?:.*)(?:\n(?!\s*-\s*\*\*|##\s).*)*)", text)
    value = " ".join(m.group(1).split()) if m else ""
    return value if _clean(value) else ""


def read_pack(root: Path, wi_id: str, cfg: dict) -> tuple[dict, list[str]]:
    """What the human filled in, and everything that still stops it from being recorded, in one pass."""
    spec = spec_dir(root, wi_id, cfg)
    p = spec / "human-review.md"
    if not p.exists():
        die(f"{p.relative_to(root).as_posix()} not found — run wf-wi-human-review {wi_id} without --done first")
    text = p.read_text(encoding="utf-8")
    raw = _pack_field(text, "Decision")
    word = raw.strip("*_`. ").lower()
    decision = ("approve" if word in ("approve", "approved") else
                "request-changes" if re.fullmatch(r"(request|change)s?(ed)? (request|change)s?(ed)?", word) else "")
    problems = []
    if not decision:
        problems.append("§ 9 Decision is " + (f"'{raw}'" if raw else "empty") + " — write Approve or Request changes")
    reviewer, notes = _pack_field(text, "Reviewer"), _pack_field(text, "Notes")
    if not reviewer:
        problems.append("§ 9 Reviewer is empty — write your name")
    if decision == "request-changes" and not notes:
        problems.append("§ 9 Notes is empty — write what has to change")
    answers = comprehension_answers(text)
    if decision != "request-changes":  # the answers are the condition for an approval
        problems += [f"§ 8 {x}" for x in check_comprehension(text)]
        problems += open_blocking_findings(spec)
    problems += review_errors(root, spec, cfg)
    calls = {r[0]: r[-1] for r in _rv_rows(text) if len(r) > 2}
    disputed = {i: calls.get(i, "") for i, _, status in _findings(spec) if status == "Won't Fix?"}
    problems += [f"§ 6 {i}: write approve or reject for this Won't Fix proposal" for i, call in disputed.items()
                 if not re.search(r"approve|reject|accept", call, re.I)]
    return {"decision": decision or raw, "reviewer": reviewer, "notes": notes, "answers": answers,
            "wont_fix": disputed}, problems


def record_approval(root: Path, wi_id: str, reviewer: str, decision: str, notes: str) -> Path:
    """Fill the Verdict section of human-review.md, including the revision nobody should type by hand."""
    cfg = load_cfg(root)
    p = spec_dir(root, wi_id, cfg) / "human-review.md"
    if not p.exists():
        die(f"{p.relative_to(root).as_posix()} not found — prepare the review pack first")
    text = p.read_text(encoding="utf-8")
    if not _clean(reviewer):
        die("--reviewer must be the human's real name")
    label = {"approve": "Approve", "request-changes": "Request changes"}[decision]
    if label == "Approve":
        gaps = check_comprehension(text) + review_errors(root, p.parent, cfg)
        if gaps:
            die("cannot record an approval yet: " + "; ".join(gaps))
    head = require_clean_code(root, cfg)
    m = re.search(r"(?m)^##[^\n]*Verdict[^\n]*\n", text)
    if not m:
        die("human-review.md has no Verdict section")
    nxt = re.search(r"(?m)^##\s", text[m.end():])
    end = m.end() + nxt.start() if nxt else len(text)
    old = text[m.end():end]
    raised = re.search(r"(?m)^\s*-\s*\*\*New findings raised:\*\*.*$", old)
    body = [f"- **Decision:** {label}", f"- **Reviewer:** {reviewer.strip()}",
            f"- **Date:** {_dt.date.today().isoformat()}", f"- **Revision:** {head}",
            f"- **Notes:** {' '.join(notes.split())}".rstrip()]
    if raised:
        body.append(raised.group(0).strip())
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(text[:m.end()] + "\n".join(body) + "\n" + ("\n" + text[end:] if nxt else ""))
    return p


# ----------------------------------------------------------------------------- C. engineering evidence store

def evidence_dir(root: Path) -> Path:
    d = root / ".wf" / "evidence"
    d.mkdir(parents=True, exist_ok=True)
    return d


def results_path(root: Path) -> Path:
    return evidence_dir(root) / "results.json"


def journal_path(root: Path) -> Path:
    return evidence_dir(root) / "journal.jsonl"


def load_results(root: Path) -> dict:
    p = root / ".wf" / "evidence" / "results.json"
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        die(f".wf/evidence/results.json is not valid JSON ({e}) — restore it from git")
    return {}


def save_results(root: Path, data: dict) -> None:
    with open(results_path(root), "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n")


def journal_append(root: Path, entry: dict) -> None:
    with open(journal_path(root), "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps({"ts": _now(), **entry}, ensure_ascii=False) + "\n")


# -------- test baseline + tamper evidence

def file_hash(p: Path) -> str:
    """Line endings are ignored: a Windows checkout of the same test is the same test."""
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:16]


def baseline_tests(root: Path, globs: list[str]) -> dict:
    return {f: file_hash(root / f) for f in test_files(root, globs)}


def record_baseline(root: Path, wi_id: str, globs: list[str], reset: bool = False, why: str = "") -> dict:
    """First run freezes every test file. Later runs only ADD files that are new, so running this
    again can't hide a change; --reset (journalled) starts over after a re-specification."""
    data = load_results(root)
    wi = data.setdefault(wi_id, {})
    current = baseline_tests(root, globs)
    if reset or not wi.get("baseline"):
        wi["baseline"] = current
        wi["tamper_ok"] = {}
        wi["baseline_at"] = _now()
        if reset:
            journal_append(root, {"wi": wi_id, "type": "baseline-reset", "why": why})
    else:
        for f, h in current.items():
            wi["baseline"].setdefault(f, h)
    save_results(root, data)
    return wi


def baseline_problem(root: Path, wi_id: str) -> str | None:
    wi = load_results(root).get(wi_id, {})
    if "baseline" not in wi:
        return f"no test baseline for {wi_id} — run 'evidence.py record-baseline' at review start"
    if not wi["baseline"]:
        return f"the test baseline for {wi_id} is empty — check paths.test_globs in .wf/config.json"
    return None


def tamper_check(root: Path, wi_id: str, globs: list[str]) -> list[str]:
    """Baselined test files that were changed or deleted without an authorisation for that exact version.
    New test files are fine: every fix is supposed to add one."""
    wi = load_results(root).get(wi_id, {})
    ok = wi.get("tamper_ok") or {}
    if not isinstance(ok, dict):  # kit 1.0.0 stored paths only, which authorised every later change too
        ok = {}
    changed = []
    for path, h in (wi.get("baseline") or {}).items():
        p = root / path
        now = file_hash(p) if p.is_file() else "deleted"
        if now != h and ok.get(path) != now:
            changed.append(path + (" (deleted)" if now == "deleted" else ""))
    return changed


def allow_tamper(root: Path, wi_id: str, path: str, finding_id: str, note: str = "") -> None:
    """Authorise one test file as it is right now; any later change needs a new authorisation."""
    path = re.sub(r"^\./", "", path.replace("\\", "/"))
    data = load_results(root)
    wi = data.setdefault(wi_id, {})
    if path not in (wi.get("baseline") or {}):
        die(f"{path} is not in the test baseline of {wi_id} — new test files need no authorisation")
    if not isinstance(wi.get("tamper_ok"), dict):
        wi["tamper_ok"] = {}
    p = root / path
    wi["tamper_ok"][path] = file_hash(p) if p.is_file() else "deleted"
    wi.setdefault("tamper_reasons", []).append({"path": path, "finding": finding_id, "note": note, "ts": _now()})
    save_results(root, data)
    journal_append(root, {"wi": wi_id, "type": "test-change-authorized", "path": path,
                          "finding": finding_id, "note": note})


# -------- which files are source code

def source_filter(cfg: dict):
    """True for application source: under the configured app folders, a known language, not a test."""
    roots = [r.strip("/") for r in (_paths(cfg).get("client", "client"), _paths(cfg).get("server", "server")) if r]
    is_test = matcher(test_globs(cfg) + DEFAULT_TEST_GLOBS[:3])
    e2e = (_paths(cfg).get("e2e") or "e2e").strip("/") + "/"
    ignored = matcher(GENERATED + ["**/*.d.ts"])

    def check(path: str) -> bool:
        parts = set(path.split("/")[:-1])
        return (Path(path).suffix.lower() in _mutation.EXTENSIONS and not parts & SKIP_DIRS
                and (any(r in ("", ".") or path.startswith(r + "/") for r in roots))
                and not path.startswith(e2e) and not is_test(path) and not ignored(path))
    return check


def changed_lines(root: Path, cfg: dict) -> dict[str, set[int]] | None:
    """Source files this branch changed -> 0-based indexes of added/changed lines. None without a base."""
    base = merge_base(root, cfg)
    if not base:
        return None
    r = git_run(root, "diff", "-U0", "--no-color", "--no-ext-diff", "--no-renames", "--src-prefix=a/", "--dst-prefix=b/",
                base, "HEAD")
    out: dict[str, set[int]] = {}
    keep, cur = source_filter(cfg), None
    for line in r.stdout.split("\n"):
        if line.startswith("+++ "):
            name = line[4:].rstrip("\t\r")
            cur = name[2:] if name.startswith("b/") and keep(name[2:]) else None
            if cur:
                out.setdefault(cur, set())
        elif cur and line.startswith("@@"):
            m = re.match(r"@@ -\S+ \+(\d+)(?:,(\d+))? @@", line)
            if m:
                start, count = int(m.group(1)), int(m.group(2) or 1)
                out[cur].update(range(start - 1, start - 1 + count))
    return out


# -------- mutation testing

def run_mutation(root: Path, wi_id: str, test_cmd: str, n_mutants: int = 12, seed: int = 0) -> dict:
    """Change up to `n_mutants` lines this WI wrote, one at a time, and see whether the tests notice."""
    cfg = load_cfg(root)
    in_git = bool(revision_of(root))
    head = require_clean_code(root, cfg) if in_git else ""
    scope = changed_lines(root, cfg) if in_git else None
    if in_git and scope is None:
        die(f"can't compare with '{main_branch(cfg)}' — check git.main_branch in .wf/config.json")
    if scope is None:
        scope = {f: None for f in project_files(root) if source_filter(cfg)(f)}

    rng = random.Random(seed)
    pools = []
    for f, lines in sorted(scope.items()):
        p = root / f
        if not p.is_file():
            continue
        raw = p.read_bytes()
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            continue
        found = _mutation.mutants(text, p.suffix, lines)
        rng.shuffle(found)
        if found:
            pools.append((p, raw, text, found))
    picked = []  # one per file in turn, so a big file can't use the whole allowance
    while pools and len(picked) < n_mutants:
        for p, raw, text, found in list(pools):
            if len(picked) >= n_mutants:
                break
            picked.append((p, raw, text, *found.pop()))
        pools = [x for x in pools if x[3]]

    def tests_pass(timeout):
        try:
            return subprocess.run(test_cmd, shell=True, cwd=root, capture_output=True, timeout=timeout).returncode == 0
        except subprocess.TimeoutExpired:
            return False  # a hang counts as noticed

    records = []
    if picked:
        t0 = time.time()
        if not tests_pass(3600):
            die("the test command fails on unchanged code, so it can't judge mutants — make it pass first")
        limit = max(60, 5 * (time.time() - t0))
        for p, raw, text, i, new in picked:
            src = _mutation.split_lines(text)
            try:
                p.write_bytes("".join(src[:i] + [new] + src[i + 1:]).encode("utf-8"))
                caught = not tests_pass(limit)
            finally:
                p.write_bytes(raw)
            records.append({"file": p.relative_to(root).as_posix(), "line": i + 1, "from": src[i].strip()[:80],
                            "to": new.strip()[:80], "caught": caught})
    killed = sum(r["caught"] for r in records)
    score = round(killed / len(records), 3) if records else None
    survivors = [r for r in records if not r["caught"]]
    data = load_results(root)
    data.setdefault(wi_id, {})["mutation"] = {
        "score": score, "killed": killed, "survived": len(survivors), "mutants": len(records),
        "survivors": [{k: r[k] for k in ("file", "line", "from", "to")} for r in survivors],
        "revision": head, "checked_at": _now(), "command": test_cmd}
    save_results(root, data)
    journal_append(root, {"wi": wi_id, "type": "mutation-run", "score": score, "killed": killed,
                          "survived": len(survivors)})
    return {"score": score, "killed": killed, "survived": len(survivors), "mutants": records}


# -------- review budget

def review_budget(root: Path, cfg: dict, max_lines: int | None = None) -> dict:
    """Lines a reviewer has to read on this branch. Tests are counted separately; docs, evidence,
    lock files and generated files are not counted."""
    limit = max_lines if max_lines is not None else int(_quality(cfg).get("review_budget_max_lines") or 400)
    out = {"source": 0, "tests": 0, "ignored": 0, "max": limit, "over": False}
    r = git_run(root, "diff", "--numstat", "-z", "-M", f"{main_branch(cfg)}...HEAD")
    if r.returncode != 0:
        return {**out, "error": f"can't compare with '{main_branch(cfg)}' — check git.main_branch"}
    is_test = matcher(test_globs(cfg) + DEFAULT_TEST_GLOBS[:3])
    skip = matcher(GENERATED + (_paths(cfg).get("budget_ignore") or []))
    records = [p for p in record_paths(cfg)] + [".wf"]
    fields = r.stdout.split("\0")
    i = 0
    while i < len(fields):
        parts = fields[i].lstrip("\n").split("\t")
        i += 1
        if len(parts) < 3:
            continue
        path = parts[2]
        if not path:  # rename: the old and new names follow as separate fields
            path = fields[i + 1]
            i += 2
        n = sum(int(x) for x in parts[:2] if x.isdigit())
        if skip(path) or any(path == d or path.startswith(d + "/") for d in records):
            out["ignored"] += n
        elif is_test(path):
            out["tests"] += n
        else:
            out["source"] += n
    out["over"] = out["source"] > limit
    return out


# -------- everything the DoD checks in this layer

def layer_problems(root: Path, wi_id: str, cfg: dict, max_lines: int | None = None) -> list[tuple[str, str]]:
    """[(kind, message)], kind in baseline | tamper | budget | mutation | mutation-record."""
    out = []
    p = baseline_problem(root, wi_id)
    if p:
        out.append(("baseline", p))
    out += [("tamper", f"test changed since the review baseline without an authorisation: {c}")
            for c in tamper_check(root, wi_id, test_globs(cfg))]
    b = review_budget(root, cfg, max_lines)
    if b.get("error"):
        out.append(("budget", "review budget not checked: " + b["error"]))
    elif b["over"]:
        out.append(("budget", f"review budget exceeded: {b['source']} changed source lines vs max {b['max']} — "
                              "split the WI into smaller work items"))
    thr = _quality(cfg).get("mutation_threshold")
    if thr is not None:
        mut = load_results(root).get(wi_id, {}).get("mutation")
        if mut is None:
            out.append(("mutation-record", f"no mutation record for {wi_id} — run 'evidence.py mutation-run' before DoD"))
        else:
            stale = revision_problem(root, mut.get("revision", ""), "the mutation record", cfg)
            if stale:
                out.append(("mutation-record", stale))
            elif mut.get("score") is None:
                if mut.get("mutants") != 0:
                    out.append(("mutation-record", "the mutation record has no score — run it again"))
            elif mut["score"] * 100 < thr:
                out.append(("mutation", f"mutation score {mut['score']} < threshold {thr} — tests do not catch broken code"))
    return out


# -------- debug journal

def record_fix(root: Path, wi_id: str, finding_id: str, hypothesis: str, test: str, result: str) -> None:
    """Every fix: hypothesis -> test -> result. Flailing leaves a trace; method leaves a record."""
    journal_append(root, {"wi": wi_id, "type": "fix", "finding": finding_id,
                          "hypothesis": hypothesis, "test": test, "result": result})


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(prog="evidence.py", description="evidence records for dev-workflow",
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    sp = ap.add_subparsers(dest="cmd", required=True)

    def cmd(name, *required):
        p = sp.add_parser(name)
        for r in required:
            p.add_argument(f"--{r}", required=True)
        return p

    p = cmd("record-review", "wi", "implementer", "reviewer"); p.add_argument("--fixer", default="")
    p.add_argument("--verdict", required=True, choices=["Verified", "Changes Requested"])
    p.add_argument("--dim", action="append", default=[], metavar='R1="<evidence>"',
                   help='result of one review dimension; "N/A: <why>" where it does not apply')
    p = cmd("record-approval", "wi", "reviewer"); p.add_argument("--notes", default="")
    p.add_argument("--decision", required=True, choices=["approve", "request-changes"])
    cmd("check-approval", "wi")
    p = cmd("record-baseline", "wi"); p.add_argument("--reset", action="store_true"); p.add_argument("--why", default="")
    cmd("tamper-check", "wi")
    p = cmd("allow-tamper", "wi", "path", "finding"); p.add_argument("--note", default="")
    p = cmd("mutation-run", "wi", "command"); p.add_argument("--mutants", type=int, default=12)
    p.add_argument("--seed", type=int, default=0)
    p = cmd("budget"); p.add_argument("--max-lines", type=int)
    cmd("record-fix", "wi", "finding", "hypothesis", "test", "result")
    p = cmd("check-dod", "wi"); p.add_argument("--max-lines", type=int)

    a = ap.parse_args(argv)
    root = find_root()
    cfg = load_cfg(root)
    globs = test_globs(cfg)
    wi = resolve_wi(root, a.wi) if hasattr(a, "wi") else ""

    if a.cmd == "record-review":
        p = record_review(root, wi, a.implementer, a.reviewer, a.verdict, a.fixer, a.dim)
        print(f"recorded {p.relative_to(root).as_posix()}: {a.verdict} @{revision_of(root)[:12]}")
    elif a.cmd == "record-approval":
        p = record_approval(root, wi, a.reviewer, a.decision, a.notes)
        print(f"recorded {p.relative_to(root).as_posix()}: {a.decision} @{revision_of(root)[:12]}")
    elif a.cmd == "check-approval":
        pack, problems = read_pack(root, wi, cfg)
        for k in ("decision", "reviewer", "notes"):
            print(f"{k}: {pack[k] or '(empty)'}")
        for k, v in [*pack["answers"].items(), *pack["wont_fix"].items()]:
            print(f"{k}: {v or '(empty)'}")
        for x in problems:
            print(f"FAIL {x}")
        print(f"check-approval {wi}: {len(problems)} problem(s); nothing recorded")
        sys.exit(1 if problems else 0)
    elif a.cmd == "record-baseline":
        if a.reset and not a.why.strip():
            die("--reset needs --why \"<reason>\" (it is journalled)")
        rec = record_baseline(root, wi, globs, a.reset, a.why)
        print(f"baseline recorded: {len(rec['baseline'])} test files for {wi}")
        if not rec["baseline"]:
            die("no test file matches paths.test_globs in .wf/config.json — fix the patterns, the DoD gate will fail")
    elif a.cmd == "tamper-check":
        changed = tamper_check(root, wi, globs)
        for c in changed:
            print(f"FAIL {c}")
        note = baseline_problem(root, wi)
        if note:
            print(f"NOTE {note}")
        print(f"tamper-check {wi}: {len(changed)} unjustified test change(s)")
        sys.exit(1 if changed else 0)
    elif a.cmd == "allow-tamper":
        allow_tamper(root, wi, a.path, a.finding, a.note)
        print(f"authorized: {a.path} ({a.finding}) — this version only")
    elif a.cmd == "mutation-run":
        res = run_mutation(root, wi, a.command, a.mutants, a.seed)
        if not res["mutants"]:
            print("mutation score n/a: this WI changed no source line that can be mutated")
        else:
            print(f"mutation score {res['score']}: killed {res['killed']}, survived {res['survived']}")
        for m in res["mutants"]:
            if not m["caught"]:
                print(f"SURVIVOR {m['file']}:{m['line']} {m['from']} -> {m['to']}")
    elif a.cmd == "budget":
        b = review_budget(root, cfg, a.max_lines)
        if b.get("error"):
            die(b["error"])
        print(f"budget: {b['source']} source lines (max {b['max']}){' OVER' if b['over'] else ''}; "
              f"not counted: {b['tests']} test lines, {b['ignored']} docs/evidence/generated lines")
        sys.exit(1 if b["over"] else 0)
    elif a.cmd == "record-fix":
        record_fix(root, wi, a.finding, a.hypothesis, a.test, a.result)
        print(f"journal: fix {a.finding} recorded")
    elif a.cmd == "check-dod":
        problems = layer_problems(root, wi, cfg, a.max_lines)
        for _, msg in problems:
            print(f"FAIL {msg}")
        print(f"evidence DoD {wi}: {len(problems)} problem(s)")
        sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
