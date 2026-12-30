# Work Item lifecycle & gates

## Statuses
```
Planned ─► Specified ─► In Progress ─► Implemented ─► In Review ─┬─► Verified ─► Human Approved ─► Done
                                                                  │      ▲
                                                                  ▼      │
                                                       Changes Requested ─► Fixed ─(rejudge)┘
Any state ─► Blocked (reason + blocking WI/issue);  Blocked ─► previous state
Human review rejected ─► Changes Requested
Verified ─► In Review (reopened: the review was incomplete or wrong; needs --why)
```

| Status | Set by | Meaning |
|---|---|---|
| Planned | `wf-impl-plan` | In backlog, ordered, not specified |
| Specified | `wf-wi-plan` | Spec folder complete, **DoR passed** (dependencies may still be open — CR1) |
| In Progress | `wf-wi-implement` (start) | Being built; all dependency WIs are `Done` |
| Implemented | `wf-wi-implement` (end) | Code + tests green locally |
| In Review | `wf-wi-review` (start) | Under review |
| Changes Requested | review / rejudge / human review | Open Blocker or Major findings |
| Fixed | `wf-wi-fix` | Fixes applied, awaiting rejudge |
| Verified | review / rejudge | All review dimensions recorded, no open Blocker/Major |
| Human Approved | `wf-wi-human-review` | The human signed off |
| Done | `wf-wi-finalize` | **DoD passed**, merged to main, docs updated |
| Blocked | any | Cannot proceed |

## Which command next (used when a skill is run in the wrong status)
| Current status | Next command |
|---|---|
| Planned | `wf-wi-plan <WI>` |
| Specified | `wf-wi-implement <WI>` (needs all dependencies `Done`) |
| In Progress | `wf-wi-implement <WI>` (resume) |
| Implemented | `wf-wi-review <WI>` |
| In Review | `wf-wi-review <WI>` (resume) |
| Changes Requested | `wf-wi-fix <WI>` |
| Fixed | `wf-wi-rejudge <WI>` |
| Verified | `wf-wi-human-review <WI>` |
| Human Approved | `wf-wi-finalize <WI>` |
| Done | next WI from `wf-status` |
| Blocked | resolve blocker, then `wf.py set-status <WI> "<previous>"` |

`wf.py set-status` enforces these transitions. `Verified` and `Human Approved` are refused while their
records are missing or out of date, or a Blocker/Major is open.

**Reopen a review** — `wf.py set-status <WI> "In Review" --by <who> --why "<reason>"`, then `wf-wi-review <WI>`.
The old verdict stops counting and every dimension runs again.

**Fix Minor findings from `Verified`** — when the user asks for it: `wf.py set-status <WI> "Changes Requested"
--by <who> --note "<finding IDs>"`, then `wf-wi-fix <WI> --include-minor` and `wf-wi-rejudge <WI>`.

**`--force` belongs to the user.** It skips the checks, so a skill never uses it on its own: say what was
refused and why, and use it only after the user explicitly agrees. It needs `--why` and is logged in History.

## Scope changes — what happens to an existing WI
Used by `wf-project-plan` (impact table) and `wf-impl-plan --replan` (carries it out).

| WI status | When its scope changes |
|---|---|
| Planned | Update it directly |
| Specified | `wf.py set-status <WI> Planned --by wf-impl-plan --note "scope change IN-nnn"`, update it, then `wf-wi-plan <WI>` revises the affected parts of the spec |
| In Progress … Human Approved | Finish it as it is; the change becomes a new WI. If the change makes it pointless, ask the user whether to finish or stop it |
| Blocked | Use the row for the status it had before it was blocked |
| Done | Always a new WI |

A removed feature keeps its FR row with priority `Won't` and a short reason. If it is already built, propose a WI
that removes the code.

**Urgency** (`High`, `Normal`, `Low`) says when to build a WI; Priority (MoSCoW) says how necessary it is. Order of the
`Planned` WIs in the plan: High first, together with the `Planned` WIs they depend on; then Normal, by dependencies and MoSCoW;
Low last, unless another WI depends on it. Nothing moves ahead of a WI that is `Specified` or already started. A WI
without the field is Normal.

## Definition of Ready — checked at the end of `wf-wi-plan`
Checklist: `.wf/checklists/dor.md`. **Dependencies do NOT need to be Done** to specify a WI (CR1):
you may plan ahead. Instead, the DoR requires each dependency's contract to be known
(dependency spec exists, or the assumed interface is written in the PRD's *Dependency assumptions*).

## Dependency gate — checked at the start of `wf-wi-implement`
All WIs in *Depends on* must be `Done`. If not → stop, list them with their status; status stays
`Specified`. If a dependency's as-built contract differs from this WI's *Dependency assumptions*,
update the spec first (re-run the affected part of `wf-wi-plan`).

## Definition of Done — checked by `wf-wi-finalize`
Checklist: `.wf/checklists/dod.md`.

## Release readiness — checked by `wf-project-review`
`docs/01-methodology/readiness-check.md` → Go / No-Go.
