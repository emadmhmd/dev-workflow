# Definition of Ready (end of wf-wi-plan)

Automated part: `python .wf/scripts/wf.py gate dor <WI>` (files exist, no placeholders, traceability).
Judgement part: tick each item only after checking it. Record the result in the WI History note.

- [ ] Dependency contracts known — every dependency WI is specified, or its assumed interface is written
      in PRD § Dependency assumptions *(dependencies do NOT need to be Done — CR1)*
- [ ] PRD complete: goal, scope, out-of-scope, user stories, acceptance criteria (Given/When/Then)
- [ ] Attribute validation table complete for every input/field (type, required, rules, message)
- [ ] API contract defined (endpoints, request/response, errors, auth) — or N/A with reason
- [ ] Data changes defined (entities, migrations) — or N/A with reason
- [ ] UI states defined (empty, loading, error, success, permission-denied), each with its real wording in the
      PRD's Copy table, in the tone of design-direction.md — if UI
- [ ] Test cases cover positive, negative, edge, boundary, security, a11y; every AC and task has ≥ 1 TC
- [ ] NFR section + light threat model filled
- [ ] Risks + mitigations listed
- [ ] `context.md` lists required docs (≤ ~5) and a "do NOT load" list
- [ ] No open questions — or each has an owner + default assumption
- [ ] No conflict with SAD / NFRD / conventions (or an ADR records the deviation)
