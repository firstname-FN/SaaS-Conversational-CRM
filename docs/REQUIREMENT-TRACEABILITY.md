# Requirement traceability · initial baseline

**C57 · REQ-OPS-001 / REQ-TEN-001 / REQ-CRM-001 → QA15.** [Author-run drills](../tests/security/README.md#step-am-sustained-and-scale-drills) cover paced traffic, checkout, memory observations and exact recovery under synthetic load. No independent acceptance change.

**C56 · REQ-DASH-001 / REQ-TEN-001 / REQ-CRM-001 / REQ-OPS-001 → QA15.** [Local evidence](../tests/security/README.md#step-al-local-measurements) covers scoped reads, mid-read revocation, capture reconciliation and interrupted worker recovery. No acceptance change.

**C55 · REQ-UI-001 / REQ-PRIV-001 → F13 / V02 / V32.** [QA08 local regression](../tests/security/README.md#step-ak-device-regression) verifies keyboard access, editor preservation, emulated orientation changes and offline focus recovery without private replay. Not independent conformance or installed-device evidence.

**C54 · REQ-CRM-001 / REQ-UI-001 / REQ-TEN-001 → F03 / V03.** [Local browser and database checks](../tests/security/README.md#step-aj-crm-regression) cover separate enquiries for one contact, search return on page two, exact enquiry history and retry without a repeated write. Not large-directory, independent accessibility or release evidence.

**C53 · REQ-AUTH-001 / REQ-TEN-001 / REQ-PRIV-001 / REQ-UI-001 → F00 / F13.** [Account verification](../tests/security/README.md#step-ai-account-verification) extends Y01–04 with local membership filtering, switch and recovery tests. Issuer simulated; API, database and Chromium exercised locally. No independent acceptance.

**C52 · REQ-UI-001 / REQ-AUTH-001 / REQ-PRIV-001 / REQ-OPS-001 → F13 / V32.** [Local PWA evidence](../tests/security/README.md#step-ah-pwa-verification): public asset scope, disconnected launch, fresh access check and update isolation. Browser prompt simulated, native install and independent QA pending.

## Evidence labels

Use these qualifiers alongside existing requirement IDs and dispositions. They describe separate facts, not automatic promotions. Record only the scope demonstrated, with a revision and evidence reference. No status changes are implied by this guide.

- **Specified** names the intended behaviour. **Approved** cites the decision and its limits, not a general grant to implement or deploy.
- **Implemented locally** names the working path and environment. **Simulated** names each substituted external effect. Both can apply: local renewal restrictions do not prove live payment settlement.
- **Tested** identifies the cases actually run, results and omissions. Distinguish historical evidence from current runs. **Independently verified** requires a separate human review record for the exact revision and scope.
- **Production approved** requires explicit release authority and applicable gates. **Deployed** requires a verified deployment receipt for the named target and revision; it does not prove operational health.

Report failed, blocked, skipped and unknown outcomes explicitly. On drift, identify the affected claims and required retests. Preserve the original evidence; do not relabel old results as current.

**C49 · REQ-UI-001 / REQ-DASH-001 · V01 · QA08.** [Dashboard target regression](../tests/security/README.md#step-ae-dashboard-regression) passed locally for AD-01. Independent physical-device and accessibility review outstanding. No change to the security register.

## Step AD security evidence map

**C48 · All OPEN: 9 critical (C), 13 high (H).** These are [blueprint design conditions](security/BLOCKERS.md), not 22 observed defects. [Control owners](security/CONTROL-REGISTER.md) must supply the evidence below. For local acceptance, examine each applicable path or prove the excluded path unreachable in the reviewed candidate (routes, grants, packaged components and negative checks). A hidden button or missing provider account is insufficient. Exclusion does not close the original condition. SC11 applies throughout: reconcile scope, hashes, histories and independent review.

Condition | Controls | Evidence required from responsible team before enabling the affected behavior
---|---|---
B01 C | SC04 | Messaging: deny a foreign number or workspace at exchange and send. Recheck consent and ownership at dispatch.
B02 C | SC04 | Voice: reconcile authorized account, consent, spend reservation and one durable outbound intent. No inline call.
B03 C | SC03 | Integrations: bind authorization, callback, comments, events and revocation to the approved actor and connection.
B04 C | SC01 SC10 | Identity: reject wrong audience and stale membership. Demonstrate issuer recovery and session invalidation across businesses.
B05 C | SC02 SC10 | Data: compare every role including operators. Show field denial and no ambient tenant access through support or administrative flags.
B06 C | SC02 | Data: reject cross-tenant references; inspect restricted-role view and relationship results.
B07 H | SC02 | Database operations: prove transaction-local context, clean pool reuse on error and no external calls inside transactions.
B08 C | SC06 SC07 SC10 | Automation: preserve human takeover after restart and suppress pending worker and tool effects until authorized resume.
B09 H | SC03 | Integrations: cancelled or failed exchange stays disconnected. Verify protected storage, rotation and revocation without exposing material.
B10 H | SC03 | Integrations: isolate products and brands. Concurrent refresh and disconnect must affect only the correct grant generation.
B11 H | SC06 | Messaging: reconstruct the correct number and conversation window from authoritative event time after cache loss. Deny at expiry.
B12 H | SC05 SC09 | Workers: interrupt before and after commit. Confirm durable deduplication, one receipt and reconciled charge, including unknown outcomes.
B13 H | SC05 | Workers: match every queue to a consumer. Compare API and tool authorization and dispatch semantics.
B14 C | SC04 | Callbacks: verify provider origin and bind the event to the tenant's authorized account. Reject conflicting metadata and duplicates.
B15 H | SC07 | AI: proposed deal changes and follow-ups remain inert without validated terms, human decision and fresh authority.
B16 H | SC06 | Realtime: verify credential-free URLs, heartbeat compatibility, bounded slow clients and immediate revocation on reconnect or live subscription.
B17 H | SC06 | Inbox: reconcile history, expired windows, draft conflicts and channel restrictions. Missing data must not appear as sample content.
B18 H | SC01 SC08 | API: inventory all routes and error paths. Verify correlation, neutral errors and bounded admissions before and after identity.
B19 H | SC08 | Media: resume from durable verified offsets. Confirm private quarantine, destination checks, bounded streams and safe failures.
B20 C | SC07 | Tools: enforce each operation's scope server-side. Deny unapproved effects even when descriptions or annotations imply approval.
B21 H | SC02 | Architecture: reconcile membership, pause state, provider types and status transitions across contracts, database and runtime.
B22 H | SC09 | Finance: version rates and limits, reconcile actual usage and prove explicit quota and upload failure without truncation.

**Traceability delta:** REQ-UI-001 and REQ-DASH-001 → [AD-01](KNOWN-ISSUES.md#step-ad-qa08-return), QA08 open. REQ-AUTH-001 / REQ-TEN-001 / REQ-PRIV-001 → [identity review](../tests/security/README.md#step-ad-reviewer-worksheet). REQ-OPS-001 / REQ-PAY-001 → [operational thresholds](PLAN.md#step-ad-budget-decisions). Retain all 21 requirement IDs; the [Step X comparison](PLAN.md#product-coverage) is not a new acceptance count.

**C47 · [AC correction checks](../tests/security/README.md#step-ac-correction-checks).** REQ-PAY-001 / REQ-CRM-001 / REQ-AUTH-001 / REQ-PRIV-001 → subscription-aware forms and preserved contact and safety operations. REQ-DASH-001 / REQ-UI-001 → pending counts, readback interruption, retry and duplicate-write checks. [Local disposition](KNOWN-ISSUES.md#step-ab-returns); no new server privilege or independent sign-off.

**C46 · [AB journey](../tests/security/README.md#step-ab-integrated-verification).** REQ-AUTH-001 / REQ-TEN-001 → access narrowing and fresh re-entry. REQ-CRM-001 / REQ-DASH-001 → assigned quote, completed history, one closed win and scoped aggregates. REQ-PAY-001 → separate simulated subscription renewal, grace and cure. REQ-UI-001 → saved-view readback and [returns](KNOWN-ISSUES.md#step-ab-returns). REQ-OPS-001 / REQ-HIST-001 → [audit limits](PHASE-1.md#step-ab-integrated-phase-1-audit) and paired histories. No independent acceptance.

**C45 · [AA verification](../tests/security/README.md#step-aa-workspace-verification):** REQ-AUTH-001 / REQ-TEN-001 / REQ-PRIV-001 → assignment scope, removal, masking and cross-account denial. REQ-CRM-001 / REQ-UI-001 → owner settings, work stages, follow-ups, scoped saved views and responsive journey. REQ-PAY-001 → usage display and term restrictions only. Local evidence, not independent acceptance.

**C44 · [Step Z local cases](../tests/security/README.md#step-z-integration-verification)** add bounded executable evidence for the C43 mapping below. SA-11 and SA-17 now reach new synthetic owner membership, not live provisioning. Y15 positive transfer, scheduled cancellation and independent verification remain open.

**C43 · Proposed [Step Y contract](TECH-SPEC-2026-2031.md#step-y-authentication-and-subscription-handoff) → [acceptance cases](../tests/security/README.md#step-y-acceptance-cases).** REQ-AUTH-001 / REQ-TEN-001: Y01–06, Y08–09, Y13, Y15. REQ-PAY-001 / REQ-OPS-001: Y04–07, Y10–16. REQ-CRM-001 / REQ-PRIV-001 / REQ-UI-001: Y02, Y05, Y08–11, Y13–15. Covers the handoff portions of SA-01/02/03/04/06/07/08/11/16/17 only. No implementation or acceptance status changes.

**C42 · Current audit:** [21 primary outcomes and 32 screen dispositions](PLAN.md#product-coverage) · [18 Super Admin gaps](PLAN.md#super-admin-audit). Owner approval of W does not close any independent verification row. Earlier entries below describe their respective checkpoints.

Source: [product](MASTER-PRODUCT-SPEC.md) and [features](FEATURE-REGISTRY.md). B numbers are local [blockers](security/BLOCKERS.md); G numbers are [journey criteria](security/REFERENCE-REVIEW.md), not execution gates. **Local P1:** partial REQ-AUTH-001, REQ-TEN-001, REQ-DASH-001 (access events only), REQ-OPS-001 and workspace UI evidence, locations and limitations in [handoff](PHASE-1.md). C11 [local retests](PHASE-1.md#local-remediation-c11) cover A01–02 (REQ-TEN-001), A03–06 (REQ-UI-001), verified login (REQ-AUTH-001) and seven-day counts (REQ-DASH-001). [C12](PHASE-1.md#pre-infrastructure-readiness-review) reopened A06 for compact navigation. [C13](PHASE-1.md#step-a-local-readiness) corrected it locally; manual REQ-UI-001 evidence remains incomplete. [C15](STEP-C.md) adds synthetic identity, loopback TLS, managed schema, readiness and offline bundle evidence for REQ-AUTH-001, REQ-TEN-001, REQ-OPS-001 and REQ-HIST-001. [Step D](PHASE-1.md#step-d-free-plan-release-review) reproduced C15 and records free-tier release blockers D01–05. Provider acceptance remains unverified. Other product requirements are proposed and unverified. [Step E](PHASE-1.md#step-e-free-tier-runtime-and-local-remediation) adds local live-decision, admission, quota, interruption and managed recovery evidence for these controls. [Step F](PHASE-1.md#step-f-functional-completion-and-local-qa) adds partial REQ-CRM-001, REQ-DASH-001, REQ-TEN-001, REQ-OPS-001 and REQ-UI-001 evidence. [Step G](PHASE-1.md#step-g-remaining-product-functionality) adds partial REQ-CRM-001, REQ-DASH-001, REQ-PRIV-001, REQ-TEN-001, REQ-OPS-001, REQ-PAY-001 and REQ-UI-001 evidence; no real settlement, outreach or deletion assurance. [Step H](PHASE-1.md#step-h-final-product-audit-and-acceptance-preparation) maps the P1 screen gaps and adds local role, recovery, export interruption and focus evidence for REQ-TEN-001, REQ-CRM-001, REQ-OPS-001, REQ-PRIV-001 and REQ-UI-001. [Step I](PHASE-1.md#step-i-product-gap-closure-and-ui-completion) extends local REQ-DASH-001, REQ-CRM-001, REQ-AUTH-001, REQ-TEN-001, REQ-BRAND-001, REQ-PAY-001, REQ-OPS-001 and REQ-UI-001 evidence. [Step J](PHASE-1.md#step-j-independent-verification-and-final-acceptance-review) reconciles all 21 rows at C21 with tests and missing proof. Use the [screen workbook](../tests/security/README.md#step-j-screen-workbook) for independent decisions. [Step K](PHASE-1.md#step-k-durable-event-infrastructure-and-reliability-completion) adds local stage-work evidence for REQ-CRM-001, REQ-TEN-001, REQ-PRIV-001 and REQ-OPS-001, not provider REQ-INBOX-002 acceptance. [Step L](PHASE-1.md#step-l-performance-accessibility-and-operational-readiness) adds local REQ-TEN-001, REQ-CRM-001, REQ-UI-001 and REQ-OPS-001 evidence for concurrent projections, QA08 samples and QA15 drills. [Step M](PHASE-1.md#step-m-final-scope-reconciliation-and-acceptance-closure) reconciles all 21 requirements for C25, including V02 keyboard access and browser role isolation. Owner review pending; release blocked. Owners and phases follow the feature and control registers. Evidence described below is required for closure, not implied by partial checks.

Requirement | Feature / conditions | Observable acceptance and recovery proof
---|---|---
REQ-AUTH-001 | F00 B04/18 | Only current verified identity and action rights permit access; removal closes streams and pending work
REQ-TEN-001 | F00 B05–07/21 | Two-tenant, six-role outcomes agree across relations, views, caches and storage including pooled reuse
REQ-DASH-001 | F01 G02/05 | Scoped metrics match verified event counts; unavailable provider is not zero or a successful reply
REQ-META-001 | F02 B01/09/14 | Only verified account linkage survives reload; cancellation leaves no connection; echoes do not create new requests
REQ-INBOX-001 | F02 B08/11 | Human takeover remains after restart until explicit resume; expiry preserves draft and blocks ineligible dispatch
REQ-INBOX-002 | F02 B12/13/16/17 | History, reconnect and retries yield one visible logical message; distinct status updates remain visible
REQ-CRM-001 | F03 G01/04/05/06 | Two distinct enquiries survive a retry; structured fields intact, owner visible, authorized result beyond first page found
REQ-VISIT-001 | F03 B03/10/15 G09/11/12 | Suggestion, booking and notification remain separate; only verified event confirms time and zone
REQ-AI-001 | F04 B08/15/20 | Withdrawn source no longer retrieved; unsupported claim escalates; no model-authorized effect
REQ-AI-002 | F04 B20 | Unreviewed skill cannot promote; rollback restores prior version without restoring grants
REQ-FLOW-001 | F05 B12/13/20 | Invalid graphs blocked, dry run has no effects, policy change pauses pending run
REQ-SOC-001 | F06 B03/10/19/22 | Interrupted upload reconciles before retry; channel, audience, schedule and spend require approval
REQ-SHOP-001 | F07 B12/14 | Mapped shop order follows verified event; checkout return alone cannot settle funds
REQ-TOOL-001 | F08 B04/18/20 | Read-only grant cannot write; tool or payload change invalidates approval and revoked key loses access
REQ-BRAND-001 | F09 B04/09 | No custom host activation before ownership and TLS proof; loss of verification falls back safely
REQ-PRIV-001 | F09 G08/10 | Withdrawal suppresses pending marketing; lifecycle receipt explains deletion or lawful hold
REQ-CAST-001 | F10 B01/11/22 | Final eligibility removes opt-outs, additions require new approval, quota or cap stops dispatch
REQ-PAY-001 | F11 B12/14/22 | Duplicate receipts create one balanced settlement; parallel reservations respect available funds and cap
REQ-OPS-001 | F12 B04/05 | [Step N](PHASE-1.md#step-n-secure-platform-operator-interface-and-v25-completion) tests visible expiry on synthetic queue metadata only; restricted restore reconciles revocations, pause and money before reopening
REQ-UI-001 | F13 G03/07 B16/17 | Keyboard and mobile recovery preserve context safely without auto-send or cross-workspace data
REQ-HIST-001 | Governance · A/C/H | Both old byte sequences remain exact prefixes; corrections use new dated entries. [0D](../governance/README.md) checks the initial prefixes, sequence and paired dates; use a trusted Git base for later history and independently review every addition

**Update per changed row:** record decision and date, implementation path and revision, evidence reference and environment, observed outcome and gate status, reviewer, remaining limitation and release target. Split partial delivery into linked child IDs. Do not delete retired IDs. A changed dependency reopens affected evidence; use the [packet](../agents/templates/WORK-PACKET.md) to track it.

## Super Admin delivery matrix

**C41 · [Integrated local checks](../tests/security/README.md#step-w-integration-verification)** join SA-01/02/03/04/05/06/07/09/11/15/16/17/18 using the same service account and separate authenticated contexts. Existing local checks remain the evidence for flags, reseller terms, usage, templates and notices. See [outstanding review by requirement](PHASE-1.md#remaining-scope-and-production-readiness). No row receives independent acceptance from automation.

**C40 · [Package 5 local checks](../tests/security/README.md#step-v-analytics-verification)** exercise SA-18 using commercial fixtures, ledger reconciliation, subscriber filters, support and staff denial, clock-bound history and missing data. Not evidence of audited financial statements or independent acceptance.

**C39 · [Package 4 local checks](../tests/security/README.md#step-u-billing-verification)** exercise SA-04/11/12/16/17 and the SA-03 coupon boundary. Proves local behavior only, not customer onboarding, external event authenticity, tax compliance, bank reconciliation or independent approval.

**C38 · [Package 3 local checks](../tests/security/README.md#step-t-support-verification)** exercise SA-05/06/07/15 on a selected synthetic member setting. No production identity switching, whole-tenant restore, paid ledger reconciliation or independent approval is implied.

**C37 · [Package 2 local checks](../tests/security/README.md#step-s-business-verification)** cover service metadata for SA-02/03/08/10/13/14. Coupon management is not proof of SA-04/16/17 billing. No tenant control bridge, real notice delivery or independent acceptance.

**C36 · [Local Package 1 evidence](../tests/security/README.md#step-r-platform-verification)** covers the isolated subset of SA-01/06/07/09, not production identity, private access or the commercial roadmap. [Coupon acceptance](PLAN.md#coupon-review-example) remains planned.

**C34 · Approved requirements, independent evidence pending for every row.** These are delivery slices of the existing register, not 18 completed features. Source: [AD-29](ARCHITECTURE-DECISIONS.md) and the [approved plan](PLAN.md#approved-capabilities). See [acceptance scenarios](../tests/security/README.md#hybrid-authority-acceptance). Priority follows the approved proposal; dependencies in the roadmap govern build order.

Slice | Priority | Feature and parent requirement | Required proof
---|---|---|---
SA-01 | Critical | F00 F12 · REQ-AUTH-001 | Portal and workspace sessions cannot substitute for one another.
SA-02 | Critical | F12 · REQ-OPS-001 | Confirm target, protect last owner, revoke on suspension, honor retention on deletion.
SA-03 | Critical | F09 F12 · REQ-TEN-001 | Plan and pricing previews match effective access; no membership changes. Only Super Admin may issue, revoke or permanently delete a revoked workspace percentage coupon. No removal of ledger or audit evidence.
SA-04 | Critical | F11 · REQ-PAY-001 | Subscription payout routes to platform merchant, never the subscriber's commerce ledger. Exclude waived fees from receipts.
SA-05 | Critical | F00 F12 · REQ-AUTH-001 REQ-PRIV-001 | Ticket and incident paths are bounded; preview cannot write; every edit retains true attribution.
SA-06 | Critical | F00 F03 · REQ-TEN-001 REQ-CRM-001 | Owner works independently; two workspaces remain isolated across all projections.
SA-07 | Critical | F12 F13 · REQ-OPS-001 REQ-UI-001 | Step-up, banner, expiry, exit, owner history and protected logs agree.
SA-08 | High | F12 · REQ-OPS-001 | Flag rollout and rollback affect exactly the selected cohort.
SA-09 | High | F00 F12 · REQ-AUTH-001 | Staff cannot escalate or reuse revoked scopes.
SA-10 | Medium | F09 F12 · REQ-BRAND-001 REQ-TEN-001 | Reseller sees only assigned accounts; unlinking takes effect immediately.
SA-11 | High | F12 · REQ-OPS-001 | Duplicate provisioning produces one workspace; interrupted setup remains closed.
SA-12 | High | F11 · REQ-PAY-001 | Meter samples deduplicate and match the correct workspace and rate period.
SA-13 | High | F09 · REQ-BRAND-001 | Template rollback preserves local overrides and excludes private values.
SA-14 | Medium | F12 F13 · REQ-UI-001 | Targeted notices expire and retract without leaking across audiences.
SA-15 | High | F12 · REQ-OPS-001 REQ-PRIV-001 | Isolated restore honors legal holds, current revocations and payment reconciliation.
SA-16 | Critical | F11 · REQ-PAY-001 | Duplicate receipts, reversals and discrepancies reconcile without silent loss. Match each discount to its invoice line once.
SA-17 | High | F11 F12 · REQ-PAY-001 REQ-OPS-001 | Grace, suspension, recovery and cancellation follow effective contract dates. Check one invoice, fixed cycles and ongoing until revoked, each through 100%, then return to normal price.
SA-18 | High | F01 F12 · REQ-DASH-001 | Metrics reconcile to known fixtures, without exposing customer records.
