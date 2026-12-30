# OmniFlow delivery plan

**C57 · [Step AM](PHASE-1.md#step-am-sustained-local-validation).** Three fresh local baseline runs and a separate concurrency ramp inform QA15. Peak, p99 and continuity criteria still require owner and independent review.

**C56 · [Step AL](PHASE-1.md#step-al-performance-and-recovery).** Short local pilots and a worker interruption drill inform QA15. Agree peak mix, burst limits, tail criteria and recovery review before independent acceptance testing. No budget approval implied.

**C55 · [Step AK](PHASE-1.md#step-ak-device-and-keyboard-access).** Local keyboard, safe-area and offline recovery changes. [QA08 evidence](../tests/security/README.md#step-ak-device-regression) covers one engine and emulated devices only. Physical and independent review remains open.

**C54 · [Step AJ](PHASE-1.md#step-aj-crm-workflow).** Local returning-contact, pipeline and follow-up improvements. The [read count comparison](../tests/security/README.md#step-aj-crm-regression) is not a capacity or latency result. QA08 and QA15 remain open.

**C53 · [Step AI](PHASE-1.md#step-ai-local-account-access).** Local onboarding, membership selection, sign-out before switching and recovery rehearsal. Independent identity and device review remains open. No hosted identity authority.

**C52 · [Step AH](PHASE-1.md#step-ah-workspace-pwa).** F13 now includes local install metadata, public-only offline launch and deferred updates. Review the [physical-device checks](../tests/security/README.md#step-ah-pwa-verification) before accepting installability. Earlier gaps below are historical. Phase 2 remains locked.

**C49 · [Step AE audit](PHASE-1.md#step-ae-project-audit).** Step 2 below: AD-01 corrected and retested locally. Confirm scope and evidence custody with the owner before independent review. Do not expand features or treat this result as approval of the operating budgets.

## Step AD closure plan

**C48 · Step AC approved; no Phase 1 exit.** This is the current work order proposed for review, not authorization to implement or deploy. [Acceptance packet](PHASE-1.md#step-ad-independent-acceptance-packet) · [Private review worksheet](../tests/security/README.md#step-ad-reviewer-worksheet). The Step X inventory below remains a historical comparison.

Order | Who acts and what is needed | Evidence to move on
---|---|---
1 · Scope and custody | Owner + maintainer: select local boundaries for all 13 screens, record exclusions, nominate reviewers and confirm a private reporting route. | Named accountable parties, complete checkout and artifact references, access-controlled record and explicit scope decisions. Missing provenance stops review.
2 · Correct and freeze | UI engineering, **separate authorization required**: resolve [AD-01](KNOWN-ISSUES.md#step-ad-qa08-return) across dashboard states without weakening privacy, grace restrictions or save feedback. | Every applicable target at least 48 × 48 CSS px without clipping. Repeat AC journeys and geometry; produce a new reviewed inventory and package hashes. Reopen affected evidence on any drift.
3 · Independent acceptance work | Product, accessibility, identity, security, privacy and finance reviewers: run the worksheet on the frozen correction. Operations prepares agreed budgets in parallel. | Positive and stop cases for each retained screen, all role boundaries, and disposition of every [security condition](REQUIREMENT-TRACEABILITY.md#step-ad-security-evidence-map). No untested row marked passed.
4 · Operational proof | Operations + independent witness: after explicit test authority and budget approval, measure the real route mix and isolated failure/recovery cases. | Signed measurements and reconciled restoration, or RETURN with remediation and retest owner. A quarantine drill alone cannot pass.
5 · Decide | Independent decision owner: inspect evidence, exceptions, exclusions and retests. | Record RETURN or ACCEPT LOCAL MILESTONE privately for the exact candidate. GATE-19 requires independent review. Acceptance neither authorizes deployment under GATE-20 nor unlocks Phase 2.

### Step AD budget decisions

**Proposals, not service commitments.** Preserve stricter controls. Start from the [original proposed budgets](PHASE-1.md#proposed-acceptance-budgets); never select limits after seeing results. Record approver, date, target environment and every missing value before the run.

- **Workload:** two isolated workspaces with 100 contacts and 500 enquiries each, six roles and 80:20 skew. Four clients at two total requests/s, 80% list/search, 10% workspace and 10% manual writes. One minute warm-up, ten measured minutes, three fresh runs. Define the dashboard queue share, realistic peak concurrency, burst rate and duration, worker volume and noisy-neighbor mix separately; the baseline is not peak capacity.
- **Service:** proposed per-run p95 reads ≤300 ms, writes ≤600 ms, unexpected errors/timeouts <1% of offers including unexpected throttling. Agree p99 and burst thresholds separately. Record per-route samples, body-complete latency, pool wait, offered versus completed rate, expected denials and recovery. Proposed pressure recovery ≤60 s, worker queue p95 age ≤30 s and drain ≤5 min after restart. The [old pilot](PHASE-1.md#step-o-independent-acceptance-and-final-readiness) was shorter and predates activation. Do not raise connection limits to manufacture a pass.
- **Continuity:** proposed core RPO ≤15 min from the last recoverable commit to incident, RTO ≤4 h from incident to independently verified safe service. Set separate objectives for objects, keys, billing and audit. Restore into isolation with writes and delivery blocked; compare binding generations, session invalidation, role removals, holds, consent, deletions, jobs, balances and uncertain receipts. Reconcile every divergence. Require two people to authorize reopening; a timer alone cannot reopen.
- **Hard stops:** foreign data, continued revoked access, private data after lock, duplicate committed effects, unexplained money differences or missing required audit evidence override timing. Stop, preserve restricted evidence, contain and return to the responsible owner. Set monthly INR caps, alerts, support staffing and rollback triggers using the [cost worksheet](#capacity-and-operating-costs); no purchase approved.

### Private deployment prerequisites

**Not a deployment design approval.** Architecture must choose a commercially eligible private target, region, tenancy model, data residency and support boundary. Isolate customer UI/API, workers and platform/operator identities and origins. Inventory ingress, authenticated routes, restricted database roles, session fences, queue consumers and outbound allowlists. Require private storage, quarantine, recoverable key custody, rotation, secret-free logs, monitoring and a tested incident escalation path. No Hobby commercial target.

**Implementation gaps before real use:** replace fixture proofs with approved issuer enrollment, passkey-first MFA, verified invitations, independent loss recovery and account selection. Prove the [binding contract](TECH-SPEC-2026-2031.md#binding-and-provisioning-protocol) under expiry, downgrade, transfer, repair and rollback; fence outstanding work. Do not append disposable 019/020 to managed-v9 or promote the synthetic issuer. A production path needs separately reviewed migrations, backup verification, rollback rehearsal and service separation. A hosted launch also needs legal, privacy, processor, support and financial approvals, including cancellation timing, reconciliation and settlement responsibilities.

**Excluded unless separately authorized and verified:** public signup, real customers, external identity or notifications, live payment collection, unrestricted operator access, reseller delegation, custom-domain publication, private offline drafts, usable integration keys and outbound webhooks. No connected inbox, broadcasts, AI, workflow automation, voice, social, visits or commerce. For the 18 [operator outcomes](#super-admin-audit), SA-11/17 now have a local synthetic binding and renewal exercise, not a production service; retain all independent review requirements. Apply the [release checklist](#production-readiness-checklist) again for any actual target.

**C47 · [Step AC](PHASE-1.md#step-ac-corrective-implementation)** corrects both Step AB UX returns locally. Review renewal restrictions and dashboard recovery against the [new checks](../tests/security/README.md#step-ac-correction-checks). Independent Phase 1 acceptance remains outstanding. No release or next-phase grant.

**C46 · [Step AB integrated audit](PHASE-1.md#step-ab-integrated-phase-1-audit).** The owner approved AA. The same assigned enquiry now has local evidence through completion, won reporting, renewal failure and fresh re-entry. [Two UX returns](KNOWN-ISSUES.md#step-ab-returns) before acceptance. The Step X comparison below is historical. No authorization for remediation, hosted work or Phase 2.

**C45 · [Step AA](PHASE-1.md#step-aa-business-dashboard-and-employee-workspace)** adds local evidence for roadmap priority 2 in the activated profile. Review owner controls, linked-team scope, assigned work, typed templates and menu pinning. No public installability, agency delegation, channel or release claim. Independent acceptance remains separate.

**C44 · [Step Z local activation](PHASE-1.md#step-z-local-workspace-provisioning).** Step X below is the pre-integration audit. The owner has approved Step Y decisions Y1–Y4. One disposable profile now connects a simulated subscription to verified local CRM membership. Review the [remaining gaps](../tests/security/README.md#step-z-integration-verification) before further work. No live connection, release or phase change.

**Step X · Product gap audit and development roadmap**

## Step X decision brief

**C42/H42 · Documentation only · Step W approved · Phase 1 local only · NO-GO for production.**

OmniFlow can demonstrate a manager capturing an enquiry, a salesperson advancing an assigned deal and a Super Admin reconciling a simulated subscription. **It cannot yet take a real customer message from a connected account through an authorized human reply.** The five Super Admin packages are useful local work, not the entire conversational CRM.

**Recommendation:** After settling sign-in and recovery, prove that one subscribed service account controls exactly one intended CRM workspace, without granting anyone membership. Keep real sign-in, payments and channels disconnected. After independent Phase 1 acceptance, the first customer-facing milestone should be **one verified inbound message → one assigned enquiry → one human reply with a receipt**. Do not start with campaigns, AI or a multi-provider rollout.

[Product coverage](#product-coverage) · [Owner and team](#owner-and-employee-experience) · [Super Admin](#super-admin-audit) · [Roadmap](#prioritized-delivery-sequence) · [Capacity and cost](#capacity-and-operating-costs) · [Release checklist](#production-readiness-checklist) · [Existing approved decisions](#approved-saas-hierarchy)

### What the evidence supports

Inventory | Finding | What it does not mean
---|---|---
[14 features](FEATURE-REGISTRY.md) | 8 have some local behavior, including simulated controls. 6 have no working end-user module: F02, F04, F05, F06, F07, F10. | Not a percentage complete. The missing inbox is central to the product.
[21 requirements](REQUIREMENT-TRACEABILITY.md) | 11 have bounded evidence, including history governance. 10 lack their principal outcome. Each ID appears once in the primary mapping below. | No requirement is signed off by this audit.
[32 design boards](design/SCREENS.csv) | 13 Phase 1 surfaces have local implementations or substitutes. The other 19 are design targets: 10 in Phase 2, 2 in Phase 3, 7 in Phase 4. | A screen, preview or simulated button is not a delivered service. 0 of 13 independently accepted.
[18 Super Admin outcomes](#super-admin-audit) | Five packages implemented and exercised locally; all 18 still need independent disposition. | Not a deployed operator service or permission to open private workspaces.
[22 stop-ship entries](security/BLOCKERS.md) | All remain open. Some concern deliberately absent future capabilities. | These are required controls, **not** 22 newly discovered defects.

**Audit basis.** Reviewed the 145-path Step W working inventory `d8aa6e2059f7266d5b04a0cedc419c8b2e6442f51fd78e4b84b1a8d9b6f805b1`, including files outside the README-only base commit. Compared the [product journey](MASTER-PRODUCT-SPEC.md), [design transitions](SCREEN-AND-JOURNEY-INVENTORY.md), application entry points, migrations, worker handlers, packaging and local tests. [Step W](PHASE-1.md#step-w-integrated-super-admin-qa) previously passed 113 local, 22 compatibility, 13 governance and 8 package checks. These are **prior automated results**, not new runtime tests or human acceptance. No hosted environment, external provider, commercial quote or legal eligibility was verified here. Missing means no working route through this checkout, not a claim about an external system.

### Where the customer journey stops

1. **Start a business.** [Setup](../apps/web/src/main.tsx) can save a draft in the tab. The [API](../services/api/foundation.py) separately provisions a workspace or accepts an invitation using a trusted assertion. A completed draft is neither a verified identity nor an activated subscription.
2. **Apply the contract.** The [platform catalog](../ops/portal_api.py) accepts up to 100,000,000 contacts on a plan. The [CRM policy tool](../ops/console.py) supports Starter up to 100 or Team up to 1,000. The [billing simulation](../supabase/migrations/016_billing.sql) records an invitation reference, not a CRM account. A plan name, email or matching label is not a safe link. Reject unmapped limits rather than silently clipping them.
3. **Acquire a lead.** An authorized manager can [submit an enquiry](../services/api/access.py) or the owner can [import contacts](../services/api/product.py). Neither path authenticates a WhatsApp sender, creates a conversation thread, captures channel consent or schedules a reply. A contact can have multiple genuine enquiries.
4. **Follow up.** The [worker](../services/workers/local.py) has two handlers. Its `inbox.v1` projects [created, qualified and closed enquiry events](../supabase/migrations/006_events.sql), not messages. Assignment and stage history exist; a delivered reply, a booked slot and a won deal are separate facts. Today only the CRM part is demonstrated.
5. **Collect and measure.** The platform can simulate a renewal, payout and refund. A workspace wallet, platform SaaS settlement, customer order payment and reseller commission are four distinct accounting concerns. None is evidence of the others. Real collection, booking, channel response time and operating profit are unavailable.

## Product coverage

**Local** = functioning only within the tested scope. **Partial** = useful subset without the complete journey. **Simulation** = real local logic with synthetic identities, clocks, sinks or receipts. **Missing** = specification or design without the required implementation. **Blocked** = implementation or activation depends on a decision or evidence. Independent verification is pending throughout. Phase numbers indicate earliest eligibility, not authorization.

### Local and partial outcomes

Feature and primary requirement | What works locally | Gap and acceptance test
---|---|---
F00 · REQ-AUTH-001 | [Session exchange](../services/api/foundation.py), [passkeys, invitations and revocation](../services/api/access.py). Synthetic issuer and virtual device tests. | **Partial.** Real issuer enrollment, passkey and authenticator recovery, lost device and origin policy. Prove that a replaced device and stale session cannot reopen data.
F00 · REQ-TEN-001 | [Six-role, two-workspace checks](../tests/security/test_access.py), scoped records, membership revisions and worker checks. | **Partial.** Bind platform restrictions to the intended tenant. Revoke across API, jobs, caches, storage and future realtime; repeat with the same person and reference in two workspaces.
F01 · REQ-DASH-001 | [Workspace intake](../apps/web/src/Console.tsx), access activity and [separate platform analytics](../ops/reporting.py). | **Partial.** No live queue age, genuine first response, handoff or booking measures. Reconcile each tile to permitted source records; disconnected metrics must say unavailable.
F03 · REQ-CRM-001 | [Enquiries](../apps/web/src/Enquiries.tsx), [contacts and deals](../apps/web/src/Product.tsx), assignment, search, revisions and bounded transfers. | **Partial.** Configurable pipeline, channel identity, typed field definitions, follow-up ownership, tasks and reminders need decisions or work. Prove separate intents, replay safety, search beyond page one and no silent field loss.
F08 · REQ-TOOL-001 | [Developer console](../apps/web/src/Console.tsx) simulates key metadata, expiry, removal and fixed webhook results. | **Simulation.** No usable issued credentials, external delivery or MCP server. Require scoped issuance, custody, rotation, revocation, destination checks and a denial test for changed effect or scope.
F09 · REQ-BRAND-001 | [Workspace profile, accent](../apps/web/src/main.tsx), alias and subaccount drafts; [partner assignment](../ops/portal/business.js). | **Partial.** No delegated reseller portal, verified DNS, TLS or branded login. Verify ownership before activation and safe fallback on proof loss. Unlink must end delegated access.
F09 · REQ-PRIV-001 | [Contact controls](../services/api/product.py) include evidence reference, withdrawal, restriction, selected export and hold-aware redaction. | **Partial.** Purpose-specific source evidence, processor obligations, suppression at dispatch and later deletion across indexes, files and backups remain open. Test withdrawal during pending work and hold during restore.
F11 · REQ-PAY-001 | [Internal wallet](../supabase/migrations/004_product.sql) and [simulated merchant ledger](../supabase/migrations/016_billing.sql) are separate. | **Local + simulation.** Require approved rates, reservation caps, signed external events, provider and bank matching, refund and dispute handling. Duplicate or delayed delivery must not create another charge.
F12 · REQ-OPS-001 | [Queue triage](../ops/console.py), [V25 diagnostics](../ops/cases.py) and the separate [platform rehearsal](../ops/portal_api.py). | **Partial.** No staffed operations, external audit custody or full recovery. Independently restore a selected tenant, preserve revocations and reconcile financial state before reopening.
F13 · REQ-UI-001 | [Responsive shell](../apps/web/src/main.tsx), permitted destination search, offline lock and verified re-entry. | **Partial.** Not a complete installable PWA, searchable record universe or private offline store. Test keyboard, touch, zoom and reconnection with no stale data or silent resend.
Governance · REQ-HIST-001 | [Checks](../governance/README.md) inventory the working tree and protect registered ledger prefixes. | **Local.** Independently review the exact inventory, both append-only histories and release artifacts. Local checks do not establish hosted enforcement.

### Missing end-user outcomes

Feature and primary requirement | Missing capability | First useful proof before enabling it
---|---|---
F02 · REQ-META-001 | Official Meta account connection, WhatsApp Embedded Signup, Coexistence eligibility and optional history consent. | Cancel without linking; verify account ownership and scopes server-side; disconnect revokes grants. Reject a foreign callback and classify an echo without creating an enquiry.
F02 · REQ-INBOX-001 | Shared threads, assignments, human takeover, channel window and eligible reply composer. | One agent takes over, restart preserves the pause, another actor cannot double-send, and an expired window blocks free-form replies without losing the draft.
F02 · REQ-INBOX-002 | Ordered history, realtime projection, reconnect, delivery status and retry. | Reorder and duplicate events, lose connectivity after submission, then reconnect. Show one message with correct status; close access on revocation.
F10 · REQ-CAST-001 | Template management, audience selection, campaigns, scheduling, suppression and spending controls. | Freeze a reviewed audience and quote. Remove late opt-outs; added recipients require fresh review. Stop at quota or cap. No bulk sends as the first channel test.
F04 · REQ-AI-001 | AI specialists, routing, approved knowledge retrieval and cited drafts. | Use permitted sources only, remove withdrawn evidence, abstain on uncertainty, respect takeover and escalate to a human. No autonomous external effects.
F04 · REQ-AI-002 | Versioned skill evaluation, promotion, rollback and oversight. | A failed evaluation blocks promotion. A rollback restores a prior model or skill version, not revoked data permissions.
F05 · REQ-FLOW-001 | Visual and list-based workflow builder, validated nodes, waits, retries and error paths. | Reject invalid graphs, dry-run without side effects and stop a pending step after authority changes. Require a versioned receipt for each effect.
F03 · REQ-VISIT-001 | Calendar linking, slot conflicts, appointment confirmation, rescheduling and cancellation. | Two users compete for one slot; only a verified provider receipt confirms booking. Show both time zones and track notification separately. A pipeline timeline is not a calendar.
F06 · REQ-SOC-001 | Social calendar, approved uploads, comments, publishing and click-to-WhatsApp ads. | Resume an interrupted upload without duplication. Confirm the intended account and audience. Drafting, publishing and activating spend require distinct decisions.
F07 · REQ-SHOP-001 | Store connection, catalog sync, orders, hosted checkout and customer receipts. | Replay a signed order event, reject a mismatched shop and show a browser redirect as pending. Never credit a SaaS subscription or internal wallet from a store payment.

**Coverage that needs explicit work even without a dedicated requirement ID:** website forms and chat need separate scope, abuse controls, consent and tenant-bound mappings. Messenger, Instagram DMs and comments require separate account, permission and policy evidence even after WhatsApp works. Voice needs lawful consent, call windows, rate caps, recording policy, transcript access and no redial on uncertain outcomes. Email needs verified sender identity, threading, bounce handling and suppression. Track these under the [ingestion roadmap](#owner-customization-and-ingestion-roadmap), F02/F04/F06 and privacy controls; do not infer delivery from a shared channel label.

### Owner and employee experience

[Current role evidence](../tests/security/test_access.py) is narrower than the target rights in the minimum-rights table below. Test dashboard counts, lists, detail, exports and background work separately, not just menu visibility.

Role | Observed local experience | Most important missing journey
---|---|---
Business owner | Workspace activity, 1/7/30-day UTC intake filters, pipeline, team, supported roles, appearance, visibility, internal wallet and direct Team-plan CSV/JSON exports of consented contacts. | Complete verified setup, assign granular rights, see effective plan limits and actual subscription invoices. Do not introduce a second approver for routine owner actions.
Administrator | Manager CRM and team operations, limited invitations and developer history. | Operational queues with explicit delegation. No self-promotion, owner transfer, billing authority or spend increase.
Supervisor | Intake and cases linked to assigned agents; scoped deal visibility. | Team workload, escalation and confirmed handoff within current assignments only.
Sales agent | Assigned enquiries and permitted stage changes; no manager contact directory. | A personal work queue, next action, scoped conversation and appointment follow-up. Avoid granting bulk export or global contact access.
Content manager | Identity and permitted shell; no sales pipeline in the tested role matrix. | Draft content and templates without private sales data, audience export or independent publishing authority.
Read-only member | Linked masked rows without deal detail or unmasked analytics. | Safe filters and summaries that preserve masking after drill-down, reassignment and reconnect.

**CRM limits.** The local [product API](../services/api/product.py) permits up to five custom key/value entries per contact and batches of 1–10 references or rows. An import of reference and label is not automatic channel acquisition. Enquiry stages are New, Qualified and Closed; deal transitions are separate. List, Kanban and creation timeline do not implement arbitrary stages, Gantt dependencies, sales sequences or calendar bookings. Prioritize the next-action workflow over adding more dashboard cards.

**Design reconciliation.** Use the [screen workbook](../tests/security/README.md#step-j-screen-workbook) with [Step N](PHASE-1.md#step-n-secure-platform-operator-interface-and-v25-completion), [Step P](PHASE-1.md#step-p-direct-owner-operations) and [Step W](PHASE-1.md#step-w-integrated-super-admin-qa) corrections. Historical statements that V25 is absent or that routine exports require another approver are superseded.

Phase | Frozen screen IDs | Review boundary
---|---|---
1 · 13 | V01 V02 V03 V04 V05 V12 V13 V14 V15 V24 V25 V26 V32 | Workspace reporting and CRM, security, developer simulations, internal budget, diagnostic simulator, draft setup and offline lock. Decide accept, revise or explicitly narrow each substitute.
2 · 10 | V06 V07 V08 V09 V10 V11 V16 V27 V28 V31 | Desktop and mobile inbox, window expiry, broadcast, official connection, review evidence, one-reply decision and quick compose.
3 · 2 | V21 V22 | AI draft review and workflow builder. No separate screen count for MCP or knowledge controls.
4 · 7 | V17 V18 V19 V20 V23 V29 V30 | Google permissions, YouTube, ads, orders, calendar and voice. Email and other channels still need their own journey decisions.

## Super Admin audit

The [approved capabilities](#approved-capabilities) remain the target. [R](PHASE-1.md#step-r-platform-trust-foundation), [S](PHASE-1.md#step-s-local-business-administration), [T](PHASE-1.md#step-t-isolated-support-and-recovery), [U](PHASE-1.md#step-u-simulated-subscription-billing), [V](PHASE-1.md#step-v-platform-analytics) and [W](PHASE-1.md#step-w-integrated-super-admin-qa) are the evidence trail. Q numbers refer to [portal design views](#portal-map-and-review-frames), not additional accepted CRM screens.

Outcome | Local disposition | Outstanding proof or implementation
---|---|---
SA-01 · Q01 | **Partial:** separate platform session, issuer, audience and one designated owner. | Trusted enrollment, real MFA recovery and independent session isolation tests. An operator must never acquire a CRM identity by signing in.
SA-02 · Q03/Q04 | **Partial:** catalog create, search, rename, transfer, suspension, reactivation and archive. | Bind to actual service rights, verify last-owner protection and retention. Archive is not restore or permanent tenant deletion; leave destructive controls off.
SA-03 · Q05/Q06 | **Local + simulation:** versioned plans, limits, module controls and exclusive percentage coupons. | Enforce mapped limits, add-ons and upgrades across consumers. Verify tax, expiry, provider cleanup and suppression after restore before real discounts.
SA-04 · Q08 | **Simulation:** isolated platform merchant, invoices, collections, fees and adjustments. | Verified merchant account, provider receipts, customer invoice visibility and separate accounting for subscriber commerce.
SA-05 · Q11/Q12 | **Simulation:** one mapped member display preference, read-only preview and separate confirmed repair. | No general impersonation or CRM administration. Approve each resource and action separately; prove immediate withdrawal across sessions.
SA-06 · Q03/Q12 | **Partial:** independent owner actions, six-role CRM tests and no inherited platform membership. | Test plan restrictions on real tenant paths, linked workspaces and concurrent updates without taking decisions away from the business owner.
SA-07 · Q14 | **Partial:** protected event history, true actor, reason, countdown, owner notices and incident review. | Searchable audit filters, external retention, alerting, delivery evidence and independent review. A simulated reviewer is not a human acceptance record.
SA-08 · Q09 | **Partial:** global, plan-version and workspace restrictions. | Versioned rollout and rollback across APIs, jobs and clients. Flags must not grant roles or make an unimplemented module usable.
SA-09 · Q10 | **Partial:** expiring staff permission, personal history, assigned incident review and revocation. | Bounded finance, support and technical roles with separation of duties. Never delegate ownership, private preview or coupon authority.
SA-10 · Q09 | **Partial:** partner metadata, branding, commission terms, assignments and unlink. | Assigned-only reseller access, branding proof, commission accounting and revocation. No implicit visibility into child contacts or messages.
SA-11 · Q07 | **Simulation:** one invitation identifier for an eligible subscription. | Idempotent tenant provisioning, verified invitation delivery, acceptance and retry. Interrupted creation must remain inaccessible.
SA-12 · Q08 | **Simulation:** five simulated usage categories with rate versions and reversals. | Collect authenticated, deduplicated units from actual workers. Reconcile late corrections, tenant limits and rate changes. A usage row does not prove a channel exists.
SA-13 · Q09 | **Partial:** versioned accent and layout defaults with pins. | Schema compatibility, override precedence and rollback on actual workspaces. No arbitrary executable configuration.
SA-14 · Q09 | **Partial:** scheduled notices, selected audiences, expiry and retraction. | Delivery, deduplication, read status and withdrawal on each eligible client. A scheduled row is not receipt by an employee.
SA-15 · Q13 | **Simulation:** one setting restored to quarantine with hold, contract and financial checks. | Full tenant backup, independent keys, off-site retrieval, replay controls and witnessed reopening. Never restore old grants, reusable deleted coupons or duplicate payouts.
SA-16 · Q08 | **Simulation:** signed local receipts, idempotency, disputes, mismatches and corrected payouts. | Independent signing boundary, durable retry workers, provider and bank matching, exception owner and evidence of daily close.
SA-17 · Q07 | **Simulation:** explicit trial and renewal clock, cancellation, grace, recovery and plan changes. | Scheduler, dunning, customer notices, proration rules and verified access changes at boundaries. No repeat trial on a retry.
SA-18 · Q02 | **Local reporting on simulations:** INR cohorts, current run rate, filtered directory, usage and contribution. | Independent finance reconciliation, measured costs, history completeness, scale and reporting policy. Estimated contribution is not profit.

**Evidence limits.** [Portal](../tests/security/test_portal.py), [support](../tests/security/test_support.py) and [billing and reporting](../tests/security/test_billing.py) tests cover discrete local paths. The [integrated review](REQUIREMENT-TRACEABILITY.md#super-admin-delivery-matrix) connects a subset, not every permission and feature combination. The older V25 rehearsal requires an owner ticket and two separate staff votes for timed diagnostic counters; it is not the private-access portal.

**Decisions to preserve.** Only the Super Admin chooses the workspace and authorizes a custom positive percentage through 100% for one invoice, fixed cycles or ongoing until revoked. No additional approver or redeemable code. Optional permanent deletion of a revoked definition preserves immutable invoices and audit evidence; settle unresolved effects and respect preservation holds first. A full fee waiver need not waive usage. Private access remains [Option C](#option-c-access-policy): bounded owner ticket or documented security/recovery incident, never a way to authorize billing.

## Prioritized delivery sequence

**Proposal, not new scope.** Start review now. Each subsequent build needs a bounded grant. For each phase, design against the [dependency map](DEPENDENCY-MAP.md), use isolated fixtures first and obtain an independent decision before moving on. The priorities below refine, not replace, the approved order. Roles are accountabilities to assign, not named reviewers.

Priority and phase | Work and accountable lead | Dependency and exit evidence
---|---|---
0 · Phase 1 decisions | Product + security: settle trusted sign-in, recovery, owner rights, effective plan limits and launch exclusions. QA: inventory every substitute. | [I01–I04, I08–I09](KNOWN-ISSUES.md). Record role and recovery matrix, 13 screen dispositions, unsupported plans, named reviewers and measurable budgets. No new product code in this decision.
1 · Phase 1 identity and provisioning | Identity + data: validate enrollment and revocation first, then bind account, workspace, owner invitation and contract revision. Keep separate sessions and authorities. | After 0. Demonstrate the two-workspace test below. Cover expired invites, duplicate trials, partial failure, downgrade, cancellation and restored state. Fail closed on an unknown binding.
2 · Phase 1 owner and employee workflows | Product + CRM: effective rights preview, scoped next actions, typed fields and configurable stages, menu preferences, safe public-shell installability. Define limits for white-label and reseller access. | After 1. Owner configures, supervisor assigns, salesperson follows up, reader stays masked. Remove the salesperson mid-task. Deny stale actions and preserve legitimate history. Do not require a second person for direct owner controls.
3 · Phase 1 acceptance | Independent QA + security + operations: verify controls, accessibility, private architecture, budget, recovery, deployment separation and rollback. | Plan alongside 0; execute against the final candidate after 1–2. Record QA01–08, QA14–15 and independent disposition. Failures return to the owning team. Phase 2 still requires an explicit grant.
4 · Phase 2 single-channel inbox | Integrations + CRM: resolve I05. Start with official WhatsApp account connection, Coexistence rules, consent and verified inbound capture. Add assignment, takeover, eligible human reply and delivery status. | After Phase 1 acceptance and authorization. QA09 plus duplicate and distinct-intent checks in QA10. First sandbox outcome is one attributable conversation, not a marketing send. No live traffic without separate permission.
5 · Phase 2 channel expansion | Integrations + privacy: approved Messenger and Instagram surfaces, website intake if approved, template lifecycle, broadcasts and real response metrics. | After 4. Prove reconnect, sender scoping, denial on disconnect, suppression and spend limits per source. Complete QA10 and permission-specific review. Leave unsupported channels off.
6 · Phase 3 draft assistance | AI safety + workflow team: resolve I06, then cited drafts, specialist routing, skill review, bounded workflows, restricted tools and MCP. | After Phase 2 acceptance and authorization. [Agent policy](../services/agents/README.md) and QA11. Revoke a source and pause a running flow. No model, tool or retrieved text can authorize its own effect.
7 · Phase 4 appointments and communications | Integrations + privacy: resolve I07 per provider. Start with conflict-safe calendar operations, then separately authorize voice, email, social publishing and ads. | After Phase 3 acceptance and authorization. QA12 with provider-specific cancellation, consent, account, timezone, recording, delivery and spend receipts. A voice proposal is not a confirmed visit.
8 · Phase 4 revenue and commerce | Finance + integrations: establish real metering, platform subscription collection and payout reconciliation before paid use. Separately verify store orders, hosted checkout, refunds and any reseller settlement. | Separate commercial approval and sandbox for each rail. QA13 plus finance reconciliation and independent recovery. No live paid effect in any earlier phase. Disable a rail on unexplained imbalance.

### Step Y specification for review

**C43 · Step X approved.** Review the [authentication and subscription handoff](TECH-SPEC-2026-2031.md#step-y-authentication-and-subscription-handoff) and [16 proposed acceptance cases](../tests/security/README.md#step-y-acceptance-cases). The original Step X brief follows.

**Scope to approve first: Phase 1 identity and subscription handoff specification, local documentation only.** Decide who verifies a new owner, what recovers a lost device, which plan versions fit the CRM and what remains available during grace, suspension and cancellation. Agree how to treat existing workspaces above a reduced limit without deleting records. Document a refusal path for unsupported contracts, not a trial that appears to work. Deliver a state table, role matrix and test cases before requesting code or migration authority.

**Acceptance scenario for a later implementation:** the same person belongs to A and B. Replay a trial for A after an interruption: there is one binding and one invitation, with no data access before verification. Grant only the verified role. Lower A's cap and revoke a feature while a job is waiting. Recheck the pending job and changed API request; neither can use stale rights. Suspend A, verify B is unchanged, then recover A without restoring a revoked member, repeating a charge or creating another trial. A platform operator sees service metadata, not CRM content. Record both denials and successful outcomes.

## Capacity and operating costs

**Observed infrastructure.** React/TypeScript, FastAPI and PostgreSQL have local paths. [Managed-v9](../supabase/managed/assemble.py) selects 001–006, 008–010 and 012 for a fresh rehearsal. It is not an upgrade for a populated database. [Customer packaging](../ops/package.py) separates app, function and worker and declares release unauthorized. Operator cases and platform migrations 013–018 are not the customer deployment. Do not solve the handoff by shipping the privileged portal in the customer archive. [Target components](TECH-SPEC-2026-2031.md) such as hosted queue coordination, realtime, screened object storage, managed keys and retrieval still require selection, operations and proof.

**Sizing evidence.** The earlier [Step O pilot](PHASE-1.md#step-o-independent-acceptance-and-final-readiness) measured 100 paced HTTP requests at two offers per second over 50 seconds. In its separate burst, p95 was 495.55 ms and pool checkout p95 was 463.40 ms. Two workers drained 1,000 stage events in 4.667 seconds **before** the HTTP test. Pool waiting is the first investigation target, not proof of maximum throughput. This was not sustained mixed traffic, provider latency, a current platform load test or an SLA.

**Before scaling:** agree peak active tenants, concurrent agents, connections per process, inbound and outbound events per second, typical and maximum media sizes, retention, regional latency and retry bursts. Measure p95/p99, error and rejection rates, checkout waits, oldest queued item, lag per tenant and time to recover under concurrent reads, writes, worker load and a noisy tenant. Test failover and backlog drain with worker loss. Adjust bounded pooling and admission before adding replicas; never exceed the database connection budget.

**Monthly cost worksheet · INR, values unknown.** No purchase or hosted change in Step X. A zero-spend review is not a zero-cost service. Use dated commercial quotes, recorded units and one currency conversion policy. No Hobby deployment. Price a private commercial target only after the designated reviews and separate authorization.

Cost owner | Inputs to collect for pilot, expected month and peak month | Control
---|---|---
Operations | Web, API, workers, database, standby, queue, domains, certificates, monitoring, key service, support and on-call | Fixed subscriptions plus metered compute hours. Include non-production, failover and restore drills. Cap concurrency.
Data + security | Retained database, media, immutable logs and backups in GB-month, reads/writes, downloads and regional egress | Multiply each billable unit by its rate. Set storage and upload limits without violating holds or required retention.
Integrations + AI | Billable channel units by category and region, voice minutes, email, input/output tokens, retrieval, transcription and media processing | Version rates, include retries where billed, reserve before use and stop at tenant and platform caps. Ad budgets separate.
Finance | Merchant fixed and percentage fees, dispute costs, refunds, taxes, commissions, licenses and human support | Reconcile to statements, separate pass-through tax and customer funds, and avoid counting a fee twice.

For each scenario compute **monthly operating cost = fixed costs + sum of billable units × matching rate + staffing and contingency not already included**. Compare net subscription revenue after discounts, credits and refunds, excluding tax, against costs on the same basis. Break-even paying workspaces = fixed monthly cost divided by positive average contribution per paying workspace, rounded up. If rates, subscriber mix or contribution are missing or nonpositive, do not quote break-even. [Step V](PHASE-1.md#step-v-platform-analytics) used illustrative costs; [Step W](PHASE-1.md#step-w-integrated-super-admin-qa) showed ₹5,000 collected less ₹100 fee = ₹4,900 simulated settlement, not profit. Require a monthly ceiling, alert thresholds, a stop rule and a named budget owner before any billable action.

## Production readiness checklist

**All boxes are open.** For each item record revision, environment, expected and observed result, evidence reference, reviewer and date. Use restricted storage for sensitive evidence. A blocked or untested path is not a pass. For later features keep the release path disabled and require a documented scope decision, not a silent waiver.

- [ ] **Product and independent QA:** reconcile the 21 rows, 18 operator outcomes and applicable journeys with the [QA workbook](../tests/security/README.md). Complete owner retest, employee UAT and explicit accept, revise or defer decisions for all 13 Phase 1 designs and portal substitutes.
- [ ] **Identity and isolation:** verify real enrollment, recovery, MFA, delegation, expiry and revocation; repeat the six-role matrix with two tenants through every data path. Include plan, agency and support boundaries, pooled connection reuse and worker permissions.
- [ ] **Security:** independently review [SC01–SC11](security/CONTROL-REGISTER.md) against every open B01–B22 condition. Verify secrets custody, key rotation, least privilege, dependency provenance, upload quarantine, egress restrictions, rate limits, redaction and tamper-resistant remote logging. Record closure evidence rather than changing status from a local pass.
- [ ] **Privacy and support:** approve [lawful purposes, notices, retention and processors](security/PRIVACY.md), transfer regions, rights, deletion, holds and suppression. Test ticket expiry, incident escalation, visible access, attribution, owner notification and independent review. Keep unsupported private access off.
- [ ] **Accessibility · QA08:** exercise keyboard, focus, announcements with real screen readers, native 200% zoom, contrast, reduced motion, physical touch devices, narrow widths, multiple engines and account switching offline. Screenshots are not sign-off.
- [ ] **Capacity and cost · QA15:** sign workload, service objectives, budget, commercial eligibility, monitoring thresholds and rollback triggers. Pass sustained mixed load, noisy-tenant, outage, admission and restore exercises on the proposed architecture.
- [ ] **Continuity:** name on-call, incident, privacy and finance owners. Witness isolated restore of records, objects, configuration and keys. Reconcile grants, holds, deletions, takeover state, unsettled money and unknown deliveries. Measure actual recovery against the [proposed 15-minute loss and four-hour recovery objectives](../ops/README.md). A local cold copy or single-setting quarantine is insufficient.
- [ ] **Integrations · QA09–13 as applicable:** independently validate official permission, consent, callback mapping, deduplication, timeout reconciliation, provider outage, kill switch and logout for each channel and tool. Confirm fresh human approval for consequential effects.
- [ ] **Commercial:** approve customer terms, tax, refund, cancellation, proration and discount policy. Match metered usage, invoices, signed provider events, journal, processor statements and bank receipts. Resolve every unexplained difference before enabling money movement.
- [ ] **Release:** review every changed file and ledger prefix (QA14), reproducible bundles, environment isolation, migration and rollback on the exact revision. Obtain [GATE-19 independent acceptance and GATE-20 explicit target authorization](../agents/02-GATES.md) separately. Neither this report nor approval of Step W supplies either one.

**Handoff:** product owner to review Y1–Y4 and assign independent reviewers. [Project state](PROJECT-STATE.md) · [Open decisions](KNOWN-ISSUES.md) · [Evidence trail](PHASE-1.md). Phase 2 remains locked.

---

**Approved baseline and earlier plans.** [Step Q designs](#step-q-design-review) and the five-package sequence below describe the approved targets. Use the Step X audit above for delivery status.

## Approved SaaS hierarchy

**C34 · Owner approved SA-01 through SA-18 and Option C, hybrid authority.** This replaces the C33 proposal. Approval establishes the product requirements; it does not enable customer access, payments, deployment or a phase transition. See [AD-29](ARCHITECTURE-DECISIONS.md), [technical contract](TECH-SPEC-2026-2031.md#hybrid-platform-authority), [development requirements](REQUIREMENT-TRACEABILITY.md#super-admin-delivery-matrix) and [acceptance scenarios](../tests/security/README.md#hybrid-authority-acceptance).

```text
Platform Super Admin — SaaS owner and subscription recipient
├── Platform staff — explicitly delegated duties only
├── Business Workspace A — Owner A → teams, members and spaces
├── Business Workspace B — Owner B → teams, members and spaces
└── Optional agency or reseller — only explicitly assigned accounts
```

The platform owner controls the service. The business owner runs their company within the subscribed plan without another person's approval. A space belongs to one workspace. Neither subscription, agency relationship nor shared user identity grants access to another workspace. Platform staff are not customer administrators.

### Option C access policy

Scope | Who and when | Boundary
---|---|---
Platform administration | Super Admin directly, or staff with an explicit subset of administrative duties | No customer ticket for plans, billing, workspace lifecycle, operational metadata, functionality or configuration. No implicit access to CRM contents.
Business operations | Business owner and authorized members in the active workspace | Preserve [C32](PHASE-1.md#step-p-direct-owner-operations). No routine platform approval. Neither workspace can inspect or administer its peers.
Routine private support | Designated Super Admin, only with a live ticket from the affected workspace owner | One workspace, explicit purpose, scope and expiry. Read-only by default. Support staff do not inherit impersonation. Closing the ticket ends access.
Exceptional private access | Designated Super Admin, only for a documented security or recovery incident | A ticket is not required. Bind the incident, reason, necessary actions and expiry; notify the affected owner and require independent review. Never use this route for ordinary support.

**View as user** is a read-only preview limited to that user's effective rights. **Elevated management** is a distinct, explicitly confirmed platform action, not a customer action. Both require an applicable private-access grant for business data. Show the workspace, real actor, effective identity, mode, countdown and exit. No silent switching, credential disclosure, fabricated consent or audit suppression. Platform ownership is not perpetual customer login.

### Approved capabilities

ID | Capability | Acceptance condition
---|---|---
SA-01 | Separate Super Admin console | Only the designated platform owner has full platform authority. Workspace users cannot assign themselves this identity. Staff receive explicit, revocable subsets, never automatic impersonation rights.
SA-02 | Workspace lifecycle | Create, inspect, edit, assign or transfer ownership, suspend, reactivate, archive, restore and delete a selected child workspace. Confirm the target and consequences. Suspension ends access; deletion respects retention and legal holds. Do not silently delete data on cancellation.
SA-03 | Product and permission controls | Create and edit plans, monthly and annual pricing, trials, [Super Admin-only workspace percentage coupons](#coupon-review-example), add-ons, quotas, feature bundles, branding defaults and workspace overrides. Preserve legacy contracts. Show the effective permissions and affected workspaces before applying changes. A plan unlocks a feature, not access to another business’s records.
SA-04 | Subscription revenue | The platform owner’s designated merchant account receives SaaS subscription payments. Track invoices, renewals, failures, cancellations, credits, refunds, disputes, taxes, fees and net settlements per workspace. Verify provider events and reconcile without double-counting. Keep subscriber sales, customer payments and internal wallet balances separate.
SA-05 | Workspace administration and impersonation | Enter one selected workspace as platform administrator or preview as a selected user. Permit direct creation, editing and deletion of business records and configuration only under Option C. A user preview respects that user’s rights; elevated edits must explicitly use platform authority. Never sign an action as the customer alone.
SA-06 | Independent business operations | Keep C32 direct owner operations. No platform permission required for routine business decisions within the subscribed plan. No sibling visibility through search, reports, exports, notifications, background jobs or cached data.
SA-07 | Accountability | Require fresh strong authentication, a reason, target, visible access banner, expiry and explicit exit for privileged sessions. Record the true actor, effective identity, target workspace, action, time and outcome in a protected log. No password, MFA seed or raw secret disclosure. No impersonation of customer consent or suppression of audit history.
SA-08 | Feature flags | Target one workspace, a cohort or all eligible accounts. Preview impact and roll back without expanding data rights.
SA-09 | Platform staff | Delegate bounded finance, support or technical duties. Revocation ends existing access; staff cannot grant themselves platform ownership or impersonation.
SA-10 | Agencies and resellers | Manage assignments, branding and commission terms separately. Unlinking ends delegated access. No inherited customer data access.
SA-11 | Provisioning | Create one workspace and owner invitation per authorized trial or verified subscription. Retries resume safely; partial setups remain inaccessible.
SA-12 | Usage metering | Attribute AI, voice, messaging, storage and API usage to workspace, unit, billing period and rate version. Deduplicate retries and reconcile corrections.
SA-13 | Configuration and templates | Version platform defaults, preview changes, preserve explicit workspace customizations and restore prior versions. Never distribute customer content or secrets as defaults.
SA-14 | Announcements | Target audiences, schedule, expire or retract notices, and prevent cross-workspace disclosure and duplicate delivery.
SA-15 | Backup and restoration | Restore only the selected workspace in quarantine. Validate isolation, holds, revocations and financial reconciliation before reopening. Private inspection follows Option C.
SA-16 | Payment reconciliation | Match authenticated payment events to invoices and payouts. Reconcile fees, taxes, refunds, credits and disputes by currency. Flag mismatches without inventing receipts.
SA-17 | Subscription lifecycle | Support trial, activation, renewal, failed payment, grace, suspension, recovery and cancellation. Apply the effective plan once; cancellation is not data deletion.
SA-18 | Platform analytics | Show subscriber counts, conversion, recurring revenue, churn, usage, costs and margin using documented periods and currencies. Distinguish estimates, missing data and settled amounts.

### Development roadmap

These are dependency-ordered work packages, not permission to skip the phase gates below. Each needs a separately authorized implementation scope, independent review and recorded acceptance. Use synthetic data first. Paid integrations and settlement stay behind the commercial and Phase 4 gates.

Order | Work package and planned console surfaces | Exit evidence
---|---|---
1 | Trust foundation: SA-01, SA-06, SA-07, SA-09. Separate sign-in, platform staff, security and audit. | Role matrix, strong authentication, revocation and two-workspace isolation tests.
2 | Administration: SA-02, SA-03, SA-08, SA-10, SA-13, SA-14. Workspace directory and detail, plans, modules, partners, defaults and announcements. | Verify effective access, preview, lifecycle consequences and rollback. Destructive operations wait for recovery proof.
3 | Support and continuity: SA-05, SA-15. Tickets, incident access, preview banner, elevated actions and restore review. | Simulate ticket closure, incident expiry, owner notification, audit review and single-workspace recovery. No private access at launch without these controls.
4 | Commercial operations: SA-04, SA-11, SA-12, SA-16, SA-17. Subscribers, provisioning, consumption, invoices and reconciliation. | Verify trial and payment transitions, idempotency, refund and settlement reconciliation in an approved sandbox before live billing.
5 | Reporting: SA-18. Platform dashboard and drill-down into authorized commercial metadata. | Reconcile metrics against known fixtures and ledger totals. Prove no business-record exposure.

The existing V25 screen covers only a synthetic diagnostic workflow. These planned surfaces are not additions to the current 13-screen acceptance count. Document designs, keyboard and mobile states, errors, empty states, recovery and permissions before building each surface.

## Step Q design review

**C35 · Owner decision.** Step P recommendations approved, including independent business owners, passkey and authenticator priority, customizable operations, safe automatic intake and offline roadmap. All 18 requirements, Option C, the commercial direction and all five work packages confirmed. Step Q is approved for design and technical planning. C36 supersedes the pending design decision: the owner approved the preview and authorized local Package 1 only. This is not a substitute for independent product, accessibility, security or release evidence.

**New requirement · SA-03/04/16/17.** Only the designated Platform Super Admin can create, authorize, issue, change, revoke or permanently delete a revoked percentage coupon for a selected workspace. Any positive percentage through 100% is selectable, not just presets. The same Super Admin makes the decision and confirms it. No staff delegation, workspace approval, customer redemption option, global code or second approver. A coupon affects subscription pricing, not access rights. See [billing design](TECH-SPEC-2026-2031.md#workspace-coupon-lifecycle) and [negative cases](../tests/security/README.md#step-q-verification-plan).

### Portal map and review frames

Dedicated platform sign-in → platform console. Never add this menu to the business CRM. These Q identifiers describe proposed views and subviews, not new V screens. The separate offline study illustrates nine navigation destinations and three account examples; the table also specifies states not simulated. Sample plan names, prices and counts are not commercial commitments.

View · package | Entry and primary task | Result or safe stop
---|---|---
Q01 · 1 | Staff & security → separate sign-in → passkey or authenticator verification → current platform designation | Show real identity, session age and exit. Reject customer identity and revoked staff sessions.
Q02 · 5 | Overview → period, currency and freshness → paid workspaces, recurring value, active coupons and open owner tickets | Trend with data table, plan mix and filtered directory. Unavailable data is not zero. Staff see only authorized measures, never coupon tools.
Q03 · 2 | Workspaces → search service metadata by identifier, plan or status → inspect a single account | Show verified target, owner status, plan, renewal, overrides and lifecycle. No CRM results. Retain filters on return.
Q04 · 2 | Account → create, edit, transfer, suspend, resume, archive, restore or delete | Review impact, verify recipient for transfer, preserve last owner. Show session revocations, retention or hold block and receipt. Restore requires Q13.
Q05 · 2 | Plans & pricing → compare monthly or annual → clone version → edit price, trial, bundles, quota, seats, add-ons and defaults | Preview effective rights and affected subscriptions. Schedule a new version, preserve existing terms, revert prospectively.
Q06 · 2 → 4 | Coupons → select one verified subscription → percentage and period → preview → confirm as Super Admin | Show discount, payable amount, end and next full price. Show pending, applied, expired and revoked states. Offer permanent deletion only after revocation. Stale quotes require a new review.
Q07 · 4 | Subscriptions → trial or verified purchase → provisioning → renewals, failures, grace, suspension and recovery | Resume interrupted setup once. Show next change, cancellation date and access impact separately from deletion.
Q08 · 4 | Subscription → usage, invoice, adjustments and payout → match merchant totals | Separate subscription settlement from customer commerce. Hold discrepancies, display disputes and trace compensating entries.
Q09 · 2 | Platform controls → modules, flags, templates, agencies or notices → preview audience | Confirm rollout or rollback; keep explicit overrides, partner boundaries and delivery history.
Q10 · 1 | Staff & security → scope role by permission, target and expiry → review effective rights | Revoke active access immediately. Never offer ownership, coupon control or private preview as delegable duties.
Q11 · 3 | Support access → owner ticket or documented incident → eligibility and scope | Fail closed on wrong target, stale authority or missing evidence. Show denial without revealing another account.
Q12 · 3 | Authorized session → view as user **or** confirm elevated change | Persistent identity and countdown banner, exit and protected receipt. No switch in place.
Q13 · 3 | Recovery → selected backup → isolated restore → compare grants, holds and ledger | Keep quarantined until reconciliation and independent recovery checks pass.
Q14 · 1 | Audit history → filter actor, target, action, time and outcome → inspect receipt | Protected timeline, incident notices and review queue. A business owner sees only their own access history in the CRM.

**Desktop layout.** Fixed service navigation grouped by Monitor, Commercial and Operations. The header identifies the platform owner, never a workspace persona. Overview places the four totals above trend and plan mix, then recent workspaces. Directory rows identify workspace, plan, price and status before Inspect. Account details separate subscription from lifecycle actions. Pricing cards share an interval switch; the version editor sits below them. Coupon inputs sit beside the invoice preview.

**Narrow and accessible variants.** Collapse navigation to a labelled menu; stack named rows, then preview and confirmation in reading order. Keep target, role and exit visible during private access. Provide keyboard navigation, labelled fields, focus return on cancel, error summary and announced receipts. Use text as well as color in light, dark and forced colors. Tenant branding cannot change trusted controls. Show loading without previous results, empty with eligible next steps, denied without private details and stale with refresh. Offline locks sensitive views; never queue privileged work. Pending disables duplicate confirmation. On unknown outcome look up the receipt before retry. Cancel before submission has no effect. Re-entry revalidates identity and target; discard sensitive drafts on switch or exit.

### Authority matrix

Action | Platform Super Admin | Platform staff | Business owner | Member or agency
---|---|---|---|---
Service lifecycle, plans and defaults | Direct | Explicit service subset only | Own settings within plan | Assigned settings only
Manage percentage coupons | Exclusive, direct | Never | Never | Never
Subscription invoice | Merchant administration | Scoped reconciliation only | Own billed amounts | Only assigned billing visibility
Business operations | No standing membership | No platform grant | Direct within own workspace | Explicit local permission and assignment only; agency link alone gives none
Private support or incident entry | Q11 and Q12 only | No | Opens or closes own ticket | No
Grant business permissions | No routine approval role | No | Direct within own business | No power over owner decisions

**Routine journey.** Owner A raises a ticket → Super Admin selects A and verifies scope, reason and expiry → fresh authentication → read-only preview intersects current member permissions with ticket scope. Banner: “Workspace A · Super Admin viewing as member · Read only · time left · Exit”. For a change, leave preview, revalidate authority, show the exact create/edit/delete diff and confirm as Super Admin. Recheck at commit. Ticket closure, expiry, role loss or exit ends access and clears projections. Show A its history. B receives nothing.

**Incident journey.** No ticket only for security or recovery. Record necessity, affected workspace, permitted resources, duration, owner notification and independent reviewer. Use the same mode separation and immediate exit rules. Track notice delivery, failed notices, actions and review to closure. No impersonated consent, coupon issuance in support mode or routine troubleshooting through this route.

### Coupon review example

**C36 · Owner approved all three durations**, each including 100%: one eligible invoice, recurring for a specified positive number of billing cycles, or ongoing until revoked. Show duration explicitly on review. One renewal by default and no stacking remain proposals. Confirm eligible line items, precision, rounding and tax handling before billing development.

**Optional permanent deletion.** Super Admin → Coupons → select the exact workspace and coupon → Revoke → verify revoked status → Delete permanently. Show the workspace, percentage, duration and irreversible effect. Cancel leaves it revoked. Confirm with fresh Super Admin verification; remove the coupon from the account/profile, including lists, search and reusable definitions. No restore or reuse. Do not silently delete on revocation. This does not erase posted invoices, the independent audit record or amounts already settled. C37 implements this management flow in the disposable platform catalog only. C39 exercises invoice enforcement and simulated settlement. No provider objects exist. Live cleanup, verified provider behavior and bank reconciliation remain untested.

Example for Workspace A, ₹5,000 eligible monthly fee, no other charges:

Rate | Reduction | Fee due | Following renewal if one cycle
---|---|---|---
10% | ₹500 | ₹4,500 | ₹5,000
12.5% custom | ₹625 | ₹4,375 | ₹5,000
100% | ₹5,000 | ₹0 | ₹5,000

Workspace B remains unchanged. Show any remaining usage, add-ons and applicable tax separately. A fully waived invoice is not cash received. For delivery use the [five packages](#development-roadmap) in order: reserve exclusive authority in 1, design versioned quotes in 2, prove private modes cannot reach commerce in 3, integrate billing in 4, reconcile reports in 5. Stop for review at every exit.

## Existing delivery gates

Browser/PWA → authenticated API → policy decision → short Postgres transaction → durable outbox → isolated worker → approved provider. Verified callbacks enter a durable inbox; realtime is a projection, not the record. Redis handles bounded caches, transport and rate coordination, never sole authority. Private object storage holds screened media. A separate control plane manages platform operations. Every boundary is independently authorized. See [registry](INDEX.md).

## Approved strict minimum-rights model (only the [local subset](PHASE-1.md) exists)

AD-28 permits [Step N](PHASE-1.md#step-n-secure-platform-operator-interface-and-v25-completion) only as a disposable rehearsal. It grants no entitlement to any tier.

The platform, optional agency and workspace memberships are separate scopes, not an inherited permission chain. The table below describes workspace roles only. A subscription can restrict but never grant permissions. Default deny unless listed; separate delegated capabilities for exports, regulated data, payments, publishing and keys. The [C32 owner decision](PHASE-1.md#step-p-direct-owner-operations) authorizes direct business operations in the owner’s own workspace. No second person approves or reverses those owner controls. Do not simulate an approval or waive independent checks for platform administration, releases, support diagnostics or regulated effects.

Role | Allowed baseline | Boundary
---|---|---
workspace_owner | Team, billing, connections, domain, delegate | Step-up; protected last owner; no ledger writes
admin | Operational CRM, limited staff invitations and developer history | Cannot elevate self, change owner controls or raise spend cap
supervisor | Assign, review drafts, take over team threads | Assigned team only; no credentials
sales_agent | Own assigned contacts, deals, replies | No bulk send or export
content_manager | Draft templates, campaigns and posts | No audience export or independent publication
readonly | Permitted masked records | No mutation, download or key issue

## Strict order · each exit needs human sign-off plus T evidence

1. **Foundation & security** — settle runtime (blueprint Python 3.12+; local 3.11 is not proof), web/API boundary, roles, migration rollback, MFA, vault, audit, spend controls and restore drill. Earlier read-only inventory did not establish an application schema, runtime role, hardened Auth or deployed service. Confirm redirect domains, strong password rules, bot controls, MFA and hosting suitability before onboarding. Do not assume an OAuth server or vector extension is enabled.
2. **Meta & Coexistence** — verified business and official Embedded Signup, account ownership, history consent, echoes, human inbox, approved templates, suppression, billing reconciliation, demonstration evidence per permission. No external launch on pending approvals.
3. **AI / Flow / MCP** — approved knowledge sources and lawful processing, retrieval isolation, bounded DAG, scoped tools, approvals, pause and recovery evidence. Start draft-only. Build own flow experience; review [n8n licensing](https://docs.n8n.io/sustainable-use-license/) before any alternative.
4. **Voice / SMM / Ads / Email / Commerce** — per-provider sandbox receipts, calling restrictions, Google verification and any required CASA, sender validation, advertising review and financial reconciliation. Gate integrations independently; unsupported providers stay off.

No rollout until jurisdiction, processors, support channel, owners, capacity, budget, RPO/RTO and commercial hosting terms are signed off. Designs spanning later phases are not permission to implement them.

## Owner customization and ingestion roadmap

User-approved direction, not a release or phase transition. Apply the phase gates above.

1. **Authentication first.** Prefer passkeys and authenticator apps. Verify trusted issuer enrollment, device replacement, reauthentication, rate limits, session invalidation and audited recovery before real accounts. Do not collect codes in support or permit email alone to satisfy MFA.
2. **Business customization.** Keep supported roles and team visibility owner-controlled. Add granular per-member grants with a preview of effective rights, configurable menu order, pipeline stages, custom fields and workflow templates as their modules open. Use versioned typed settings, not arbitrary scripts or SQL. Only show connected and entitled operations. Settings will group Workspace profile, Appearance, Security and Team. Messaging will group the shared inbox, permitted social channels and website conversations. Gantt requires actual start and end dates.
3. **Automatic contact intake.** Gate website forms/chat, authorized Meta messages and comments, provider-supported channels and AI voice results independently. Authenticate source, bind provider account to tenant server-side, enforce replay windows and deduplicate stable event IDs before processing. Verify signatures over bounded raw bytes when supported. A public form needs separate abuse controls and must never choose the tenant or grant permission. Bound bytes, nesting, fields, rate, retries and queue use per source and tenant. Reject ambiguous encodings and duplicate keys. Validate typed mappings before writes; store external content as data, never as code, commands, templates or model instructions. No URL fetching from a field. Use parameterized storage, context-safe output and spreadsheet-safe exports. Preserve provenance and consent separately. Quarantine failures with redacted diagnostics. Prove tenant isolation, malformed-input handling, replay safety, quota behavior, rollback and recovery before activation.
4. **PWA offline.** Start with installability and a versioned public shell only. Never cache authenticated responses or credentials in the service worker. Before enabling private drafts, agree device protection, workspace/user partitioning, expiry, logout and revocation purge, lost-device risk and data minimization. Show pending state and last sync; reverify access on reconnect, compare versions, resolve conflicts explicitly and use idempotency keys. Never silently replay messages, payments, exports or permission changes. Test cold start, app updates, storage exhaustion, flaky connectivity, cross-account reuse and interrupted uploads on multiple engines and real devices. Until then keep private views locked offline.
