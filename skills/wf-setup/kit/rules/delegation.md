# Delegation to roles (any platform)

The **orchestrator** is the main agent session running the skill. Roles are defined once,
tool-agnostically, in `.wf/roles/<role>.md`:

| Role | File | Writes |
|---|---|---|
| doc-writer | `roles/doc-writer.md` | docs only |
| tester | `roles/tester.md` | test cases, test code, test results |
| frontend-dev | `roles/frontend-dev.md` | client code |
| backend-dev | `roles/backend-dev.md` | server code |
| frontend-reviewer | `roles/frontend-reviewer.md` | findings only (read-only) |
| backend-reviewer | `roles/backend-reviewer.md` | findings only (read-only) |
| ui-judge | `roles/ui-judge.md` | findings + trivial logged CSS/copy polish |
| pen-tester | `roles/pen-tester.md` | findings + local test scripts (read-only on source) |

## The command is the request
Running a `wf-*` skill **is** the user's explicit request to start the roles that skill names. Don't ask again,
and don't do a role's work yourself because "the user didn't ask for sub-agents". If a review role can't be
started, stop and say so (point 3 below); never review inline instead.

## How to delegate, by platform
1. **Native sub-agents available** (Claude Code, OpenCode, Copilot custom agents, …):
   spawn the role's sub-agent. In the Claude Code plugin the agents are named after the role
   (shown as `dev-workflow:<role>` when namespaced). Generated agent files for other tools come
   from `python .wf/scripts/wf.py agents --tool <claude|opencode|copilot>`.
2. **Generic sub-agent/task tool only:** spawn a general sub-agent whose prompt starts with:
   "Read `.wf/roles/<role>.md` and act strictly as that role." followed by the brief.
3. **No sub-agents at all:** do the work in this session by reading the role file — EXCEPT for
   review roles (`*-reviewer`, `ui-judge`, `pen-tester`). Separation of duties (P6) requires a
   fresh context for them: stop, print a ready-to-paste prompt (role file + brief) for the user
   to run in a **new session or another tool**, and continue when they report the session done
   (the reviewer writes its findings directly into `findings.md`).

## Brief format (every delegation)
```
ROLE: <role> — read .wf/roles/<role>.md first and follow it.
WI: <WI-ID> — <title>          SKILL: <skill name>
READ ONLY THESE: docs/specs/<WI-ID>/context.md + the files it lists, plus: <extra files>
SCOPE: <files/areas/tasks in scope>   OUT OF SCOPE: <...>
DELIVERABLE: <exact files to create/change or report format>
DONE WHEN: <verifiable criteria>
DO NOT: <hard rules, e.g. do not modify tests to make them pass>
```
Reviewers get the spec folder + the diff (`git diff <main>...wi/<WI-ID>`), **never** the
implementer's reasoning or chat history.

## Verify before advancing
After each delegation verify the promised artifact exists, is non-empty and meets "DONE WHEN".
If incomplete or blocked → retry once with a sharper brief. Still blocked → stop and report the
exact blocker to the user. Never advance on an unverified step.

## Parallelism
Run delegations in parallel only when their write sets are disjoint (e.g. backend + frontend when
the API contract is fixed; all reviewers, which are read-only). Otherwise run sequentially.

## Model selection (D8 — the user chooses per mission)
- Agent definitions never hard-code a model (`model: inherit`).
- At mission start, unless the user passed `--models "tester=sonnet,backend-dev=opus,..."`,
  ask ONE question listing the roles this skill will use, each with the default
  "same as current session", and let the user override any of them.
- Record the choice with `wf.py mission start ... --models "..."`, then pass the chosen model when
  spawning each role (e.g. Claude Code Agent tool `model` parameter). On platforms that cannot
  set a per-agent model, tell the user which roles need which model so they can switch manually.
