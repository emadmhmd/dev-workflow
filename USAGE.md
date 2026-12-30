# dev-workflow — Usage Guide

How to install and use the workflow in Claude Code and other AI coding tools, and how to share it
with your team. For the methodology itself see
[`skills/wf-setup/kit/docs/methodology.md`](skills/wf-setup/kit/docs/methodology.md).

---

## Contents
1. [Prerequisites](#1-prerequisites)
2. [Claude Code and ZCode](#2-claude-code-and-zcode)
3. [Other AI tools](#3-other-ai-tools-codex-cursor-gemini-cli-copilot-opencode)
4. [Sharing with the team](#4-sharing-with-the-team)
5. [Daily workflow](#5-daily-workflow)
6. [Command reference](#6-command-reference)
7. [wf.py helper reference](#7-wfpy-helper-reference)
8. [Updating](#8-updating)
9. [Troubleshooting](#9-troubleshooting)

---

## 1. Prerequisites

| Tool | Why | Needed by |
|---|---|---|
| Git | branches per Work Item, direct merge at finalize | everyone |
| Python ≥ 3.9 | `.wf/scripts/wf.py` (standard library only) and the Claude Code hooks | everyone |
| `openpyxl` (`python -m pip install openpyxl`) | only for `wf-tracker` (xlsx) | whoever generates the tracker |
| Node.js (npx) | Context7 + Playwright MCP servers (optional, recommended) | everyone using MCP |
| Git Bash (Windows) | Runs the plugin hooks (Claude Code through `sh`; the ZCode launcher finds Git Bash itself) | Claude Code and ZCode on Windows |

---

## 2. Claude Code and ZCode

### 2.1 Install the plugin (once per machine)

From a local folder:
```
/plugin marketplace add "C:\path\to\dev-workflow"
/plugin install dev-workflow@sw-factory
```
From the team's Git repository (after it is pushed — see §4):
```
/plugin marketplace add <org>/<repo>
/plugin install dev-workflow@sw-factory
```
Restart Claude Code. The plugin provides:
- 14 skills (`/dev-workflow:wf-…`)
- 8 sub-agents (doc-writer, tester, frontend-dev, backend-dev, frontend-reviewer,
  backend-reviewer, ui-judge, pen-tester)
- hooks — fixed-doc guard, format/lint on edit, type-check + unit tests on Stop during implement/fix
  (all no-ops in projects without `.wf/config.json`)
- MCP servers — Context7 and Playwright

### 2.2 Start a project
```
git clone <boilerplate-url> my-app
cd my-app
claude
/dev-workflow:wf-setup "My App" MYAPP
```
`wf-setup` installs the kit into `.wf/`, creates `docs/`, `AGENTS.md`, `CLAUDE.md`, detects your
run/test commands into `.wf/config.json`, runs a smoke check and makes the initial commit. When it
asks about portability, accept the defaults (vendor skills into `.agents/skills/`, install the git
pre-commit hook) if the project will be shared.

### 2.3 Invoking commands
- Full name: `/dev-workflow:wf-wi-plan WI-03`
- Type `/wf-` and pick from the list, or just ask: *"run wf-wi-plan WI-03"*.

### 2.4 Choosing models per mission (D8)
Skills that delegate to sub-agents ask which model each role should use for this run. Skip the
question by passing the choice:
```
/dev-workflow:wf-wi-implement WI-03 --models "tester=sonnet,backend-dev=opus,frontend-dev=sonnet"
/dev-workflow:wf-wi-review WI-03 --models "backend-reviewer=opus,frontend-reviewer=opus,ui-judge=opus,pen-tester=opus,tester=sonnet"
```

### 2.5 Fresh context for reviews
Run `wf-wi-review` and `wf-wi-rejudge` after `/clear` or in a new session, so the reviewer never
shares the implementer's context (the reviewer sub-agents run in fresh contexts anyway).

### 2.6 ZCode
ZCode runs the same plugin: 14 skills, 8 sub-agents, the hooks and both MCP servers.
- **Install:** Settings → Plugin Management → Discover → **+** → add the `dev-workflow` folder (or
  `<org>/<repo>`) as a marketplace → **Get** `dev-workflow`. CLI: `zcode plugins marketplace add
  "<folder>"` then `zcode plugins install dev-workflow@sw-factory`.
- **Invoke:** skills are listed as `dev-workflow:wf-…` in the `/` menu; "run wf-wi-plan WI-03" works
  too. Sub-agents are `dev-workflow:<role>`. ZCode cannot pick a model per sub-agent, so
  `delegation.md`'s rule applies: it tells you which roles need which model.
- **Hooks:** `hooks/zcode-hooks.json` runs the same checks through `hooks/run-hook.cmd`, which finds
  Git Bash itself when ZCode starts hooks with cmd.exe. Both MCP servers start through
  `mcp/npx-launcher.cjs` (Node.js must be on PATH).
- **ZCode runs its installed copy, not your source folder.** After changing the plugin: refresh the
  marketplace (marketplace page → gear → Marketplace Sources), update the plugin, open a new task.

---

## 3. Other AI tools (Codex, Cursor, Gemini CLI, Copilot, OpenCode)

### 3.1 Install the skills
From the plugin folder:
```
python install.py --list                         # where each tool reads skills from
python install.py --tool agents                  # ~/.agents/skills (shared by several tools)
python install.py --tool codex --tool cursor     # specific tools (repeatable)
python install.py --tool gemini --tool copilot --tool opencode
python install.py --dest <skills folder>         # any tool not listed
python install.py --tool cursor --uninstall      # remove
```
Tool folder locations change over time — if your tool doesn't see the skills, check its
documentation and use `--dest`.

> If the project already has the skills vendored in `.agents/skills/` (see §4.2), many tools pick
> them up from the repo and no install is needed.

### 3.2 Invoke commands
Use your tool's skill syntax (`/wf-wi-plan WI-03`, `$wf-wi-plan WI-03`, …). If the tool has no skill
support, say *"run wf-wi-plan WI-03"* — `AGENTS.md` tells the agent where the skill file is and to
follow it.

### 3.3 Sub-agents
Generate native agent files inside the project:
```
python .wf/scripts/wf.py agents --tool opencode     # .opencode/agent/
python .wf/scripts/wf.py agents --tool copilot      # .github/agents/
python .wf/scripts/wf.py agents --tool claude       # .claude/agents/ (Claude Code without the plugin)
```
All of them point to the single source `.wf/roles/<role>.md`. If a tool has no sub-agents, the
review skills print a ready-to-paste prompt for a **new session** (separation of duties).

### 3.4 MCP servers
Copy your tool's configuration from `.wf/MCP-SETUP.md` (Cursor, VS Code/Copilot, Codex, Gemini CLI,
OpenCode). MCP is optional: skills fall back to official docs and Playwright CLI scripts.

### 3.5 Hooks
The plugin hooks run in Claude Code and ZCode. In every project, also install the tool-agnostic git
pre-commit hook:
```
python .wf/scripts/wf.py githooks install
```
It validates the implementation plan, runs the configured lint command, and refuses `.env` files.

---

## 4. Sharing with the team

There are two complementary layers.

### 4.1 Share the plugin (the tool)

Push this folder to a private Git repository (once):
```
cd dev-workflow
git init -b main
git add .
git commit -m "feat: dev-workflow 1.0.0"
git remote add origin <your-private-repo-url>
git push -u origin main
```
Teammates install it:
- **Claude Code:** `/plugin marketplace add <org>/<repo>` → `/plugin install dev-workflow@sw-factory`
- **Other tools:** `git clone <repo>` → `python install.py --tool <their tool>`

Optional — make Claude Code offer the plugin automatically in a project by committing
`.claude/settings.json` in that project (teammates are prompted when they trust the folder):
```json
{
  "extraKnownMarketplaces": {
    "sw-factory": { "source": { "source": "github", "repo": "<org>/<repo>" } }
  },
  "enabledPlugins": { "dev-workflow@sw-factory": true }
}
```

### 4.2 Share the workflow inside each project (works with zero install)

Commit these in every project:

| Path | What |
|---|---|
| `.wf/` | config, rules, roles, templates, checklists, `wf.py` |
| `.agents/skills/wf-*` | the commands (vendored by `wf-setup`) |
| `AGENTS.md` | instructions every AI tool reads |
| `CLAUDE.md` (and optional `GEMINI.md`) | point to `AGENTS.md` |
| `docs/` | plan, specs, findings, ADRs, registers |

Already git-ignored by `wf-setup`: `.wf/state/`, `*.md.lock`,
`docs/03-product/implementation-tracker.xlsx`, `e2e/.scratch/`.

Vendor or refresh the skills manually at any time:
```
python .wf/scripts/wf.py vendor --source <path-to-dev-workflow>/skills --targets agents
```
> Use `--targets agents` only. Adding `claude` would make Claude Code users with the plugin see
> every command twice.

### 4.3 Team working agreements

1. **One WI per person at a time.** Each WI lives on its own branch `wi/<WI-ID>`.
2. **Specs are committed on `main`** — pull before `wf-wi-plan`; specs can be written ahead of
   dependencies (CR1).
3. **Never hand-edit statuses** in `implementation-plan.md`; the skills use `wf.py`
   (`set-status`, `task-status`, `sync`), which enforces allowed transitions and writes history.
   Resolve merge conflicts in the plan by keeping both history rows, then run
   `python .wf/scripts/wf.py sync --all` and `validate`.
4. **Separation of duties:** the person/session that implemented a WI doesn't review it.
5. **Human approval** (`wf-wi-human-review`) is given by a named person — recorded in `human-review.md`.
6. **Fixed docs** (methodology, runbook, SAD, NFRD, conventions rules) change only through an ADR
   (`wf-adr`); lessons are appended to conventions automatically at finalize.
7. **Same kit version** across the team — check `kit_version` in `.wf/config.json`.

---

## 5. Daily workflow

```
Project start (once)
  wf-setup "My App" MYAPP
  → put notes, sheets, diagrams in docs/02-brainstorm/
    your logo, colours, fonts in docs/02-brainstorm/brand/
    screenshots of websites you like in docs/02-brainstorm/ui-inspiration/
  wf-project-plan "My App"          answer the question rounds; approve FRD/SDD/design direction
  wf-impl-plan                      approve the Work Item list + dependency graph

Per Work Item
  wf-wi-plan WI-03                  spec folder + DoR          → Specified
  wf-wi-implement WI-03             TDD on wi/WI-03            → Implemented   (dependencies must be Done)
  (fresh session) wf-wi-review WI-03                           → Verified | Changes Requested
  wf-wi-fix WI-03                                              → Fixed
  (fresh session) wf-wi-rejudge WI-03                          → Verified | Changes Requested | Blocked (after max rounds)
  wf-wi-human-review WI-03          prepares human-review.md; fill it in and save
  wf-wi-human-review WI-03 --done   checks and records what you wrote → Human Approved | Changes Requested
  wf-wi-finalize WI-03              DoD, docs, lessons, direct merge → Done

Scope change (any time after the first plan)
  → put the new files in docs/02-brainstorm/ (add "Priority: High", "Normal" or "Low" to say when to build it)
  wf-project-plan                   asks only about the change; approve the impact → documents updated, files archived
  wf-impl-plan --replan             approve the new and moved Work Items

Any time
  wf-status                         where we are + next command
  wf-adr "Use Postgres row-level security"
  wf-tracker                        xlsx view of the plan

Before release
  wf-project-review [--scope full|security|perf]   → Go / No-Go
```

Where things land:

| Artifact | Path |
|---|---|
| Plan + tracker | `docs/03-product/implementation-plan.md` |
| Inputs already planned + what they changed (`intake.md`) | `docs/02-brainstorm/archive/IN-<nnn>-<slug>/` |
| Brand files | `docs/03-product/brand/` |
| Spec of a WI | `docs/specs/<WI-ID>/` (context, prd, tasks, test-cases) |
| All findings of a WI (review + rejudges + human) | `docs/specs/<WI-ID>/findings.md` |
| Human review pack | `docs/specs/<WI-ID>/human-review.md` |
| Proof records (how and when) | `.wf/rules/evidence.md` |
| Evidence / screenshots | `docs/specs/<WI-ID>/evidence/` |
| Project reviews | `docs/reviews/` |
| ADRs | `docs/04-tech-specs/adr/` |

---

## 6. Command reference

| Command | Entry status | Arguments | Result |
|---|---|---|---|
| `wf-setup` | — | `<name> [CODE] [--upgrade]` | Kit + docs + AGENTS.md + config + initial commit |
| `wf-project-plan` | — | `["<Project Name>"]` | Overview, FRD, SDD, design direction; later runs update only the changed scope |
| `wf-impl-plan` | — | `[--replan]` | Implementation plan, all WIs `Planned`; `--replan` adds and reorders after a scope change |
| `wf-wi-plan` | Planned / Specified | `<WI>` | Spec folder; `Specified` if DoR passes |
| `wf-wi-implement` | Specified / In Progress | `<WI> [--models …]` | Code + tests; `Implemented` |
| `wf-wi-review` | Implemented / In Review | `<WI> [--models …]` | findings.md; `Verified` or `Changes Requested` |
| `wf-wi-fix` | Changes Requested | `<WI> [--include-minor] [--models …]` | Fixes; `Fixed` |
| `wf-wi-rejudge` | Fixed | `<WI> [--models …]` | Verification in findings.md; `Verified` / `Changes Requested` / `Blocked` |
| `wf-wi-human-review` | Verified | `<WI> [--done]` | Review pack + your verdict; `Human Approved` or `Changes Requested` |
| `wf-wi-finalize` | Human Approved | `<WI>` | DoD, docs, lessons, merge; `Done` |
| `wf-project-review` | — | `[--scope full\|security\|perf] [--models …]` | Release report; Go / No-Go |
| `wf-status` | — | `[WI]` | Status and next command (read-only) |
| `wf-adr` | — | `"<title>" [--status] [--supersedes]` | ADR + decision log |
| `wf-tracker` | — | `[--out path]` | `implementation-tracker.xlsx` |

---

## 7. wf.py helper reference

Run from the project root: `python .wf/scripts/wf.py <command>` (use `python3` or `py -3` if
`python` is not Python 3). Skills call these for you; they are also handy by hand.

| Command | Purpose |
|---|---|
| `status` | Files waiting in the inbox, open intake records, summary, in-flight WIs, blockers, next recommended command |
| `show <WI>` | Print a WI block, unmet dependencies, spec folder state |
| `validate` | Plan checks: IDs, statuses, forward dependencies, cycles, FR coverage |
| `trace <WI> [--code]` | FR → task → AC → TC (→ test files with `--code`) |
| `gate dor\|dod <WI> [--run]` | Automated part of Definition of Ready / Done |
| `check [--only lint,typecheck]` | Run configured lint/typecheck/test/build commands |
| `next-id <kind> [--wi] [--module] [--cat] [--count]` | Next free ID (adr wi fr nfr task ac tc e2e rv pr in) |
| `set-status <WI> <Status> --by <who> [--note] [--why] [--force]` | Change WI status (transition rules + evidence + history). `--force` and reopening a review need `--why` |
| `task-status <TASK> <Status>` | Change a task status (updates progress) |
| `sync <WI>\|--all` | Recompute progress, review rounds, open findings |
| `scaffold-spec <WI>` | Create spec files from templates |
| `add-finding --wi <WI> --json <file\|->` | Append findings with auto IDs (lock-safe) |
| `update-finding <RV-ID> --status <S> --by <label> [--note]` | Change a finding's status with history |
| `add-round --wi <WI> --type <Review\|Rejudge-N\|Human> --by <who> --verdict <txt>` | Log a review round |
| `mission start\|end\|show` | Active skill + chosen models (used by hooks) |
| `tracker [--out]` | Generate the xlsx tracker |
| `agents --tool claude\|opencode\|copilot\|all` | Export roles as native sub-agents |
| `vendor --source <skills dir> [--targets agents]` | Copy `wf-*` skills into the project |
| `githooks install` | Install the tool-agnostic pre-commit hook |
| `upgrade-check` | Is it safe to upgrade now? Run it from the new kit; changes nothing |
| `doctor` | Check kit, config and docs for problems |

---

## 8. Updating

**Plugin maintainer**
1. Change the plugin, then run the tests: `python -m unittest discover -s tests -v`.
2. Bump `version` in `.claude-plugin/plugin.json`, `.zcode-plugin/plugin.json`,
   `.claude-plugin/marketplace.json` and `skills/wf-setup/kit/VERSION` (and `kit_version` in
   `templates/config.tmpl.json`), and in every `SKILL.md` (metadata and the *Kit check* line); add a `CHANGELOG.md` entry.
3. Commit and push.

**Teammates**
- Claude Code: `/plugin marketplace update sw-factory` (then restart).
- ZCode: refresh the marketplace, then update the plugin.
- Other tools: `git pull` in the plugin repo, then `python install.py --tool <tool>` again.

**Each project**
- Upgrade between Work Items, on the main branch with nothing uncommitted. `wf-setup --upgrade` checks this first and
  tells you when to wait; the skills tell you when the project and the plugin have different versions.
- Run `wf-setup --upgrade` — refreshes `.wf/` rules, roles, templates, checklists, scripts and the
  methodology doc, merges new config keys, reports test patterns that match no file, re-vendors skills. It shows changes to the kit's sections of `AGENTS.md` and asks before applying them. Your other docs are never touched.
  Commit the result.

---

## 9. Troubleshooting

| Symptom | Fix |
|---|---|
| "Run wf-setup first" | The project has no `.wf/config.json` — run `wf-setup` in the project root. |
| `transition X → Y not allowed` | You're running a command out of order — `wf-status` shows the right one. To reopen a `Verified` WI: `set-status <WI> "In Review" --by <who> --why "<reason>"`. `--force` is the user's decision, needs `--why` and is logged. |
| `dependency gate failed` | A dependency WI isn't `Done` yet. You can still spec ahead with `wf-wi-plan`. |
| `openpyxl is required` | `python -m pip install openpyxl` (or use a virtual environment). |
| Hooks don't run (Windows) | Install Git for Windows (provides `sh`/Bash) and make sure Python ≥ 3.9 is on PATH. ZCode: update the plugin so `hooks/run-hook.cmd` is installed. |
| ZCode runs an old version of the plugin | ZCode installs a copy: refresh the marketplace, update the plugin, open a new task. |
| Commands appear twice in Claude Code | Skills are both in the plugin and in `.claude/skills/` — remove the vendored `.claude/skills/wf-*`. |
| Tool doesn't see the skills | Check where that tool reads skills and reinstall with `python install.py --dest <folder>`. |
| MCP server fails to start on Windows | Use `"command": "cmd", "args": ["/c", "npx", "-y", "…"]` (see `.wf/MCP-SETUP.md`). In ZCode the plugin needs Node.js on PATH (it starts npx through `mcp/npx-launcher.cjs`). |
| Plan merge conflict | Keep both history rows, then `wf.py sync --all` and `wf.py validate`. |
| `timed out waiting for lock` | A crashed run left `*.md.lock`; delete it (stale locks older than 2 minutes are cleared automatically). |
