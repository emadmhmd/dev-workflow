# PRD — {{WI_ID}} — {{TITLE}}
> Version 0.1 · Status: Draft · Module: {{MODULE}} · Priority: {{PRIORITY}} · FRs: {{FR_IDS}}

## 1. Goal
{{One paragraph: the outcome for the user.}}

## 2. Scope
### In scope
### Out of scope

## 3. User stories
| ID | As a … | I want … | So that … | Task |
|---|---|---|---|---|

## 4. Acceptance criteria
| AC ID | Given | When | Then | FR |
|---|---|---|---|---|

## 5. Attribute validation
| Entity.field | Type | Required | Rules | Default | Error message |
|---|---|---|---|---|---|

## 6. Business rules
| BR ID | Rule |
|---|---|

## 7. Roles & permissions (this WI)
| Action / endpoint / screen | ROLE-… | ROLE-… |
|---|---|---|

## 8. Error & exception handling
| Situation | User-facing behaviour / message | System behaviour (log, retry, status code) |
|---|---|---|

## 9. UI (N/A — <reason> if no UI)
### Screens & states
Mark each state `yes`, or `—` when it can't happen on that screen.

| Screen | Empty | Loading | Error | Success | Permission-denied | Notes |
|---|---|---|---|---|---|---|
### Copy
The real wording for every state marked `yes`, in the tone of design-direction.md. Error messages for single
fields stay in § 5.

| Screen | State | Heading / message | Action label |
|---|---|---|---|

### UX notes (shaped against design-direction.md)
Job & audience · primary action · hierarchy · layout & responsiveness · interactions.

## 10. API contract (N/A — <reason> if none)
| Method | Path | Auth / roles | Request | Response (2xx) | Errors (code → meaning) |
|---|---|---|---|---|---|

## 11. Data & migrations
| Change | Entity / table | Details | Migration name |
|---|---|---|---|

## 12. Non-functional requirements (from NFRD)
| NFR ID | Requirement for this WI | Budget / target | How verified |
|---|---|---|---|
Cover: performance budget, a11y level, SEO (public pages), logging/audit, i18n, privacy.

## 13. Threat model (light, STRIDE on new surfaces)
| Asset / entry point | Threat (STRIDE) | Mitigation | Verified by (TC) |
|---|---|---|---|

## 14. Dependency assumptions
| Dependency WI | Status now | Interface / behaviour assumed | Verify at implement start |
|---|---|---|---|

## 15. Risks
| Risk | Mitigation |
|---|---|

## 16. Open questions / assumptions
| # | Question | Owner | Default assumption |
|---|---|---|---|

## 17. Traceability matrix
| FR | Task(s) | AC(s) | TC(s) |
|---|---|---|---|
