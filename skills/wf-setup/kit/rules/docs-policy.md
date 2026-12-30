# Documents policy

| Document | Type | Changed by |
|---|---|---|
| `docs/00-registers/doc-register.md` | Fixed structure, auto-updated rows | Every skill's Close-Out |
| `docs/00-registers/code-register.md`, `decision-log.md` | Fixed structure | Close-Out |
| `docs/01-methodology/methodology.md` | Fixed (from kit) | Kit upgrade only |
| `docs/01-methodology/runbook.md` | Fixed (boilerplate) | Only via ADR |
| `docs/01-methodology/compare-approach.md`, `readiness-check.md` | Fixed (boilerplate) | Rarely, manually |
| `docs/04-tech-specs/sad.md` | Fixed (boilerplate) | Only via ADR (deviation recorded) |
| `docs/04-tech-specs/nfrd.md` | Fixed (boilerplate) | Project-specific additions via ADR |
| `docs/04-tech-specs/conventions/*.md` | Fixed + appended *Lessons* | `wf-wi-finalize` (Lessons section only) |
| `docs/02-brainstorm/` (inbox), with `brand/` and `ui-inspiration/` | New inputs, not planned yet | The user; emptied by `wf-project-plan` |
| `docs/02-brainstorm/archive/IN-<nnn>-<slug>/` | Planned inputs + `intake.md` | `wf-project-plan`; status also by `wf-impl-plan` |
| `docs/03-product/brand/` | Logo, fonts, brand guide: rules for every UI | `wf-project-plan`, from files the user supplies |
| Project Overview, FRD, SDD, Design Direction | Variable | `wf-project-plan`, later skills |
| `docs/03-product/implementation-plan.md` | Variable | `wf-impl-plan`; statuses via `wf.py` only |
| `docs/specs/<WI-ID>/*` | Variable | WI skills |
| ADRs | Variable | Any skill's Close-Out or `wf-adr` |

**Rule:** a project never silently deviates from a fixed doc. Deviation = an ADR with status
`Accepted` + a row in the *Project Overrides* section of `doc-register.md`.

ADR bar (all three must hold, or it is a deviation from a fixed doc): hard to reverse, surprising
without context, the result of a real trade-off. Keep ADRs short; the value is recording *that*
and *why*.

`implementation-tracker.xlsx` is a generated view: produced on demand by `wf-tracker`, never edited
by hand, and git-ignored by default.

**Inbox and archive.** Every file in `docs/02-brainstorm/` outside `archive/` is a new input; README files don't
count. Archived files have been planned already: never read them as input, open one only to check a past decision.
