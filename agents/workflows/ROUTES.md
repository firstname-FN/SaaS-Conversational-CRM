# Stage 0C · task router

After [startup](../00-START-HERE.md), select every applicable route. IDs below use the [registry](../../docs/INDEX.md); names in the last column open the procedure. Add the [dependency map](../../docs/DEPENDENCY-MAP.md) rows for each affected module. Use the union of reads and the **intersection of permissions**: a related task type never expands the user's grant. Apply [gates](../02-GATES.md) throughout.

ID | Request | Additional reads | Procedure
---|---|---|---
T01 | Research or compare | E, AD, MP | [Research](PLAYBOOK.md#research)
T02 | Documentation or instruction change | I, AD, PS, TR | [Documentation](PLAYBOOK.md#documentation)
T03 | New feature | MP, FR, TR, DM, J, SC | [Feature](PLAYBOOK.md#feature)
T04 | Incorrect behavior | KI, TR, DM, FR | [Bug fix](PLAYBOOK.md#bug-fix)
T05 | Error or outage symptom | KI, DM, O, K | [Error resolution](PLAYBOOK.md#error-resolution)
T06 | Improve existing capability | FR, TR, TS, DM | [Improvement](PLAYBOOK.md#improvement)
T07 | Refactor without behavior change | TS, AD, DM, TR | [Refactoring](PLAYBOOK.md#refactoring)
T08 | Defensive remediation | S, SC, B, K, O | [Security remediation](PLAYBOOK.md#security-remediation)
T09 | UI or journey | X, J, U, F, E, SB, VI | [UI and UX](PLAYBOOK.md#ui-and-ux)
T10 | Schema or migration | D, DM, L, O, AD | [Database](PLAYBOOK.md#database)
T11 | Provider or integration | F, W, K, L, DM | [Integration](PLAYBOOK.md#integration)
T12 | Configuration, CI or dependency | TS, AD, S, K, O | [Configuration](PLAYBOOK.md#configuration)
T13 | Deploy or promote | PS, O, SC, KI, AD | [Deployment](PLAYBOOK.md#deployment)
T14 | Incident or emergency recovery | O, K, L, SC | [Emergency recovery](PLAYBOOK.md#emergency-recovery)
T15 | Investigate why | KI, TR, DM | [Investigation](PLAYBOOK.md#investigation)

## Worked routing decisions · illustrative, not executed

- “Why are two appointments visible?” → T15, CRM + booking + AI edges. A1 evidence only. Distinguish two records from duplicate presentation. Do not reschedule, contact a customer or start T04 without authority.
- “Fix duplicate appointments after a voice retry” → T04 + T11, include T05 if errors are present; F03/F04, REQ-VISIT-001, B12/B14/B15. Read W/F/M/U/D/L, check both booking and notification receipts. If schema work is necessary, stop for T10 and A5. Today there is no app to patch.
- “Improve broadcast speed” → T06 plus campaign, queue and spend edges. Preserve consent, caps and exact recipients. No live sends or removal of approvals to achieve throughput.
- “Document Stage 0” → T02, A2. Map requirements and rules; check documents, links and ledgers. T12 automation, T13 releases and A3 code are excluded even when described.
