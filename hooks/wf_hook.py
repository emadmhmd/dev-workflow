#!/usr/bin/env python3
"""Hooks of the dev-workflow plugin (Claude Code and ZCode).

pre  (PreToolUse Edit|Write)  : ask for confirmation before editing a fixed document (needs an ADR)
post (PostToolUse Edit|Write) : format + lint the edited file in client/ or server/ (config commands)
stop (Stop)                   : during wf-wi-implement / wf-wi-fix, run typecheck + unit tests

Every hook is a no-op when the project has no .wf/config.json.
A blocked post/stop is reported on stderr with exit code 2, or with --json as JSON on stdout and exit
code 0 (the ZCode launcher chains a fallback with `||`, which must only run when sh is missing).
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

FIXED_ALWAYS = [
    r"^docs/01-methodology/",
    r"^docs/04-tech-specs/conventions/",
]


def fixed_patterns(cfg: dict) -> list[str]:
    """Runbook/SAD/NFRD paths come from config (paths.runbook/sad/nfrd), so a project that
    keeps them elsewhere is still guarded; the methodology/ and conventions/ folders stay fixed."""
    paths = cfg.get("paths", {})
    custom = [
        paths.get("runbook", "docs/01-methodology/runbook.md"),
        paths.get("sad", "docs/04-tech-specs/sad.md"),
        paths.get("nfrd", "docs/04-tech-specs/nfrd.md"),
    ]
    return FIXED_ALWAYS + [rf"^{re.escape(p)}$" for p in custom if p]


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    as_json = "--json" in sys.argv[2:]

    def block(message):
        # post: lint failed · stop: checks failing — the agent must fix this before going on
        if as_json:
            print(json.dumps({"decision": "block", "reason": message} if mode == "stop"
                             else {"continue": False, "reason": message}))
            return 0
        print(message, file=sys.stderr)
        return 2

    try:
        data = json.load(sys.stdin)
    except Exception:
        data = {}
    root = Path(
        os.environ.get("CLAUDE_PROJECT_DIR")
        or os.environ.get("ZCODE_PROJECT_DIR")
        or data.get("cwd")
        or os.getcwd()
    )
    cfg_file = root / ".wf" / "config.json"
    if not cfg_file.exists():
        return 0
    try:
        cfg = json.loads(cfg_file.read_text(encoding="utf-8"))
    except Exception:
        return 0
    hooks = cfg.get("hooks", {})
    cmds = cfg.get("commands", {})

    if mode in ("pre", "post"):
        fp = (data.get("tool_input") or {}).get("file_path") or ""
        if not fp:
            return 0
        p = Path(fp)
        try:
            rel = (p if p.is_absolute() else root / p).resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            return 0

        if mode == "pre":
            if hooks.get("warn_fixed_docs", True) and any(re.search(rx, rel) for rx in fixed_patterns(cfg)):
                reason = (f"'{rel}' is a FIXED document. Changes require an Accepted ADR "
                          "(.wf/rules/docs-policy.md). Exception: appending to the 'Lessons' section of a "
                          "conventions file during wf-wi-finalize, or a kit upgrade of methodology.md.")
                print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                                         "permissionDecision": "ask",
                                                         "permissionDecisionReason": reason}}))
            return 0

        # post: format + lint changed source files
        paths = cfg.get("paths", {})
        code_roots = [paths.get("client", "client"), paths.get("server", "server"), paths.get("e2e", "e2e")]
        if not hooks.get("format_on_edit", True) or not any(rel.startswith(r.rstrip("/") + "/") for r in code_roots if r):
            return 0
        for key in ("format_file", "lint_file"):
            c = cmds.get(key, "")
            if not c:
                continue
            # A command without a {file} placeholder still gets the file appended,
            # so "npm run lint:file --" works the same as "npm run lint:file -- {file}".
            if "{file}" in c:
                c = c.replace("{file}", f'"{rel}"')
            else:
                c = f'{c} "{rel}"'
            r = subprocess.run(c, shell=True, cwd=root, capture_output=True, text=True)
            if r.returncode != 0 and key == "lint_file":
                out = ((r.stdout or "") + (r.stderr or ""))[-2500:]
                return block(f"wf: lint failed for {rel} — fix before continuing:\n{out}")
        return 0

    if mode == "stop":
        if data.get("stop_hook_active") or not hooks.get("check_on_stop", True):
            return 0
        state = root / ".wf" / "state" / "active.json"
        if not state.exists():
            return 0
        try:
            skill = json.loads(state.read_text(encoding="utf-8")).get("skill", "")
        except Exception:
            return 0
        if skill not in ("wf-wi-implement", "wf-wi-fix"):
            return 0
        failures = []
        for key in ("typecheck", "test_unit"):
            c = cmds.get(key, "")
            if not c:
                continue
            r = subprocess.run(c, shell=True, cwd=root, capture_output=True, text=True)
            if r.returncode != 0:
                failures.append(f"[{key}] {c}\n" + ((r.stdout or "") + (r.stderr or ""))[-2000:])
        if failures:
            return block("wf: checks failing during " + skill
                         + " — keep working until green (never weaken tests):\n\n" + "\n\n".join(failures))
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
