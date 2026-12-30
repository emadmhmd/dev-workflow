---
name: wf-setup
description: Step 0 of the dev-workflow. Initialises the spec-driven + test-driven workflow inside a freshly cloned boilerplate repository (copies the .wf kit, creates the docs structure and fixed/variable docs, AGENTS.md/CLAUDE.md, config with run/test commands, smoke check, initial commit). Also upgrades the kit with --upgrade. Use when starting a new project from a boilerplate or when the user says "wf-setup".
metadata:
  version: 1.3.0
  usage: "wf-setup <project-name> [PROJECT-CODE] [--upgrade]"
---

# wf-setup — Step 0: initialise the workflow in a cloned boilerplate

Run **inside the root of a cloned boilerplate** (D2: no boilerplate URL yet — the user clones it
first, then runs this). The kit to install is the `kit/` folder **next to this SKILL.md**
(resolve this skill's directory from your platform; it contains `kit/rules`, `kit/roles`,
`kit/templates`, `kit/checklists`, `kit/docs`, `kit/scripts`).

Arguments: `<project-name>` (required unless `--upgrade`), `[PROJECT-CODE]` (3–5 uppercase
letters; propose one from the name if missing), `--upgrade`.

## Procedure

### 1. Confirm location
- Show the current directory and what you detect (client/server folders, package manifests,
  existing `docs/`, `.git`, existing `AGENTS.md`). If it does not look like a project root, ask
  before writing anything.
- If `.wf/config.json` already exists and `--upgrade` was not given → stop and offer `--upgrade`.

### 2. Git (D5)
- No `.git` → `git init -b main`.
- If remote `origin` points at the boilerplate repository, ask: "Remove the boilerplate `origin`
  so this project is never pushed into the boilerplate repo? (recommended: yes — you will add your
  own remote later)". Never create or push to a remote yourself.
- Record the main branch name in config (`git.main_branch`).

### 3. Install the kit → `.wf/`
Copy `kit/rules`, `kit/roles`, `kit/templates`, `kit/checklists`, `kit/scripts`, `kit/README.md`,
`kit/MCP-SETUP.md`, `kit/VERSION` into `.wf/`. If the boilerplate root has a prefilled config
(`wf.config.example.json`, or another neutral name the user points to — `.wf/config.json` itself
can't hold it, since its presence makes setup stop and offer `--upgrade` instead) start
`.wf/config.json` from it, then run `python .wf/scripts/wf.py upgrade-config` to add any key it lacks;
otherwise from `.wf/templates/config.tmpl.json`. Either way, replace
`{{PROJECT_NAME}}` / `{{PROJECT_CODE}}`. A prefilled file's values (paths, commands, quality) are
still shown to the user at step 6 for confirmation, not applied silently.
Verify: `python .wf/scripts/wf.py --help` runs (Python ≥ 3.9 required; if missing, tell the user).

### 4. Replace boilerplate placeholders
Search the repo (excluding `.git`, `node_modules`, build output, `.wf/templates`, and any glob in
`config.json → paths.placeholder_ignore`, e.g. `**/*.tsx`/`**/*.jsx` and per-feature doc templates)
for placeholders matching `\{\{[A-Z][A-Z0-9_]*\}\}` only — an uppercase name such as
`{{PROJECT_NAME}}` or `{{DB_NAME}}`, never a loose `{{...}}` (which also matches React/JSX inline
style objects like `initial={{ y: 18 }}`, template-literal interpolation, or a per-feature doc
template's own `{{...}}` placeholders meant to stay literal until that feature is specced). Replace
`{{PROJECT_NAME}}`, `{{PROJECT_CODE}}` and obvious derived ones (package names, DB name, container
names). For any other matched placeholder (ports, domains, …) ask the user in one batch (≤ 5
questions, each with a recommended value).

**License.** Before replacing anything in `LICENSE`/`LICENSE.md`/`LICENSE.txt`, read it. If it says it is
a placeholder (e.g. "this is a placeholder license"), don't stamp a name and year into it: ask once which
license the project uses — MIT, Apache-2.0, proprietary (all rights reserved), or "decide later" — then
write the full text of the choice with the real holder and year. "Decide later" leaves the file untouched
and adds it to the open items. No license file, or a real one → no question.

**Lowercase placeholders.** Run `python .wf/scripts/wf.py placeholders`. It lists every unresolved
`{{...}}` in the docs, such as `{{ms}}` in the NFRD. Never replace these yourself: show the list and
let the user resolve them now, or keep them as open items. For one that is meant to stay literal, add its
file to `paths.placeholder_ignore`.

### 5. Docs structure
Create (never overwrite existing files):
```
docs/00-registers/   doc-register.md, code-register.md, decision-log.md   (from templates)
docs/01-methodology/ methodology.md (ALWAYS from kit/docs — it is owned by the plugin),
                     runbook.md, compare-approach.md, readiness-check.md   (keep boilerplate's; else kit starters)
docs/02-brainstorm/  README.md: "Inbox: drop new inputs here, at the start and for every scope change (notes, sheets,
                     diagrams, designs of this product). Add 'Priority: High', 'Normal' or 'Low' to say when to build it.
                     Then run wf-project-plan, which moves planned files to archive/."
                     brand/README.md: "Your own logo, colours, fonts and brand guide. Followed exactly; moved to
                     docs/03-product/brand/ after planning."
                     ui-inspiration/README.md: "Screenshots of other websites, and links in notes.md. Optional file names:
                     like-… or avoid-…. Used as ideas, never copied."
                     archive/README.md: "Inputs already planned, one folder per run. Not read again."
docs/03-product/     project-overview.md, frd.md, design-direction.md, automation-test-cases.md (from templates)
docs/04-tech-specs/  sad.md, nfrd.md, conventions/{fe,be,db,api,git}.md   (keep boilerplate's; else kit starters)
                     sdd.md (template), adr/
docs/specs/          (empty, .gitkeep)
docs/reviews/        (empty, .gitkeep)
```
If the boilerplate keeps fixed docs elsewhere, move nothing — record their real paths in
`doc-register.md` instead. Mark kit starters as `Draft` in the register.
In every file you create here, replace `{{PROJECT_NAME}}`, `{{PROJECT_CODE}}` and `{{DATE}}`; leave the other
placeholders of the planning docs for `wf-project-plan`. Then run `python .wf/scripts/wf.py placeholders --update-register`: a doc that still has unresolved
placeholders, including the boilerplate's own SAD/NFRD, becomes `Draft`. It turns `Active` only when the
user says its values are agreed.
If `sad.md`/`nfrd.md`/`runbook.md` are starters, fill what you can detect (stack, versions,
commands) and list the rest as open items for the user.

### 6. Commands & quality config
Detect commands from the runbook, `package.json` scripts, `Makefile`, `pyproject.toml`,
`docker-compose.yml`, etc. Fill `.wf/config.json → commands` (install, run, format, format_file
with `{file}`, lint, lint_file, typecheck, test_unit, test_integration, test_e2e, coverage, build,
static_analysis, dependency_audit; optional: `setup` — the script that prepares a fresh clone, such as
`npm run setup` — and `e2e_setup`, such as `npx playwright install chromium` in the e2e app) and `paths` (client, server, e2e — the boilerplate's real
top-level folder names, whatever they are called here, never assumed to be literally `client`/
`server`). Build `test_globs` FROM those detected `client`/`server`/`e2e` values (e.g. if the
backend folder is `api/`, the test globs become `api/**/*.test.*`, `api/**/test_*.py`, …), never
copy `config.tmpl.json`'s own `client`/`server` defaults verbatim. Then check that the tests write JUnit XML and coverage files where `.wf/rules/evidence.md` says; if not,
list it as an open item, because no WI can pass the DoD without them. Read the coverage threshold and
max review rounds from the NFRD into `quality` (D7). Show the table to the user and confirm in one
question.

### 7. Agent instructions (portable — CR4)
- `AGENTS.md` from `.wf/templates/agents-md.tmpl.md`. If the boilerplate already has one, keep its
  content and add exactly two sections from the template, each once and each skipped if that heading is
  already there:
  1. from the line `## How we work — spec-driven + test-driven workflow` up to, not including, the next
     line that starts with `## `;
  2. from the line `## Workflow commands` up to, not including, the next line that starts with `## `.
  Afterwards check that each of the two headings appears exactly once in `AGENTS.md`.
- `CLAUDE.md` = `@AGENTS.md` (template). Offer `GEMINI.md` with `@AGENTS.md` too.
- Fill the commands table from config.

### 8. Portability options — ask ONE question (multi-select, recommended defaults ✔)
1. ✔ Vendor the `wf-*` skills into the repo at `.agents/skills/` so every teammate and tool has
   the commands after cloning: `python .wf/scripts/wf.py vendor --source <dir containing this skill> --targets agents`.
   (Add `claude` only for teammates who will NOT install the Claude Code plugin — otherwise
   Claude Code would list the commands twice.)
2. ✔ Before installing the git pre-commit hook, check for the two things it would otherwise block
   silently on the project's *next* commit: `git ls-files | grep -E "\.env$|\.env\.[^e]"` (a tracked
   `.env` — the hook refuses any commit that touches one) and the configured `lint` command (the
   hook runs it on every commit). If either fails now, tell the user plainly before installing the
   hook — which file(s) to `git rm --cached` plus an `.env.example`/`.gitignore` entry, or what
   lint is currently failing on — rather than installing a hook that immediately blocks their first
   real commit with no context. Then install it: `python .wf/scripts/wf.py githooks install`.
3. ☐ Export native sub-agent files for other tools: `python .wf/scripts/wf.py agents --tool opencode|copilot`
   (Claude Code plugin users already have the agents).
4. ☐ Write MCP config for other tools — see `.wf/MCP-SETUP.md`.

### 9. .gitignore
Append if missing: `.wf/state/`, `*.md.lock`, `docs/03-product/implementation-tracker.xlsx`,
`e2e/.scratch/`, `__pycache__/`, and the folders the tests write to (coverage, JUnit and browser reports).

### 10. Prepare and smoke check
Prepare the project in this order, and keep a list of what you could not do:
1. **Env files** — if `commands.setup` is empty, copy each `.env.example` to `.env` where that is
   missing. Never overwrite one. Leave secrets to the user or the project's own generator.
2. **Services** — if the tests need a database or cache and the project has a compose file, ask once, then
   start only those services and wait until they are healthy. Without Docker, name what must be running.
   Check that a container already on that port belongs to this project, not to another clone.
3. **Install** — run `commands.setup` if set (it installs, and usually migrates and seeds); otherwise
   `commands.install`, then the runbook's migration command.
4. **Browsers** — run `commands.e2e_setup` if set.

If a step is impossible or the user declines, don't let it surface as failing tests: print
**"Before the tests can run"** with the exact commands, in order.

Then run `python .wf/scripts/wf.py check` (lint, typecheck, unit, integration, build).
It must pass on the empty project. On failure: show the failing command + output tail, propose a
fix, and ask before changing boilerplate code. Then run `python .wf/scripts/results.py baseline` (stores today's
overall coverage, which later WIs may not lower) and `python .wf/scripts/wf.py doctor`.

### 11. Initial commit
`chore(wf): initialise dev-workflow kit for <project-name>` (nothing is pushed).

### 12. Close-Out
Follow `.wf/rules/close-out.md` (no WI). Next command: put raw inputs in `docs/02-brainstorm/` (your logo, colours and
fonts in `brand/`, screenshots of websites you like in `ui-inspiration/`), then run `wf-project-plan "<Project Name>"`.

## --upgrade
1. **Check first** — from the project root run the script of the kit you are about to install, not the project's:
   `python "<this skill's folder>/kit/scripts/wf.py" upgrade-check`. It changes nothing. If it prints `WAIT`, stop and
   show the reasons. Go on only if the user has heard what each one costs and still wants to; never commit, stash or
   switch branches for them without asking.
2. **Replace the kit** — `.wf/rules`, `.wf/roles`, `.wf/templates`, `.wf/checklists` and `.wf/scripts` as whole folders,
   so files the kit dropped disappear, and overwrite `.wf/README.md`, `.wf/MCP-SETUP.md`, `.wf/VERSION` and
   `docs/01-methodology/methodology.md` from the kit.
3. **Config** — run `python .wf/scripts/wf.py upgrade-config`: it adds new keys without changing existing values,
   prints the old → new version and warns about test patterns that match no file. For those, show the user the
   current and proposed patterns, then run it again with `--fix-test-globs`. If it lists WIs whose evidence must be
   recorded again, tell the user. If `quality.coverage_baseline` is null, offer `results.py baseline`.
4. **`AGENTS.md`** — if step 1 showed differences, show them again and ask once whether to apply them. Change only
   the lines the kit changed and keep the project's own additions. If the user declines, list it as an open item.
5. **Skills** — re-vendor if `.agents/skills/wf-*` exists. Never touch other docs.
6. **Finish** — run `python .wf/scripts/wf.py doctor`, update the doc-register row, commit
   `chore(wf): upgrade kit to <version>` and tell the user that `git revert <sha>` undoes it. WIs already
   `In Progress` on a branch: merge main into that branch before continuing. Mention the main changes from the
   plugin's `CHANGELOG.md` in ≤ 5 lines.
