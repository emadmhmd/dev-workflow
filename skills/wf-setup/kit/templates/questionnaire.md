# Project questionnaire — question bank (wf-project-plan)

Ask in rounds of ≤ 5, only questions whose answer is not already in `docs/02-brainstorm/` or the
code. Work the **frontier**: ask only questions whose prerequisites are settled. Each question
carries a recommended answer; "yes" accepts it.

## 0. Project type (ask first, on its own)
0. What are we building: an **MVP** (first release, more to follow), a **POC** (test an idea, probably
   thrown away) or a **full build** (the whole scope is committed)? It decides question 4.

## A. Vision & goals
1. What problem, for whom, and what do they do today instead?
2. What does success look like in 3/6/12 months (KPIs with targets)?
3. What is uniquely true about this product vs alternatives?
4. By project type:
   - *MVP:* What is the MVP boundary — what can wait for v2?
   - *POC:* What exactly are we testing, what result means yes or no, and by when? What is deliberately
     left out (performance, polish, edge cases, production hardening)?
   - *Full build:* What is in scope and what is out? Is it delivered in phases, and which ones?

## B. Users & roles
5. Which user types exist? What can each create/read/update/delete?
6. Is there multi-tenancy (organisations/workspaces)? Can a user belong to several?
7. Who administers users and settings? Self-signup or invite-only?

## C. Core flows
8. Walk me through the 3 most important journeys end to end.
9. Which flows have approvals, state transitions, or deadlines?
10. What happens on failure/cancellation at each step?

## D. Data & entities
11. Main entities and relationships; which are owned by whom?
12. Validation rules per field (format, length, uniqueness), defaults, required.
13. Soft delete vs hard delete; audit history; data retention.
14. Import/export needs; reporting/aggregation needs.

## E. Integrations
15. External systems (payments, email/SMS, SSO, storage, analytics); direction and auth.
16. Webhooks or scheduled jobs?

## F. Constraints & NFR specifics (beyond the NFRD)
17. Expected scale (users, records, requests/s) now and in 12 months.
18. Locales/languages, RTL, time zones, currencies.
19. Compliance (GDPR, HIPAA, PCI, local data residency); PII categories.
20. Availability target, backup/restore expectations, environments.

## G. Design direction
The answers are input for the rendered samples (wf-project-plan, step 5); the user decides from those.
Always ask this section in a first plan when the product has a UI; only confirm what the `brand/` files answer. In a scope
update, ask it only when the look changes or new brand or inspiration files arrived.
21. Brand assets (logo, colours, fonts)? Light/dark — chosen from the usage scene?
22. Personality in 3–5 adjectives; references you like and dislike (and why).
23. Density: data-heavy operator UI or spacious consumer UI?
24. Accessibility level (default WCAG 2.2 AA) and target devices.
25. Which websites or apps inspire you?
   - *`ui-inspiration/` is empty:* ask for screenshots or links; "skip" is a fine answer.
   - *It has files:* for each, say what stands out (layout, navigation, spacing, colours) and ask what to take from it
     or avoid. One round can cover several. If you can't view images, ask the user to describe them.

## H. Challenge round (devil's advocate)
- Contradictions between stated goals and scope.
- Roles that exist in flows but not in the roles matrix (and vice versa).
- Risky assumptions (third-party limits, data availability, legal).
- *MVP:* features that can move out without hurting the goals. *POC:* anything that doesn't help answer
  the question being tested. *Full build:* scope with no goal behind it.
