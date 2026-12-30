# Open issues and decisions · not a production bug report

**C57 · QA15 remains open.** [Step AM](PHASE-1.md#step-am-sustained-local-validation) repeated the paced workload successfully. Burst checkout delay, longer memory observation, witnessed restoration and safe reopening remain outstanding. No customer capacity claim.

## Step AL capacity limits

**QA15 · open · engineering and independent QA.** [Short pilots](PHASE-1.md#step-al-performance-and-recovery) still show high checkout delay under simultaneous offers. Validate sustained load, larger agreed datasets, burst recovery and two-person reopening separately. Do not increase pool size on these results.

## Step AK QA08 returns

**AK-01–03 · corrected locally · independent verification pending · REQ-UI-001 · UI engineering → accessibility QA.** The C54 Chromium build lost focus on mobile Help dismissal and rail collapse during rotation (AK-01), allowed the search shortcut to replace a dialog (AK-02), and placed a dialog inside simulated unsafe margins (AK-03). At 390 × 420 with 47 px top and 34 px bottom insets, measured margins changed from 18/18 to 59/46 px. Repeat [C55 checks](../tests/security/README.md#step-ak-device-regression) on physical devices before closure. No change to the release gate.

## Step AD QA08 return

**AD-01 · CORRECTED LOCALLY · independent verification pending · REQ-UI-001 / REQ-DASH-001 · V01 · UI engineering → independent accessibility QA.** [C47 display measurement](../tests/security/README.md#ad-01-measurement-record) found 13 of 17 dashboard controls shorter than 48 CSS px at each sampled width. Review [dashboard rules](../apps/web/src/desk.css) and effective hit areas. Require at least 48 × 48 CSS px throughout, no reflow or focus regression and independent physical verification. [Step AE regression](../tests/security/README.md#step-ae-dashboard-regression) passed locally after removing undersized control overrides and enlarging the clickable checkbox labels. Not a new security condition or a finding about WCAG conformance. [Closure order](PLAN.md#step-ad-closure-plan).

## Step AB returns

**C47 · [Local correction results](PHASE-1.md#step-ac-corrective-implementation) · Independent review pending.**

**C46 · [Audit](PHASE-1.md#step-ab-integrated-phase-1-audit) · [Reproduction](../tests/security/README.md#step-ab-integrated-verification).**

ID / owner | Status and observation | Closure evidence
---|---|---
AB-01 · CRM UX | Corrected locally · During grace, C46 [intake](../apps/web/src/Enquiries.tsx) allowed review and submission, then suggested reauthentication. [Policy](../ops/activation.py) denies the write. | Explain renewal before data entry. Test current, grace, suspended and cured sessions, including permitted contact edits and denials without mutation.
AB-02 · Dashboard UX | Corrected locally · C46 [work queue](../apps/web/src/Desk.tsx) showed success before refreshed counts. The saved view persists. | Check delayed and failed refresh, no contradictory settled count, no duplicate save, correct view after reload.
AB-03 · QA | Interpretation recorded · Historical QA03 and Step J differ from the owner-only contract. | Use the C46 guide and C32 when reviewing roles. Independent confirmation still due.

## Earlier issues

**C45 · [AA limits](PHASE-1.md#step-aa-business-dashboard-and-employee-workspace):** No scheduler, push, multi-action calendar or historic staff attribution. Public-shell installation, real-device QA08, sustained QA15 and independent signoff remain open. The separate test profile does not close production blockers.

**C44 · I02/I03:** Y1–Y4 approved for local work. [Step Z](PHASE-1.md#step-z-local-workspace-provisioning) covers new synthetic accounts only. Existing-workspace transfer, positive migration proof, identity recovery operations, scheduled cancellation and independent assurance remain open. Approval of a default is not production acceptance.

**C43 · I02/I03 remain open.** [Step Y defaults](TECH-SPEC-2026-2031.md#decisions-for-review) await product, security, data and finance review. Required before activation: trusted issuer and recovery evidence, supported seat and plan mapping, grace and cancellation terms, and tested revocation across all consumers.

**C42 · I02/I03 dependency:** [Step X](PLAN.md#where-the-customer-journey-stops) distinguishes CRM policy limits from the separate platform catalog. Require a reviewed identity and entitlement mapping before automatic provisioning. This is a missing contract, not an observed production incident.

The canonical design conditions are [B01–B22](security/BLOCKERS.md), all open. Track implementation defects only after evidence of actual behavior. The items below are additional planning dependencies, not confirmed failures. Items remain **open** until closure evidence is reviewed. The project owner accepted independent review responsibility. See the [local decisions](PHASE-1.md).

ID | Due / owner | Decision needed | Closure evidence
---|---|---|---
I01 | Before implementation · maintainer | Owner selected; restricted evidence and private reporting route still need confirmation outside this repository | Named responsibilities and tested private routing confirmed without publishing details
I02 | P1 entry · product/security | Strict baseline selected, support and automatic recovery off; review local matrix and real identity enrollment | Signed capability and step-up matrix linked to AD-08
I03 | P1 · architecture and owner | [Step E](PHASE-1.md#step-e-free-tier-runtime-and-local-remediation) free-tier simulations only, $0. Commercial target will be private after development and QA. | Owner selection and review of private stack, bounded connections, trusted usage and identity controls, recovery, alerting, QA15 and explicit release grant. No Hobby deployment.
I04 | Before real data · privacy/ops | Retention schedule, processor terms, jurisdictions, backup and incident objectives | Counsel and operations decisions plus recovery evidence before rollout
I05 | P2 · product | Public form scope, consent text, duplicate contact semantics and first-response event | G01–G08 criteria resolved; AD-09 successor and sandbox receipts
I06 | P3 · AI safety | Approved processors, locale evaluation, skill release thresholds and rollback owner | AD-10 successor and reviewed AI inventory
I07 | P4 · integrations | Provider versions, regulated voice, payment, Google and ads eligibility | Provider-specific approvals and isolated settlement/booking evidence
I08 | Before UI acceptance · design | Validate narrow and compact navigation; A06 retested locally in C13, independent closure pending | Recorded browser, assistive and user review evidence; static HTML is not proof
I09 | Separate Stage 0D · maintainer | Repository tooling authorized; independent review and hosted controls remain open | Review exact 0D snapshot. Separate approval before changing Git settings, publishing workflow or requiring checks; verify hosted results independently

## Step N · current review

[Step N](PHASE-1.md#step-n-secure-platform-operator-interface-and-v25-completion) replaces M’s missing V25 disposition with a synthetic implementation. Independent review is still required. No trusted staff directory, real MFA enrollment, operational monitoring, external audit custody or production support is provided. Unchanged capacity, restoration and accessibility gaps below still apply.

## Step M · return to owner

[Step M](PHASE-1.md#step-m-final-scope-reconciliation-and-acceptance-closure) supersedes earlier candidate pointers. V02 keyboard behavior corrected locally. V25 not delivered; do not substitute a quota terminal for time-limited support. Record product dispositions and independent evidence for I01–04 and I08–09. The local API cache experiment did not establish a benefit and was reverted. Agree a representative burst budget and recovery plan before capacity acceptance.

## Step L · remaining assurance

[Step L](PHASE-1.md#step-l-performance-accessibility-and-operational-readiness) measures a synthetic workload, not a supported customer capacity. Investigate checkout delays under bursts; do not raise connection limits on this evidence. I01–04 and I08–09 remain open. Require human QA08, agreed QA15 service targets, independently witnessed recovery and separate commercial-stack validation. A successful quarantine deliberately leaves access off.

## Step K · return for review

[Step K](PHASE-1.md#step-k-durable-event-infrastructure-and-reliability-completion) adds executable SC05 evidence for local CRM stage facts only. Review both queue handlers, staffing, retention, admission under sustained backlog and recovery targets. No live channels or broker. J remains the historical decision, not a verdict on C23.

## Step J decision · return for evidence

[Step J](PHASE-1.md#step-j-independent-verification-and-final-acceptance-review) leaves I01–04 and I08–09 open. SC05 is listed for P1 but the worker contract is not executable evidence. Product and security owners must resolve that boundary before exit; neither local receipts nor disabling channels closes B12/B13. The original V25 support flow is absent and support remains disabled. Track each item through the [decision record](PHASE-1.md#decision-record); do not infer a release from scope agreement or the local rerun.

## Step I review queue

[Step I](PHASE-1.md#step-i-product-gap-closure-and-ui-completion) adds local workflows for V01, V03–04, V12–15 and a terminal rather than a support portal. Require independent review of the developer simulation boundary, agency non-inheritance, scope invalidation, operator identities, journal reconciliation and intake definitions. Resolve developer inventory retention before exceeding the local cap. No credential, webhook delivery, subaccount provisioning, custom domain, support session or production authority follows. I01–04 and I08–09 remain open.

## Step H review queue

[Step H](PHASE-1.md#step-h-final-product-audit-and-acceptance-preparation) records C19 findings H-A–D and local regression results. Independent review pending: UI/CRM owners verify stale confirmations, deal prerequisites, focus and saved time zone. Privacy and operations owners verify both normal and interrupted export, reconcile consumed tickets before requesting a new approval and keep real transfers off. Return the candidate on mismatch. I01–04 and I08–09 still need evidence. Decide the remaining P1 screen scope separately from later integrations.

## Step G open decisions

[Step G](PHASE-1.md#step-g-remaining-product-functionality) implements a synthetic subset of the historical Step F gaps. Before real data, verify consent evidence and lawful retention, approval staffing, transfer limits, redaction beyond active records, role revocation timing and private platform/finance segregation. A populated predecessor needs a separate migration design; the rehearsal rejects it. No billing, messaging or production target authority.

## Step F remaining scope

[Step F](PHASE-1.md#step-f-functional-completion-and-local-qa) verifies manual synthetic enquiry intake, assignment and progression only. Product and security owners must review assignment recovery after membership changes, custom fields, deals, bulk permissions and retention before expanding access. No automatic inheritance of stale assignments. I01–I04 and I08 still require evidence.

## A06 reopened · C12

**C13 update:** [Step A](PHASE-1.md#step-a-local-readiness) restored 48×48px compact targets at all five desktop widths. Regression added and passed locally. The historical observation below remains the reproduction case. I08 stays open for manual testing and owner review.

Observed on C11/H11, P1 F13 REQ-UI-001. The compact desktop Workspace details button measures 47×48 instead of at least 48×48 CSS pixels. The expanded rail remains available. Design/web owner to correct and QA to repeat [the compact test](../tests/security/README.md#compact-navigation-retest) before hosted consideration. Exact candidate, evidence and manual review gaps: [readiness review](PHASE-1.md#pre-infrastructure-readiness-review). Independent owner closure pending.

For a new defect record task ID, expected vs observed result, reproducibility, affected revision, phase and feature, impact, owner, safe workaround, evidence, next review and closure conditions. Link regressions to [TR](REQUIREMENT-TRACEABILITY.md); reopen if evidence becomes stale.

## Hybrid authority implementation prerequisites

[AD-29](ARCHITECTURE-DECISIONS.md) settles the policy, not operational readiness. Before implementing private support, security and privacy reviewers must define maximum session durations, incident qualification, notification deadlines, independent review ownership, retention and the exact permitted elevated operations. Before billing, finance and legal reviewers must verify merchant onboarding, supported jurisdictions, tax treatment, cancellation/grace terms, refund and payout reconciliation. Before restoration or deletion, operations must agree recovery objectives, holds, deletion windows and evidence of tenant-specific recovery. Close only against the [SA acceptance scenarios](../tests/security/README.md#hybrid-authority-acceptance).
