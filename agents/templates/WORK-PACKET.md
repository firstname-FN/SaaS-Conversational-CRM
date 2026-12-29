# Reusable work packet · copy only the applicable sections

Use in conversation or an approved tracker. A template is not an authorization. Keep secrets, customer content, raw errors, private evidence and hidden reasoning out. For small tasks consolidate into a short paragraph without omitting applicable decisions. [Gate definitions](../02-GATES.md)

## 1 · Task brief

- Task ID / date / phase / T categories / owner / reviewer / handoff recipient:
- User objective in their terms / affected user / latest correction / exclusions:
- Authority evidence / A IDs / allowed reads / allowed writes / prohibited side effects / expiry:
- Branch and baseline / pre-existing work / applicable document IDs and one binding rule from each:

## 2 · Impact assessment

- Current observed behavior and source / intended behavior / unknowns:
- Feature and requirement IDs / blockers / upstream inputs / downstream consumers:
- Roles, tenant boundaries, data purpose and retention / possible spend or provider effects:
- Compatibility, accessibility, operations impact / risk owner / stop conditions:

## 3 · Plan and checkpoint

- Ordered authorized steps and assigned paths / shared contract revision / prerequisites:
- Rollback or containment option / required separate approvals:
- Last verified checkpoint / changes since / unfinished work / next safe action:

## 4 · Acceptance criteria (repeat per outcome)

Requirement | Given actor, state and scope | Requested action | Expected observable result | Denial, failure or recovery | Evidence needed
---|---|---|---|---|---
Example only: REQ-INBOX-002 | Authorized agent reconnects | Restore history | One bubble per logical message | Pending draft retained on interruption | Synthetic event and UI counts

## 5 · Verification report

Gate / criterion | Environment and revision | Expected vs observed | Result or exclusion reason | Evidence reference | Reviewer / date
---|---|---|---|---|---
Example only: GATE-11 | No runnable application | Reconnect behavior unobserved | NOT RUN | None | Pending

## 6 · Handoff

- Delivered / deferred / blocked; distinguish observed, tested, inferred, proposed and unknown:
- Actual files and reason / unrelated changes preserved / failed attempts / residual risks:
- Reviewed revision / independent decision / ledger IDs / next authorized action / approvals missing:

## 7 · Incident packet (restricted channel only)

- Awareness time and zone / severity / incident lead / affected service and impact class:
- Containment authorized, performed and confirmed separately / preservation reference:
- Privacy and notification owner / deadlines / next update / recovery criteria and authorizers:
- Reconciliation status / follow-up owners and dates. Never place incident details in development logs.
