#!/usr/bin/env python3
"""results.py — executed test results of a Work Item (docs/specs/<WI>/results.json).

A TC counts as verified only when a real test run (JUnit XML) or recorded manual evidence exists for
the code that is here now. File format and rules: .wf/rules/evidence.md.

Commands (<WI> is the short or the full ID):
  collect --wi W [--only test_unit,…]   run the configured suites + coverage and write the record
  record-manual --wi W --tc TC --result pass|fail --expected E --actual A --artifact PATH
  validate --wi W                       check the record (also: validate <spec-dir>)
  baseline                              measure overall coverage, store it as quality.coverage_baseline

`collect` keeps manual evidence, and record-manual keeps collected results, so the order is free.
Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.dont_write_bytecode = True  # no __pycache__ inside the project's .wf/
sys.path.insert(0, str(Path(__file__).resolve().parent))
import evidence as ev  # noqa: E402

TS = re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}")
SUITES = ["test_unit", "test_integration", "test_e2e"]
JUNIT_GLOBS = ["**/junit*.xml", "**/*-junit.xml", "**/test-results.xml", "**/reports/**/*.xml"]
COVERAGE_GLOBS = ["**/coverage-summary.json", "**/coverage.json", "**/lcov.info"]
# Files with nothing worth covering, or that only wire the app together.
COVERAGE_IGNORE = ["**/*.config.*", "**/migrations/**", "**/main.ts", "**/__init__.py"]


def _tc_rows(text: str):
    rows = []
    header = None
    for line in text.splitlines():
        if line.startswith("|") and line.count("|") >= 3:
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if header is None:
                if any(h.lower() == "tc id" for h in cells):
                    header = [h.lower() for h in cells]
                continue
            if set("".join(cells)) <= set("-: "):
                continue
            if header:
                rows.append({h: (cells[i] if i < len(cells) else "") for i, h in enumerate(header)})
    return rows


# ----------------------------------------------------------------------------- JUnit

RANK = {"pass": 0, "skip": 1, "fail": 2}


def _junit_cases(xml_paths, root: Path):
    """name -> {status, flaky} over all files. The worst result wins when a name appears twice."""
    out = {}
    for rel in xml_paths:
        p = Path(rel) if Path(rel).is_absolute() else root / rel
        if not p.exists():
            continue
        try:
            tree = ET.parse(p)
        except ET.ParseError:
            continue
        for tc in tree.iter("testcase"):
            name = f"{tc.get('classname', '')} {tc.get('name', '')}".strip()
            status, flaky = "pass", False
            for child in tc:
                if child.tag in ("failure", "error"):
                    status = "fail"
                elif child.tag == "skipped" and status != "fail":
                    status = "skip"
                elif child.tag == "flaky" or (child.tag == "properties" and
                                              any((p2.get("name") or "").lower() == "flaky" for p2 in child)):
                    flaky = True
            if name:
                old = out.get(name, {"status": "pass", "flaky": False})
                out[name] = {"status": max(status, old["status"], key=RANK.get), "flaky": flaky or old["flaky"]}
    return out


# ----------------------------------------------------------------------------- coverage

def _rel_source(root: Path, report: Path, name: str) -> str | None:
    """Path of a covered file relative to the project; reports use absolute or app-relative names."""
    name = name.replace("\\", "/")
    p = Path(name)
    bases = [None] if p.is_absolute() else [root, *[d for d in report.parents if d == root or root in d.parents]]
    for base in bases:
        full = p if base is None else base / name
        if full.is_file():
            try:
                return full.resolve().relative_to(root.resolve()).as_posix()
            except ValueError:
                return None
    return None


def read_coverage(root: Path, reports: list[Path]) -> dict[str, tuple[int, int]]:
    """file -> (covered lines, total lines), from istanbul json-summary, coverage.py json or lcov.
    One format per folder is enough: a file seen twice keeps its first figures."""
    order = {"coverage-summary.json": 0, "coverage.json": 1, "lcov.info": 2}
    out: dict[str, tuple[int, int]] = {}

    def add(report, name, covered, total):
        rel = _rel_source(root, report, name)
        if rel:
            out.setdefault(rel, (int(covered), int(total)))

    for p in sorted(reports, key=lambda x: order.get(x.name, 3)):
        try:
            if p.name == "lcov.info":
                name = hit = total = None
                for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
                    if line.startswith("SF:"):
                        name, hit, total = line[3:].strip(), 0, 0
                    elif line.startswith("DA:") and name:
                        total += 1
                        hit += line[3:].split(",")[1].strip() != "0"
                    elif line.startswith("end_of_record") and name:
                        add(p, name, hit, total)
                        name = None
                continue
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data.get("files"), dict):  # coverage.py
                for name, f in data["files"].items():
                    s = f["summary"]
                    add(p, name, s["covered_lines"], s["num_statements"])
            else:  # istanbul json-summary
                for name, f in data.items():
                    if name != "total" and isinstance(f, dict) and "lines" in f:
                        add(p, name, f["lines"]["covered"], f["lines"]["total"])
        except (ValueError, KeyError, IndexError, TypeError):
            print(f"WARNING unreadable coverage report skipped: {p}")
    return out


def read_line_hits(root: Path, reports: list[Path]) -> dict[str, dict[int, bool]]:
    """file -> {line number: was it run}, from lcov or coverage.py json (a summary has no lines)."""
    out: dict[str, dict[int, bool]] = {}

    def add(report, name, lines):
        rel = _rel_source(root, report, name)
        if rel:
            seen = out.setdefault(rel, {})
            for n, hit in lines.items():
                seen[n] = seen.get(n, False) or hit

    for p in reports:
        try:
            if p.name == "lcov.info":
                name, lines = None, {}
                for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
                    if line.startswith("SF:"):
                        name, lines = line[3:].strip(), {}
                    elif line.startswith("DA:"):
                        n, hits = line[3:].split(",")[:2]
                        lines[int(n)] = hits.strip() != "0"
                    elif line.startswith("end_of_record") and name:
                        add(p, name, lines)
            elif p.name == "coverage.json":
                for name, f in json.loads(p.read_text(encoding="utf-8")).get("files", {}).items():
                    if "executed_lines" in f:
                        add(p, name, {**{n: False for n in f.get("missing_lines", [])},
                                      **{n: True for n in f["executed_lines"]}})
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            print(f"WARNING unreadable coverage report skipped: {p}")
    return out


def _pct(pairs) -> float | None:
    pairs = list(pairs)
    total = sum(t for _, t in pairs)
    return round(100 * sum(c for c, _ in pairs) / total, 2) if total else None


def coverage_record(root: Path, cfg: dict, cov: dict, hits: dict | None = None) -> dict:
    """Overall figure plus what this branch changed: only its own lines where the report has line data,
    so old untested code in a file it touched doesn't count against it; otherwise the whole file."""
    rec = {"overall": _pct(cov.values())}
    changed = ev.changed_lines(root, cfg)
    if changed is None:
        return rec
    ignore = ev.matcher(COVERAGE_IGNORE + ((cfg.get("paths", {}) or {}).get("coverage_ignore") or []))
    files = [f for f in sorted(changed) if not ignore(f)]
    hits, part = hits or {}, {}
    for f in files:
        if f in hits:
            own = [hits[f][i + 1] for i in changed[f] if i + 1 in hits[f]]
            part[f] = (sum(own), len(own))
        elif f in cov:
            part[f] = cov[f]
    rec["changed"] = {"overall": _pct(part.values()), "files": {f: _pct([p]) for f, p in part.items()},
                      "not_measured": [f for f in files if f not in part]}
    return rec


def coverage_problems(cov: dict, quality: dict) -> list[str]:
    """Default scope `changed`: the threshold applies to the lines this WI changed, and overall coverage may
    not fall below quality.coverage_baseline. Scope `overall`: the threshold applies to the project."""
    threshold = float(quality.get("coverage_threshold", 0) or 0)
    if threshold <= 0:
        return []
    problems, overall, changed = [], cov.get("overall"), cov.get("changed")
    if quality.get("coverage_scope", "changed") == "overall" or not isinstance(changed, dict):
        if overall is None:
            return [f"coverage not reported in results.json (threshold {threshold:g}%) — run 'results.py collect'"]
        return [f"coverage {overall}% < threshold {threshold:g}%"] if float(overall) < threshold else []
    if changed.get("not_measured"):
        problems.append("changed files missing from the coverage report (nothing runs them, or add them to "
                        "paths.coverage_ignore): " + ", ".join(changed["not_measured"][:5]))
    if changed.get("overall") is not None and float(changed["overall"]) < threshold:
        low = ", ".join(f"{f} {v}%" for f, v in changed.get("files", {}).items() if v is not None and v < threshold)
        problems.append(f"coverage of changed code {changed['overall']}% < threshold {threshold:g}% ({low})")
    start = quality.get("coverage_baseline")
    if start is not None:
        if overall is None:
            problems.append("overall coverage not reported in results.json — run 'results.py collect'")
        elif float(overall) < float(start) - 0.1:  # rounding, not a real drop
            problems.append(f"overall coverage fell to {overall}% (baseline {start}%)")
    return problems


# ----------------------------------------------------------------------------- validate

def project_root(directory: Path) -> Path:
    """The folder that holds .wf/ — or, without a kit, docs/specs/<WI> -> project root."""
    root = ev.find_root(directory)
    return root if (root / ".wf" / "config.json").exists() else directory.resolve().parents[2]


def validate(directory: Path, cfg: dict, root: Path | None = None) -> list[str]:
    problems: list[str] = []
    d = Path(directory)
    root = root or project_root(d)
    quality = cfg.get("quality", {}) or {}

    tc_path = d / "test-cases.md"
    if not tc_path.exists():
        return [f"missing {tc_path.name}"]
    rows = _tc_rows(tc_path.read_text(encoding="utf-8"))
    if not rows:
        return ["test-cases.md has no TC table"]

    res_path = d / "results.json"
    if not res_path.exists():
        return ["missing results.json — executed-results evidence is required (never-tested ≠ passed)"]
    try:
        res = json.loads(res_path.read_text(encoding="utf-8"))
    except Exception as e:
        return [f"results.json is not valid JSON: {e}"]

    rev = str(res.get("revision") or "")
    automated = [r for r in rows if "manual" not in (r.get("level") or "").lower()]
    if rev or automated:
        p = ev.revision_problem(root, rev, "results.json", cfg)
        if p:
            problems.append(p)

    junit = res.get("junit", [])
    cases = _junit_cases(junit, root) if junit else {}
    for j in junit:
        if not (Path(j) if Path(j).is_absolute() else root / j).exists():
            problems.append(f"junit report not found: {j}")

    manual = res.get("manual_evidence", {}) or {}
    for r in rows:
        tc = (r.get("tc id") or "").strip()
        level = (r.get("level") or "").strip().lower()
        if not tc:
            continue
        if "manual" in level:
            e = manual.get(tc)
            if not isinstance(e, dict):
                problems.append(f"{tc} is manual with no recorded evidence in results.json")
                continue
            if str(e.get("result", "")).lower() != "pass":
                problems.append(f"{tc} manual evidence result is {e.get('result')!r}")
            for k in ("expected", "actual", "timestamp", "artifact"):
                if not str(e.get(k, "")).strip():
                    problems.append(f"{tc} manual evidence missing '{k}'")
            if not TS.match(str(e.get("timestamp", ""))):
                problems.append(f"{tc} manual evidence timestamp must be ISO-like (YYYY-MM-DDTHH:MM)")
            art = e.get("artifact", "")
            if art and not (d / art).exists():
                problems.append(f"{tc} evidence artifact not found: docs/specs/{d.name}/{art}")
            p = ev.revision_problem(root, e.get("revision") or rev, f"{tc} manual evidence", cfg)
            if p:
                problems.append(p)
        else:
            rx = re.compile(re.escape(tc) + r"(?!\d)")
            hits = [n for n in cases if rx.search(n)]
            if not hits:
                problems.append(f"{tc} ({level or 'level?'}) not executed in any junit report")
                continue
            for n in hits:
                st = cases[n]
                if st["flaky"]:
                    problems.append(f"{tc} is flaky ({n}) — quarantine or stabilize before DoD")
                if st["status"] == "skip":
                    problems.append(f"{tc} was skipped ({n}) — skipped is not verified")
                elif st["status"] != "pass":
                    problems.append(f"{tc} failed in {n}")

    problems += coverage_problems(res.get("coverage") or {}, quality)

    # TDD provenance (GAP-23) — validated when present; set quality.require_tdd_evidence to enforce
    tdd = res.get("tdd") or {}
    for tc, prov in tdd.items():
        if not isinstance(prov, dict):
            continue
        for phase in ("red", "green"):
            ref = prov.get(phase)
            if ref and not (d / ref).exists() and not (root / ref).exists():
                problems.append(f"{tc} tdd {phase} evidence not found: {ref}")
    if quality.get("require_tdd_evidence"):
        for r in automated:
            tc = (r.get("tc id") or "").strip()
            if tc and not (tdd.get(tc) or {}).get("red"):
                problems.append(f"{tc} has no TDD red→green provenance (quality.require_tdd_evidence)")
    return problems


# ----------------------------------------------------------------------------- write the record

def _load_record(d: Path) -> dict:
    p = d / "results.json"
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        ev.die(f"{p} is not valid JSON ({e}) — restore it from git")
    return {}


def _reports(root: Path, cfg: dict, key: str, default: list[str]) -> dict[Path, tuple]:
    match = ev.matcher((cfg.get("paths", {}) or {}).get(key) or default)
    files = ev.project_files(root, ev.SKIP_DIRS - {"coverage", "build", "dist"} | {"docs"})
    return {root / f: ((root / f).stat().st_mtime_ns, (root / f).stat().st_size) for f in files if match(f)}


def _run(root: Path, cfg: dict, keys: list[str]) -> bool:
    ok, ran, cmds = True, 0, cfg.get("commands", {}) or {}
    for k in keys:
        if not cmds.get(k):
            print(f"SKIP {k}: not configured in .wf/config.json")
            continue
        ran += 1
        print(f"RUN  {k}: {cmds[k]}", flush=True)
        good = subprocess.run(cmds[k], shell=True, cwd=root).returncode == 0
        print(f"{'PASS' if good else 'FAIL'} {k}")
        ok = ok and good
    if not ran:
        ev.die("no suite is configured in .wf/config.json → commands")
    return ok


def _fresh(root, cfg, key, default, before) -> list[Path]:
    """Only reports this run wrote: an old file must not pass as a new result."""
    return sorted(p for p, sig in _reports(root, cfg, key, default).items() if before.get(p) != sig)


def collect(root: Path, cfg: dict, wi_id: str, only: list[str] | None) -> int:
    head = ev.require_clean_code(root, cfg)
    d = ev.spec_dir(root, wi_id, cfg)
    if not d.exists():
        ev.die(f"{d.relative_to(root).as_posix()} not found")
    j0 = _reports(root, cfg, "junit_reports", JUNIT_GLOBS)
    c0 = _reports(root, cfg, "coverage_reports", COVERAGE_GLOBS)
    ok = _run(root, cfg, only or [*SUITES, "coverage"])
    junit = _fresh(root, cfg, "junit_reports", JUNIT_GLOBS, j0)
    cov = _fresh(root, cfg, "coverage_reports", COVERAGE_GLOBS, c0)
    if ev.code_changes(root, "HEAD", cfg):
        ev.die("the test run changed tracked files — git-ignore its output, then collect again")
    rec = _load_record(d)
    # Copied next to the record: the next test run overwrites the originals.
    keep = d / "evidence" / "junit"
    shutil.rmtree(keep, ignore_errors=True)
    copies = []
    for p in junit:
        target = keep / p.relative_to(root).as_posix().replace("/", "__")
        keep.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(p, target)
        copies.append(target.relative_to(root).as_posix())
    for e in (rec.get("manual_evidence") or {}).values():
        if isinstance(e, dict) and not e.get("revision"):
            e["revision"] = rec.get("revision", "")
    rec.update(revision=head, collected_at=ev._now(), junit=copies,
               coverage=coverage_record(root, cfg, read_coverage(root, cov), read_line_hits(root, cov)))
    ev._write_json(d / "results.json", rec)
    print(f"collected {len(copies)} junit report(s), overall coverage {rec['coverage']['overall']}% "
          f"→ {(d / 'results.json').relative_to(root).as_posix()}")
    if not copies:
        print("FAIL no JUnit report was written — add a JUnit reporter to the test config, "
              "or set paths.junit_reports to where it writes")
    if not cov:
        print("FAIL no coverage report was written — enable json-summary, coverage.py json or lcov output, "
              "or set paths.coverage_reports")
    return 0 if ok and copies and cov else 1


def record_manual(root: Path, cfg: dict, wi_id: str, a) -> int:
    d = ev.spec_dir(root, wi_id, cfg)
    head = ev.require_clean_code(root, cfg)
    tcs = d / "test-cases.md"
    levels = {(r.get("tc id") or "").strip(): (r.get("level") or "").lower()
              for r in _tc_rows(tcs.read_text(encoding="utf-8") if tcs.exists() else "")}
    if "manual" not in levels.get(a.tc, ""):
        ev.die(f"{a.tc} is not a manual test case in {tcs.relative_to(root).as_posix()}")
    art = Path(a.artifact.replace("\\", "/"))
    full = next((p for p in (d / art, root / art) if p.is_file()), None)
    if not full or d.resolve() not in full.resolve().parents:
        ev.die(f"artifact {a.artifact} must be an existing file under {d.relative_to(root).as_posix()}/")
    rec = _load_record(d)
    rec.setdefault("manual_evidence", {})[a.tc] = {
        "result": a.result, "expected": a.expected, "actual": a.actual, "timestamp": ev._now(),
        "artifact": full.resolve().relative_to(d.resolve()).as_posix(), "revision": head}
    ev._write_json(d / "results.json", rec)
    print(f"{a.tc}: {a.result} @{head[:12]}")
    return 0


def set_baseline(root: Path, cfg: dict) -> int:
    before = _reports(root, cfg, "coverage_reports", COVERAGE_GLOBS)
    ok = _run(root, cfg, ["coverage"])
    overall = _pct(read_coverage(root, _fresh(root, cfg, "coverage_reports", COVERAGE_GLOBS, before)).values())
    if overall is None or not ok:
        ev.die("coverage baseline not stored: " + ("the coverage command failed" if not ok else "no readable coverage report"))
    cfg.setdefault("quality", {})["coverage_baseline"] = overall
    ev._write_json(root / ".wf" / "config.json", cfg)
    print(f"quality.coverage_baseline = {overall}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validate"); v.add_argument("directory", nargs="?"); v.add_argument("--wi")
    c = sub.add_parser("collect"); c.add_argument("--wi", required=True)
    c.add_argument("--only", help="comma-separated command names; the record then holds only these suites")
    m = sub.add_parser("record-manual")
    for x in ("wi", "tc", "expected", "actual", "artifact"):
        m.add_argument(f"--{x}", required=True)
    m.add_argument("--result", required=True, choices=["pass", "fail"])
    sub.add_parser("baseline")
    a = ap.parse_args(argv)

    if a.cmd == "validate" and a.directory:
        d = Path(a.directory).resolve()
        root = project_root(d)
    else:
        root = ev.find_root()
        d = None
    cfg = ev.load_cfg(root)
    if a.cmd == "collect":
        return collect(root, cfg, ev.resolve_wi(root, a.wi), a.only.split(",") if a.only else None)
    if a.cmd == "record-manual":
        return record_manual(root, cfg, ev.resolve_wi(root, a.wi), a)
    if a.cmd == "baseline":
        return set_baseline(root, cfg)
    if d is None:
        if not a.wi:
            ap.error("validate needs --wi or a spec folder")
        d = ev.spec_dir(root, ev.resolve_wi(root, a.wi), cfg)
    problems = validate(d, cfg, root)
    for p in problems:
        print(f"FAIL {p}")
    print(f"results evidence: {'PASS' if not problems else f'{len(problems)} problem(s)'}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
