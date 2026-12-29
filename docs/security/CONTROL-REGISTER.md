# Security control and evidence register

All controls **specified only; no operational assurance**. Each row routes to the detailed owner via [INDEX](../INDEX.md). B IDs are the original [open blockers](BLOCKERS.md), not additional findings. See [standards](ASSURANCE.md), [requirements](../REQUIREMENT-TRACEABILITY.md) and [manual gates](../../agents/02-GATES.md). No partial coverage closes a blocker.

Control | Phase / owner | Blockers | Required evidence and gates
---|---|---|---
SC01 Identity and session | P1 F/D | B04 B18 | Revocation, assurance and bounded admission outcomes; 08, 11
SC02 Tenant data isolation | P1 D | B05 B06 B07 B21 | Restricted-role matrix, composite relationships, transaction cleanup and contract inventory; 08, 09
SC03 Credentials and OAuth | P1 K/F | B03 B09 B10 | Redacted artifacts, scoped linking, cancellation, rotation and disconnect; 06, 08, 13
SC04 Channel and voice authority | P2 then P4 W/F | B01 B02 B14 | Account ownership, consent, callback binding and spend authorization; 08, 13, 15
SC05 Durable event handling | P1 W | B12 B13 | Queue consumer inventory, committed deduplication and interrupted receipt reconciliation; 09, 11, 16
SC06 Takeover and realtime | P2 U/W | B08 B11 B16 B17 | Durable takeover, window clock, reconnection, channel-specific drafts and revocation; 08, 11, 12
SC07 Model and tool authority | P3 M | B08 B15 B20 | Retrieval isolation, typed intent, human decision, fenced effects and rollback; 08, 14
SC08 Media, egress and supply | P1 F/T | B18 B19 | Private quarantine, bounded streams, approved destinations and artifact inventory; 06, 07, 13
SC09 Money and quotas | P1 W/D | B12 B22 | Verified journal, reservations, rate revisions and reconciled discrepancies; 09, 15
SC10 Privacy, operator and recovery | P1 L/O | B04 B05 B08 | Restricted logs, deletion/hold receipts, support expiry and measured restore; 06, 08, 16
SC11 Agent governance | Stage 0 A/T | Cross-cutting | Authorization, complete change inventory, append-only prefix evidence and independent review; 00–03, 17–19

Review the full GATE list; these are key checks, not exclusions. Evidence must name control, affected actor and boundary, exact revision, environment, expected and observed outcomes, reviewer, date and restricted reference. Reopen on changed assumptions, edition or dependency. Refer to [O](../../ops/README.md) for actual incidents, not public issue logs.
