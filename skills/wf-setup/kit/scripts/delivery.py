#!/usr/bin/env python3
"""delivery.py — release lifecycle validation (evidence, not vibes).

Closes the "ready-to-deploy != successfully-deployed" gap: a release candidate is
only shippable when the *actual* git revision, pipeline evidence, role-separated
acceptance, and post-deploy smoke checks are all recorded and consistent.

CLI (run from the project root):
    python .wf/scripts/delivery.py docs/reviews/release.json

release.json (all fields validated against the repo and each other):
{
  "candidate": "<sha or ref>",        // must resolve; deploy must equal it
  "pipeline": {"id": 123, "status": "success",
               "url": "https://ci/123", "commit": "<sha>"},
  "acceptance": {"qa": {"by": "sara", "date": "2026-12-21", "verdict": "pass"},
                 "product": {"by": "omar", "date": "2026-12-21", "verdict": "pass"},
                 "uat": {"by": "client", "date": "2026-12-21", "verdict": "pass"}},
  "merge": {"policy": "protected",    // protected|pr|direct|manual|queue
            "approvals": 2},
  "deploy": {"authorized_by": "release-manager", "target": "production",
             "deployed_revision": "<sha>", "rollback": {"method": "...", "tested": true}},
  "smoke": {"health": "https://app/health", "status": "pass",
            "checks": ["health", "login journey", "db connectivity"]},
  "feedback": {"incidents": [], "lessons": ["..."]}
}

Never deploys anything itself; validation only. Standard library only.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import subprocess
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path.cwd()
ROLES = ("qa", "product", "uat")


def _git(*args):
    r = subprocess.run(["git", *args], cwd=str(ROOT), capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def validate(path: Path) -> list[str]:
    problems = []
    try:
        rel = json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        return [f"release.json is not valid JSON: {e}"]

    cand = rel.get("candidate", "")
    sha = _git("rev-parse", "--verify", f"{cand}^{{commit}}") if cand else None
    if not sha:
        problems.append(f"candidate {cand!r} does not resolve to a commit in this repo")
    else:
        # Evidence files may be uncommitted (commit code -> record evidence -> commit evidence);
        # anything *else* dirty means the validated tree is not the release tree.
        dirty = [l for l in (_git("status", "--porcelain") or "").splitlines()
                 if not (l.split()[-1] if l.split() else "").endswith("release.json")]
        if dirty:
            problems.append(f"working tree is dirty ({len(dirty)} file(s) beyond release.json) — "
                            "release evidence must be produced at a committed revision")

    # pipeline evidence must be for the same commit
    pipe = rel.get("pipeline") or {}
    if pipe.get("status") != "success":
        problems.append(f"pipeline status is {pipe.get('status')!r} — a release needs a green pipeline")
    if not pipe.get("id"):
        problems.append("pipeline id missing (no verifiable CI run)")
    if sha and pipe.get("commit") and pipe["commit"] != sha and not sha.startswith(pipe["commit"]):
        problems.append(f"pipeline ran on {pipe['commit'][:12]} but candidate is {sha[:12]} — rerun CI on the candidate")

    # role-separated acceptance (distinct people, pass verdicts, dates)
    acc = rel.get("acceptance") or {}
    people = []
    for role in ROLES:
        entry = acc.get(role)
        if not isinstance(entry, dict):
            problems.append(f"acceptance.{role} missing — QA, product and client/UAT are separate gates")
            continue
        if entry.get("verdict") != "pass":
            problems.append(f"acceptance.{role}.verdict is {entry.get('verdict')!r}")
        if not str(entry.get("by", "")).strip():
            problems.append(f"acceptance.{role}.by missing — approvals are by people, not roles")
        people.append(entry.get("by"))
        d = str(entry.get("date", ""))
        try:
            if d and _dt.date.fromisoformat(d) > _dt.date.today():
                problems.append(f"acceptance.{role}.date {d} is in the future")
        except ValueError:
            problems.append(f"acceptance.{role}.date {d!r} is not ISO (YYYY-MM-DD)")
    if len(people) != len(set(people)):
        problems.append("acceptance roles must be different people (separation of duties)")

    # merge policy
    merge = rel.get("merge") or {}
    policy = merge.get("policy", "direct")
    if policy not in ("protected", "pr", "direct", "manual", "queue"):
        problems.append(f"merge.policy {policy!r} is not one of protected|pr|direct|manual|queue")
    if policy in ("protected", "pr", "queue") and int(merge.get("approvals", 0) or 0) < 1:
        problems.append(f"merge.policy {policy} requires merge.approvals >= 1")

    # deploy authorization + revision binding (GAP-29/32)
    dep = rel.get("deploy") or {}
    if not str(dep.get("authorized_by", "")).strip():
        problems.append("deploy.authorized_by missing — production deploy needs a named authorizer")
    if dep.get("target") not in ("staging", "production"):
        problems.append(f"deploy.target {dep.get('target')!r} must be staging or production")
    dr = dep.get("deployed_revision", "")
    if sha and dr and dr != sha and not sha.startswith(dr):
        problems.append(f"deployed_revision {dr[:12]} != candidate {sha[:12]} — what shipped is not what was validated")
    if dep.get("target") == "production" and not (dep.get("rollback") or {}).get("tested"):
        problems.append("production deploy without a *tested* rollback plan")

    # post-deploy smoke (GAP-33)
    smoke = rel.get("smoke") or {}
    if smoke.get("status") != "pass":
        problems.append(f"post-deploy smoke status is {smoke.get('status')!r} — pipeline green is not app green")
    if not smoke.get("checks"):
        problems.append("post-deploy smoke has no recorded checks (health, critical journeys, db)")

    # feedback loop (GAP-34)
    fb = rel.get("feedback") or {}
    for inc in fb.get("incidents", []):
        if not isinstance(inc, dict) or not inc.get("regression_test"):
            problems.append("an incident has no regression_test — production issues must loop back into the suite")
    return problems


def main(argv=None):
    ap = argparse.ArgumentParser(description="Validate a release.json evidence record")
    ap.add_argument("release", nargs="?", default="release.json")
    args = ap.parse_args(argv)
    if not args.release:
        args.release = "release.json"
    p = Path(args.release)
    if not p.exists():
        print(f"FAIL release record not found: {p}")
        return 1
    problems = validate(p)
    for x in problems:
        print(f"FAIL {x}")
    print(f"release evidence: {'PASS — Go' if not problems else f'{len(problems)} problem(s) — No-Go'}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
