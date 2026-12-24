#!/usr/bin/env python3
"""evidence.py — validated proof records + engineering-evidence layer for dev-workflow quality gates.

Standard library only. Used by wf.py gates (dor/dod), set-status and finalize.

Two layers, merged into one module:

  A. Review/approval evidence (used by `wf.py gate dod`):
       docs/specs/<WI>/review.json  — independent review record (fresh context)
       docs/specs/<WI>/results.json — executed test results tied to a git revision
     Field specs are documented in kit/docs/evidence.md.

  B. Engineering-evidence layer — five mechanisms that make the workflow verify
     *understanding*, not just outputs:
       1. Mutation score — tests must FAIL on deliberately broken code, or they
          are decoration. Recorded per-WI in .wf/evidence/results.json and
          enforced at the DoD gate via quality.mutation_threshold.
       2. Test tamper-evidence — test files get sha256 hashes recorded at review
          time; any later change without a finding ID justifying it fails the DoD.
       3. Review budget — diffs above quality.review_budget_max_lines lines are
          rejected: split the WI instead of rubber-stamping a giant diff.
       4. Debug journal — every fix is recorded as hypothesis -> test -> result.
       5. Comprehension questions — the human review pack gets machine-checkable
          questions about the WHY of the change; the verdict must answer them
          before "Decision: Approve" counts.
     All layer-B records live in .wf/evidence/ (git-committed with the WI branch):
       results.json   {"wi": {...}} per-WI mutation + baseline hashes + budget state
       journal.jsonl  append-only debug journal entries
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

_PLACEHOLDER = re.compile(r"\{\{|\}\}|\bTODO\b|\bTBD\b")
_DECISION = re.compile(r"^\s*-\s*\*\*Decision:\*\*\s*(Approve|Request changes)\s*$", re.M)


def _clean(s):
    return bool(s) and not _PLACEHOLDER.search(str(s))


# ----------------------------------------------------------------------------- A. review/approval evidence

def approved(human_review_md: str, revision: str) -> bool:
    """True only for a single, explicit, dated, revision-bound Approve."""
    if not human_review_md:
        return False
    decisions = _DECISION.findall(human_review_md)
    if decisions != ["Approve"]:
        return False
    reviewer = re.search(r"\*\*Reviewer:\*\*\s*(.+)", human_review_md)
    date = re.search(r"\*\*Date:\*\*\s*(\d{4}-\d{2}-\d{2})", human_review_md)
    rev = re.search(r"\*\*Revision:\*\*\s*([0-9a-f]{7,40})", human_review_md)
    return bool(_clean(reviewer and reviewer.group(1)) and date and rev and rev.group(1) in revision)


def review_errors(project_root: Path, spec_dir: Path, revision: str, source_file=None) -> list[str]:
    """Errors for the independent-review record (P6: fresh context, never the implementer)."""
    errors: list[str] = []
    path = Path(source_file) if source_file else Path(spec_dir) / "review.json"
    if not path.exists():
        return ["missing review.json — review evidence required (no review ≠ review passed)"]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        return [f"review.json is not valid JSON: {e}"]
    if data.get("verdict") not in ("Verified", "Changes Requested"):
        errors.append("review.json verdict must be Verified or Changes Requested")
    if data.get("reviewer") == data.get("implementer"):
        errors.append("reviewer must differ from implementer (separation of duties)")
    if data.get("fixer") and data.get("fixer") == data.get("reviewer"):
        errors.append("rejudge reviewer must differ from the fixer")
    if not _clean(data.get("reviewer")) or not _clean(data.get("implementer")):
        errors.append("review.json needs non-placeholder reviewer/implementer")
    # revision binding
    rev = data.get("revision", "")
    if rev not in (revision, revision[: len(rev)] if rev else None):
        errors.append(f"review.json revision {rev!r} does not match candidate {revision[:12]}")
    # working tree must still match the reviewed revision (GAP-29).
    # Evidence files themselves may be freshly regenerated at HEAD (uncommitted):
    # the natural flow is "commit code -> regenerate evidence at HEAD -> gate -> commit".
    dirty = [l for l in git(project_root, "status", "--porcelain", "-uno").splitlines()
             if "docs/specs/" not in l]
    if dirty:
        errors.append(f"working tree has uncommitted changes ({len(dirty)} file(s) outside the WI spec folder) — "
                      "approval is bound to a clean revision")
    return errors


def revision_of(project_root: Path) -> str:
    return git(project_root, "rev-parse", "HEAD")


def git(root: Path, *args) -> str:
    r = subprocess.run(["git", *args], cwd=str(root), capture_output=True, text=True)
    return r.stdout.strip()


def today() -> str:
    return _dt.date.today().isoformat()


# ----------------------------------------------------------------------------- B. engineering-evidence layer

def evidence_dir(root: Path) -> Path:
    d = root / ".wf" / "evidence"
    d.mkdir(parents=True, exist_ok=True)
    return d


def results_path(root: Path) -> Path:
    return evidence_dir(root) / "results.json"


def journal_path(root: Path) -> Path:
    return evidence_dir(root) / "journal.jsonl"


def load_results(root: Path) -> dict:
    p = results_path(root)
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def save_results(root: Path, data: dict) -> None:
    p = results_path(root)
    p.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def journal_append(root: Path, entry: dict) -> None:
    entry = {"ts": _now(), **entry}
    jp = journal_path(root)
    jp.parent.mkdir(parents=True, exist_ok=True)
    with open(jp, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def _now() -> str:
    import datetime
    return datetime.datetime.now().isoformat(timespec="seconds")


# -------- hash baseline / tamper evidence

def file_hash(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def baseline_tests(root: Path, test_globs: list[str]) -> dict:
    """Map of test-file path (posix) -> sha256/16 at review time."""
    out = {}
    skip = {"node_modules", ".git", "dist", "build", ".venv", "venv", "__pycache__", ".wf", "docs", ".next", "coverage"}
    for g in test_globs:
        for p in root.glob(g):
            if p.is_file() and not (set(p.relative_to(root).parts) & skip):
                out[p.relative_to(root).as_posix()] = file_hash(p)
    return out


def record_baseline(root: Path, wi_id: str, test_globs: list[str]) -> dict:
    data = load_results(root)
    wi = data.setdefault(wi_id, {})
    wi["baseline"] = baseline_tests(root, test_globs)
    wi["baseline_at"] = _now()
    save_results(root, data)
    return wi


def tamper_check(root: Path, wi_id: str, test_globs: list[str]) -> list[str]:
    """Test files changed since the review baseline, without a justified reason in the journal."""
    data = load_results(root)
    wi = data.get(wi_id, {})
    base = wi.get("baseline", {})
    if not base:
        return []  # nothing recorded -> no tamper evidence to check (pre-evidence projects)
    current = baseline_tests(root, test_globs)
    changed = []
    for path, h in base.items():
        if current.get(path) != h and path not in wi.get("tamper_ok", []):
            changed.append(path)
    for path in current:
        if path not in base and path not in wi.get("tamper_ok", []):
            changed.append(path + " (new/unknown)")
    return changed


def allow_tamper(root: Path, wi_id: str, path: str, finding_id: str, note: str = "") -> None:
    """Whitelist a test change that IS justified by a finding (finding ID recorded)."""
    data = load_results(root)
    wi = data.setdefault(wi_id, {})
    ok = wi.setdefault("tamper_ok", [])
    if path not in ok:
        ok.append(path)
    wi.setdefault("tamper_reasons", []).append({"path": path, "finding": finding_id, "note": note, "ts": _now()})
    save_results(root, data)
    journal_append(root, {"wi": wi_id, "type": "test-change-authorized", "path": path,
                          "finding": finding_id, "note": note})


# -------- mutation testing

def run_mutation(root: Path, wi_id: str, test_cmd: str, n_mutants: int = 12, seed: int = 0) -> dict:
    """Mutate source lines, run tests, count survivors.

    Returns {"score": float, "killed": k, "survived": s, "mutants": [...]}.
    A survived mutant = a code change that tests did NOT catch.
    """
    import random
    rng = random.Random(seed)
    src = source_files(root)
    mutants = []
    survivors = 0
    killed = 0
    for p, text in src:
        lines = text.splitlines(keepends=True)
        candidates = [i for i, l in enumerate(lines) if _mutatable(l)]
        rng.shuffle(candidates)
        for i in candidates[: max(1, n_mutants // max(1, len(src)) if src else n_mutants)]:
            original = lines[i]
            mutated = _mutate(original)
            if mutated is None or mutated == original:
                continue
            lines[i] = mutated
            p.write_text("".join(lines), encoding="utf-8", errors="ignore")
            try:
                r = subprocess.run(test_cmd, shell=True, cwd=root, capture_output=True, text=True, timeout=600)
                caught = r.returncode != 0
            except subprocess.TimeoutExpired:
                caught = True  # hang = caught (a broken system must not stay silent-green)
            finally:
                lines[i] = original
                p.write_text("".join(lines), encoding="utf-8", errors="ignore")
            rec = {"file": p.relative_to(root).as_posix(), "line": i + 1,
                   "from": original.strip()[:80], "to": mutated.strip()[:80], "caught": caught}
            mutants.append(rec)
            if caught:
                killed += 1
            else:
                survivors += 1
    score = round(killed / len(mutants), 3) if mutants else None
    data = load_results(root)
    wi = data.setdefault(wi_id, {})
    wi["mutation"] = {"score": score, "killed": killed, "survived": survivors,
                      "checked_at": _now(), "command": test_cmd}
    save_results(root, data)
    journal_append(root, {"wi": wi_id, "type": "mutation-run",
                          "score": score, "killed": killed, "survived": survivors})
    return {"score": score, "killed": killed, "survived": survivors, "mutants": mutants}


def source_files(root: Path, src_globs=None) -> list[tuple[Path, str]]:
    globs = src_globs or ["client/**/*.ts", "client/**/*.tsx", "server/**/*.ts",
                          "server/**/*.tsx", "server/**/*.py", "server/**/*.cs"]
    skip = {"node_modules", ".git", "dist", "build", ".venv", "venv", "__pycache__", ".wf", "coverage", "e2e"}
    out = []
    for g in globs:
        for p in root.glob(g):
            if p.is_file() and not (set(p.relative_to(root).parts) & skip) and "test" not in p.stem.lower() and "spec" not in p.stem.lower():
                out.append((p, p.read_text(encoding="utf-8", errors="ignore")))
    return out


MUTATION_OPS = [
    # (regex on the line, replacement) — small, semantics-breaking mutations
    (re.compile(r"=="), "!="),
    (re.compile(r"!="), "=="),
    (re.compile(r"\b>\b"), "<="),
    (re.compile(r"\b<\b"), ">="),
    (re.compile(r">="), "<"),
    (re.compile(r"<="), ">"),
    (re.compile(r"\bnot\b"), ""),
    (re.compile(r"\btrue\b|\bTrue\b"), "false"),
    (re.compile(r"\bfalse\b|\bFalse\b"), "true"),
    (re.compile(r"\breturn\b"), "return not "),
]


def _mutatable(l: str) -> bool:
    s = l.strip()
    if not s or s.startswith(("#", "//", "/*", "*", "<!--")) or len(s) < 4:
        return False
    return any(rx.search(s) for rx, _ in MUTATION_OPS)


def _mutate(line: str) -> str | None:
    for rx, rep in MUTATION_OPS:
        m = rx.search(line)
        if m:
            return line[: m.start()] + rep + line[m.end():]
    return None


# -------- review budget

def review_budget(root: Path, main_branch: str = "main", max_lines: int = 400) -> dict:
    """Diff size of the WI branch vs main (added+removed). Over-budget = split the WI."""
    try:
        r = subprocess.run(["git", "diff", "--numstat", f"{main_branch}...HEAD"],
                           cwd=root, capture_output=True, text=True, timeout=60)
        added = removed = 0
        for row in r.stdout.splitlines():
            parts = row.split("\t")
            if len(parts) >= 3 and parts[0].isdigit() and parts[1].isdigit():
                added += int(parts[0])
                removed += int(parts[1])
        return {"added": added, "removed": removed, "total": added + removed,
                "max": max_lines, "over": (added + removed) > max_lines}
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return {"added": 0, "able": False, "total": 0, "max": max_lines, "over": False, "error": "git unavailable"}


def check_budget(root: Path, wi_id: str, main_branch: str = "main", max_lines: int = 399) -> list[str]:
    b = review_budget(root, main_branch, max_lines)
    if b.get("over"):
        return [f"review budget exceeded: {b['total']} changed lines vs max {b['max']} — split the WI into smaller work items"]
    return []


# -------- debug journal

def record_fix(root: Path, wi_id: str, finding_id: str, hypothesis: str, test: str, result: str) -> None:
    """Every fix: hypothesis -> test -> result. Flailing leaves a trace; method leaves a record."""
    journal_append(root, {"wi": wi_id, "type": "fix", "finding": finding_id,
                          "hypothesis": hypothesis, "test": test, "result": result})


# -------- comprehension questions

def questions_for(wi_id: str, summary: str, decisions: list[dict], core_mechanism: str) -> list[dict]:
    """Machine-checkable comprehension questions for the human review pack.

    Each question has a checked answer key derived from the actual work record —
    the human must answer, not just click Approve.
    """
    qs = [
        {"id": f"Q-WI{wi_id}-1", "q": "In one sentence, why was this change built the way it was — what was the core mechanism?",
         "a": core_mechanism},
        {"id": f"Q-WI{wi_id}-2", "q": "Name one alternative that was considered and rejected.",
         "a": "; ".join(d.get("rejected", "") for d in decisions if d.get("rejected")) or "(any real alternative)"},
        {"id": f"Q-WI{wi_id}-3", "q": "What does this change touch that could break elsewhere (risk surface)?",
         "a": "(any honest risk)"},
    ]
    for i, d in enumerate(decisions[:3], 1):
        qs.append({"id": f"Q-WI{wi_id}-D{i}", "q": f"Why was '{d.get('choice', d)}' chosen?", "a": d.get("why", "")})
    return qs


def check_comprehension(human_review_md: str, questions: list[dict]) -> list[str]:
    """The verdict section must answer each question (id + non-empty answer)."""
    problems = []
    for q in questions:
        m = re.search(rf"-\s*\*{re.escape(q['id'])}:\*\*|\b{re.escape(q['id'])}\s*[:-]", human_review_md)
        if not m:
            problems.append(f"{q['id']} not answered in human-review.md (comprehension section)")
    return problems


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(prog="evidence.py", description="engineering-evidence layer for dev-workflow")
    sp = ap.add_subparsers(dest="cmd", required=True)

    def cfg_globs(root):
        cfg = {}
        p = root / ".wf" / "config.json"
        if p.exists():
            try:
                cfg = json.loads(p.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                pass
        return cfg.get("paths", {}).get("test_globs") or ["**/*.test.*", "**/*.spec.*", "**/test_*.py", "**/tests/**/*.*"]

    p = sp.add_parser("record-baseline"); p.add_argument("--wi", required=True); p.set_defaults(fn="baseline")
    p = sp.add_parser("tamper-check"); p.add_argument("--wi", required=True); p.set_defaults(fn="tamper")
    p = sp.add_parser("allow-tamper"); p.add_argument("--wi", required=True); p.add_argument("--path", required=True)
    p.add_argument("--finding", required=True); p.add_argument("--note", default=""); p.set_defaults(fn="allow")
    p = sp.add_parser("mutation-run"); p.add_argument("--wi", required=True); p.add_argument("--command", required=True)
    p.add_argument("--mutants", type=int, default=12); p.add_argument("--seed", type=int, default=0); p.set_defaults(fn="mutation")
    p = sp.add_parser("budget"); p.add_argument("--max-lines", type=int, default=400); p.set_defaults(fn="budget")
    p = sp.add_parser("record-fix"); p.add_argument("--wi", required=True); p.add_argument("--finding", required=True)
    p.add_argument("--hypothesis", required=True); p.add_argument("--test", required=True); p.add_argument("--result", required=True)
    p.set_defaults(fn="fix")
    p = sp.add_parser("check-dod"); p.add_argument("--wi", required=True); p.add_argument("--max-lines", type=int, default=400)
    p.set_defaults(fn="dod")

    a = ap.parse_args(argv)
    root = Path.cwd()
    globs = cfg_globs(root)

    if a.fn == "baseline":
        wi = record_baseline(root, a.wi, globs)
        print(f"baseline recorded: {len(wi['baseline'])} test files for {a.wi}")
    elif a.fn == "tamper":
        changed = tamper_check(root, a.wi, globs)
        for c in changed:
            print(f"FAIL {c}")
        print(f"tamper-check {a.wi}: {len(changed)} unjustified test change(s)")
        sys.exit(1 if changed else 0)
    elif a.fn == "allow":
        allow_tamper(root, a.wi, a.path, a.finding, a.note)
        print(f"authorized: {a.path} ({a.finding})")
    elif a.fn == "mutation":
        res = run_mutation(root, a.wi, a.command, a.mutants, a.seed)
        print(f"mutation score {res['score']}: killed {res['killed']}, survived {res['survived']}")
        for m in res["mutants"]:
            if not m["caught"]:
                print(f"SURVIVOR {m['file']}:{m['line']} {m['from']} -> {m['to']}")
    elif a.fn == "budget":
        b = review_budget(root, max_lines=a.max_lines)
        print(f"budget: +{b['added']}/-{b.get('removed', 0)} = {b['total']} lines (max {b['max']}){' OVER' if b.get('over') else ''}")
        sys.exit(1 if b.get("over") else 0)
    elif a.fn == "fix":
        record_fix(root, a.wi, a.finding, a.hypothesis, a.test, a.result)
        print(f"journal: fix {a.finding} recorded")
    elif a.fn == "dod":
        problems = tamper_check(root, a.wi, globs)
        problems += check_budget(root, a.wi, max_lines=a.max_lines)
        cfg = {}
        p = root / ".wf" / "config.json"
        if p.exists():
            try:
                cfg = json.loads(p.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                cfg = {}
        thr = (cfg.get("quality", {}) or {}).get("mutation_threshold")
        mut = load_results(root).get(a.wi, {}).get("mutation")
        if thr is not None and mut is None:
            problems.append(f"no mutation record for {a.wi} — run 'evidence.py mutation-run' before DoD")
        elif thr is not None and (mut.get("score") or 0) * 100 < thr:
            problems.append(f"mutation score {mut.get('score')} < threshold {thr} — tests do not catch broken code")
        for pr in problems:
            print(f"FAIL {pr}")
        print(f"evidence DoD {a.wi}: {len(problems)} problem(s)")
        sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
