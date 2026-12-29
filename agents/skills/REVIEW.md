# Independent review skills

These are review instructions, not executable plugins. Use [registry IDs](../../docs/INDEX.md) for the detailed controls. Select every affected lens. Record reviewer, evidence and gaps against the exact change, never a generic sign-off.

Lens | Review sequence | Return for correction when
---|---|---
Architecture · P, DM, AD | Trace input → owner → decision → state → receipt. Compare dependency map, compatibility and rollback. | A consumer, owner or transition is unexplained
Security · K, S, T | Classify inputs and effects; inspect changed lines, output handling, audit and error decisions against policy. | Proof is missing, sensitive output appears or checks are weakened
Tenant isolation · D, F, U | Compare all affected roles with approved rights across read, write, storage, cache, jobs and reconnect. | Decisions differ across boundaries or depend on privileged test identity
AI · M, L | Check source rights, proposal vs execution, consent, approval expiry, evaluation and rollback. | Model output substitutes for a grant or human decision
Provider and money · W, F | Confirm contract edition, permissions, account binding, expiry, receipt and reconciliation. | Unknown outcomes are retried blindly or a client return credits funds
UX and accessibility · X, U, J | Follow the task without a mouse; compare focus, recovery, themes, labels, zoom, offline and mobile states. | Critical path lacks an equivalent accessible action or status is misleading
Release · O, T, SC | Match evidence to artifact, environment and approvals. Verify observability, rollback owner and open blockers. | Target is unclear, gate incomplete, artifact changed or recovery unproven
