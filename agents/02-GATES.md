# Execution and verification gates · manual decisions with Stage 0D integrity checks

Task states: **received → understood → scoped → authorized → in progress → verification → independent review → accepted**. At any point record blocked, interrupted or withdrawn with reason and next owner. Acceptance of documentation or implementation is not release authority. Use [work packet](templates/WORK-PACKET.md). The [0D checker](../governance/README.md) supplies partial evidence for GATE-03, 06, 10, 11, 17 and 18. It cannot approve, deploy or assert a reviewer identity. All gate decisions still need accountable review.

## Evidence rules

Label statements **user decision** (dated instruction), **observed** (path and revision), **tested** (environment, revision and result), **inferred** (basis), **proposed** (decision needed) or **unknown**. Use PASS only with supporting evidence, FAIL for a mismatch, BLOCKED for missing authority/dependency, NOT RUN for unexecuted or skipped work, N/A for a justified reviewed exclusion. Record pending review explicitly. Never convert missing evidence to N/A. Changed inputs invalidate affected results. Store sensitive proof only in approved restricted storage.

Gate | When required | Evidence and stop condition
---|---|---
GATE-00 | All requests | Objective, scope and authority match; otherwise no action
GATE-01 | All requests | Relevant document IDs and applied constraints recorded; resolve missing or conflicting rules
GATE-02 | All changes | Each outcome has acceptance and failure behavior before changes
GATE-03 | All changes | Compare full baseline and final inventory including untracked files; unexplained edits block handoff as accepted
GATE-04 | Executable work | Reproducible build and type results for affected targets
GATE-05 | All changes | Changed lines reviewed for maintainability, omissions and unintended behavior
GATE-06 | All changes | K handling, sanitized outputs and appropriate publication review; stop on suspected exposure
GATE-07 | Dependencies, build or artifacts | Reviewed source, license, frozen graph and verified artifact provenance
GATE-08 | Identity, data or effects | Role, field, tenant and revocation evidence per T
GATE-09 | Persistent state | Consistency, compatibility, recovery and authorized migration evidence
GATE-10 | All changes | Acceptance proof per outcome; documents require correct links, routing and reconciled status
GATE-11 | Changed behavior or references | Relevant regression results, prior contract and downstream consumers checked
GATE-12 | User surfaces | U/X journey, keyboard, assistive, responsive and failure-state evidence
GATE-13 | Integrations | Official contract, grants, isolated receipt, failure and retry evidence
GATE-14 | Model, retrieval, flow or tool | M eligibility, approval, evaluation, stop and rollback evidence
GATE-15 | Money or billed effects | W reservation, settlement, cap, reversal and reconciliation evidence
GATE-16 | Operational impact | O monitoring, containment, owner and demonstrated recovery
GATE-17 | All changes | Registry, state, decisions and affected requirements agree with actual work
GATE-18 | Project writes | Prior ledger bytes preserved, dated paired entries; if writes barred, report pending
GATE-19 | All changes | Independent human review for exact revision; author may submit but not approve
GATE-20 | Releases only | Explicit target and revision authorization after prior gates; no implicit promotion

Numbers are identifiers, not permission to postpone checks. Assess applicability at scope time, recheck after changes, and repeat dependent gates after corrections. Unresolved applicable results prevent acceptance or release, not a truthful partial handoff. For documentation-only work, record grouped exclusions for unaffected runtime gates.

## Anti-slippage checkpoints

- Before a change, compare requested outcomes to existing features and decisions. No new framework, feature, contract or redesign just because it seems preferable.
- At each checkpoint compare expected and actual paths. Stop on unexpected output, new privilege, ownership conflict or dependency drift. Do not revert others’ changes. Keep incomplete work distinguishable from working behavior.
- A button is not an end-to-end action; a successful response is not durable persistence; queuing is not delivery; a passing build is not user acceptance. Require evidence at the actual boundary.
- On failure record the first observation and smallest justified correction. A second attempt requires new evidence and reassessed assumptions. A third requires a materially different explanation or independent review. Stop thereafter, or immediately if safety, authority or data integrity is uncertain. Do not retry an uncertain external effect. Report attempts, state, impact and the decision needed.
- Before handoff compare the original request, latest correction, work inventory and proof row by row. Disclose untested behavior. Never weaken a check, erase history, silently abandon work or substitute a different task.
