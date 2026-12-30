# Phase 1 · local foundation handoff

## Step AM sustained local validation

**C57/H57 · QA15 · diagnostic, not independent acceptance.** Customer and restricted operator assets from `92def43` were previewed separately. No live identity or privileged session was attached. Only test runners and documentation changed in AM. The [procedure](../tests/security/README.md#step-am-sustained-and-scale-drills) uses disposable PostgreSQL 17.12, CPython 3.12 and in-process ASGI. These are not browser, WAN or managed-service timings.

Three sequential fresh clusters, each with two tenants, 100 contacts and 500 enquiries apiece. Four owner sessions, 80:20 skew. Each run returned 200 for a separate burst of 50, 120 warm-ups and 1,200 measured offers at 2/s over ten minutes. Two session refresh rounds per run. All paced routes met the [proposed](PLAN.md#step-ad-budget-decisions) per-run p95 bounds (300 ms reads, 600 ms writes) with zero unexpected errors. Nearest-rank milliseconds:

| Run | Route | n | p50 | p95 | p99 | Hold p95 |
|---|---|---:|---:|---:|---:|---:|
| 1 | list | 480 | 20.11 | 29.53 | 36.62 | 22.6 |
| 1 | search | 480 | 20.29 | 30.75 | 46.37 | 23.5 |
| 1 | workspace | 120 | 38.95 | 55.85 | 65.31 | 49.28 |
| 1 | capture | 120 | 21.81 | 32.18 | 43.11 | 24.59 |
| 2 | list | 480 | 21.2 | 30.37 | 39.42 | 23.57 |
| 2 | search | 480 | 21.07 | 31.07 | 38.64 | 23.79 |
| 2 | workspace | 120 | 37.8 | 51.32 | 67.44 | 46.37 |
| 2 | capture | 120 | 23.33 | 30.81 | 36.44 | 24.22 |
| 3 | list | 480 | 20.52 | 29.39 | 37.16 | 22.46 |
| 3 | search | 480 | 20.69 | 29.46 | 37.32 | 23.09 |
| 3 | workspace | 120 | 38.94 | 52.52 | 67.27 | 47.5 |
| 3 | capture | 120 | 21.48 | 29.29 | 43.27 | 23.75 |

| Run | Burst response / checkout p95 ms | Paced checkout p95 ms | Lag p95 ms | Drain / age p95 s | Recovery s | RSS KiB at 0 / 400 / 800 / 1200 |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 470.73 / 434.36 | 0.88 | 3.11 | 4.688 / 6.825 | 30.028 | 76376 / 76376 / 76640 / 76640 |
| 2 | 642.67 / 603.7 | 0.93 | 3.15 | 5.308 / 7.399 | 30.032 | 76752 / 76752 / 77016 / 77016 |
| 3 | 620.33 / 575.56 | 0.9 | 3.06 | 5.321 / 7.585 | 30.024 | 76204 / 76204 / 76468 / 76468 |

Each drain covered 1,000 initial facts. After timing, each run reconciled all 137 additional tenant/enquiry pairs including burst and warm-up, rejected a stale acknowledgement after lease expiry and left no unfinished work. All sampled connections were idle at checkpoints with one live asyncio task. RSS covers the client/API test process, not PostgreSQL or the whole host. These short observations cannot rule out slow leaks.

**Separate larger fixture.** Two tenants each with 500 contacts and 1,000 enquiries. Two workers drained 2,000 initial facts in 9.25 s (age p95 14.646 s). All 80 burst and 20 sequential requests returned 200. Ten captures reconciled after interruption in 30.03 s. The tier changes both session count and simultaneous requests; sessions are not distinct users. Do not compare this balanced mix directly to the skewed sustained runs.

| Sessions | Simultaneous requests | Response p95 ms | Checkout p95 ms | Two subsequent workspace reads ms |
|---:|---:|---:|---:|---:|
| 2 | 10 | 136.02 | 80.59 | 72.88 |
| 4 | 20 | 225.38 | 186.14 | 77.51 |
| 10 | 50 | 545.53 | 498.72 | 73.79 |

**Decision:** keep current pooling and admission controls. Checkout delay grows under burst pressure. There is no agreed burst or p99 budget; percentiles cannot be subtracted to infer processing time. Capacity at sustained peak, mixed roles under load, multi-hour memory stability, operator recovery and safe reopening remain unverified. No new infrastructure, production data or external services.

## Step AL performance and recovery

**C56/H56 · local diagnostic, not QA15 acceptance.** The owner workspace read used 12 database method calls. [The API](../services/api/foundation.py) now reads profile, viewer, transaction time and permitted reports in one statement. Restricted fields remain absent. Activity, devices and summary are separate reads; a final live principal check rejects mid-read revocation. This is not a transaction-wide snapshot. No schema, session, pool, timeout, worker, dependency or infrastructure change.

[Matched pilots](../tests/security/README.md#step-al-local-measurements) on separate disposable PostgreSQL 17.12 clusters, same 2-CPU sandbox, no competing test suites. Each tenant started with 100 contacts and 500 enquiries. Four owner sessions, 80:20 tenant mix. After a separate 50-offer burst and 20 warm-ups, all 100 measured requests returned 200 at two offers/s in each run. Nearest-rank local ASGI milliseconds, before → after:

| Route | n per run | p50 | p95 | p99 | Connection held p95 | Calls |
|---|---:|---:|---:|---:|---:|---:|
| List | 40 | 21.04 → 20.76 | 29.98 → 29.52 | 35.97 → 32.52 | 23.09 → 22.68 | 4 → 4 |
| Search | 40 | 19.73 → 19.31 | 25.94 → 28.89 | 34.91 → 31.91 | 19.86 → 21.77 | 4 → 4 |
| Workspace | 10 | 43.20 → 32.71 | 55.53 → 44.24 | 55.53 → 44.24 | 50.43 → 39.71 | 12 → 6 |
| Capture | 10 | 20.42 → 20.18 | 28.63 → 30.12 | 28.63 → 30.12 | 22.85 → 25.36 | 4 → 4 |

The call reduction is deterministic for this owner path. Ten samples make p95 the maximum. Search and capture p95 rose; do not generalize the workspace improvement. Paced checkout p95 was 0.90 → 0.93 ms. Both bursts returned 50/50 HTTP 200 and all four connections idle. Burst response p95 was 545.18 → 483.91 ms, checkout p95 513.69 → 436.65 ms. Checkout remains the main burst constraint. Separate percentiles cannot be subtracted. No peak budget or supported tenant count inferred.

- Two workers drained 1,000 initial facts in 5.460 → 4.989 s (age p95 7.781 → 7.235 s). The drain preceded API traffic, so this variation is not a benefit of the API change. Both pilots reconciled 17 later captures after a worker disconnect in 30.03 s each, rejected a stale acknowledgement and left no unfinished work.
- The separate compatibility drill recovered admission in 0.018 s. Checkpoint age 0.572 s; isolated restore and quarantine 0.543 s. One post-checkpoint capture absent by design. No reopening, off-site recovery, RPO or RTO assurance.
- Chromium 158, unchanged customer assets, separate synthetic activation fixture with 100 contacts and 500 enquiries. Navigation to dashboard controls: 514 ms first, 277–294 ms on four repeats. Click to ten enquiry cards: 75–91 ms. These are two-frame DOM proxies, not field Web Vitals or a before/after browser comparison.

**Decision:** retain the grouped read. Keep [QA15 open](KNOWN-ISSUES.md#step-al-capacity-limits). No sustained acceptance runs, infrastructure expansion or hosted tests in AL.

## Step AK device and keyboard access

**C55/H55 · local customer workspace · F13 / QA08.** Use Tab then Enter to skip navigation. If the focused rail disappears on rotation, focus moves to the navigation toggle. A dialog opened from the mobile drawer returns there when the original control is hidden. Ctrl+K or Command+K focuses an existing settings search without replacing another dialog. The [workspace shell](../apps/web/src/main.tsx) keeps native dialog behavior and the existing role-filtered destinations.

[Dialog and lock styles](../apps/web/src/style.css) account for short windows and device insets. The [offline lock](../apps/web/src/Pwa.tsx) focuses its heading, announces a connection check and retains the retry button in keyboard order. Re-entry focuses main content after the connection and access checks. No offline actions or new storage. [Chromium checks and limits](../tests/security/README.md#step-ak-device-regression) do not constitute independent accessibility acceptance.

## Step AJ CRM workflow

**C54/H54 · V03 / F03 · local only.** In **Contacts**, select an active record and choose **Add enquiry**. Owners and admins start with the saved code and name, enter a separate interest and review before saving. **Back to contact** reopens the record and reruns the prior directory search at its cursor. This position is in memory for the direct round trip, not saved across reload, sign-out or a workspace change. The existing history action does not prefill a new enquiry.

In **Enquiries**, combine submitted text with priority, UTC creation window and stage. Stage changes retain the current filters and layout; a moved item may no longer match. Counters describe all visible records, not just matches. Retry a failed list read without resubmitting the change. In **Work queue**, expand a row and select **Show stage history** to inspect that specific enquiry without leaving the follow-up editor. Full contact history remains manager-only.

[Local regression](../tests/security/README.md#step-aj-crm-regression) covers the round trip, delayed and failed reads, two distinct enquiries, responsive controls and employee history. No new API, schema, storage, permission, dependency or infrastructure. Production latency, physical-device accessibility and independent acceptance remain unverified.

## Step AI local account access

**C53/H53 · F00 / F13.** In the isolated activation profile, use **Sign in or join** from the CRM or open `/activate`. Owners verify an existing designation, review the plan, accept and finish setup. Employees review a separate invitation. Returning members choose a verified membership or use the existing passkey path. **Workspace details → Sign out and switch workspace** ends the current session before returning to account access. Save workspace settings first. The account page is network-only; hidden, expired or disconnected choices must be verified again.

**Recovery:** confirm revocation using independent issuer proof. The existing local transaction revokes sessions and passkeys across businesses, removes affected invitations and blocks stale proofs. The browser also discards local session, activation and passkey ceremony cookies. Lost all factors? Access remains blocked. Recovery does not transfer ownership or reinstate membership.

[Local checks](../tests/security/README.md#step-ai-account-verification) exercise the [identity journey](TECH-SPEC-2026-2031.md#identity-and-owner-journey) using a test issuer outside the page. The ordinary customer package has neither the account adapter nor this issuer. No hosted registration, real MFA enrollment, notifications, issuer-wide revocation, support override or release assurance.

## Step AH workspace PWA

**C52/H52 · F13 / V32 · Phase 1 local only.** The customer workspace now has an [install manifest](../apps/web/public/manifest.webmanifest), OmniFlow icons and standalone layout. Open the built workspace at `/` in a supported top-level secure browser. Use **Install OmniFlow** in navigation when offered, or **Help & guidance** for browser instructions. Browser eligibility, user choice and OS support determine installation. The operator portal is unchanged.

- **Offline:** after a successful online load and worker activation, reopening `/` without connectivity shows only the public lock screen. **Check connection** retries access verification, not a prior edit. Check the latest record before resubmitting an interrupted action. No private offline drafts, outbox, push or replay. First launch, storage eviction and unsupported browsers may require connectivity.
- **Updates:** finish pending work, close all workspace tabs and installed windows, then reopen. A failed integrity check rejects the replacement; there is no forced reload. For local rollback discard the disposable browser profile and use the prior verified package. Do not assume a server rollback removes an installed worker.
- **Evidence:** [PWA regression](../tests/security/README.md#step-ah-pwa-verification) covers real Chromium worker installation, cold offline reload, access denial and update handling with synthetic API responses. A prompt simulation is not native installation. No hosting or release authorization. Physical devices, other engines, accessibility, recovery and independent acceptance remain open.

## Step AE project audit

**C49/H49 · Phase 1, local only. Not ready for production.**

- **What works locally:** an owner can activate a synthetic business, invite an employee, assign an enquiry, track a follow-up and record a sale. Platform administration, billing and renewal restrictions use isolated simulations. A recorded win is not a payment.
- **What changed:** [AD-01](KNOWN-ISSUES.md#step-ad-qa08-return) corrected locally. Dashboard targets passed the 48 × 48 CSS pixel rule across eight states at four widths. [Regression evidence](../tests/security/README.md#step-ae-dashboard-regression). No feature or permission changes.
- **What blocks release:** 0/13 surfaces independently accepted; [22 design conditions](REQUIREMENT-TRACEABILITY.md#step-ad-security-evidence-map) still open. Real identity and recovery, physical accessibility, installability, sustained load and safe restoration remain unproven.
- **Next:** hold feature scope. Assign independent reviewers to the [acceptance packet](#step-ad-independent-acceptance-packet) and agree [operating limits](PLAN.md#step-ad-budget-decisions). Fix demonstrated failures before expanding the PWA. No Phase 2 or release approval.

**Audit trail:** [AGENTS.md](../AGENTS.md) → [startup](../agents/00-START-HERE.md) → [document registry](INDEX.md) → [current state](PROJECT-STATE.md) → [manual gates](../agents/02-GATES.md). Earlier entries below describe their own revisions.

## Step AD independent acceptance packet

**C48/H48 · Decision: RETURN for corrective work and independent review.** The owner approved Step AC and authorized a local audit, verification and documentation only. No independent reviewer has signed this packet. **0 of 13 Phase 1 screens independently accepted; 22 design conditions open.** GATE-19 is pending, GATE-20 is unauthorized, production is NO-GO and Phase 2 remains locked.

**Start here:** [Closure order and budget decisions](PLAN.md#step-ad-closure-plan) · [Reviewer worksheet](../tests/security/README.md#step-ad-reviewer-worksheet) · [22-condition evidence map](REQUIREMENT-TRACEABILITY.md#step-ad-security-evidence-map) · [Open issues](KNOWN-ISSUES.md#step-ad-qa08-return). This packet replaces earlier handoff instructions for the present candidate, not the historical evidence or the original requirements.

### Decision requested from the owner

1. **Keep the local scope explicit.** Decide separately for each screen below whether to retain the bounded implementation for review, require changes or defer that surface. A simulation cannot be accepted as its live counterpart. Any reduction requires a recorded decision; none is assumed.
2. **Return AD-01 to UI engineering.** Authorize a separate correction and regression pass if desired. Do not sign QA08 on the current dashboard. No application change was made during this audit.
3. **Assign independent reviewers privately.** Name a product/QA lead, security and privacy reviewers, an operations/recovery witness and a finance reviewer. Record a decision owner independent of the implementation. Confirm the restricted evidence channel before collecting records. No names or sensitive artifacts in Git.
4. **Resolve operating assumptions before new trials.** Approve or revise the [workload and restoration proposals](PLAN.md#step-ad-budget-decisions). No load, recovery, provider or hosting work is authorized by this packet.

### AD-01 · Dashboard target size

**Observed on the compiled C47 CRM:** in the empty owner queue with Saved views expanded, 13 of 17 visible enabled controls were shorter than the project's 48 CSS pixel minimum at **each** of 320, 390, 900 and 1366 px. The four metric cards were 98 px tall. No page-width overflow was observed. For example, Refresh work measured 55 × 44 on narrow screens and 55 × 40 on wider screens. The status and stage selectors were 40 px high at all four widths.

This is a [project QA08](#proposed-acceptance-budgets) return, not a WCAG conformance determination. The [measurement procedure](../tests/security/README.md#step-ad-reviewer-worksheet) used isolated synthetic display inputs, not a database or authenticated end-to-end session. Verify on the real local journey after correction. The earlier navigation-rail repair is a different surface. AB-01 and AB-02 remain corrected locally; neither was independently signed off.

### Phase 1 screen decisions

Every row starts **NOT RUN by independent QA**. The third column is the proposed acceptance boundary, not a waiver. Compare the [original boards](design/SCREENS.csv), [positive and negative workbook](../tests/security/README.md#step-j-screen-workbook) and current rules below. A mandatory missing capability means RETURN unless the owner explicitly revises scope.

ID | Reviewer and local exercise | Missing work or decision before acceptance
---|---|---
V01 | Product + QA: reconcile owner, linked supervisor and agent totals to visible IDs. Compare local due days with UTC intake. Interrupt readback. | **Fix AD-01.** Recheck AB-02. No genuine channel wait or response metrics; do not label absent data zero.
V02 | QA: search destinations by keyboard, select, dismiss, revoke and switch workspace. | Verify spoken results and focus return. Decide destination-only scope versus full record search.
V03 | Sales + QA: same intent twice, distinct enquiry, reassign, complete, win and close. Compare history and report; repeat in grace. | Verify AB-01 and stale access denial. Work stages do not replace sales stages. Visits and actual messaging excluded.
V04 | Owner + design: change profile, field template, pin and appearance; race edits. Verify administrator denial. | Scope to local settings. Domain ownership, TLS and delegated agency publishing are not delivered.
V05 | Identity + security: fresh proof, virtual passkey, session revoke, independent-factor recovery and old-device refusal. | Require real enrollment and device-loss evidence before external use. No email-only recovery or support override.
V12 | Security: verify owner inventory, read-only administrator access and cross-tenant denial. | Keep simulations distinct from usable credentials. No external key issuance or MCP authority.
V13 | Creating owner + security reviewer: review exact simulated terms; cancel without effect, then activate once. | Use [C32 direct owner rules](../tests/security/README.md#c32-owner-review), not a second manager. No real secret returned.
V14 | Integration QA: compare fixed receipt and rejection sinks; pause and verify no dispatch. | Arbitrary endpoints and real webhooks stay off pending destination and egress controls.
V15 | Operations: reconcile reference, time and safe outcome with history after reload. | A simulated receipt is not delivery. Require reconciliation before any eventual retry of an unknown outcome.
V24 | Finance: reconcile held, available and settled amounts, race a limit and retry. Compare renewal with sale. | Wallet, merchant subscription and deal value are separate. No cash settlement, live top-up or scheduled cancellation proof.
V25 | Independent operators: separate case, two votes, requester session, expiry and revocation. | Diagnostics only. Preserve the separate [Option C policy](PLAN.md#option-c-access-policy); never treat a case vote as private CRM membership.
V26 | Identity + product: reset anonymous draft, reject wrong claim, resume once, sign in separately and reserve a seat. | No live identity delivery, self-enrollment, existing tenant transfer or production account chooser.
V32 | Accessibility + operations: interrupt collection and readback, lock, reconnect and verify no automatic replay. | Decide public-shell installability scope. No permission for private offline persistence. Test real devices and network loss.

### What was verified in AD

- The pre-edit governance inventory matched C47. The retained customer and operator repeat directories were identical to their respective first builds. Recomputed all five artifact hashes and 25 archive member hashes (10 application, 13 function, 2 worker), compared extracted files, and checked the three operator assets. The CRM assets matched the compiled inputs used for AC browser checks. Release authorization in the manifest is false.
- **Historical, not rerun in AD:** AC reported 192 executions: 113 ordinary, 22 activation, 14 dashboard, 22 compatibility, 13 governance and 8 function smoke. The shared six foundation executions count once. Retained suite summaries support the first five groups. The eight smoke responses were reported in AC, not independently replayed here. The compatibility log records one deliberately missing post-checkpoint capture; quarantine is not successful restoration of a bound business.
- AD checked the [requirements](REQUIREMENT-TRACEABILITY.md), [18 operator outcomes](PLAN.md#super-admin-audit), screen and blocker inventories, reviewed the local frontend geometry and ran repository verification. No product suite, database migration, actual restore, load trial, hosted review, payment or deployment. No independent assurance inferred.

**Review identity.** The README-only Git base is not the product. Use all 156 working paths, including untracked files. Keep these C47 references separate from the new C48 documentation snapshot and the future corrected candidate. If the original artifacts are unavailable to the reviewer, mark provenance BLOCKED until a separately authorized rebuild and comparison. A matching engineering subset alone does not certify changed documentation.

Reference | SHA-256
---|---
C47 full inventory | `18fa69955d2bbbba5653a59e702c31b7376af96e424232580b3991ecef4db102`
C47 customer manifest | `e500d1a8423914425c7faf33f3fefda9071875ac78091d2dc416ab1995fedfd5`
C47 application archive | `80f55f3f3a58997eed6568583565fce4883c9b06252ba563cd88610e2561d381`
Engineering map, 82 non-Markdown paths, unchanged by AD | `5397fbfad7c9b19524ef407b3aacf80c56d3f9a058ecdfb8d923d89127448304`

## Step AC corrective implementation

**C47/H47 · Step AB approved. Both UX findings corrected and tested in the local profile.** The server remains authoritative. No API policy, database migration, package dependency, payment integration or hosting change. [Test procedure](../tests/security/README.md#step-ac-correction-checks) · [Issue dispositions](KNOWN-ISSUES.md#step-ab-returns). The C46 report below describes the uncorrected baseline.

### What changed for the workspace

**AB-01 · Renewal grace.** The banner explains the restriction before data entry. On Enquiries, owners can search and inspect history but cannot enter a new record, advance its stage or change a deal. The disabled form is visually distinct. Invitations, role expansion, transfers, settings, new passkeys, developer mutations and dashboard writes pause as well. These controls use the existing service phase, not a client-side subscription timer.

A fresh authorized user can still edit existing contacts, withdraw consent, restrict records and revoke other sessions. The owner can reduce access without enabling new invitations. The browser test edited a contact, restricted it, removed a member and revoked a separate session. The API independently denied new intake. Suspension invalidated access. Simulated settlement did not revive the old session; after fresh entry the owner created a new enquiry.

**AB-02 · Save and refresh.** Saving a view hides the old count behind an updating label. The dashboard waits for the refreshed workspace and queue before reporting success. When a queue read fails, the dashboard shows unavailable metrics rather than zeroes, keeps edits locked and offers **Retry refresh**. That button reads the latest state without sending another save. If workspace verification fails, the private screen clears instead. Three intentional saves produced exactly three write requests and three persisted views after reload.

**Verified locally:** 22 activation cases (including both corrections), 14 dashboard cases, 113 ordinary CRM and platform executions, and 22 compatibility checks passed. Shared foundation cases counted once.

### Review boundary

The seven-view read-only walkthrough shows the actual synthetic browser states. Desktop and narrow Chromium checks do not establish device accessibility. Trial, current, grace, suspension and recovery refer to the local simulator. The two fixes do not resolve the [22 open design conditions](security/BLOCKERS.md), physical-device and assistive-technology QA08, agreed sustained-load and recovery QA15, or independent acceptance of the 13 Phase 1 surfaces. The compatibility drill deliberately omits one post-checkpoint capture; it is not a bound-tenant restore. No real identities, external delivery, payment, hosted access, spend or release. **NO-GO · GATE-19 pending · GATE-20 unauthorized · Phase 2 locked.**

## Step AB integrated Phase 1 audit

**C46/H46 · Owner approved Step AA. Local journey passed; return for corrections before acceptance.** This is an engineering audit of the synthetic profile, not an independent review, launch decision or authorization for Phase 2. Baseline: C45, `861f0663adc90c732e966783d67d3f8fce14685aabd59ea8cd09ad599628caf3`. Only tests and records changed. [Reproduction and evidence](../tests/security/README.md#step-ab-integrated-verification) · [Open findings](KNOWN-ISSUES.md#step-ab-returns) · [Phase 1 workbook](../tests/security/README.md#step-j-screen-workbook).

**Local runs:** 113 ordinary executions, 22 compatibility tests, 20 activation cases and 14 dashboard cases passed. Count the shared six foundation executions once. The separate grace browser diagnostic reproduced AB-01 and is not a passing UX check.

### One business from enrollment to renewal

The [integrated case](../tests/security/test_desk.py) follows one enquiry, not separate demonstrations spliced together. It uses the platform and customer APIs with separate synthetic identities. The browser journey is a second fixture, not a live payment or a browser tour of every API operation.

Checkpoint | Observed result
---|---
Platform → owner | A designated recipient claims and activates a mapped trial. Only a separate sign-in opens the CRM. The employee accepts a seat; occupancy is two. The platform principal is not a workspace member.
Owner → employee | Removing stage-move permission invalidates the employee session. After fresh entry, the agent sees no unassigned work. Assignment exposes the same enquiry; moving is denied, scheduling is allowed.
Follow-up → sale | The owner sees one high-priority quote due today. The agent completes it, qualifies the enquiry, opens a deal for 15,000 minor units, proposes, wins and closes. The completed queue retains both task events. The owner sees one win and no pending tasks. No subscription payment was created by the sale.
Renewal → restriction | First simulated payment establishes a paid term. A failed renewal enters restricted grace: the same completed record remains readable, new intake is denied. Advancing to suspension denies the queue. Settlement does not revive an old session.
Fresh return | A new employee sign-in restores the same completion and history, still without move permission or the owner’s team aggregate. This is re-entry after billing recovery, **not backup restoration**.

### Walkthrough review and returns

Reviewed all eight AA captures. The owner’s success message appeared with a stale saved-view counter. Waiting for server readback shows one view. Reloading shows three open records, then applying **Today** returns only Cedar Works. The employee instead sees Oak Workshop and its action history. The revised captures include the 900 px reload check alongside 320, 390 and 1366 px. This proves neither physical-device accessibility nor every screen at every width.

- **AB-01 · Return to CRM UX.** A fresh owner in renewal grace could fill, review and submit a new enquiry despite the limited-access banner. The server returned 403 and created no contact. “Verify your access again” suggests the wrong remedy. Disable unavailable actions and explain the subscription restriction; retain permitted edits and safety controls. Recheck other write surfaces before closure.
- **AB-02 · Return to dashboard UX.** Success can precede updated counts. The saved filter survives reload; there is no evidence of lost data. Make pending refresh distinct from a reconciled count, including when readback fails.
- **AB-03 · QA instructions reconciled.** Earlier QA03 and Step J wording predate the direct-owner decision. Use the [current test interpretation](../tests/security/README.md#step-ab-integrated-verification). No authority change.

### Completion audit

[Screen inventory](design/SCREENS.csv) | Local evidence | Remaining decision or proof
---|---|---
V01, V03 · dashboard and pipeline | Scoped workload, filters, closed sale, permission denial, linked supervisor regression | Resolve AB-01/02. Verify role journeys independently. A CRM task is not a customer reply.
V02, V04 · navigation and settings | Destination search, profile, pin, stage slots and field templates | Confirm production design scope, keyboard and speech behavior. No reseller authority from branding.
V05, V26 · security and onboarding | Virtual passkey, signed fixture claims, owner activation, separate employee entry | Real issuer enrollment, device loss and account selection. Anonymous setup remains a draft.
V12–V15 · developer controls | Owner-only simulation, scope checks and local history | Not live credentials, network delivery or provider receipts. Accept a reduced scope or defer.
V24 · wallet and billing | Holds and simulated subscription ledger, separate from sales | Finance review, real settlement controls, scheduled cancellation and reconciliation.
V25 · operator | Separate case diagnostics and constrained support rehearsal | No generic customer impersonation. Independent access review; do not substitute the diagnostic terminal for support.
V32 · offline recovery | Private UI lock and online re-entry | Public-shell installability, real devices, assistive technology, native zoom and cross-engine review.

**Coverage is not sign-off.** All 13 Phase 1 design IDs are accounted for; zero have independent acceptance recorded. The [21-requirement comparison](PLAN.md#product-coverage) still has 11 rows with bounded evidence and 10 missing end-user outcomes. Z–AB deepen identity, tenancy, dashboard, CRM and subscription evidence; they do not add a channel. Of the [18 Super Admin outcomes](PLAN.md#super-admin-audit), this journey directly links SA-02/03/06/11/17 to workspace behavior. The other outcomes retain their prior limits, including simulated billing, scoped private support and quarantine-only recovery.

**Decision: NO-GO.** All [22 design blockers](security/BLOCKERS.md) remain open (9 critical, 13 high); these are not 22 newly reproduced failures. QA08 and QA15 remain incomplete. No agreed sustained budgets, witnessed recovery of a bound tenant, live identity, hosted changes, real payment, outbound delivery or independent certification. GATE-19 pending, GATE-20 unauthorized. Proposed next step: separately authorize local corrections for AB-01/02 and regression tests. Product and QA must then review the reduced scope and nominate independent reviewers before any acceptance decision.

## Step AA business dashboard and employee workspace

**C45/H45 · Step Z approved. Local review only.** The activated CRM now connects the work queue to real enquiry, membership and subscription records in the disposable database. It is not a static dashboard or an inbox. The downloadable review is a read-only record of a synthetic browser session; use the [test guide](../tests/security/README.md#step-aa-workspace-verification) to exercise the application.

### What to review

1. **Owner · Overview.** Check the plan, service state, seats (including reservations) and contacts. Select Overdue, Due today, Upcoming or Completed. Counts follow the selected stage, priority and member, not just the eight displayed rows. The separate sales report still uses the canonical lifecycle. A won deal is not a payment.
2. **Customize.** Rename a stage or append one, add a Budget number template and pin Enquiries after Overview. Templates are optional shortcuts in Contacts. Renaming a stage relabels existing work at that position; removing a field template does not erase stored values. Appearance controls remain separate.
3. **Permissions.** Select an active administrator, supervisor or agent. Review the proposed abilities and role scope before confirming. The owner can restrict scheduling, completion, moving work and assigning to agents. Confirmation signs out that member here. These switches do not replace role checks or delegate billing, identity, export or ownership. The owner acts directly, without a second approver.
4. **Supervisor.** Only linked agents contribute to the queue. Select a member to inspect open work, review reassignment to another linked agent, or set a follow-up. Reports must be enabled for the team breakdown. An unlinked agent is not a valid assignment target.
5. **Sales agent · My work.** Open an assigned enquiry, choose an action and workspace due date, flag priority and save. Use a personal view to revisit the filter. Mark complete and open Completed to see recent changes. Scheduling again replaces the current action and retains history. Removed members lose access; the owner can reassign work without deleting it.

**Limits.** One current reminder per enquiry, visible in the CRM on load or refresh. No scheduled delivery, email, push, calls, recurring tasks or linked channel. Completion records a status, not proof of contact. Team totals reflect current assignments, not historical staff attribution. Closed enquiries without a task are omitted from the queue. Restricting a contact hides the work. Read-only members keep the existing masked experience. Content managers, platform staff and partners do not acquire queue access. Branding does not delegate access, host a domain or provide reseller administration. Public-shell installation, physical device testing and independent accessibility and security review remain open.

**Local results:** 13 dashboard cases, 20 activation cases, 113 ordinary local executions and 22 compatibility checks passed. The separate compatibility drill intentionally omits one post-checkpoint capture; it does not prove restoration of a bound workspace.

**Boundary.** [020](../supabase/migrations/020_desk.sql) follows 019 only in the activated test profile. [Adapter](../ops/desk.py) · [Dashboard](../apps/web/src/Desk.tsx) · [Decisions](ARCHITECTURE-DECISIONS.md). Ordinary CRM builds share the interface but receive no dashboard without the authenticated profile projection. No customer package gains platform services. No live data, hosted migration, payment, spend, release or Phase 2 authorization. Step O remains NO-GO; GATE-19 pending and GATE-20 unauthorized.

## Step Z local workspace provisioning

**C44/H44 · Owner approved Step Y decisions Y1–Y4 and authorized local code, tests and disposable migrations.** In the new **activation profile**, a simulated subscription can now lead to a real local CRM workspace, an owner session and an employee session. No hosted registration, external identity provider, email, actual payment or production migration. [Specification](TECH-SPEC-2026-2031.md#step-y-authentication-and-subscription-handoff) · [Test guide](../tests/security/README.md#step-z-integration-verification) · [Migration 019](../supabase/migrations/019_activation.sql) · [Local adapter](../ops/activation.py).

### Review the owner and employee experience

1. **Start.** The fixture designates a verified synthetic owner for Maple Studio and maps a versioned Team plan: two seats, 200 contacts, monthly billing, 14 trial days. The Super Admin service creates and enrolls the business. Enrollment reserves a unique workspace, not a login. The disconnected CRM setup page remains a draft.
2. **Review.** At [Activate](../ops/owner/activate.html), the owner verifies with a signed local identity, checks the business, plan, limits and deadlines, then selects Asia/Kolkata and Grove. No caller chooses a tenant or gives themselves an owner role.
3. **Claim and resume.** Accept the owner invitation, reload and verify again. The saved operation resumes rather than allocating another tenant. Until activation completes there is no owner session. A failed mandatory audit rolls back creation. Repeating the same operation is safe; changing the accepted preferences on replay is not.
4. **Enter.** Confirm activation. A separate verified exchange opens the scoped dashboard. In Security & access, register a virtual passkey, sign out and sign back in. This tests the browser ceremony, not a physical device or hosted MFA enrollment.
5. **Invite.** Team & invitations shows one occupied seat. Invite a sales agent. The pending invitation reserves the second seat. The employee reviews the target and role in a separate identity context and accepts. The CRM opens with sales permissions, not owner controls. A cancelled or replaced invitation cannot be used to accept a different role.

### Policy behavior in the disposable profile

Decision | Implemented locally | Remaining boundary
---|---|---
Y1 · Identity | Separate purpose-bound proofs, verified address, MFA with passkey or password plus authenticator claim, trusted independent-factor recovery, session and passkey invalidation across businesses. | Signed test adapter only. No public signup, real address verification, authenticator delivery, lost-all-factors override or external recovery notification. The issuer supplies workspace context, not a production account chooser.
Y2 · Provisioning | One account and reserved workspace pair; recipient matches the service designation. Claim review and application use a version and a receipt. Initial tenant, profile, owner and activation audit commit together. | New accounts only. No automatic legacy import, live notification, cross-database delivery or ownership transfer. Conflicting transfers are refused rather than partially changing owners.
Y3 · Service access | Trial or current status enables eligible rights. A failed renewal after a paid cycle permits scoped reads, existing contact edits and selected restrictions through the original seven-day invoice deadline. Trial or fully waived predecessors do not qualify. Suspension invalidates prior sessions and work. | Explicit simulation clock plus deadline checks, no recurring scheduler. Cancellation uses the existing immediate simulation; future paid-through cancellation scheduling remains open. Only the simulated merchant is connected.
Y4 · Plan and limits | Explicit mapping, contact and seat ceilings, feature restrictions and preserved excess records. If over seats the owner must choose whom to remove. No last-owner removal. | Starter 1–100 and Team 1–1,000 contacts; mapped seat ceiling at most 100. Only Reports and local API simulations are mapped. The lower of physical CRM policy and commercial limits applies. Increasing physical limits still needs existing independent operator controls.

**Isolation:** 019 is a final, dedicated disposable profile. Do not append it to the managed-v9 rehearsal or expose the test issuer. The ordinary local suite retains its separate fixtures. The packaged customer app contains optional seat and restricted-state presentation and API extension points, not the identity injector, activation assets, platform schema or a public registration service. The downloadable walkthrough is read-only, not an authenticated browser or a reusable login.

**Results:** 20 activation cases, 113 ordinary local executions and 22 compatibility checks passed. The 11-frame review was checked at 1366, 390 and 320 px. The compatibility quarantine drill intentionally omits one post-checkpoint capture; it does not prove recovery of a bound workspace.

**Verification boundary:** the [local test suite](../tests/security/test_activation.py) exercises parts of all 16 Y scenarios and additional races. A passing case does not certify all Y acceptance conditions. In particular, the full role matrix, real recovery and account switching, existing-tenant transfer, live delivery, scheduled cancellation, policy outages across services and restore still need independent proof. No removal of B01–B22; manual QA08, QA15 and owner UAT outstanding. GATE-19 pending, GATE-20 not authorized, Phase 2 locked. **Production: NO-GO.**

**Handoff:** review the synthetic journey and the remaining limits before granting further work. To undo the rehearsal, discard the isolated cluster. No customer data to migrate or external side effect to reverse. Earlier checkpoints follow.

## Step W integrated Super Admin QA

**C41/H41 · Owner approved Step V and authorized local integration and QA across Packages 1–5.** This is a review of synthetic workflows, not independent acceptance. **Production decision: NO-GO.** [Test procedure](../tests/security/README.md#step-w-integration-verification) · [Cross-package rules](TECH-SPEC-2026-2031.md#step-w-integration-rules) · [Migration 018](../supabase/migrations/018_integration.sql) · [Requirements](REQUIREMENT-TRACEABILITY.md#super-admin-delivery-matrix).

### Follow the integrated journey

1. **Workspaces → Maple Studio → Manage billing.** The selected account follows the Super Admin through subscriptions, coupons, invoices and settlements. Switching to Indigo Labs shows no Maple invoices. This filter is for navigation, not a security boundary.
2. **Enroll → trial → 100% once → issue.** One invitation is recorded. The first ₹5,000 fee is fully waived. Cancel the irreversible removal dialog, then separately confirm permanent deletion after exhaustion. The old invoice remains at ₹0. The next invoice is ₹5,000.
3. **Collect → settle → Analytics.** The second cycle collects ₹5,000. Processing costs ₹100, leaving ₹4,900 settled. The report shows the same two cycles, one enrolled workspace and ₹60,000 annualized recurring value. No subscriber sales or customer wallets participate.
4. **Owner ticket → read-only preview → exit → elevated confirmation.** A display preference changes from Compact to Comfortable. The workspace owner closes the ticket during a second preview. Access ends in the database and the browser clears the view on recheck.
5. **Incident → acknowledgment → recovery → review → staff revocation.** A different simulated session records the incident review. The operator revokes that staff permission and the reviewer is refused on refresh. This tests role separation, not independent sign-off by a person. Recovery copies only the selected preference to quarantine.

### Findings and retests

Observed before the fix | Resolution and local retest
---|---
An active support grant survived the end of subscription grace. | A committed loss of eligibility closes cases and leases. Another session cannot apply a pending repair. Payment recovery requires a fresh ticket. History remains available.
An unsettled payment did not prevent backup review, and the old contract check omitted financial corrections. | Require reconciled balances and bind the copy to the workspace’s billing history. A refund and matching clawback after staging still invalidate the old restore, even when the unsettled amount returns to zero.
An unconfirmed coupon review could still be submitted after leaving private mode. | Entering a private grant discards the current view’s commercial review. Confirm is denied during access and conflicts after exit. A new review is required.

Additional checks cover blocking archive with unsettled money, coupon deletion during a payout mismatch, duplicate delivery after a rolled-back fee posting and responsive billing navigation. Preview rollback must not revoke a live ticket or post a charge.

**Automated evidence.** 113 local checks (3 initial, 3 restored, 16 portal, 16 billing/reporting, 14 support/integration, 16 casework, 12 event and 33 CRM) and 22 compatibility checks passed with no skips in the final runs. Chromium exercised billing navigation at seven widths from 320 to 1366 pixels, including cancellation of the deletion review with Escape. All twelve review captures opened at 320, 390 and 1366 pixels. Step M engineering input: 71 files, SHA-256 `f435d2d74f9a34bbb5537522c6c95c41a3a0cb59ba6224aeedad406925dcd3b5`.

### Remaining scope and production readiness

The following checks are **open**, not deferred approvals. Cross-reference the [18 approved outcomes](PLAN.md#approved-capabilities) and [stop-ship register](security/BLOCKERS.md).

- [ ] **Identity and audit · SA-01/07/09.** Exercise real MFA enrollment, recovery and revocation with independent reviewers. Staff currently have limited security and incident review functions, not full delegated finance, support or technical roles. Review retention, monitoring and tamper evidence outside the test administrator’s control.
- [ ] **Workspace operations · SA-02/03/06/08/10/13/14.** Validate production tenant enforcement, quota and add-on behavior, transfer, reseller permissions, template precedence, notice delivery and revocation across clients and workers. Catalog controls are local metadata. Archive is not reversible workspace deletion. Destructive operations remain blocked pending retention and recovery proof.
- [ ] **Private support and recovery · SA-05/15.** Only a mapped synthetic layout is supported. No general impersonation, CRM record administration, full tenant backups or live promotion. Validate real incident authorization, owner delivery, legal holds, encryption, independent recovery and suppression of revoked or deleted state.
- [ ] **Money and provisioning · SA-04/11/12/16/17.** Validate external identity invitation, metering and retry workers, scheduled renewals, provider sandbox events and bank reconciliation under separate authorization. Approve jurisdiction, taxes, proration, cancellation, refund and discount policies. No payment integration or spend here.
- [ ] **Reporting · SA-18.** Review cohort semantics, currency scope, actual costs, historical completeness and load limits. Estimates are not accounting profit. Validate against independent records before relying on financial outputs.
- [ ] **Release gates.** Manual QA08 including assistive technology, native zoom and physical devices; QA15 budgets and witnessed load/recovery; security and privacy evidence for all 22 stop-ship entries; independent human review of the exact candidate. No Phase 2, hosted rollout or live payment authorization. GATE-19 pending, GATE-20 not authorized.

**Handoff.** The read-only walkthrough contains twelve test captures, not a live privileged session. Discard the disposable cluster to undo. Review these results and the remaining work before authorizing any further implementation. Older entries below describe earlier checkpoints.

## Step V platform analytics

**C40/H40 · Owner approved Step U and authorized Package 5 locally.** The designated Super Admin can open Analytics in the separate [portal](../ops/portal/reporting.js). [Metric definitions](TECH-SPEC-2026-2031.md#step-v-reporting-rules) · [Data boundary](../supabase/migrations/017_reporting.sql) · [Calculations](../ops/reporting.py) · [Review procedure](../tests/security/README.md#step-v-analytics-verification).

### Review the five-workspace simulation

View | What to check | Example result
---|---|---
Overview | Current subscription states and plan mix, billed versus collected chart with a monthly data table | Two active, one trial, one suspended and one cancelled. ₹6,500 MRR and ₹78,000 ARR.
Cohorts | Select up to 366 days. Trial starts and cancellations use simulated transition dates. | One of two trials converted. No opening cohort means churn is unavailable, not 0%.
Financials | Inspect invoice discounts, billed usage, credits, tax, fees, holds, cash and settlement | ₹39,090 invoiced, ₹37,590 collected, ₹1,500 overdue. ₹676.80 fees, ₹29,488.20 settled and ₹7,425 unsettled.
Estimates | Compare estimated unit costs with net revenue | ₹32,323.20 net revenue less ₹1,200 variable cost = ₹31,123.20 contribution. The 96.29% illustrative margin excludes fixed costs and is **not profit**.
Subscribers | Filter by plan, subscription state and workspace name. Expand an account to review its selected invoice cycles. | Maple Studio has five invoices, including a ₹2,500 first-cycle discount. No member, CRM or customer-payment data.

**Boundary.** The portal uses a disposable database with synthetic INR subscriptions. The public review shows only test captures. No live telemetry, currency conversion, real merchant, persistent historical backfill or production-scale reporting. The dashboard is read-only apart from security audit logging. Discard the cluster to undo; no changes to managed-v9 or customer application behavior.

**Evidence.** 108 local tests (3 initial, 3 restored, 16 portal, 14 billing and reporting, 11 support, 16 casework, 12 event, 33 CRM) and 22 compatibility tests passed. The eight read-only review captures were checked at 1366, 390 and 320 pixels. Step M engineering input: 70 files, SHA-256 `d145e33bd0dc53cee9e8df9fbbd4061c00b43de1f8b40bb9c92111c3ea8883ab`.

**Next decision.** Review Step V and the metric definitions. All five packages have local implementations, not production acceptance. A separate cross-package review would need authorization. Step O remains NO-GO. Independent review and GATE-19 pending, GATE-20 not authorized, Phase 2 locked.

## Step U simulated subscription billing

**C39/H39 · The owner approved Step T and authorized local Package 4.** [Simulation rules](TECH-SPEC-2026-2031.md#step-u-simulation-rules) · [Checks](../tests/security/README.md#step-u-billing-verification) · [Portal](../ops/portal/business.js) · [Receipt verifier](../ops/sim_billing.py) · [Ledger](../supabase/migrations/016_billing.sql). The read-only review shows synthetic test captures, not a live operator session.

### What to review

1. **Subscriptions.** Select an existing workspace or create one with a verified synthetic owner. Trial activation records one invitation. Advance each clock deliberately. Plan upgrades and downgrades take effect at a boundary. Check failed collection, grace, suspension, recovery, cancellation and reactivation without another trial.
2. **Coupons.** Only the designated Super Admin selects and authorizes the discount. One invoice, fixed cycles and ongoing support up to 100%. Review, issue once and verify consumption. Revocation stops future use. Permanent removal after revocation preserves existing invoices and audit evidence.
3. **Invoices.** Inspect the plan fee, excluded usage, discount, tax, credit, paid amount and balance. The first ₹5,000 fee is waived. No payment or payout occurs. At renewal the example adds ₹200 for voice and ₹936 illustrative tax to the regular fee. ₹6,136 is outstanding, then overdue after the seven-day deadline.
4. **Settlements.** A signed test receipt restores service. ₹6,136 collected less ₹122.72 processing yields ₹6,013.28 for the platform merchant. A ₹6,000 report posts nothing. The corrected payout settles once. After excluding tax, estimated net revenue is ₹5,077.28. Inspect the paired journal entries, refunds, dispute holds, chargebacks and clawbacks separately from subscriber commerce or wallets.

**Boundary.** The clock, meters, identity bindings, invitation and merchant are local fixtures. No live charges, provider accounts, automatic renewal jobs, external messages, bank reconciliation, tax compliance claim or private CRM access. Invoices stay in the isolated portal. Existing catalog-only accounts are not silently enrolled. Discard the disposable cluster to undo. No managed-v9, customer distribution or hosted change is authorized.

**Evidence.** Passed 103 local tests (3 initial, 3 restored, 16 portal, 10 billing, 10 support, 16 casework, 12 event, 33 CRM) plus 22 compatibility tests. The ten read-only captures were checked at 1366, 390 and 320 pixels. Step M engineering input: 67 files, SHA-256 `8d7f12ede755ef9bb7d360049751cc85bbdec9333e706129e85e5f228b307f64`.

**Next decision.** Review the simulation and decide whether to authorize Step V, Package 5 local reporting (SA-18). Independent acceptance is outstanding. Step O remains NO-GO, GATE-19 pending, GATE-20 not authorized, Phase 2 locked.

## Step T isolated support and recovery

**C38/H38 · Owner approved Step S and authorized local Package 3.** [Technical boundary](TECH-SPEC-2026-2031.md#step-t-support-boundary) · [Test procedure](../tests/security/README.md#step-t-support-verification) · [Architecture decision](ARCHITECTURE-DECISIONS.md). The implementation covers one synthetic member’s layout setting. It does not provide general impersonation, real customer access or an entire tenant backup.

Review | Implemented locally | Limit
---|---|---
Workspace owner | Separate [support page](../ops/owner/index.html) for opening, inspecting and closing tickets, acknowledging incidents and viewing the workspace’s own history. | Fresh CRM owner session and explicit fixture mapping required. Not mounted in the shipped CRM assets.
Super Admin | [Support queue](../ops/portal/support.js) with selected workspace, member alias, reason, expiry, exit and visible countdown. | One private mode per view. Commerce and staff management are blocked in that mode. No customer session issued.
Preview and repair | Read-only display view, exit, separate review of a proposed layout change and explicit confirmation. Creation, replacement and reset are attributed to the real platform actor. | Live owner ticket or bounded documented incident. No messages, exports, customer consent or general CRM record operations.
Incident | Security or recovery scope, affected-owner in-app notice, acknowledgment and separate post-incident review. | Synthetic reference, no external incident validation or email delivery. Reviewer sees only assigned metadata.
Recovery | Seal one scoped setting, verify integrity and current authorization, check hold and commercial configuration, restore into quarantine. | No live promotion, full tenant restore or payment reconciliation. Workspace deletion remains blocked.

**Evidence.** 93 local tests (3 initial, 3 restored, 16 platform, 10 support, 16 casework, 12 event and 33 CRM) and 22 compatibility checks passed. The browser test closed a ticket from the owner context during an active preview, checked automatic clearing in the operator context, then exercised an exceptional recovery and review in a third context. The 64 Step M engineering inputs hash to `1775a68fb8986dab9706b0dad234c6d319dac981449089415c6fa3dfeb2d5cd3`.

**Handoff.** Discard the disposable cluster to undo. Managed-v9 and customer distribution exclude the support rehearsal. Independent owner, accessibility, security, privacy and recovery review are pending. GATE-19 pending, GATE-20 not authorized, Phase 2 locked. No authority to deploy, move funds or perform actual support. Package 4 requires a new local implementation grant.

## Step S local business administration

**C37/H37 · Owner approved Step R and authorized local Package 2.** Service administration runs inside the separate [platform portal](../ops/portal/index.html), not the customer app. [Business interface](../ops/portal/business.js) · [API](../ops/portal_api.py) · [migration](../supabase/migrations/014_business.sql) · [review and tests](../tests/security/README.md#step-s-business-verification). No production account, default owner, hosted change, actual subscription charge or customer data access.

Review area | Implemented locally | Boundary
---|---|---
Workspaces | Create, find, rename, assign or transfer to a verified business recipient, suspend, reactivate and archive. | Service metadata and effective modules only. No customer provisioning, session bridge, restoration or destructive workspace deletion.
Plans and pricing | Publish INR monthly and annual prices, trial days, seats, contact limit and module bundle. Review and change one assigned version. | New versions preserve existing contracts. An active coupon blocks changing terms until revoked. No proration or payment.
Coupons | Super Admin alone can issue, edit, revoke and separately permanently delete the revoked definition. Review selected account, term, fee, discount and net amount. | One active coupon per account. One invoice, 1–1,200 fixed cycles or ongoing until revoked. Exact positive percentage through 100%, up to six decimal places. Half-up to paise on one eligible fee. No stacking, taxes, usage, billing events or cycle consumption.
Feature controls | Restrict Inbox, Automation, Reports or API globally, by plan version or per workspace. Preview affected accounts. | Removing a restriction preserves the other restrictions. No grant of CRM data rights.
Partners | Create and edit agency or reseller terms, brand and commission percentage. Assign or unlink by workspace. | No delegated sign-in, commission payout or inherited membership.
Defaults and notices | Version layout/accent templates, pin an account or republish older defaults. Schedule a targeted notice, inspect its audience and retract. | Local catalog only; no public distribution or outbound delivery.

**Authority.** [Command contract](TECH-SPEC-2026-2031.md#local-business-command-boundary): two-minute server review, fresh five-minute verification, same Super Admin confirms directly, exact revision and atomic audit. Staff retain only Step R rights. Permanently deleting a revoked coupon removes its definition, not the separate audit event. The numeric limits, trial handling and preview rounding are local implementation choices for review, not approved production tax or settlement rules.

**Evidence.** Disposable PostgreSQL and Chromium suite: 83 local checks (3 initial, 3 restored, 16 platform, 16 casework, 12 event and 33 CRM) plus 22 compatibility checks. The first expanded browser run timed out selecting a partner by label; switching to the accessible combobox role resolved it. The repeated browser journey covers 100% for six cycles, amendment to ongoing 12.5%, revocation, cancel and permanent deletion. The 58 Step M engineering inputs hash to `9f3b7e2fae33c6bc62154dcedf7029f8492af00f12d8af404c32837294681c41`.

**Handoff.** Discard the disposable cluster to undo. Managed-v9 and customer artifacts exclude this catalog. Independent security, finance, accessibility and owner acceptance remain pending. Package 3 requires separate authorization; this work grants no private inspection, actual recovery or release permission. GATE-19 pending, GATE-20 not authorized, Phase 2 locked.

## Step R platform trust foundation

**C36/H36 · Owner approved the Step Q designs and local Package 1 (SA-01/06/07/09).** The [coupon decision](PLAN.md#coupon-review-example) includes all three durations, 100% and optional permanent deletion after explicit revocation. Coupon operations are not part of this implementation. [Review procedure](../tests/security/README.md#step-r-platform-verification) · [technical design](TECH-SPEC-2026-2031.md#step-q-data-boundaries).

Surface | Local implementation | Boundary
---|---|---
Q01 · Platform identity | [Separate ASGI factory](../ops/portal_api.py), dedicated origin, issuer and audience. Signed one-use MFA assertion for a provisioned identity, passkey or authenticator claim, maximum proof age two minutes. | Synthetic test adapter only. No default account, user picker, actual enrollment, customer session exchange, fallback password or public listener.
Q10 · Staff & security | [Portal](../ops/portal/index.html) shows badge, verification method, verification and expiry times, staff scope and exit. A single designated owner may confirm session-only or personal-history access for 1, 8 or 24 hours, change it or revoke it. | Pre-provisioned staff only. Target, reason, current session view and revision required. No grant of ownership, coupon controls, finance, support, CRM or workspace access. No directory for staff.
Q14 · Security audit | [Database](../supabase/migrations/013_platform.sql) records known-principal sign-in attempts, history reads, access changes, conflicts, denials, detected expiry and logout. Owner sees the latest 100 events; delegated personal history contains only the actor’s own untargeted events. | Changes and audit writes commit together. Separate guard and runtime roles; no direct runtime table access. Not an independently retained external audit sink. No credentials or private business records.

**Runtime controls.** The socket-only database checks the session verifier, principal epoch and grant deadline on each request. Sessions last at most 15 minutes from verification. Changes require verification within five minutes; rereading a session cannot refresh it. Changing or revoking a grant rotates the epoch and invalidates existing sessions and unused proofs. The browser checks visible access every ten seconds, clears on hidden/offline/exit, and never retries a privileged command automatically. No CRM routes or packages mount the portal. V25 retains its separate owner-ticket controls. The only shared API adjustment exposes the existing strict JSON path list as a boundary class attribute for isolated overrides.

**Tested locally.** Disposable PostgreSQL, Python 3.12, ASGI and Chromium: 75 checks (3 initial + 3 cold-copy, 8 platform, 16 casework, 12 event and 33 CRM), plus 22 compatibility checks. The first browser run caught an expiry selector still visible during revocation. Fixed the hidden-state cascade; the repeated run verified cancellation, grant, revoke, history, offline lock and logout, with layout checks at 1366, 768, 390 and 320 pixels. Screens are synthetic, not independent UAT. The 56 non-Markdown engineering inputs under the Step M selection hash to `aa49d7ec670ceea5e1bd2b2f99afc1a78f048b6d66f7e29cc99ba58ba3d9be38`.

**Handoff.** Owner and independent QA/security review pending. Confirm session handling, accessible interaction, least privilege, audit retention, real provider and recovery design before promotion. Discard the isolated cluster after each run. Do not deploy, migrate hosted data or enable billing. This does not reopen or replace the frozen acceptance evidence. Package 2 implementation requires a separate grant; GATE-19/20 remain pending/not authorized and Phase 2 locked.

## Step P direct owner operations

**C32/H32 · User decision:** business authority belongs to the workspace owner. This supersedes C31 reviewer assignment for workspace exports and developer simulations. No additional approver or fabricated reviewer identity. Confirmation of an action is not a request for permission. This does not change engineering sign-off, operator access, legal obligations or phase gates.

**Implemented locally:**

- V24 Team owners prepare 1–10 consented contact codes and choose CSV or JSON. A ten-minute, one-use download window replaces the review deadline. The server checks tenant, requester membership version, freshness, plan, consent and contact revisions again at collection. No admin inspection, cancellation or collection of owner export tickets. No export snapshot of names.
- V12–15 the creating owner reviews and activates a local simulation immediately. Only that owner controls checks, pause, revoke and removal after explicit key revocation. Administrators retain local history and inventory visibility only. Activation is logged as such; no working secrets, outgoing requests or real webhooks.
- Team & invitations: owners invite and assign Administrator, Supervisor, Sales agent, Content manager or Read only. Change role compares the previous role, invalidates membership-based grants and sessions and clears outgoing invitations. No promotion to owner, owner removal, owner impersonation or cross-workspace grants. Only owners can edit the workspace profile, change team visibility, remove members and cancel invitations. Admins retain routine CRM work and limited staff invitations. A restricted contact can be permanently redacted by an owner after confirmation, never under legal hold. Customer consent and withdrawal remain independent of business hierarchy.
- V05 prioritizes passkeys and trusted authenticator-app verification. Browser ceremonies are locally exercised with virtual devices; live authenticator enrollment, key recovery and issuer integration are not connected. No email-only bypass. V25 support still requires an owner ticket and independent platform controls. Support staff do not approve business actions.
- Current contact import and enquiry API boundaries reject ambiguous duplicate JSON fields, invalid UTF-8, non-standard numeric constants and excessive decoder recursion before schema processing. Keep bounded sizes, typed fields, parameter binding, text-only rendering and CSV formula handling. This is not a guarantee against all attacks or a live ingestion service. [Roadmap and future safeguards](PLAN.md#owner-customization-and-ingestion-roadmap).

**Contract:** new `POST /api/team/role` takes `person`, `previous`, `role`. `POST /api/contacts/export` and `POST /api/console/request` no longer accept `reviewer`. Neither decision endpoint accepts `approve`. Existing browser confirmation, context and freshness checks still apply. The historical API path names do not imply third-party review. Use only matched fresh managed-v9 rehearsals; never issue old requests against a new schema. [Retest](../tests/security/README.md#c32-owner-review).

**Evidence:** strict build, 67 local database/API/browser executions and 22 compatibility checks passed. Single-owner browser transfers and simulated credentials required no separate approver. Direct disconnected setup checked at six widths; embedded guide and 37 image views checked at 320/390/1366 px. 124 paths, 50 Step M engineering inputs `87cff9daf06aa6eb953520ca61eef6641ed9d9b900c19336de4550431458a082`. Compare the full checker inventory for independent review. No hosted actions, provider calls or spend. Owner recommendation approval is not UAT. Step O remains NO-GO: 0/13 independently accepted, 22 blockers, GATE-19 pending, GATE-20 unauthorized, Phase 2 locked. Entries below describe historical builds.

## Step P assigned approvals and contact files

**C31/H31 · Owner design feedback only, not UAT.** C30: V01 returned for daily sign-in chart changes. The other twelve, including V26, looked right with follow-ups. This section supersedes the old generic approval wording and V25 fixture admission. See [retest](../tests/security/README.md#c31-owner-review). No phase change.

**Workspace boundary.** Owner selects one other active owner or administrator from this workspace (up to 100 listed by member ID). The export and key/webhook request APIs now require `reviewer` (member UUID); no caller tenant. Membership is resolved in the session workspace, not from a global administrator directory. The old unassigned SQL entry points are dropped. At approval the caller must match the assignment and membership version, still have the role and a fresh session, and act within 10 minutes. No eligible reviewer means no approval, not a platform override. Owner-only one-time export collection still rechecks consent, revisions and approver membership. Pending export details and cancellation are restricted to the requester and selected reviewer with current memberships. Authorized developers (owners and admins here) retain local inventory and history visibility, not authority to approve unassigned requests. This does not introduce general departmental delegation or change two-person contact redaction rules.

**Support boundary.** The separate socket-only V25 simulator now requires an explicit queue-diagnostics ticket from a freshly verified workspace owner. One ticket per workspace at a time, absolute limit one hour. Its ID and tenant must match the case; only the designated platform owner can be the requesting operator. Two separate staff votes are still necessary; voters cannot read the diagnostic counters. Only the requesting session, for at most 15 minutes, can read waiting, leased, dead and oldest age. Closing the ticket, loss of owner membership or expiry blocks further access. Ticket creation and closure are database rehearsals only, not a customer-facing helpdesk. No real support, impersonation or customer data access. The pre-existing offline infrastructure terminal for policy, billing and queue maintenance is separate from support; no standing operator login granted. Review those privileges independently before any release; do not use them as a support workaround.

**Dashboard and transfers.** V01 uses independent Bars/Line controls with pointer and keyboard inspection and a seven-day UTC activity table. Owners/admins see this workspace’s totals; others see their own. No additional fetch on chart changes. V24 → Contact transfers (Team, fresh owner) supports CSV and JSON; V03 points to it. Use synthetic UTF-8 CSV with `reference,label`, 1–10 create-only rows, 3,500-byte file limit and existing request limit. Single-line names, escaped quotes and commas supported. Preview locally before confirmation. Duplicate codes or quota failures abort the batch. Import never grants consent. Download an approved selection once in either format. CSV quotes fields and prefixes formula-like values with an apostrophe; use JSON to preserve exact values. No phone/email fields, unbounded uploads or automatic batching.

**Remaining decisions.** The trusted identity bridge requires recent signed AAL2 authenticator evidence; the disconnected app cannot enroll or validate a real code. Email-only proof is not a substitute. V32 now shows an offline lock and recovery guidance across pages. Reconnect rechecks access; there is no private offline store, cold-start shell cache, queued writes or automatic dispatch. Before offline editing, approve device/storage protection, revocation, expiration, conflict resolution and replay tests. Keep the current sidebar until channel work is authorized. Proposed Messaging → shared inbox and connected channel filters; keep profile and appearance under Settings then. Phase 2 covers approved Meta channels, Phase 3 AI workflows, Phase 4 voice and other provider-specific work. Website forms and chat, social DMs/comments and voice intake need explicit source authorization, tenant binding, consent, deduplication, assignment and official API availability. No connector or live delivery enabled. Gantt scheduling remains distinct from V03 creation dates.

**Reference decisions:** use scoped sub-account permissions as a reference [1](https://help.gohighlevel.com/support/solutions/articles/155000002544-sub-account-user-roles-permissions-and-assigned-data). Prefer explicit, expiring grants over default access or impersonation; compare Salesforce [1](https://help.salesforce.com/s/articleView?err=1&id=sf.granting_login_access.htm&type=5&language=en_US) and HubSpot [2](https://knowledge.hubspot.com/account-security/limit-logins-to-trusted-ip-addresses). Group future operational channels and consent-aware intake, informed by Bitrix24 [3](https://helpdesk.bitrix24.com/open/25813887/) [1](https://helpdesk.bitrix24.com/open/25788799/). These are design references, not dependencies or vendor certifications.

**Local evidence:** strict build, 65 local database/API/browser executions and 22 compatibility checks passed. The review guide was checked at 320/390/1366 px; direct disconnected setup at six widths. 123 paths, 49 Step M engineering inputs `9e6b038fa682f2610ee5ee2805cd2dabb85a138a962c0be14f21c3f7067f4820`. Compare the full checker inventory for independent review. No hosted action or spend. Step O NO-GO stands. 0/13 independently accepted, 22 blockers; human accessibility, performance, security and recovery decisions pending. GATE-19 pending; GATE-20 not authorized; Phase 2 locked. Earlier handoffs below are historical.

## Step P dashboard and developer review

**C30/H30 · Design feedback only.** C29: V01 returned for changes; V26 not reviewed despite positive feedback on the disconnected preview. V02/03/04/05/12/13/14/15/24/25/32 looked right, with follow-ups below. No screen accepted as UAT. [Retest guide](../tests/security/README.md#c30-design-retest). Previous entries below are historical.

- V01: inspect daily volume as a line or bars, compare current stages for the selected intake cohort, or expand the daily table. Filters and chart changes use the existing authorized snapshot. Won is a deal outcome, not an enquiry stage.
- V03: List, Kanban and Timeline share the same page (up to ten enquiries), filters, masking and actions. Board counts are page counts; totals above the board are not. Timeline orders actual creation timestamps in workspace time. No planned end dates, scheduling, custom workflow or drag-to-write. View changes do not fetch extra pages. This is not a capacity benchmark.
- V12–15: only owners request; another workspace owner or administrator must approve within ten minutes. Choose a minimal scope or event and a 1/7/30-day lifetime from request. Edit before submitting. For planned rotation request a replacement under a distinct label, test then revoke the old key; for compromise revoke immediately. Replace rather than silently expanding approved access. Webhook changes and resuming paused simulations require revocation and a new request. Owners and administrators can inspect history per destination within the latest 100 developer events. No supervisor or reporting-line entitlement.
- Only a freshly verified owner can confirm removal after explicit key revocation. `DELETE /api/console/key` uses existing workspace context and JSON id/revision. Success 204, role/freshness denial 403, stale or unavailable 409. Inventory metadata is removed, not audit events or opaque tenant-bound references. Expired/invalidated entries cannot be deleted or newly revoked under current rules. These and webhook records still count toward 50; review retention before production. No real keys, endpoints, payments or deliveries.
- V24: on Team, a workspace owner requests an export; a separate workspace owner or administrator approves within ten minutes. Only the requester collects once. This is separation of duties, not departmental hierarchy. A sole owner without an eligible second person cannot self-approve.

**Design references, not implemented integrations:** least privilege, rotation, secret storage and audit review [1](https://docs.stripe.com/keys-best-practices); staged replacement [2](https://docs.stripe.com/keys); narrow subscriptions, HTTPS, secret verification, asynchronous processing and duplicate delivery handling [1](https://docs.github.com/en/webhooks/using-webhooks/best-practices-for-using-webhooks). Real credential handling, signed delivery, retries, reconciliation and retention policy require separate approval and validation. Our review window, role rules and quotas are local policy, not vendor requirements.

**Local evidence:** strict build, 60 database/API/browser executions and 22 compatibility checks passed. Includes migration rehearsal with populated audit references, concurrent delete, role projections and request counts. Chromium checked chart, board, timeline and webhook layouts at 320/390/900/1366 px. Disconnected setup passed six widths and embedded draft completion three. 121 paths; 47 Step M engineering inputs `d0cce99203688884e2885fe77ff6c31da427fea9c33ac90e65916217390a3619`. Use the full checker snapshot for independent review. No hosted work or spend. Step O NO-GO stands: 0/13 independently accepted, 22 blockers, human accessibility, performance, security and recovery decisions pending. GATE-19 pending, GATE-20 not authorized, Phase 2 locked.

## Step P V26 onboarding redesign

**24 December 2026 UTC · C29/H29 · Owner requested a major redesign; awaiting retest.** This supersedes the C28 checklist instructions, not the identity controls. The disconnected Overview now uses one inline setup form instead of a chain of dialogs. Name, time zone and accent are reviewed together. The desktop/mobile illustration reflects the selection but is not customer data. **Finish setup** confirms the three values in this tab without a form submission or API write. Unfinished edits are local to this screen. Reload discards the draft. **Continue to settings** opens V02; it does not activate an account.

The new palette includes all four existing colors and twelve additional choices. Color picker offers a draggable saturation/brightness field and keyboard-accessible hue, saturation and brightness sliders. The device picker and six-digit HEX input work in both modes. The same editor is in the Brand color dialog. No profile format, permission or backend changes. Light colors retain their exact swatch with darker controls for readability.

**Local evidence:** strict build, 59 local database/browser executions, 22 compatibility and 13 governance checks passed. Chromium exercised setup and reset at 320, 390, 640, 900, 1140 and 1366 CSS pixels. An initial embedded review blocked form submission. After switching to a local button action we verified the completion heading inside the restricted frame at 320, 390 and 1366 px without adding permissions. [Owner retest](../tests/security/README.md#c29-onboarding-retest). Human accessibility and independent acceptance are still pending. No spend or hosted action. GATE-19 pending, GATE-20 not authorized, Phase 2 locked.

Current 120-path candidate, 46 engineering inputs: `3e75e8719b0aa9a972ffb06b29f70cc9ff284bc1c3350aa631f9a6561e49a7ea` using the Step M subset method. Use the current full checker snapshot for review. Earlier entries below describe historical builds.

## Step P workspace draft and custom color

**24 December 2026 UTC · C28/H28 · V26 returned by the owner; corrected locally, awaiting retest.** The previous checklist counted an unavailable identity service as a fourth task and offered only four presets. This candidate changes the C27 engineering inputs. Do not carry over a prior approval or use the historical inventory scripts as current checks.

- **Draft completion:** confirm a name, time zone and color. At 3 of 3, **Continue to settings** or **Explore settings** opens the V02 command menu. Identity status is separately accessible. No account, grant, membership or MFA result is created. Anonymous drafts disappear on reload.
- **Color:** use a preset, native picker or six hex digits with optional leading `#`. The UI saves custom choices as `#RRGGBB`. The avatar and color sample use the exact color; controls can use a darker related shade for contrast. This is the existing workspace profile setting shared by members, not a new per-user override. Only a freshly verified owner or admin can apply changes to a real profile in the synthetic fixture.
- **Data boundary:** [008](../supabase/migrations/008_profile_color.sql) expands the profile constraint without altering grants or rows. The API and database accept the four named tokens or `#` followed by six ASCII hex digits. The [assembler](../supabase/managed/assemble.py), runtime and review package use managed-v6 for fresh disposable rehearsal only, still excluding 007. No hosted migration, live identity connection, deployment or expenditure.
- **Checks:** strict web build, 59 local PostgreSQL/browser executions including 29 CRM tests, 22 compatibility and 13 governance tests passed. Chromium checked the disconnected draft, command menu and reset at 320, 390, 640 and 1366 CSS pixels. The verified fixture saved and reloaded a custom color. Follow the [owner retest](../tests/security/README.md#step-p-v26-retest). No new load certification, independent security approval or human QA08 sign-off. All prior blocker and operating returns remain open.

**Current inputs:** 120 paths, 46 engineering inputs, subset SHA-256 `959de7b402967ae42fc6c88d403758e0f0e94f703c3fff2c78accd67d88ca80d` under the Step M input-map method. Use the current full checker snapshot for approval records. GATE-19 pending, GATE-20 unauthorized, Phase 2 locked. Earlier sections below are historical.

## Step O independent acceptance and final readiness

**23 December 2026 UTC · C27/H27 · RETURN for independent review. No Phase 1 exit.** The owner authorized the review, not acceptance. All 101 automated checks passed again on the frozen candidate. No independent human decisions were supplied for any of the 13 screens. The application, migrations, test programs, packages and governance policy were not changed. No hosted access, expenditure, publication or deployment.

### O1 · What to review

Review the complete working tree, not the README-only Git base `81c166b28ce667ce12204bf2327d6c2663254832`. Before writing this report we checked all 119 paths, repeated both offline builds twice in fresh directories and compared them to C26, including the manifest and separate operator assets. No differences. `release_authorized` remains false. The C27 documentation changes the full inventory and therefore the next build’s manifest; it does not change the five [CRM artifact hashes](#step-m-final-scope-reconciliation-and-acceptance-closure) or [operator build](#step-n-secure-platform-operator-interface-and-v25-completion).

| Frozen reference | SHA-256 |
|---|---|
| C26 full inventory | `f58be3320b0f0ebbab54dd02ed075f117915798683103dd7b55af652e5323093` |
| C26 manifest | `c4929345099293d4016dbc8aa0509db9666611cf6d615bf97c7a8e9e6c5db054` |
| Engineering inputs, 45 paths | `5482a9669fe60ca1277ee3fe3e7e25a4403187d6920df8bcb53ed15b8dd4deae` |

Use the [review sheet and read-only reconciliation](../tests/security/README.md#step-o-independent-review-sheet) to bind the previous evidence to this packet. Record the **current** checker snapshot separately. Stop on mismatch. Do not accept a different revision by similarity.

### O2–O4 · Product, isolation and accessibility

**Tested locally:** 58 PostgreSQL and browser executions (3 initial + 3 restored foundation, 12 operator, 12 event, 28 CRM), 22 managed compatibility, 13 governance and 8 extracted function smoke checks. No skips. Disposable PostgreSQL 17, Python 3.12, local ASGI and Chromium. Reused the newly extracted web assets with matching source API; operator assets built separately. Supplemental measurements below are not counted as extra acceptance tests.

- **UAT — not run by a human.** All 13 bounded surfaces have [positive and stop cases](../tests/security/README.md#step-j-screen-workbook). Use N for V25, not the older missing-screen disposition. Require a separate scope decision for each simulation or substitute. A restricted terminal is not a customer support grant.
- **Security — local regression passed; independent review pending.** Six-role isolation included 60 mixed offers with ten expected denials, p95 131.3 ms. The suite checked tenant projections, revoked authority, export collection, worker fences, case identity, two-person review in addition to the requester, and expiry. The case service is socket-only; its synthetic issuer and the database owner remain trusted. Direct role tests and session checks do not establish production identity custody, incident logging or external audit integrity.
- **QA08 — partial.** An additional disconnected CRM run checked nine states per profile at 1366×768, 900×640, 1280×900, 640×450, 320×360, 390×844, 844×390 and 320×720 CSS pixels. No page errors or probe failures for horizontal fit, visible button/input/select size, transition duration under reduced motion or sampled accessible names. Touch was emulated on the two 390/844 profiles; forced colors on 320×720. This is not native zoom, physical touch, speech output, another engine or full contrast certification. V25 had its own two browser tests, not this matrix.

### O5 · Capacity evidence, not a service commitment

Three sequential fresh local clusters, two short probes followed by one pilot. On each, two workers drained 1,000 queued events to 500 facts per workspace before the HTTP sample. A 50-offer burst preceded each separate workload. All 150 burst responses were HTTP 200. Pool measurements include connection setup; separate percentiles must not be subtracted to infer request processing time.

| Run | Burst p95 ms | Pool checkout p95 ms | Queue drain s | Fact age p95 s | Subsequent HTTP 200 |
|---|---:|---:|---:|---:|---:|
| Probe 1 | 526.92 | 491.61 | 4.801 | 6.981 | 20/20 sequential |
| Probe 2 | 487.76 | 451.05 | 4.644 | 6.748 | 20/20 sequential |
| Pilot | 495.55 | 463.40 | 4.667 | 6.847 | 100/100 paced |

Pilot: 10 s warm-up, 50 s measured at two offers/s. Nearest-rank milliseconds, including buffered local response, excluding network and rendering:

| Route | Offers | p50 | p95 | p99 |
|---|---:|---:|---:|---:|
| List | 40 | 18.25 | 24.74 | 25.27 |
| Search | 40 | 17.87 | 22.98 | 25.03 |
| Workspace | 10 | 39.75 | 49.83 | 49.83 |
| Capture | 10 | 22.20 | 30.59 | 30.59 |

Paced pool p95 0.79 ms and issuance lag p95 3.01 ms. The samples meet the [proposed budgets](#proposed-acceptance-budgets) for paced routes and queue drain. For ten offers, p95 and p99 are the maximum, not a reliable tail estimate. Burst checkout remains the first bottleneck to investigate. No agreed burst budget, target fleet, peak mix or sustained peak measurement. The earlier long runs were not repeated or independently witnessed here. Do not expand pools or infer a supported customer count from this sample.

### O6 · Recovery decision

In the [compatibility exercise](../tests/security/test_compat.py) the fifth held-capacity request received the expected 503; admission recovered in 0.019 s. The checkpoint was 0.589 s old; isolated restoration and quarantine took 0.535 s. One capture after the checkpoint was absent by design. The retained work was cancelled, not replayed; no stage fact appeared. Sessions were revoked, tenant suspended, epochs changed, links removed, legal hold retained and recorded balances checked. The [separate 007 test](../tests/security/test_cases.py) closed an active case on quarantine; 007 was **not** part of managed-v5 recovery. No customer traffic was reopened. The drill did not measure detection, off-site retrieval, human reconciliation or service resumption. RPO and RTO remain unverified.

### O7–O8 · Decision and required returns

All [22 original blockers](security/BLOCKERS.md) remain open. These are requirements for evidence, not 22 newly observed failures. The following groups account for each blocker once; use the [control register](security/CONTROL-REGISTER.md) for overlapping duties.

| Accountable review | Evidence still needed before accepting the affected scope |
|---|---|
| Identity, data and privacy · SC01/02/10 · B04 B05 B06 B07 B21 | Independently inspect grants, tenant keys, pooled cleanup, operator isolation, consent and restore invalidation. |
| Credentials, ingress and quotas · SC03/08/09 · B03 B09 B10 B18 B19 B22 | Verify provenance, key lifecycle, destination restrictions, budget ownership and reconciliation. Keep absent provider features off. |
| Worker and finance · SC05/09 · B12 B13 | Witness duplicate, interrupted, revoked and replay cases against receipts and journal. Local stage facts do not prove provider delivery. |
| Later channels, realtime and AI · SC04/06/07 · B01 B02 B08 B11 B14 B15 B16 B17 B20 | Confirm exclusions and keep dependent capabilities disabled. Require their own evidence before enabling them. |
| Maintainer and owner · SC11 | Review every change against the exact snapshot, reconcile both histories, attach independent decisions privately. |

**Return order:** product and QA record scope and human results; security reviews the boundary evidence; operations and the owner agree workload and recovery targets before a witnessed retest. The independent owner then records a reasoned decision for that exact revision. Missing evidence, unresolved failures or changed bytes require return, not automatic approval. **GATE-19 pending · GATE-20 not authorized · Phase 2 locked.** The sections below are historical.

## Step N secure platform operator interface and V25 completion

**23 December 2026 UTC · C26/H26 · Local implementation complete; Phase 1 exit remains NO-GO.** All 13 P1 designs now have a bounded local implementation or simulation. This replaces the missing V25 entry in the historical [M assessment](#step-m-final-scope-reconciliation-and-acceptance-closure), not the other scope limits. No screen has been independently accepted here. The owner authorized synthetic rehearsal only under [AD-28](ARCHITECTURE-DECISIONS.md). No customer access, standing support privileges, hosted changes, deployment, external delivery or expenditure.

### What the three operators can do

1. **N1–N2 · Request.** The [separate UI](../ops/v25/src/main.tsx) and [operator API](../ops/cases.py) run under `https://operator.test` in the in-process harness, not a public listener or CRM route. A trusted fixture supplies one fixed case, synthetic workspace alias, requester and two different reviewers. A case-specific one-use MFA assertion yields a distinct Secure, HttpOnly, SameSite=Strict session. No browser directory, case reassignment, resource selection or configurable duration. No membership in the existing operator role.
2. **N3–N4 · Review.** The requester submits; two other assigned operators must approve within five minutes. Each decision uses a locked case revision and session view. A first reviewer cannot approve twice. Denial, withdrawal or cancellation closes the case. The second approval starts a nonrenewable 15-minute window. Operator sessions end 30 minutes from proof; request and vote require proof younger than five minutes. [007](../supabase/migrations/007_cases.sql) enforces time on access even without a browser or sweeper. A one-second sweep records overdue cases in batches of 50.
3. **N5–N6 · Inspect and stop.** Only the submitting session may read waiting, leased and dead-letter counts and oldest open age for that workspace. No payload, contact, message, secret, replay or send capability. A banner shows the workspace, requester, UTC end and countdown. Any assigned participant can end active access. Once committed, later reads are denied. Another open tab learns via polling every two seconds, not instantaneous push. Snapshots clear after ten seconds or earlier on loss of access, hiding or offline events. Previously seen information cannot be recalled. Suspension, staff disablement and restore quarantine revoke open grants; re-enabling does not reopen them.
4. **N7 · History.** State changes, authenticated action conflicts and snapshot reads append case events in the same transaction. The second vote records activation. The UI shows the latest 20 entries. No application edit, delete or truncate privilege. This is not external immutable storage or a record of every invalid HTTP request. Database owners, fixture provisioning and the synthetic issuer remain trusted.

### N8 · Verification and return to owner

**101 automated executions/checks passed, no skips** (not distinct requirements). Disposable PostgreSQL 17: 3 initial + 3 restored foundation, 12 [case tests](../tests/security/test_cases.py), 12 event and 28 CRM access/browser tests. Separate compatibility 22, governance 13 and extracted function smoke 8. The compatibility drill observed admission recovery in 0.021 s, checkpoint age 0.673 s and isolated restore/quarantine in 0.572 s with one deliberate post-checkpoint capture missing. This is not RPO/RTO certification.

Chromium exercised three contexts, confirmation, duplicate-vote suppression, remote termination, history, offline clearing and accelerated expiry. The first run exposed a stale approval action after vote one; the response now accounts for the new vote immediately. Request and active states passed horizontal fit, 48×48 target and accessible-name probes at 320, 390, 900 and 1280 CSS pixels. Keyboard and forced-color interaction were exercised, not full WCAG verification. The browser bridge uses authenticated in-process clients, not real staff logins.

**Reproduction:** [operator review and human checklist](../tests/security/README.md#step-n-operator-review). SHA-256 of the 45 engineering input map in the 119-path checkout: `5482a9669fe60ca1277ee3fe3e7e25a4403187d6920df8bcb53ed15b8dd4deae`. Two offline builds matched. The five normal artifacts are byte-identical to C25; only the inventory manifest changes. The operator assets build separately. From their output root, `find . -type f | sort | xargs sha256sum | sha256sum` gives `0d5302757831ec67ba6258aba91ff7633b680486562c96d849b3730f60a3c8c3`. Neither the operator service nor 007 is shipped in managed-v5 or the CRM archives. Both C25/H25 prefixes were verified and in-memory changes to each rejected.

**Decision requested:** independently review the changed lines and bounded scope, complete security review, human QA08 and UAT, agree representative peak targets and verify recovery under operating conditions. No actual staff provisioning, durable external audit custody or incident operation was tested. B01–B22 remain open. GATE-19 pending; GATE-20 unauthorized; Phase 2 locked. The remainder of this document is historical evidence.

## Step M final scope reconciliation and acceptance closure

**23 December 2026 UTC · C25/H25 · NO-GO for Phase 1 exit.** The local candidate is ready for independent review, not release. The principal product gap is **V25**: a restricted operations terminal is not the timed, dual-reviewed support screen. No support access was enabled. The author cannot accept the substitutes below, certify accessibility or grant GATE-19. GATE-20 is not authorized; Phase 2 remains locked.

**Decision needed now:** the owner should decide whether the local milestone requires the original V25 design or an explicit scope revision keeping support disabled. Record the same implement-or-revise decision for each bounded surface below. Silence is not a waiver. Then have independent reviewers use the [C25 checklist](../tests/security/README.md#step-m-independent-acceptance) and [screen workbook](../tests/security/README.md#step-j-screen-workbook). Review this packet first; Steps A–L below describe earlier candidates, not current sign-offs.

### M1–M2 · Requirements, screens and roles

Against the [product baseline](MASTER-PRODUCT-SPEC.md), [requirements](REQUIREMENT-TRACEABILITY.md), [features](FEATURE-REGISTRY.md) and [screen index](design/SCREENS.csv): 11 requirements have some local evidence, ten need later work. Of the 13 P1 designs, 12 have a bounded local implementation or simulation and **one is absent**. These are dispositions, not 12 UAT passes. All 13 await independent disposition. No hosted access, customer records, live credentials, spend or external delivery.

| Phase slice · requirement | Local evidence in C25 | Return before acceptance |
|---|---|---|
| 1A–1B · REQ-HIST-001 | Pinned toolchain, offline packages, paired ledgers, 113-path inventory. | Review the whole working tree, not only the README-only base commit. Confirm private evidence handling, dependency provenance and reviewer independence. |
| 1C · F00 · REQ-AUTH-001 | V26 draft and synthetic provisioning; V05 sessions, step-up, virtual passkeys, revocation. | Real enrollment, physical authenticators, trusted issuer and recovery policy. A draft never creates a workspace. |
| 1D–1E · F00 · REQ-TEN-001 | Role-specific reads, masked data, epoch-based invalidation and fenced stage work. | Validate grants, pooled reuse, identity switching and coverage of each data store independently. |
| 1F–1G · F08 · REQ-TOOL-001 | V12 inventory and V13 approval requests are metadata only; V14 fixed webhook simulations and V15 restricted history have no network path. Vault uses isolated adapters. | No live authentication, rotation service, delegated delivery, approved external keys or MCP. Verify custody and revocation before any real grant. |
| 1H · F11 · REQ-PAY-001 | V24 owner journal, quota, reserve and release checks. | No top-up, refund, settlement or actual money movement. Review hold reconciliation separately. |
| 1H · F12 · REQ-OPS-001 | Plan and queue review, restore quarantine and backlog warnings. V25 original **blocked**. | Separate support plane, staff identities, expiry and termination, CMS and partner views absent. No automated recovery. |
| 1I · F01 · REQ-DASH-001 | V01 scoped intake counts, periods, priority, daily table and linked views. | Not the full nine-module menu, live channel metrics, response-time or handoff reporting. |
| 1I · F03 · REQ-CRM-001 | V03 scoped contact history, distinct intentions, bounded fields and transfers, assignment, stage and deal revisions. | Confirm separate views, ID-based assignment and limits. No visit booking, provider inbox or public intake. |
| 1I · F09 · REQ-BRAND-001 | V04 preferences, team, workspace branding and local alias previews. | No DNS, TLS activation, proof-loss recovery or child provisioning. |
| 1H–1I · F09 · REQ-PRIV-001 | V03/V04 restriction, export gates, consent receipts and hold-aware redaction. | Approve retention, backups, transfer and deletion policy. Local withdrawal is not evidence of marketing suppression. |
| 1I · F13 · REQ-UI-001 | V02 permitted destination search; V32 offline lock, verified re-entry and no automatic resubmission. | Not global record search, installable PWA or persistent offline drafts. Complete human QA08. |
| 1J · independent decision | Reproducible local submission, no self-approval. | Independent owner must record a decision on this exact candidate; no authorization to ship. |

**Explicitly not delivered or tested as live integrations:** F02/F10 (REQ-META-001, REQ-INBOX-001, REQ-INBOX-002, REQ-CAST-001); F04/F05 (REQ-AI-001, REQ-AI-002, REQ-FLOW-001); F03 calendar, F06/F07 (REQ-VISIT-001, REQ-SOC-001, REQ-SHOP-001). Keep QA09–13 and the 19 non-P1 designs gated. The P1 simulation evidence does not satisfy later slices of the same requirement.

**Role verification:** [test_browser_roles and test_product_workspace_matrix](../tests/security/test_access.py) use two tenants, the same people and contact code, different labels and a second manager-only record. Browser projections now run in the repository suite, not an external supplement. Both managers saw two records, team and developer destinations; only `workspace_owner` saw the wallet and developer request form. `admin` cannot self-elevate. `supervisor` saw the linked case without qualification; `sales_agent` could qualify the assigned case; `readonly` saw only the masked case without deal details; `content_manager` had no enquiry destination. These checks also cover filtered search and clearing private views offline. A separate concurrent API test checked 50 authorized or masked reads and ten expected denials. No synthetic identity establishes real staffing.

### M3 · Security disposition

**All 22 [stop-ship entries](security/BLOCKERS.md) remain open.** The [J evidence table](#stop-ship-reconciliation) remains a historical reference; these [control](security/CONTROL-REGISTER.md) updates supersede the earlier absence of queue evidence. No newly asserted production vulnerability or waiver.

| Control | B IDs | Technical evidence and remaining requirement |
|---|---|---|
| SC01 / SC02 | B04 B05 B06 B07 B21 | Sessions, revocation, two-tenant projections and cancellation/rollback tests. Review actual identity, runtime grants, tenant relationships and contract evolution. |
| SC03 | B03 B09 B10 | Envelope checks only. No OAuth or provider rotation; require verified ownership and key custody. |
| SC05 | B12 B13 | [K](#scope-and-evidence-for-sc05) implements two local consumers. [Event tests](../tests/security/test_events.py) exercise duplicate receipt, interruption, authorization and review. Local technical return addressed; require independent review. No external receipt guarantee. |
| SC08 / SC09 | B18 B19 B22 | Request bounds, synthetic quotas and offline inventory; not real ingress protection, media quarantine, commercial rate policy or fair production capacity. |
| SC10 / SC11 | B04 B05 B08 and governance | Restore invalidation and human-controlled replay. Verify protected logs, independent operator identities, documented retention and actual response ownership. |
| SC04 / SC06 / SC07 | B01 B02 B08 B11 B14 B15 B16 B17 B20 | No provider effect, takeover, realtime or model/tool authority. These gates remain before their dependent phases. |

### M4–M5 · Corrections and operating limits

- **V02 fixed locally.** Across six Chromium profiles the previous dialog opened on Close and Arrow Down left focus in the field. [SettingsSearch](../apps/web/src/main.tsx) now starts in the field, announces the result count or empty state, moves actual focus with arrows and retains native Tab, Enter and Escape. Results derive from the current permitted pages. Keyboard tests cover no results, return focus, repeated shortcut and navigation. Strict TypeScript caught a possible missing target during implementation; the guarded lookup passed the rebuild. Native 200% zoom, screen reader speech, touch hardware and a second browser engine remain unverified.
- **Burst capacity remains open.** Three separate 50-offer probes per variant, order baseline / trial / trial / baseline / baseline / trial, all 300 returned 200. A 16-entry local runtime statement cache produced p95 values 808 / 779 / 528 ms versus 581 / 567 / 610 ms without it. The shared host was not controlled for interference. No reliable improvement: reverted the trial and verified the API bytes against C24. Do not raise the pool cap or treat the [L paced runs](#step-l-performance-accessibility-and-operational-readiness) as burst capacity. Agree peak concurrency and a burst target before further tuning.
- **C25 short pilot:** 100/100 paced responses returned 200. List/search/workspace/capture p95 25.74 / 25.04 / 52.81 / 25.48 ms. A separate 50-offer burst returned 200 at p95 595.75 ms, with p95 pool checkout 545.88 ms. Two workers drained 1,000 stage events in 4.645 s (p95 age 7.286 s). The three ten-minute runs belong to C24; they were not repeated for this UI-only application change.
- **Incident and recovery:** [compatibility rehearsal](../tests/security/test_compat.py) measured 0.021 s to readiness and status after controlled overload. Cold checkpoint age 0.591 s; exactly one later capture lost as designed. Isolated restore and quarantine 0.584 s; prior records reconciled, tenant suspended, sessions revoked and pending work cancelled. Not operational RPO/RTO. On queue warnings, inspect tenant state and receipts before any retry; escalate unknown effects, preserve restricted evidence and withhold replay. On restore mismatch keep access off. Require two independent approvers before reopening, not provided here. No real alerts, off-site backups or key recovery tested.

### M6–M8 · Frozen local review candidate

**89 automated executions/checks:** 3 initial + 3 restored + 12 event + 28 access/browser + 22 compatibility + 13 governance + 8 function checks. The twelve browser role/workspace subcases are inside one method, not twelve additional passes. No skips in these runs. Separately checked nine disconnected states at six viewport profiles. Offline TypeScript/Vite build succeeded with the two known Lucide directive warnings. The [independent checklist](../tests/security/README.md#step-m-independent-acceptance) identifies unexecuted human checks.

C25 review identity: SHA-256 `d50831047113904bb705bc8d98044b3f828e44d2b8b2488a823f77dcfc82c06b` over 39 engineering inputs including worker, tests and governance code. Use the **complete** checker snapshot in the handoff and each build's manifest as well; the subset excludes narrative and is not a signature. No commit, tag, remote publication or deployment. Five offline artifact SHA-256 values, `release_authorized=false`:

| Artifact | SHA-256 |
|---|---|
| application.tar · 10 members | `29f4b35fe9654b01b4bc38015d4481d8e67e0a8d3438edea8c39f9fa6363dd74` |
| function.tar · 13 members | `09761e2166a02119d1eb2b6bbc5f7ee25ecc022fc951768b3dd9e6a8ef6cbc3a` |
| worker.tar · 2 members | `ae9ad23240cbac96e17bcf9acac4a409e01c425b17678cb1217b6c11e86e1376` |
| managed-v5.sql · fresh rehearsal only | `98f3c91d45f63e549875ed788036d8dba4a0c45caf70d1626fc6cbeaff3e79ba` |
| sandbox.example.toml | `a812768a7eeec581a1a81f782a5935571724eb67fb17fbbe26bc9c48aca3f71a` |

**Handoff:** product owner → independent QA, security, privacy and operations reviewers → independent owner decision. Any implementation change invalidates the affected evidence; rebuild and recheck before acceptance. The owner's future private commercial stack requires its own explicit authorization after development and QA. Local milestone acceptance alone cannot authorize it.

## Step L performance accessibility and operational readiness

**23 December 2026 UTC · C24/H24 · local engineering evidence only.** User approved a Phase 1 readiness exercise. This packet measures synthetic work on disposable PostgreSQL 17, not the capacity of a hosted service. No provider access, new dependencies, real data, spending, external delivery, publication or phase change. [Repeat the drill](../tests/security/README.md#step-l-local-readiness-drill) before relying on results. No independent human has signed the candidate.

### L1–L2 · Workload and results

Used the [J proposals](#proposed-acceptance-budgets) as test criteria, not binding service commitments. Per run: read p95 ≤300 ms, write p95 ≤600 ms, unexpected errors/timeouts <1% including unexpected throttles, recovery after saturation ≤60 s. The [harness](../tests/security/test_readiness.py) checks per-route latency and fails on a missed 500 ms scheduling interval. Full HTTP body receipt over local ASGI; not browser rendering, network transit or hosted cold starts.

Three new clusters on the same two-CPU sandbox, staggered 20 s apart and overlapping other QA work. Each: two tenants, 100 synthetic contacts and 500 enquiries per tenant, six roles provisioned, four owner clients. One minute warm-up then ten minutes at two offers/sec **per cluster**, 80:20 workspace split. Two signed session renewal rounds with context readback per run; no admission limit changes. Setup, warm-up and renewal requests excluded from route counts. Pool checkout includes renewal reads. [Separate mixed-role check](../tests/security/test_access.py): 12 concurrent sessions, five rounds, 50 scoped or masked reads and ten expected content-manager denials, p95 115.6 ms. No cross-tenant records observed.

**Paced result: 3,600/3,600 HTTP 200, zero unexpected errors, no missed intervals.** All four routes met the proposed p95 criteria on each run. Values below are nearest-rank **p50 / p95 / p99 in milliseconds**, not averages across trials.

| Operation | Samples per run | Run 1 | Run 2 | Run 3 |
|---|---:|---|---|---|
| List | 480 | 19.83 / 32.96 / 52.58 | 19.75 / 35.89 / 54.81 | 19.93 / 31.56 / 66.21 |
| Search | 480 | 19.71 / 34.59 / 55.03 | 20.26 / 32.46 / 49.12 | 19.51 / 29.77 / 37.65 |
| Workspace | 120 | 48.95 / 79.35 / 122.37 | 43.28 / 66.61 / 74.47 | 43.35 / 62.17 / 77.69 |
| Capture | 120 | 20.26 / 30.62 / 58.34 | 22.24 / 34.81 / 47.64 | 21.30 / 31.32 / 43.47 |
| Pool checkout | 1208 | 0.48 / 0.87 / 1.21 | 0.51 / 0.83 / 1.09 | 0.51 / 0.82 / 1.01 |
| Issuance lag | 1200 | 1.96 / 3.05 / 5.27 | 2.00 / 3.00 / 3.73 | 2.06 / 3.07 / 4.24 |
| Burst, separate | 50 | 391.91 / 575.02 / 599.88 | 522.98 / 898.40 / 945.45 | 344.84 / 554.93 / 581.71 |

**Capacity warning:** 50 simultaneous offers per cluster all returned 200, but burst response p95 was 575 / 898 / 555 ms; runtime pool acquisition p95 was 543 / 805 / 512 ms. Do not extrapolate paced results to a burst or increase the connection cap. Investigate demand shaping and queueing before selecting commercial capacity. This burst and the separate managed rejection drill are not part of the paced SLO sample.

### L3–L4 · Backlog and database work

Two peers started with 1,000 pending outbox entries each run. Required 2,000 completed lane transitions, exactly 500 local facts per tenant, p95 age ≤30 s and drain ≤300 s. The HTTP workload followed the drain with consumers idle; new captures were reconciled against pending work, not included in throughput.

| Run | Insert to fact p50 / p95 / p99 (s) | Drain (s) | Facts/s |
|---|---|---:|---:|
| 1 | 5.365 / 7.413 / 7.418 | 5.293 | 188.9 |
| 2 | 6.268 / 8.706 / 8.763 | 6.177 | 161.9 |
| 3 | 5.247 / 7.576 / 7.591 | 4.769 | 209.7 |

[Worker change](../services/workers/local.py): cache up to eight prepared statements on a dedicated local connection, **not** query results, identity decisions or authorization. Explicit empty password prevents user-file fallback for peer authentication. No changes to RLS, SQL, pool limits, API or managed settings. A disposable planner row-estimate experiment did not justify a migration. In six additional fresh probes alternating the extracted C23/C24 worker (K, L, L, K, K, L) with the same SQL, C23 took 6.731 / 6.572 / 6.405 s and C24 took 4.953 / 4.703 / 4.395 s. Median drain time was **28% lower**. Small shared-host sample, not a guarantee.

### L5 · QA08 accessibility

Observed an enabled field border at **1.44:1** against white. [CSS](../apps/web/src/style.css) now gives **3.81:1**; also strengthened muted text, placeholders and chart bars. OS forced colors now retain visible swatch names and selection. [Browser regression](../tests/security/test_access.py) checks all four palettes at 320, 390, 900 and 1366 CSS px, contrast samples (4.5:1 normal, 3:1 large text and field borders), accessible names, keyboard access to daily table data and forced-color labels. Existing compact rail, 48×48 target, reduced motion, modal focus, disconnected and responsive checks passed. Additional extracted-artifact probes: 12 role/workspace projections and six disconnected viewport profiles × nine states. No full WCAG claim: human speech, physical touch, native 200% zoom, another engine, clipping, backgrounds and independent UAT still require review.

### L6–L7 · Operations and recovery

- [Terminal](../ops/console.py) adds signals to `queues` without exposing new customer records. [Triage simulation](../tests/security/test_events.py) exercised delayed work, expired lease, escalation, single-fact reconciliation, suspension and dead letters. Warnings use the oldest job, not p95. No real paging or autonomous remediation.
- [Managed rehearsal](../tests/security/test_compat.py): four occupied admissions, non-cacheable 503 on the fifth, then healthy readiness and status **0.022 s** after release. Separate stale controls, quota stops and interrupted writes remain covered. This is a controlled admission test, not production incident response.
- Compared cold-copy file digests before startup. Restarted the original, committed one extra enquiry, then simulated loss. **Checkpoint age 0.822 s; one known later capture and its contact/intent missing as expected.** Isolated restore, quarantine and verification took **0.720 s**. Earlier business records, legal hold, consent and ledger reconciled. Sessions revoked, grants invalidated, work cancelled, tenant suspended. The proposed 15 min recovery point and 4 h service restoration objectives are **not certified**. This short interval does not prove backup cadence. No independent key recovery, off-site restore, point-in-time replay or approved reopening occurred.

### L8 · Candidate and decision

**88 regression executions/checks**: 3 initial + 3 restored + 12 event + 27 access/browser + 22 compatibility + 13 governance + 8 extracted function probes. No skips in the reported regression. Load runs, comparison probes and supplemental browser contexts are separate. Strict TypeScript and offline Vite build passed with two existing Lucide directive warnings. [Review package](../ops/package.py), SHA-256, release authorization false:

| Artifact | SHA-256 |
|---|---|
| application.tar · 10 files | `8d7ba1f8c0719478ec74ef95e2c64997152f59c1c8cc4989410f5b9ef6a4dca3` |
| function.tar · 13 files | `e4ddf16a131e006100fd9383c6d067a84438b39ca72dfc4095ea35e823b0d683` |
| worker.tar · 2 files | `ae9ad23240cbac96e17bcf9acac4a409e01c425b17678cb1217b6c11e86e1376` |
| managed-v5.sql · unchanged, fresh rehearsal only | `98f3c91d45f63e549875ed788036d8dba4a0c45caf70d1626fc6cbeaff3e79ba` |
| sandbox.example.toml · unchanged | `a812768a7eeec581a1a81f782a5935571724eb67fb17fbbe26bc9c48aca3f71a` |

**Decision: no Phase 1 exit.** Product and security owners must review scope including SC05, agree representative capacity and service budgets, assign independent reviewers and complete the [screen workbook](../tests/security/README.md#step-j-screen-workbook) against C24. Retain the [mandatory returns](#mandatory-returns), including operational ownership, alert response, retention and recovery. B01–B22 not independently cleared. GATE-19 pending, GATE-20 not authorized, Phase 2 locked. Any commercial release on the owner's private stack requires separate development completion, QA and explicit approval.

## Step K durable event infrastructure and reliability completion

**23 December 2026 UTC · C23/H23 · local engineering pass, Phase 1 exit still blocked.** The user approved Step K to address [Step J return 1](#mandatory-returns). A synthetic enquiry can now survive a worker interruption and produce one local stage fact per occurrence. This is not a messaging inbox, webhook verifier, general event bus or exactly-once delivery guarantee. J below describes the earlier candidate. No hosted access, new dependency, spend, real data, outbound delivery or change to commercial deployment plans.

### Scope and evidence for SC05

| Slice | Implemented boundary | Evidence and limits |
|---|---|---|
| K1 · outbox | [006](../supabase/migrations/006_events.sql) appends work and revision history in the same transaction as `enquiry.created`, `enquiry.qualified` or `enquiry.closed`. | Aborted capture leaves no contact, enquiry, work or work log. Concurrent identical intents produce one receipt. No backfill or implicit subscription to other events. |
| K2 · inbox | `outbox.v1` → `forward` commits `inbox.v1` before acknowledgment. `inbox.v1` → `project` commits rank fact and completion together. Unique tenant/source/lane and tenant/entity/rank. | Duplicate receive returns the existing receipt outcome. Reversing three stages never regresses maximum rank. Counts reflect **processed facts**, not authoritative CRM totals or conversions. |
| K3 · consumer | [Local worker](../services/workers/local.py) checks its peer role, allowed routines and both registry entries. Database selects a tenant then one due ticket with skip-locked claims; the worker gets no CRM payload. | Two peers compete across two tenants. CLI, incorrect role and registry drift tested. Bounded batches, not a daemon, external broker or throughput guarantee. |
| K4 · failure | 30 s fenced leases, three claims per cycle, 24 h original deadline. Explicit transient retry uses 2–4 then 4–8 s jitter, respecting a longer retry floor. Permanent rejection or exhausted attempts park work. | Expired fence cannot commit. Tests advance selected timers in fixtures. Unknown connection outcome stops processing; the next run checks durable state. No automatic replay. |
| K5 · authority | Fresh scoped producer; actor and assignee membership generations, suspension and deadline checked again. Reassignment, restriction, withdrawal and suspension cancel unfinished rows, including reviews. | Tests change authority after claim, including agent removal and privacy changes. Unknown consent permits only this internal projection, never outreach. Worker, API, issuer and operator roles are separate. |
| K6 · operations | [Terminal](../ops/console.py) reports counts, oldest age, overdue leases, stage totals and paged dead tickets for one workspace. Request and approval bind one revision to distinct operator sessions within ten minutes. | Wrong tenant, self, stale, revoked requester, expired review and repeated replay denied. Only one replay cycle per ticket, no replaced payload or deadline extension. Synthetic database identities, not real staffing or MFA evidence. |
| K7 · recovery | [Queue tests](../tests/security/test_events.py) interrupt after claim, after receipt before ack and after projection before commit. [Cold restore](../tests/security/test_compat.py) quarantines pending work. | Reclaim replaces the fence, receipts reconcile without resend, uncommitted facts roll back. Restored work is cancelled and audited, not automatically resumed. Not a power-loss, PITR or regional recovery drill. |
| K8 · regression | CPython 3.12, PostgreSQL 17, Chromium, pinned offline build. [Runbook](../tests/security/README.md#step-k-queue-drill). | **86 automated executions/checks**: foundation 3 + restored 3 + queue 11 + access/browser 26 + compatibility 22 + governance 13 + extracted function smoke 8. No skips in these runs. Not 86 distinct tests. |

**Observed correction:** the added opt-out guard initially referenced an ambiguous `revision` during capture. Both disposable suites failed; qualifying the work revision and repinning the reviewed migration fixed it. The browser run and managed rehearsal passed afterward. Supplemental J-style checks against K artifacts passed six role projections in each of two workspaces and nine disconnected states at each of six viewport profiles. These author-run probes are not independent UAT. The isolated managed restore measurement (0.360 s) is diagnostic only. No QA15 load budget, physical devices or human accessibility test claimed.

### K artifact identity

[Offline packager](../ops/package.py) · SHA-256 · `release_authorized=false`. Compare the manifest inventory separately; it includes the documentation and both ledgers. The operator terminal is not distributed. The separate worker archive contains only the consumer and the existing asyncpg pin; it is **not** a hosted function or service.

| Artifact | SHA-256 |
|---|---|
| application.tar · 10 members | `1961a5708ff7b206c456947fb6d57d83a66ab4d32b664b46defd04d116efff31` |
| function.tar · 13 members | `5e588f4c8e0f5371c635e836d8062102cc45fd5b17d6ead63d31eca7885a8f8f` |
| worker.tar · 2 members | `6f2ccdfb539935d340a59fcc14af2be0771865537d294363adfe4d786542b0a9` |
| managed-v5.sql · fresh rehearsal only, worker NOLOGIN | `98f3c91d45f63e549875ed788036d8dba4a0c45caf70d1626fc6cbeaff3e79ba` |
| sandbox.example.toml | `a812768a7eeec581a1a81f782a5935571724eb67fb17fbbe26bc9c48aca3f71a` |

**Decision requested:** product and security reviewers should assess this limited SC05 implementation and record their decision against C23, not sign the previous build. Retain [J returns](#mandatory-returns) for scope, manual QA08, approved QA15 budgets, operations and independent review. Define queue retention, backlog limits, alert escalation, staffing and recovery targets before operational use. Provider verification, real transport, channel permission checks and external outcome reconciliation remain unimplemented. B01–B22 not independently cleared; GATE-19 pending, GATE-20 not authorized, Phase 2 locked. Commercial deployment remains reserved for the owner's future private stack after development, QA and explicit approval.

## Step J independent verification and final acceptance review

**Recommendation: return for evidence and scope decisions. Phase 1 exit is blocked.** The Step I software was reproducible and the selected local contracts passed. That is not approval of the full product. The user authorized this review, not a release. The author ran the technical checks; **no independent human has signed this packet**. GATE-19 pending · GATE-20 not authorized · Phase 2 locked.

**Owner actions:** (1) decide the five [mandatory returns](#mandatory-returns), (2) approve or amend the [proposed acceptance budgets](#proposed-acceptance-budgets), (3) assign an independent reviewer to complete the [screen workbook](../tests/security/README.md#step-j-screen-workbook) and [decision record](#decision-record). No account access, hosted changes, customer data, live credentials, external delivery, payment or expenditure. No application, schema, build, dependency, test-code or policy changes in this review.

### Frozen candidate and rerun

C22/H22 · 2026-12-21 · **Reviewed input C21/H21**, branch `arena/5b41944c-saas-conversational-crm`, base `81c166b28ce667ce12204bf2327d6c2663254832`. The base alone is not the application. The full candidate includes untracked work. This is a hash freeze, not a signed release, Git tag, remote copy or immutable archive. Only review documents and the two ledgers change after the freeze.

| Identity | SHA-256 |
|---|---|
| C21 inventory · 109 paths | `a095528139f49e760f60228ad9c0f3abba317feecc0cb33034c8c6549d8f95fb` |
| Engineering subset · 35 files, unchanged through C22 | `25517139ba101f95c8ee03cbeebbc9048298fd83575e1333f5675f0202ca19eb` |
| C21 manifest · release_authorized false | `f95b9a92c6e96c3e65e1c42c1a320bb922d8742b9e72ca186958385ce40f3376` |
| application.tar · 10 members | `f53845056d274bf0386e984f939e20f89ce1f47d34f6af5be07b107337d38dc7` |
| function.tar · 13 members | `63ad519df0eb8d077635b7836586babd3aaf6e9ef9c7973594450125ddfb6f2e` |
| managed-v4.sql · fresh disposable only | `8a0c8ce09c2a8fd56b38f5a1e2c7c25741a0bb75383b0fec6ab849ab9b4c5f5c` |
| Inert settings template | `a812768a7eeec581a1a81f782a5935571724eb67fb17fbbe26bc9c48aca3f71a` |

Follow the [offline instructions](STEP-C.md#reproduce-offline) and [replay notes](../tests/security/README.md#step-j-replay-notes). A post-report manifest must name its **new** full inventory. Compare the four artifact hashes and engineering subset to the above, not a new manifest to the old manifest. Reject unexplained drift. Keep the exact reviewed copy and approvals in controlled evidence storage; an unsigned local manifest is not provenance.

**Tested** with CPython 3.12.13, PostgreSQL 17.12, Node 22.22.3, Vite 7.3.8 and Chromium 158.0.8127.0. Fresh offline typecheck and build passed with two nonfatal Lucide directive warnings. All five C21 output files matched the prior build byte for byte. Verified both member lists, contents, modes, public trees, Python sources, lock and standalone SQL before running from a temporary directory using the **extracted portable API and web assets**, copied test fixtures, SQL sources and operator handler. No production DB target or provider bindings.

| Automated evidence | Observed | What this does not establish |
|---|---|---|
| [Foundation](../tests/security/test_foundation.py) + [access](../tests/security/test_access.py) | PASS 3 initial + 3 restored + 26 access/browser executions | 29 distinct methods, not 32 independent scenarios. In-process ASGI, synthetic identities, virtual authenticator. |
| [Managed compatibility](../tests/security/test_compat.py) | PASS 22 methods, including loopback TLS, cancellation, admission and quarantined restore | Not a hosted migration, external identity service, private infrastructure or operational recovery test. |
| [Governance](../governance/test_check.py) | PASS 13 policy tests | No independent review, signed supply chain, hosted enforcement or comprehensive secret clearance. |
| Extracted disconnected function | PASS 8 response checks with no-store: root/live/status 200, ready 503, workspace 401, source/lock-layout/config requests 404 | Readiness refusal is expected. No routed service or browser-cookie deployment proof. |

**75 executions/checks, no failures or skips in the counted run.** Separately, an external Chromium harness checked all 12 role/workspace combinations below. The first temporary runner selected the existing suite rather than the extra case; no duplicate credit. The corrected run reported 12 individual passes. Also checked nine disconnected shell states in each of six viewport configurations, including simulated touch, reduced motion and forced colors; no reported layout, checked-name or page errors. These spot checks are not assistive-technology acceptance.

### Requirements and role reconciliation

All 21 [requirements](REQUIREMENT-TRACEABILITY.md) are accounted for below. Local evidence means **only** the named behavior was exercised. The [feature registry](FEATURE-REGISTRY.md) and [screen inventory](design/SCREENS.csv) are scope references, not sign-off. Evidence locators refer to C21 source lines: [foundation tests](../tests/security/test_foundation.py) F, [access tests](../tests/security/test_access.py) A, [compatibility tests](../tests/security/test_compat.py) C.

| Requirement | Evidence | Remaining acceptance boundary |
|---|---|---|
| REQ-AUTH-001 | F106–217, A162–244, C67–105 · verified claims, stale proof, invitations, virtual passkeys and revocation | Real enrollment, recovery policy, key custody, authoritative revocation and pending-effect invalidation. |
| REQ-TEN-001 | A331–396, C356–406, C537 onward · two tenants, six roles, pooled reuse and rollback | Review every grant and projection; no storage, streams or jobs proof. |
| REQ-DASH-001 | A136–152, A584–603, A699 onward · scoped daily totals, filters, drill-down | Current stages of records created in period, not event conversion rates. No provider feeds, queue-age or response-time evidence. |
| REQ-CRM-001 | A245–330, A431–492 · retry, distinct intent, assignment, search, history, concurrent changes | Human acceptance of bounded fields, transfer limits, conflict handling and ID-based assignment. No booking. |
| REQ-TOOL-001 | A604–669 · proposal, distinct approval, simulated read scope allowed/denied and revocation | No real key authentication, rotation or executable tool authority. MCP remains locked. |
| REQ-BRAND-001 | A644–669 · workspace-scoped drafts and version conflicts | No custom routing or loss-of-proof fallback exercise. Aliases create no child workspace or grant. |
| REQ-PRIV-001 | A397–430, A493–561, C207–279 · hold, restriction, redaction, withdrawal and one-time exports | Not legal erasure, real consent evidence or marketing suppression. Retained records, downloads and backups require policy. |
| REQ-PAY-001 | F hold cases, A562–583, A670–698 · reservations, duplicates, release, caps and reconciliation | No balanced payment settlement, refunds or provider receipts. Paid effects stay off. |
| REQ-OPS-001 | C207–279, C451–552 · quarantine, usage stops and interrupted writes | No active support sessions, independent operator installation, live alerts or witnessed reopening. |
| REQ-UI-001 | A699 onward plus additional browser checks · keyboard, navigation, re-entry and interrupted collection | Complete QA08. No persistent private offline drafts. |
| REQ-HIST-001 | QA14 · inventory, both byte prefixes and paired additions | Independent review of the complete working copy and private retention of provenance pending. |

**Not run, not waived:** REQ-META-001, REQ-INBOX-001, REQ-INBOX-002 and REQ-CAST-001 need official channel, takeover, timing, delivery and suppression evidence; REQ-AI-001, REQ-AI-002 and REQ-FLOW-001 need retrieval, skill and automation controls; REQ-VISIT-001, REQ-SOC-001 and REQ-SHOP-001 need verified booking, publishing and payment receipts. QA09–13 are later-phase cases, not satisfied by local simulations.

**Additional browser cross-check.** Two synthetic workspaces reused the same people and contact code with differing labels. Each had an agent-assigned case and a separate manager-only record. Supervisor and masked reader were explicitly linked to that agent. All rows below passed in both workspaces. API authorization is tested separately from whether a button is rendered.

| Role | Browser observation | API/SQL boundary checked by the suite |
|---|---|---|
| workspace_owner | Both rows, intake, developer requests, team and wallet heading | Fresh manager actions, quota limits, no self-approval, no HTTP ledger editing. |
| admin | Both rows and management views; no wallet heading or developer request form | Can review, not originate owner-only requests or raise caps. |
| supervisor | Linked row and deal view, no intake form or qualification control | Reassignment only within linked scope; lost scope invalidates access. |
| sales_agent | Assigned row, qualification and deal view; no management navigation | Foreign and unassigned transitions denied, old assignment not revived by rejoining. |
| content_manager | No CRM queue, report or management navigation | No CRM projection or console. Does not establish future publishing rights. |
| readonly | One masked row; no case name, code, interest, detail or stage action | No deal analytics, text-match results, mutation or export. |

### Stop-ship reconciliation

**All 22 remain OPEN.** These are design requirements from the [original register](security/BLOCKERS.md), not 22 newly observed defects. Owners follow its F/D/M/W/U designations. “Partial” is evidence for a narrow local behavior. “Off” means the relevant path was not tested or enabled; it is not a pass. Review [SC01–11](security/CONTROL-REGISTER.md) before any disposition.

| ID · owner | Current evidence | Required before closure |
|---|---|---|
| B01 · F | Off · no Meta linkage | Bind verified number to workspace; denial produces no job or charge. |
| B02 · F | Off · no voice dispatch | One authorized, consented and reserved intent across REST and tools. |
| B03 · F | Off · no Google grant | Review state binding, cancellation and per-identity revocation. |
| B04 · D | Partial · F106, C67, A273 | Witness revocation across all active surfaces, including pending work. |
| B05 · D | Partial · A331, A670 | Verify deployed role segregation and real operator identities. Test handler sessions do not prove staffing. |
| B06 · D | Partial · tenant-paired CRM and client records | Independent schema, relation, grant and projection review, including new tables. |
| B07 · D | Partial · C510, C537 | Confirm actual pool reuse, cancellation cleanup and no transaction across remote waits. |
| B08 · M | Off · no bot takeover | Durable pause, fenced work and explicit resume across restart. |
| B09 · F | Partial · F24–80 uses isolated vault adapters | Verified encrypted connection and reload; no false linked state on failure. |
| B10 · D | Off · no provider-token refresh | Parallel relink and refresh isolated by purpose, account and tenant. |
| B11 · W | Off · no messaging clock | Reconcile delayed inbound events per number and enforce expiry at dispatch. |
| B12 · W | Partial · A245 local receipts | Durable inbox/outbox, distinct event identity and interruption reconciliation. |
| B13 · W | Off · no queued consumers | Versioned queue-to-consumer inventory and isolated receipt per handler. |
| B14 · W | Off · no verified callbacks | Verify provider account and durable resource ownership before effects. |
| B15 · M | Off · manual stage changes only | Prove suggestions cannot promote deals, book or notify without approval. |
| B16 · U | Off · HTTP re-entry is not realtime | Authenticated stream, expiry, clean logs and slow-reader isolation. |
| B17 · U | Off · no connected inbox | Cursor repair, draft reconciliation and provider-specific send eligibility. |
| B18 · F | Partial · F106, A206, C451 | Review actual ingress, all routes, verified budgets, overload and error paths. |
| B19 · W | Off · bounded contact files are not media | Encrypted resumable cursor, bounded transfer and uncertain-receipt handling. |
| B20 · M | Partial · A604 simulated permissions | Actual tool and exact effect approval checks, including changed input. |
| B21 · D | Partial · managed-v4 membership and stage contracts | Versioned provider-to-UI round-trip with unknown and terminal states. |
| B22 · W | Partial · A493, C407 synthetic limits | Versioned capabilities, new quote on rate change and fair saturation behavior. |

### Mandatory returns

1. **Product + security, before exit decision:** reconcile SC05 with Phase 1. The [worker contract](../services/workers/README.md) is a specification. CRM receipts and fixed webhook simulations are not a durable inbox/outbox, consumer inventory or restart drill. Require separately authorized local implementation and failure tests, or explicit signed P1 scope revision retaining the stop before any dependent work. Do not silently defer SC05 because providers are off.
2. **Owner + design:** complete the [screen workbook](../tests/security/README.md#step-j-screen-workbook). Decide whether bounded CRM, developer simulations, branding drafts and the terminal are sufficient for the local milestone. Resolve V25 explicitly; it is not a delivered support portal. No waiver enables live effects.
3. **Identity + data + operations:** review enrollment, verified revocation, vault ownership, privileged reviewer provisioning, retention and real recovery. The team flow invites four non-privileged roles only; synthetic second-manager fixtures are not a real approval staffing process. Keep recovery automation and standing support disabled. Require controlled private evidence and an accountable incident route.
4. **QA + operations:** obtain budget approval and independent QA08 results, then separately authorize controlled QA15 execution. No hosted load tests. Record actual capacity, restore loss, elapsed recovery and discrepancy checks rather than extrapolating the samples.
5. **Maintainer + independent owner:** review the full untracked candidate, protected tooling, dependency provenance, sanitized outputs and the [open decisions](KNOWN-ISSUES.md). Record GATE-19 separately. No signed release, commercial stack selection, deployment or GATE-20 authorization is supplied here.

### Proposed acceptance budgets

**For review only — not approved, not measured service levels and not authorization to run load.** Preserve the stricter existing limits. Reject any cross-tenant output, unapproved action, duplicate committed effect, unreconciled money or private content after lock regardless of speed.

- **QA08:** target WCAG 2.2 AA plus the project's 48×48 CSS px interactive target rule. Require zero unresolved task-blocking keyboard, reflow, naming, focus, status or contrast failures. Check 320/390/900/1366 px, compact rail, native 200% zoom, reduced motion, forced colors, all accents, real touch, screen reader and another engine. Require 4.5:1 normal text and 3:1 large text and meaningful controls where applicable. Document exceptions against the standard, not an automated score.
- **QA15 local pilot:** propose two disposable workspaces, 100 synthetic contacts and 500 enquiries each, six roles, 80:20 tenant skew. Four clients **paced at two total API requests/s**, 80% list/search, 10% workspace reads, 10% approved manual CRM writes. Warm up one minute, measure ten, repeat three times with new fixtures. Include setup and refresh in admission planning, use fresh proof as required, never relax caps. Record full request time including body, per-route sample counts, p50/p95/p99, status distribution and pool waits. Proposed per-run p95 ≤300 ms reads and ≤600 ms writes; unexpected errors/timeouts <1% of offered requests. Count unexpected throttles as errors, report expected denials separately. A separate saturation case must reject cleanly and recover within 60 s after pressure ends. For future isolated worker drills propose p95 queue age ≤30 s and backlog drain ≤5 min after restart; current queue evidence is absent.
- **Recovery:** retain proposed core RPO ≤15 min and RTO ≤4 h. Measure from last recoverable committed checkpoint to incident, and incident to independently verified safe restoration respectively. Include key access, legal holds, suspension, revoked grants, balances and uncertain outcomes. Require two-person reopening approval. **Observed only:** 20 local ASGI searches at concurrency four, p50 31.6 ms / p95 41.0 ms; an isolated copy restore plus quarantine took 0.376 s. Neither run exercises these budgets.

### Decision record

**Current result: BLOCKED / RETURN.** Reviewer: unassigned in this record. Date and private evidence reference: pending. No signature inferred. Record each item privately as `ID · exact inventory + artifact SHA-256 · environment · owner · independent reviewer · date · expected vs observed · PASS / FAIL / BLOCKED / NOT RUN · evidence reference · corrective owner and retest date`. No credentials, customer records, personal details or sensitive logs here.

- [ ] Product owner records scope and SC05 decision, including all partial or unavailable screens.
- [ ] Design and QA record signed UAT, assistive checks and agreed workload/thresholds.
- [ ] Security, privacy and operations reconcile each applicable blocker, provenance and recovery with private evidence.
- [ ] Independent reviewer records **accept local milestone** or **return with reasons** for the precise reviewed inventory. Reject stale evidence after changes. No automatic Phase 2 start, remote publication or deployment, even after local acceptance.

## Step I product gap closure and UI completion

**C21/H21 · 2026-12-21 · Local candidate for independent review. Not a production release.** The user authorized Step I. The changes below supersede the matching Step H gaps, not its gates. C20/H20 input `2dc09b931da5262531d763d672c17eee9e889052a0ad170007e7090bc1c50085`, base `81c166b`. Review the entire working inventory, not just tracked files. No hosted changes, spending, external requests from the product, customer records, live credentials or new dependencies. The default disconnected shell has no privileged demo login.

### What to review

| Area | Local journey | Deliberate limit |
|---|---|---|
| I1 · F01 / V01 | Overview → Enquiry performance. Choose today, seven or thirty UTC calendar days and all, high or normal priority. Open the daily data table or select a metric to inspect the matching list. | Counts concern **creation date and current state**, not transitions during the period. New = awaiting review. Won can overlap qualified. Missing provider metrics are unavailable, not zero. No channel filters until channels exist. |
| I2 · F03 / V03 | Contact list → select an active contact → View enquiry history → Deal & history. Exact code, not a text match. Search and page within the selection. Stage and deal counters are all visible records; clear filters resets the list. | Owner/admin contact linking. Intake and reassignment suggest up to 100 eligible sales IDs. Supervisors see linked agents only. The database rechecks assignment. No inferred visits, automatic contact merge or persistent cross-tab selection. |
| I3 · F08 / V12–13 | Developers → API keys. Owner selects a label, read scope and lifetime, reviews and submits. A different manager must approve. Compare simulated operations to the approved scope, inspect results and revoke. | Inventory references cannot sign in. No secret is minted, displayed or stored. No delegated data access, external API authentication or key rotation. |
| I4 · F08 / V14–15 | Webhooks → select synthetic enquiry or won event, choose receipt or rejection simulator, obtain separate review, simulate, inspect Delivery history, pause or revoke. Review log covers the latest 100 workspace console events. | Only two fixed local outcomes; no URL input, network transport, payload, actual delivery, retry or automatic subscription. Pausing stops checks; revoke and request again to resume. |
| I5 · F09 / V04 | Agency branding → preview and review a name, reserved `.test` label and up to eight distinct subaccount aliases. Owner commits a versioned change; admins can inspect. Clear all fields to reset. | Drafts are labels, not memberships, domains or provisioned tenants. DNS unverified, TLS not issued. Trusted origin, login and data boundaries remain unchanged. |
| I6 · F11–12 / V24–25 | Separate [operations terminal](../ops/console.py): show one workspace's quota, suspension status, pending policy decisions and aggregate minor-unit balances. Compare net journal holds to held funds. Propose or separately confirm a plan and limit. | Not a browser admin service, support console, settlement system or emergency-access path. No customer records, payment action or ledger edit in the terminal. No support authority. |
| I7–8 · F13 / V02, V32 | Role-filtered navigation, compact report cards, keyboard-operable disclosures, responsive selectors, locked review forms, expiry and decision feedback. Previous H-A–D regressions retained. | Automated Chromium evidence only. Native zoom, physical touch, speech, cross-engine and independent design review still pending. |

### Authorization and recovery contract

[Workspace UI](../apps/web/src/Console.tsx) · [API](../services/api/product.py) · [SQL](../supabase/migrations/005_workspace.sql). Existing same-origin, bounded JSON POST and session view header required. `/api/console/state` takes `{}` and does not renew idle time. `/brand`, `/request` and `/decision` under that prefix require fresh verification. Only the owner can propose or edit agency settings. Managers can review, revoke and exercise approved simulations. Tenant and actor come from the verified principal, never a caller-selected ID. The client inventory and console log have forced row policies and no direct runtime table grants. Operations use fixed-path functions. The only read scopes are `totals:read` and `pipeline:read`. A denied scope simulation records a denial, not a real grant.

- Each request has one immutable scope, one target and a 1, 7 or 30 day lifetime from request time. Ten-minute approval window, ten simulations per approved record, 50 records per workspace including retired entries. Distinct reviewer, membership epochs, revision and active state checked under database locks. Duplicate active labels conflict. Do not silently remove audit evidence to make room. Inventory state re-evaluates on reads; refresh before review. Expired, revoked and invalidated proposals cannot be reactivated.
- `/api/workspace` adds daily intake aggregates for unmasked pipeline roles and a bounded agent directory for managers or scoped supervisors. `/api/enquiries/page` adds optional `reference`, `days`, `priority` predicates before pagination. Aggregates and detail use active contacts with the same underlying scope. Masked readers get neither reporting nor unmasked matches. Records can change between dashboard and list reads; these are not frozen financial reports.
- Operator commands: `console.py SOCKET WORKSPACE show`, `propose --plan team --limit 200`, then `confirm --plan team --limit 200 --ticket REQUEST` with the same socket/workspace arguments and a **different authorized login**. Use only a separately prepared disposable, non-root, peer-authenticated Unix-socket environment. No credentials, URL or network fallback. The terminal checks the dedicated operator role, refuses customer/issuer/admin privileges and is excluded from both application archives. The stock test runner does not provision interactive staff access. Tests exercise the command handler with two fixture session identities; they do not certify real OS identity provisioning or human separation. Plan changes retain the existing exact-value, capacity and expiry checks and invalidate pending exports. Reconcile before retrying any uncertain outcome.
- Follow the [offline build procedure](STEP-C.md#reproduce-offline). Use five pinned bodies, `managed-v4.sql` and a **fresh** isolated cluster only. Migration 005 replaces the enquiry query signature; no populated upgrade or downgrade is approved. On failure withhold routing and discard the isolated candidate. Do not point the test harness, terminal or SQL at a hosted database.

### Evidence and next decision

- Strict TypeScript/Vite build passed with two nonfatal Lucide directive warnings. CPython 3.12.13, PostgreSQL 17.12, Chromium 158: **3 initial + 3 restored + 26 access/browser executions**. [New checks](../tests/security/test_access.py) include overlapping contact codes, date/priority filters, membership loss, self-review, concurrent approval, expiry, stale writes, simulated denial, pause and quota limits, operator separation and reconciliation. Initial rehearsal caught an obsolete query signature; browser coverage caught an ambiguous select locator. Both were corrected and rerun.
- **22 [compatibility methods](../tests/security/test_compat.py)** passed. Both tenant/role matrices include console visibility. The isolated restore run took 0.384 s including quarantine; the agency drafts and log survived and the pending synthetic hook became invalid through membership rotation. No reopening. This is not production RTO. In one concurrent local test run, 20 correct searches at concurrency four had p50 64.7 ms, p95 98.0 ms. The sample is not a capacity budget.
- Chromium exercised a 30-day report, priority change, filtered drill-down, exact contact history, agency save, key request/revocation and reviewed synthetic webhook receipt, pause and history. The reviewer was a separate synthetic API identity. Report, agency and webhook views were checked at 320/390/900/1366 px for body overflow and visible control size. Six disconnected viewport configurations each covered nine states without reported exceptions. No physical authenticator or real identity provider involved.
- **Return to the [independent checklist](#independent-acceptance-checklist).** Review these new paths against the prior candidate; verify package digests, operator isolation and the local-only scope. Decide what must be delivered or formally deferred before accepting Phase 1. Live enrollment, production key custody, delegated API authentication, domain verification, private-stack operations, manual QA08, agreed QA15 and B01–22 remain unresolved. GATE-19 pending, GATE-20 not authorized, Phase 2 locked. No commercial routing or advancement follows from this handoff.

## Step H final product audit and acceptance preparation

**Decision for the owner: return for review, not Phase 1 exit.** The local CRM can be evaluated with synthetic data. It does not yet meet the full product baseline. In particular, a real user cannot complete trusted enrollment here; the developer and operator journeys below are not delivered; accessibility and performance still need human decisions. **No deployment, release, spend, real data or Phase 2.**

C20/H20 · 2026-12-21 · User approved Step H. Input: C19/H19 inventory `907712f8bc7d6ed06c0501afc27b4908a4437ad6179a89ef08502ca7a7070bf0`, base `81c166b`. Review **all 106 paths**, including untracked files. Use the new checker snapshot and matching manifest from the handoff, not the base commit or the input digest, to identify the candidate. Scope: local browser, authenticated API and disposable database regression, acceptance documents and history protection. No dependency, API permission, SQL or hosting changes. Findings below concern synthetic behavior, not provider incidents.

### Product and design review

Compared the [product journey](MASTER-PRODUCT-SPEC.md), [role plan](PLAN.md), [feature registry](FEATURE-REGISTRY.md), [requirements](REQUIREMENT-TRACEABILITY.md) and **13 Phase 1 rows** of the [screen inventory](design/SCREENS.csv). Visual spot check: the 1280 px disconnected shell uses the [V01](design/boards/V01.webp) light rail, blue selection, rounded panels and whitespace. Its setup illustration and checklist are not an executive dashboard. Other comparisons are workflow checks against the screen descriptions, not pixel matching or design sign-off. Do not populate absent screens with fake channel results.

| Scope and screens | Working locally | Still missing or requiring a decision |
|---|---|---|
| F00 · AUTH, TEN · V05, V26 | Identity proofs, workspace provisioning, invitations, session controls, virtual passkeys and role checks | Shell setup is a tab-local draft. Trusted enrollment, provider revocation, physical keys and operational recovery are unverified. No automatic recovery. |
| F01 · DASH · V01 | Access chart, scoped pipeline counts and deal values. Unconnected channels labeled unavailable. | Access-first dashboard, not the full business overview. No date/channel filters, accessible daily data table or linked waiting queue. No live revenue inference. |
| F03 · CRM · V03 | Contact and enquiry selection, multiple intentions per code, bounded custom fields, stage filters, deal history, assignment and controlled transfers | Separate pages, not a unified tabbed board. Contact detail shows an enquiry count, not linked history. Agent selection uses IDs. Visits and dispatch are separate, later effects. |
| F08 · AUTH, TEN · V12–15 | Internal API checks and restricted roles | No delegated key inventory, issuance, rotation, webhook destinations or delivery history. These four designs are not implemented. Do not enable delivery as a substitute for review. |
| F09 · BRAND, PRIV · V04 | Name, time zone, palette, team administration, sharing consent, restriction, hold-aware redaction | No domain activation, agency/subaccount console, live OAuth, marketing consent or legal erasure assurance. Retained codes, events and backups need policy. |
| F11 · PAY · V24 | Owner-only fresh balance view, caps, journal, reserve/release and duplicate protection | Not a settlement ledger, no top-ups or payment reconciliation. Payment rails are later scope. |
| F12 · OPS · V25 | Separate SQL plan decisions, quotas, admission controls and suspended restore | No operator support UI, CMS, partner dashboard or live alerting. No standing support. Any future support requires separate authorization, expiry and dual review. |
| F13 · UI · V02, V32 | Command search, keyboard navigation, offline clearing and verified re-entry | Search covers accessible settings/destinations, not global CRM search. No offline customer cache, installability evidence or persistent private drafts. Navigation does not implement the full nine-module hierarchy. |

F02, F04–07, F10 and QA09–13 are not passed by these checks. Missing P1 screens need a documented scope decision or separately approved implementation; later integrations stay gated even if their designs are visible.

### Findings and regression evidence

| ID / owner | Observed on the prior path | Local correction and retest |
|---|---|---|
| H-A · UI/privacy | A list refresh failure left an earlier stage confirmation and customer description visible. The new Chromium assertion failed before the fix. | [Enquiries](../apps/web/src/Enquiries.tsx) clears confirmation when reloading and closes deal details on failed list reads. The simulated unavailable response leaves no previous confirmation or interest. Explicit refresh restores the list, not the action. |
| H-B · CRM | The UI offered close while an open deal prevented it at the database. | Explain the prerequisite for open/proposal; close returns after a terminal deal. Browser checked open and won, API checked refusal. No change to database enforcement. |
| H-C · UI/accessibility | Closing contact or deal details removed the focused control. Review replaced its opener. Some timestamps used browser time rather than the saved workspace setting. | [Product](../apps/web/src/Product.tsx) restores row focus, with search/refresh fallback, and focuses Back on deal and privacy review. [Access](../apps/web/src/Access.tsx) and [activity](../apps/web/src/main.tsx) use saved zone labels. UTC aggregation remains explicit. Browser checked focus, Enter re-entry and UTC history. |
| H-D · Privacy/continuity | A delayed, already approved collection response could start a download after offline lock. The interrupted-only browser case observed a download before correction. | Check transfer panel lifetime, tab visibility and connectivity after reading the response. Reset panel on freshness/plan change. Suppress offline refresh. A normal collection downloads once; a second committed collection followed by offline lock does not download or auto-retry. Two consumed events, one file, no pending ticket. A new independent review is required for another copy. This cannot recall a file already downloaded. |

**Role evidence.** [Access tests](../tests/security/test_access.py) `test_product_workspace_matrix` reuses six identities across two tenants with the same code, different names, a sales assignment and a separate manager-only enquiry. In each tenant the owner and admin saw both records and contact details; the linked supervisor and sales agent saw the assigned row; the linked read-only member saw only its masked projection without deal analytics; the content manager had no pipeline. Only managers received controls. Starter export requests were refused for everyone. All foreign deal reads and stage writes were denied, no tickets appeared, all four enquiries remained new, and signed-out reads failed. Additional cases cover changed membership, stale context, fresh proof, dual review and conflicting updates. This is API evidence through restricted runtime roles, **not** six human browser sessions, storage, WS, worker or MCP evidence.

**Reproduction and limits.** Follow [offline commands](STEP-C.md#reproduce-offline) with browser mode and the [test contract](../tests/security/README.md). CPython 3.12.13, PostgreSQL 17.12, Node 22, TypeScript 5.9, Vite 7.3, Chromium 158. No hosted connections. Strict build passed with two nonfatal Lucide directive warnings. On mismatch discard the temporary bundle/cluster and withhold routing; never install the fresh-only managed-v3 artifact over populated data.

- QA01–07: three initial + three restored + 22 access/browser executions passed (28 executions, 25 distinct methods). [Compatibility](../tests/security/test_compat.py): 22 methods passed, including isolated TLS, role limits, interruption and restore. These are selected local assertions, not full acceptance of every QA row.
- QA07: one isolated managed restore and quarantine took **0.477 s**. Three membership epochs changed. The restored copy remained suspended with no live session, team link, invitation, challenge, pending export or plan decision. Compared profile, events, holds, balances, contacts, enquiries, consent and journal; a restricted record remained on legal hold. No traffic resumed. Not a production RTO or data-loss measurement.
- QA08 partial: Chromium with reduced motion, virtual CTAP2 and a synthetic ASGI bridge. Owner flow includes invalid and valid imports, grant/withdrawal and interrupted export. The second manager is an independent synthetic identity driven through the API, not a human approval. Enquiry and contact layout checked at 320/390/768/900/1366 px. Separate shell spot check: nine states each at 1280×900, 640×450, 320×360, 390×844, 844×390 and 320×720; no reported overflow, undersized visible targets, missing checked control names or browser errors. Simulated touch and forced colors do not establish real-device or speech equivalence.
- QA14: C19/H19 added to the immutable prefix checks without changing the path allowlist or pinned regression suite. A proposed edit to the protected suite was rejected and reverted byte-for-byte. Verify the candidate snapshot, archive hashes and governance results separately. Local checks are not hosted CI or independent review.
- QA15 diagnostic: 21 synthetic enquiries, five batches of four concurrent searches, 20/20 correct beyond page one. One local run: **p50 31.9 ms, p95 44.7 ms**. No traffic model, network, external queues or sustained load. No claim about production capacity.

### Independent acceptance checklist

Record a private evidence reference, exact inventory and artifact digest, reviewer, date, expected/observed outcome, exceptions and retest for each line. **Unchecked means pending**, not implied consent. Do not include credentials, personal data or unredacted traces in the repository.

- [ ] **Product owner · 1A/1I:** disposition each missing P1 screen above as implement or formally revise scope. Check invitation and approver staffing, scoped assignment, contact retention and support-off behavior. Test the actual user journey, not the artwork.
- [ ] **Maintainer · 1B/QA14:** reproduce both offline builds, compare member paths/hashes, require `release_authorized: false`, review every change against the prior inventory, verify paired histories and independent protected review. Confirm no private artifacts are published.
- [ ] **Security/data · 1C–1G:** replay the role matrix and H-A–D independently. Review revocation timing, production enrollment, origin and session controls, KMS custody, tenant isolation, bounded reads/writes and audit redaction. Review [B01–B22](security/BLOCKERS.md) individually; all are open. Provider-dependent evidence is unavailable, not waived.
- [ ] **Operations/privacy · 1H:** sign retention, lawful evidence, held data and backup treatment, restore reconciliation, protected audit, alerts, response ownership and a private commercial target. Demonstrate quarantine and explicit approval before reopening. No provider change authorized here.
- [ ] **Design/QA · QA08:** at 320/390/900/1366 and native 200% zoom, use keyboard only, a screen reader, actual touch and another engine. Check focus order and return, readable status, contrast, long names, compact controls, no stale details after scope loss, offline lock during export and no reconnect replay. Record device, OS, engine and assistive technology. Stop on any unexpected disclosure or effect.
- [ ] **Owner/operations · QA15:** agree dataset, tenant skew, read/write mix, concurrency, sustained/peak duration, percentile limits, error budget, queue age, recovery and loss targets before separate isolated performance testing. Include authorization correctness, zero duplicate effects, interruption and backlog reconciliation. The local sample is not a budget.
- [ ] **Independent owner · 1J:** reconcile [open decisions](KNOWN-ISSUES.md), review restricted evidence and explicitly accept or return this exact revision. **GATE-19 pending; GATE-20 not authorized.** No automatic transition, deployment or commercial use. Later deployment requires its own private-stack review and grant.

## Step G remaining product functionality

**C19 · 2026-12-21 · Local implementation and QA, not release approval.** Starting C18/H18 inventory `c9c0769c2fcb62de36bbe3f18585a5c5653c3e4a1053534d8e4b90349fc5112a`, base `81c166b`. The user authorized G1–9 locally, with synthetic records and disposable PostgreSQL only. No provider access, hosted SQL, deployment, credentials, purchases, external messages or live payments. No new dependencies. No data access through the anonymous shell. The future commercial target remains a separate private-stack decision after development and QA.

### Review journey and limits

Use the [isolated runner](../tests/security/run_local.py) in browser mode and [compatibility runner](../tests/security/test_compat.py). The app is still disconnected by default. The authenticated Chromium journey uses virtual WebAuthn, synthetic identities, a separate HTTPX cookie jar and in-process ASGI transport. Never seed a shared preview or real customer workspace to demonstrate this work.

| Area | Locally implemented | Boundary to review |
|---|---|---|
| G1 · Contacts | Owner/admin directory with search and ten-row paging. Open a record to see version, consent, lifecycle, enquiry count, recent decisions and up to five custom text fields. Edits compare versions. | Opaque code is immutable. A name change withdraws existing sharing consent. Not arbitrary schemas, attachments or external identities. |
| G2 · Deals | Enquiries → Deal & history. Qualify first. Open with a positive INR amount in paise, move to proposal, then won or lost; loss also available from open. Filter by stage. Forward-only event history, optimistic revisions. | One deal per enquiry. Finish an active deal before closing the enquiry. Deal value is an estimate, never collected revenue or a payment instruction. |
| G3 · Visibility | Workspace controls → link an active supervisor or read-only member to an active sales agent. Managers reassign unclosed enquiries. Supervisors can reassign only between linked agents. Sales agents progress their own records. | Links and assignments check active membership epochs. Masked readers see stage, priority, date and opaque record ID but no name, contact code, interest, sales ID, deal amount, text match or detail. Content managers have no CRM access. Up to 100 links per tenant. |
| G4 · Transfers | Team entitlement only. Fresh owner previews and imports 1–10 create-only JSON records (`reference`, `label`). Duplicate codes or quota errors roll back the whole batch. Owner requests 1–10 codes for one-time JSON export; another fresh manager approves the exact versions. | Exports include code and name only. Require active records with sharing consent. Recheck requester, reviewer, epochs, versions, expiry and consent before collection. Ten-minute lifetime, ten pending requests, no self-approval, no CSV. A lost download requires a new review. No automatic retries. |
| G5 · Analytics | Overview uses visible active records: distinct contacts with enquiries, urgent open enquiries, stage totals, open plus proposal value and won value. | Same row scope as source enquiries. No aggregate of hidden agents for supervisors. No deal analytics for masked readers. No external channel inference. |
| G6 · Privacy | Fresh managers record consent with a unique evidence UUID, withdraw it or restrict a contact immediately. Restriction removes the record from the active pipeline and blocks export. A different manager can redact unless held. | UUID is a synthetic evidence reference, not proof of real consent. Redaction removes name, custom fields and enquiry descriptions, not opaque codes, events, financial records or backups. No marketing authority, automated retention or compliance claim. Legal hold administration is not a tenant action. |
| G7 · Administration | Starter defaults to 100 contact slots. Team supports up to 1,000. A separate database operator proposes a plan/limit; a different login confirms the exact change within ten minutes. Contact counting occurs only on actual insert, including import, under database locking. | SQL control plane only, no public operator endpoint or production admin credentials. Application roles cannot change plans. No lowering below used capacity. Restricted and redacted codes still count. Local plan labels are unrelated to hosting subscriptions. |
| G8 · Wallet | Fresh workspace owner sees available, held, settled and cap in minor units plus the last 20 internal journal events if configured. Reservation and release are journaled atomically; duplicate release does not change the balance. Released operations cannot be reserved again. | No HTTP ledger writes or top-up. Internal reserve and isolated operator release only. No money movement, charge, payout or payment reconciliation. No budget means spending remains off. |

### API and data contract

[Product UI](../apps/web/src/Product.tsx) · [Product API](../services/api/product.py) · [Migration 004](../supabase/migrations/004_product.sql). Same-origin JSON POST under `/api/`, existing 4 KiB body ceiling and process request budget, verified cookie and exact `X-Omni-Context`. Reads do not extend idle time. Mutations require fresh verification. Short scoped transactions, no provider calls. Read routes do not emit contact payloads in diagnostics; effects and decisions use metadata events or separate private receipts. Errors: 401 missing session, 403 unavailable role or fresh proof, 409 conflict or unavailable object, 422 invalid schema, 429 capacity or rate limit, 503 unavailable managed controls. A conflict is not an instruction to replay a write.

- `contacts/page` accepts term and optional code cursor. `contacts/detail` takes one reference. `contacts/edit` takes reference, revision, label and a bounded map of field names (1–24 ASCII letters, numbers or underscores, starting with a letter) to text (1–100 characters). `contacts/privacy` binds an action to reference and revision. Grant requires a nonzero evidence UUID. No stored proof content.
- `contacts/import` accepts rows; client file cap 3,500 bytes. `contacts/export` accepts references. `contacts/decision` acts on a ticket (approve, cancel or collect). The approver reviews codes and versions, never gains platform powers. Transfer tests supply independent synthetic managers; provisioning another privileged user is not exposed to tenants.
- `team/scope` accepts viewer and agent UUIDs plus a boolean. `enquiries/page` adds a deal filter. `deals/detail` accepts an enquiry ID; `deals/change` accepts ID, revision and action, with a sales UUID only for assignment or integer minor units only for opening. `GET /api/workspace` projects effective pipeline, analytics and controls per role. Browser visibility is not authorization.

### G9 verification and handoff

Use the [offline build commands](STEP-C.md#reproduce-offline). Original 001–003 bytes are preserved. Rehearse 004 rollback and apply before seeding any tenant. The [assembler](../supabase/managed/assemble.py) pins four bodies, now `managed-v3.sql` only for a **fresh** disposable install with a pre-bound non-login `of_operator`. No migration for a populated v2 target. No role bootstrap in the managed artifact. The [packager](../ops/package.py) includes six Python modules, 10 portable and 13 function members. Review both manifests, artifacts and member hashes independently. Do not expose the archives, SQL, settings or API source. On failure stop, discard the isolated copy and withhold routing. A real transition requires a separately reviewed upgrade/backfill and restore plan.

- Local CPython 3.12.13 / PostgreSQL 17.12 / Chromium 158: 3 initial + 3 restored + 21 access/browser executions and 22 compatibility methods passed. The expanded run initially exhausted a shared fixture exchange counter across unrelated cases. Isolated that counter at test setup; no runtime rate or enforcement change. Negative cases include conflicting edits, cross-tenant detail, stale proof, invalid and revoked scope, wrong transition, duplicate release, quota rollback, self-approval, expired and withdrawn export, removed approver and legal hold. Managed recovery retained contact, enquiry, consent and journal records and invalidated pending exports and plan changes. No reopening.
- The browser edited a custom field, withdrew consent, opened a deal, moved it through proposal to won, filtered it and inspected workspace usage and wallet state. Contact layout checked at 320/390/768/1366 px. A separate disconnected-shell run covered nine states across six viewport configurations without reported layout or browser errors. Transfers, platform review and wallet changes were exercised at API/SQL level, not live account access. In one diagnostic run 20 local searches at concurrency four had p50 37.3 ms and p95 54.6 ms. Not a load test or service objective.
- **Return for independent review:** no manual QA08 certification, agreed QA15 budget, live key/identity custody, real privacy evidence, protected audit sink, private-stack capacity or production recovery proof. Reconcile B01–22; none is closed by these local results. No Phase 2 start, operator support access or automated recovery. GATE-19 pending and GATE-20 not authorized. Historical Step F and earlier statements reflect their respective candidates only.

## Step F functional completion and local QA

**C18 · 2026-12-21 · Local tests pass; Phase 1 exit not accepted.** User scope: local functionality and QA, starting from C17/H17 inventory `c003d7ded1ffd11bc794bcbfba5d89a4815022dd7c7ac5c0c0aa7a17079913b5`, base `81c166b`. Commercial deployment is reserved for a future private stack after development and QA. No account access, hosted SQL, credentials, real records, external delivery, paid services, publication or phase advance. No new dependencies. Two exact successor paths: [enquiry UI](../apps/web/src/Enquiries.tsx) and [003](../supabase/migrations/003_enquiries.sql). The disconnected shell intentionally does not show a private pipeline. Do not bypass authentication to demonstrate it.

### What to review

In the isolated browser journey, sign in with the synthetic verified owner. Choose **Enquiries**, enter a workspace contact code, name, interest and priority, optionally assign an active sales agent by member UUID, review, then save. A blank assignee means the creator. Reuse the same code and matching name for another intent. Search the authorized records before pagination, filter using stage totals, inspect ownership, then confirm **Qualify** or **Close enquiry**. This is a forward-only local workflow, not a sale, consent, booking or communication. Overview counts open enquiries (new + qualified); Activity log shows role-visible actions, not contact payloads. Drafts are in memory and discarded on leaving the page or losing access. Reconcile uncertain outcomes before starting another intent.

| Role | Intake | Search, dashboard and progression |
|---|---|---|
| Workspace owner / admin | Yes; self or active sales agent only | Current tenant; inactive or changed ownership flagged |
| Sales agent | No | Only assignments matching the live member and original membership epoch. Rejoining does not restore them. |
| Supervisor / content manager / readonly | No | Deny until a team or masked-record policy is approved. No claim of whole-workspace access. |

All three [API actions](../services/api/access.py) are same-origin JSON POSTs, 4 KiB limit, existing session, matching view header and process request budget. No arbitrary workspace input. `enquiries/page` uses a read-only transaction without idle extension, literal case-insensitive substring search, optional stage, and a UUID cursor for ten rows plus lookahead. `enquiries` and `enquiries/advance` additionally require fresh verification. Intake uses a caller-generated operation UUID scoped to tenant and actor. Identical retries return the original record; competing payloads, names or invalid assignments conflict without partial writes. Stage updates compare prior state and commit the event atomically. History uses target IDs in the private event ledger. The runtime has execute rights on specific functions, not direct table grants. Forced RLS checks the live principal even for the definer. Neutral 401/403/409/422 responses; never log request content. No automatic dispatch or write replay.

### Local verification record

- **Reproduce:** follow the [offline procedure](STEP-C.md#reproduce-offline) with browser mode. The original runner now rehearses rollback then commit of 001, 002 and 003. The [managed assembler](../supabase/managed/assemble.py) pins all three inputs. `managed-v2.sql` and `managed-v2` replace v1 for fresh disposable installs only. Startup checks both new RLS tables and the split pipeline grant. The [Step E layout](#reproduction-and-handoff) remains applicable except the earlier version and hashes. Never apply the fresh-install bundle to existing data. On failure discard the isolated cluster and package; no destructive down script or in-place v1 upgrade. Reopening requires independently verified compatible restoration.
- **Executed:** Python 3.12.13, PostgreSQL 17.12, Chromium 158, Node 22, strict TypeScript and Vite. Three original executions + three restored + 15 access/browser executions; 22 separate compatibility methods. All passed, no skipped browser method. Earlier iterations caught a missing API import, an SQL output name conflicting with parser syntax, and an ambiguous browser locator; corrected and reran. Synthetic TLS recovery compared committed contact and enquiry rows in addition to audit and budget records, with sessions revoked and tenants suspended before any reopening.
- **QA08 partial:** Chromium owner journey covers profile rename, accent, review and reload, passkey registration/login/revocation, invitation review/cancel, enquiry review/search/qualification, activity and dashboard readback. Widths 1366/900/768/390/320: no body overflow or sub-48px pipeline controls observed. Offline removed the private list and reconnect rechecked access. Separate disconnected shell run: nine states each at 1280×900, 640×450, 320×360, 390×844, 844×390 and 320×720 with reduced motion, simulated touch or forced colors as applicable, no reported sizing, missing-name or browser errors. Not native zoom, real touch, speech, cross-engine, actual TLS cookie or physical passkey proof.
- **QA15 diagnostic only:** 21 synthetic enquiries, five batches of four simultaneous authorized ASGI searches over a private PostgreSQL socket. In one full run 20/20 returned the sole expected result beyond page one, nearest-rank p50 30.5 ms, p95 38.4 ms. Also tested simultaneous same-operation intake, competing stage transitions, quota stop, held transaction disconnect and recovery. No agreed workload, latency, queue, error or disaster-recovery targets; no capacity or SLA conclusion.

### Phase 1 exit matrix

| Registry and requirement | Local evidence | Exit dependency / remaining scope |
|---|---|---|
| F00 AUTH / TEN | MFA proof, sessions, six-role and two-tenant checks, membership loss, scoped access and vault rotation | Real enrollment, key custody, revocation, physical authenticators and private-stack isolation |
| F01 DASH | Access metrics and scoped open pipeline counts with server time | Channel data unavailable, not zero; later provider reconciliation |
| F03 CRM | Manual contact identity, structured priority and intent, assignment, two distinct enquiries, receipt retry, server search, stage history | No general custom-field builder, reassignment of expired records, full deal lifecycle or bulk import/export. Define retention, object rights, approval and recovery before expanding. VISIT and public intake deferred. |
| F08 TOOL / F09 BRAND and PRIV | API controls, team administration, session controls and workspace branding | No delegated key issuance, domain activation, live OAuth, delivery, privacy automation or MCP grant |
| F11 PAY | Competing holds, idempotent reservations, preserved balances | No settlement or paid use; regulated ledger and reconciliation require independent evidence |
| F12 OPS | Admission, local diagnostics, quarantine and restore | Operator controls, restricted immutable audit, live alerts, response ownership and measured private recovery missing; support and automated recovery disabled |
| F13 UI / HIST | Responsive journeys, no persistent private drafts, offline clearing, C17/H17 checkpoints and paired additions | Manual QA08, independent owner review and protected release provenance pending |

Review against [traceability](REQUIREMENT-TRACEABILITY.md), [test plan](../tests/security/README.md) and [blockers](security/BLOCKERS.md). B04–07, B18 and B21 have additional local scope, transaction, body and assignment evidence only. B16–17 and B22 still require channel and operational evidence. B01–03, B08–15 and B19–20 remain deferred with effects disabled. All 22 stay open. F02, F04–07, F10 and QA09–13 are not delivered by this review. **Next decision:** owner reviews this exact candidate and remaining product scope; agree QA15 budgets and complete manual QA08. GATE-19 pending, GATE-20 not authorized. No self-approval or Phase 2 start.

## Step E free-tier runtime and local remediation

**C17 · 2026-12-21 · Local candidate only.** User decision: eventual commercial deployment belongs on a separately selected private stack after final development, QA and explicit release approval. Hobby and Free are compatibility references only. Do not upload this commercial project to Hobby, use real customer data, infer account eligibility or spend money. No hosted actions, provider calls, dependency changes, live migration, automatic publication or phase advance. Source review began at C16/H16 `f038522c94fd95ab23dc9e0a3c80751c7a76b49db14ed1cf0172a7d6bf1241ec`, base `81c166b`. The following supersedes the older sandbox runtime and packaging assumptions, not its security gates.

### Local findings against Step D

| Finding | Implemented and tested | Remaining requirement |
|---|---|---|
| D01 · Purpose and usage | [Managed admission](../services/api/managed.py) takes an injected usage snapshot. Every tracked resource is checked separately against the [Step D policy](#free-plan-rules-and-operating-limits). At 50% report a neutral review warning; at 80% refuse new work. Missing/extra counters, negative, non-integer, future or over-60-second-old readings stop admission. | Synthetic counters only. No provider collector, atomic quota reservation or spend guarantee. Account limits, existing consumption, plan eligibility and alert delivery are unverified. A stale reading must not be relabeled as new. Public assets, startup attempts and probes still consume resources; enforcement outside the app remains necessary. |
| D02 · Lifecycle | [Sandbox settings](../ops/sandbox.example.toml): direct verified TLS only. One connection per role per process, 15-second idle expiry, two planned overlapping processes. Require dedicated PostgreSQL LOGIN roles with CONNECTION LIMIT 2 **each**. Check restricted rights, revision, limit and writable state on new connections and readiness. Third concurrent pool pair refused in local rehearsal. | A login limit is not an instance, pending handshake or infrastructure quota. Session suffix formatting remains testable but startup refuses poolers. No provider deployment, autoscaling or runtime certification. Role limits are operator preconditions, not changes made by the migration. |
| D02 · Interruption | [ASGI boundary](../services/api/foundation.py) limits managed API dispatch to four in-flight requests per instance excluding liveness, with a 12-second handler timeout after admission. Saturation, unavailable controls and selected DB capacity failures return neutral 503. Lifespan stops admission and terminates both pools without the earlier sequential close waits. A leased, uncommitted synthetic write rolled back after disconnect; local exit under 500 ms. | Stop traffic and drain upstream first. Abrupt termination may skip hooks. An already committed write may have lost its response: reconcile by authorized readback, never automatically replay it. No guarantee of a provider shutdown deadline. A request already admitted may finish; a denied logout is not evidence of revocation. |
| D03 · Identity | Keep [proof verification](../services/api/identity.py) and separate application assertion verification. Managed exchange requires an additional live decision on the exact workspace, subject, operation and audience before opening the transaction. Only literal approval passes; denial returns 401, outage 503. Recheck assertion expiry after the decision. Existing one-use consumption stays atomic. Lost mandatory controls now block API work, not just readiness. | No live identity directory, hosted callback or signing service. The operator must implement time-bounded authoritative checks, credential custody, real enrollment, immediate session invalidation and verified revocation propagation, including passkeys. No support or automated recovery. |
| D04–05 · Recovery | [Standalone tests](../tests/security/test_compat.py) stop a separate committed managed-v1 fixture, copy its cluster and start only the copy on a private socket with TCP disabled. Quarantine revokes sessions, changes member epochs, suspends tenants and clears invitations and ceremonies. Profile, event, hold and budget rows compare equal before and after. No reopening. | Tiny synthetic cold copy, not continuous backup, point-in-time restore, key restoration or measured production RPO/RTO. Verify permissions, restoration, deletion reconciliation and independent reopening on the actual private architecture. |

### Reproduction and handoff

Use the [offline commands](STEP-C.md#reproduce-offline) unprivileged. The original nine-member `application.tar` remains portable. The [packager](../ops/package.py) also generates **function.tar** with twelve members: root `index.py` ASGI entrypoint, five modules, `.python-version`, hash-pinned `requirements.txt`, `vercel.json` (FastAPI, 30-second function limit and restrictive headers), and only three compiled assets under `public/`. SQL and the inert template remain outside both archives. Never expose the archive root. Manifest `members` and `function_members` bind each layout; `release_authorized` remains false. Treat provider framework detection, Python packaging, CDN behavior and headers as unverified. No hosting CLI or live bindings are required.

For local inspection, compare the two output directories including manifests, verify each artifact and member SHA-256 against the matching inventory, inspect regular-file paths, and extract the function layout into a separate empty private directory. Compare `public/` with the original archive's `web/`. From that directory run `index:app` through the isolated HTTPX ASGI transport with lifespan. Expect root/live/status 200 with identity unavailable, ready 503, anonymous workspace 401 and 404 for `/foundation.py`, `/requirements.txt` and `/vercel.json`. Require no-store responses. Do not import or extract untrusted archives.

**Observed:** 22 standalone compatibility methods passed, including overlap, cancellation, forced interruption, missing meter, lost authorization, read-only transition and committed recovery (0.349 s for the copy/restart/quarantine check in one local run). The original 3 initial + 3 restored + 12 access/browser executions passed against extracted function assets. Eight in-process package checks passed. Strict typecheck and web build passed with the two existing Lucide directive warnings. Function SHA-256 `eef573ecd3e66024d4fd78638afdc3ea553314e879e943423ba4e5ffe999bf5c`; portable archive `dfa1023093b293da561ee821e0c4211a80fb69d97646b82096fdfc4ae2b008e3`. Retain exact review receipts privately; discard failed output, not ledger history. Keep the default disconnected shell on any failure.

**Next gate:** independent review of this exact inventory, manual QA08 and QA15 budgets. Keep the Phase 1 commercial release blocked pending private architecture selection, capacity and interruption tests, real key/identity controls, privacy review, isolated recovery and integrity-protected audit evidence. Reassess runtime, budgets, origin, data location and operator access rather than carrying sandbox values into production. No private stack selected or authorized here. B01–B22 remain open, GATE-19 pending, GATE-20 not authorized and Phase 2 locked.

## Step D free-plan release review

**C16 · 2026-12-21 · Return for local work.** The [Step C](STEP-C.md) package reproduces, but **do not provision or deploy this candidate**. The owner selected **Vercel Hobby for hosting and Supabase Free for PostgreSQL only**. New spending ceiling: **$0**. Older cost comparisons are historical, not current options. No trial, add-on, upgrade, paid fallback or alternative provider. The review used public plan documents and local files only; no account inspection, remote SQL, credentials, deployment, Git publication or infrastructure changes. Only documentation and the two ledgers changed. This technical recheck by the implementing agent is **not independent human acceptance**.

### Candidate and reproducibility

Reviewed the complete 101-path C15/H15 working tree `dc24a0e77c349c78c295f440ddae126c95d74106769e49c9b5342268387d9733` against base `81c166b`, not just tracked files. [Offline procedure](STEP-C.md#reproduce-offline), Python 3.12.13, PostgreSQL 17.12, Chromium 158, Node 22.22.3 and npm 10.9.8. Rebuild before report edits matched the retained Step C output including manifest SHA-256 `3f7aeaa46904b8f181de876b227410c692391cc7a181557e257df747102eec6b`. C16 changes the inventory and hence future manifests. Do not mix receipts from different snapshots.

| Local check | Observed result | Evidence boundary |
|---|---|---|
| Governance and build | 13/13 policy regressions; offline strict typecheck and build passed with two known Lucide warnings. All 23 wheel hashes matched the lock, all three artifact digests and nine archive members matched; web bytes identical to existing local build. | Unsigned review archive, no attested runtime, SBOM, license clearance, protected release job or independent artifact review. Release flag false. |
| Original suite | 3 initial + 3 restored + 12 access/browser executions passed. | 15 distinct methods; synthetic WebAuthn and isolated cookie jar, not a real browser-to-provider session. |
| Managed suite | 12/12 passed with synthetic accounts and TLS loopback. | Direct transport only. Session pool configuration is not a pooler handshake. No real account, quota, TLS chain or entitlement verified. |
| Extracted package | Five in-process ASGI checks passed: root 200, live 200, ready 503, identity unavailable 200, anonymous workspace 401. | First manual expectation of 503 for workspace was incorrect. [Transaction guard](../services/api/foundation.py) returns 401 before querying. Corrected the temporary assertion, checked the neutral body and repeated all five without changing the app. Not a hosted smoke test. |

### Free-plan rules and operating limits

Public policy snapshot, not remaining balances. Reconfirm terms and available headroom at any later approval. **Eligibility comes before capacity.**

- **Vercel Hobby:** [1](https://vercel.com/legal/terms) restricts use to personal or non-commercial purposes and allows removal without notice. For this SaaS roadmap, commercial operation is out. Zero revenue today, a private URL, synthetic records or calling it staging do not establish eligibility. Require documented genuinely non-commercial personal use, or written clarification from Vercel if there is a business purpose or uncertainty. No upload while unresolved, including a frontend-only preview.
- **Hosting counters:** [1](https://vercel.com/docs/plans/hobby) lists 100 GB fast data transfer, 10 GB origin transfer, 1 million CDN requests, 1 million function invocations, 4 active CPU hours and 360 GB-hours provisioned memory. Track each separately, not as an estimate of supported tenants. [Fair use](https://vercel.com/docs/limits/fair-use-guidelines) allows pauses, commonly a 30-day wait and possible manual resumption. No quota circumvention or hosted load tests.
- **Supabase Free:** [2](https://supabase.com/pricing.md) lists two active projects, 500 MB database, shared CPU and 500 MB RAM. Optional 1 GB file storage and 50,000 monthly active users do not increase DB capacity or authorize extra services. [1](https://supabase.com/docs/guides/platform/manage-your-usage/egress) separates 5 GB uncached from 5 GB cached egress; do not budget 10 GB for SQL. [3](https://supabase.com/kb/faqs/platform/free-project-pausing) warns that low activity over a week can pause a project. Accept downtime, no artificial keep-alive. Confirm applicable [1](https://supabase.com/terms) and data handling privately. Free status of the designated organization is unconfirmed.
- **Capacity caveat:** [2](https://supabase.com/docs/guides/platform/org-based-billing) describes per-project DB size and counts active projects across owner/admin organizations. [1](https://supabase.com/docs/guides/platform/database-size) also describes organization-wide average daily size restrictions (402) and a separate 95% disk read-only threshold on fixed 2 GB disks. Conservatively budget 500 MB across the organization **and** check each project; do not treat disk space as usable quota or expect immediate recovery after cleanup. Track live usage, average and disk separately.
- **Proposed manual stop policy, not installed:** owner records redacted totals before each synthetic session and daily during use. At 50% of any allowance review trends; at 80% or unknown headroom stop new work and close admission. For database size use 250/400 MB, uncached egress 2.5/4 GB, active CPU 2/3.2 hours. Include existing consumption, builds, previews and retries. Stop immediately on pause, read-only state, quota denial or a billing prompt. Never replay uncertain writes, delete audit evidence, enable billing or create another account to regain service. These thresholds are not provider guarantees.

### Release findings and ownership

| Decision | Contract checked | Required closure evidence |
|---|---|---|
| D01 · Owner · blocked | Hobby eligibility for the intended use, Free organization, isolation, remaining capacity, terms, retention and region not verified. [Step B](#step-b-read-only-infrastructure-assessment) is historical. | Private purpose determination and provider clarification if needed, free-plan confirmation and dated metering record. If commercial, keep this pair local-only. |
| D02 · Runtime · return | [Managed pools](../services/api/managed.py) permit five seconds to drain **each** pool sequentially, versus [1](https://vercel.com/docs/frameworks/backend/fastapi) at most 500 ms after SIGTERM. Two pools × four × two processes = 16 example clients, not an enforced fleet cap. Three instances could need 24. | Demonstrate bounded aggregate clients across concurrency, rollout and cold starts, safe interruption and reconciliation without depending on shutdown. Validate Python entrypoint, dependency packaging, region, same-origin routing and private cache bypass. Never put the DB in the browser. |
| D03 · Identity and ingress · return | [Bridge](../services/api/identity.py) validates ES256, recent TOTP and proof-bound directory grants. [API](../services/api/foundation.py) verifies purpose-specific EdDSA assertions; issuer transaction consumes operation with session issuance. Runtime binds context per transaction. Manager-only mutations and directory pages exercised for six roles in two tenants. Default app has no managed bindings. Readiness is a signal, not a traffic switch. | No live resolver, key custody, revocation propagation, enrollment or callback wiring. A DB selection does not authorize hosted Auth. Verify immutable identity mapping, single-use intent, verified account, fresh privileged MFA, session invalidation, physical passkeys, real cookies and fail-closed routing. No support or automated recovery. |
| D04 · Data · conditional local pass | [Assembler](../supabase/managed/assemble.py) checks pinned sources. Generated SQL has one transaction, no role creation, public-schema grant changes or global default-privilege changes. Non-superuser rehearsal rolled back, installed and rejected duplicate namespace. Setup still relies on pre-created dedicated roles and temporary grants. | Inspect existing objects, default ACLs, effective rights, owner separation, forced RLS, schema exposure, role setup/revocation and session-mode compatibility privately. No hosted bootstrap or direct replay. Revision marker and selected startup probes are not a full schema comparison. |
| D05 · Operations and QA · blocked | Pre-commit rollback and original cold-copy recovery passed on **different** disposable paths. No committed managed-v1 restore witnessed. Free backup/retention limits from Step B do not establish recoverability or immutable audit. | Rehearse an isolated managed restore including quarantine, keys, identity, holds, audit and deletion reconciliation. No destructive down migration. Measure proposed 15-minute RPO / four-hour RTO, alert delivery and QA15 budgets. Complete manual QA08 and independent review. |

**Blocker reconciliation:** all [B01–B22](security/BLOCKERS.md) remain open. B04–07 and B18 have partial local identity, role, relational, transaction and request evidence; worker, socket, proxy and live role behavior not proven. B16–17 and B21–22 need full channel, reconnect, contract and quota evidence; local shell tests do not close them. B01–03, B08–15 and B19–20 concern deferred integrations, automation, media or tool authority; keep those effects disabled. [QA01–07 and QA14](../tests/security/README.md) have local evidence only; QA08 incomplete, QA09–13 deferred, QA15 blocked. No control closure by inference.

### Conditional handoff sequence

1. **Now:** remain local. Owner independently records accept/return against the exact C15 package and C16 report, date, reviewer, exceptions and restricted evidence reference. Complete manual cross-engine, native zoom, speech and touch checks. Acknowledge D01 or stop. No credentials in the record.
2. **Local engineering only after approval:** resolve D02–05 locally, rehearse post-commit recovery, repeat tests and reissue reviewed digests. If the free-only constraints cannot meet mandatory controls, do not lower the controls.
3. **Future read gate:** separately designate one eligible Hobby team and one isolated Free project, read scope, operator and expiry. Confirm plan, quota, grants and region without exporting secrets or customer data. Stop on uncertainty. No account reads authorized by this checklist.
4. **Future change gates, not authorized:** require exact target, reviewed migration and build hashes, $0 ceiling, change window, backup, rollback lead and witness. Separate database operator from runtime and issuer; review temporary owner rights, revoke setup grants, verify restricted roles before any app connection. Require separate hosting authorization for one non-commercial isolated target, automatic publishing off, only public web assets plus reviewed private API, real admission control and synthetic smoke tests. No production traffic or real CRM records.
5. **Abort:** withhold routing on any failed check, freeze writes and reconcile uncertain operations. Before commit roll back; after commit use only a compatible prior artifact or verified quarantined restore under explicit authority. No automatic reopen. GATE-19 pending, GATE-20 not authorized, Phase 2 locked.

## Step C local compatibility

**C15 · 2026-12-21.** See [engineering runbook and independent checklist](STEP-C.md) for the new local-only transport, identity, schema, probes and offline packaging. The public shell remains disconnected and now also reports boolean liveness and readiness. C14 and earlier assessments are historical. Their unresolved hosted, accessibility and owner gates remain open. No live service integration, hosted authorization or Phase 2 grant.

## Step B read-only infrastructure assessment

**C14 · 2026-12-21 · Decision: keep the application local.** The managed database is a plausible candidate, not a verified deployment target. Do not use the current Hobby plan for commercial hosting. Do not purchase an upgrade merely to complete this review. No provider was selected and the authorized new spend remains zero.

**Scope and expiry.** The user approved a single assessment of the previously designated Supabase project and Vercel team against [Step A](#step-a-local-readiness). The read grant ends with this report. The operator used the existing connectors for provider metadata and reviewed public documentation. Start: C13/H13 working-tree snapshot `0594ec5739089019297bda2f2d25227c5c64b457d6b3670a131c3d2634372d85`, base `81c166b`. No hosted SQL, customer rows, keys, environment variables, logs, billing changes, authenticated application traffic, deployment or remote writes. No application code changed. Identifiers and raw account output are excluded. Manual QA08 and independent review remain pending, not waived by this assessment.

### Observed inventory versus unknowns

| Read-only evidence | Observed in this assessment | What it does not establish |
|---|---|---|
| Supabase project and organization metadata | The designated project was active and healthy in `ap-south-1`, PostgreSQL 17, GA build `17.12.0.010`. Same major and patch family as local 17.12. | Plan, compute size, usage, remaining quota, contractual region coverage or suitability as a disposable sandbox. |
| Supabase service health | Database, Auth, pooler, REST, Storage and Realtime all reported healthy. REST reported `public` and `graphql_public`, not the proposed application schemas. | Health is not an application login, authorization, throughput or data-isolation test. Realtime reported neither an active DB nor replication connection and a different service region. Keep it off for the app pending routing and residency confirmation; this is not proof of data transfer or an outage. |
| Migration history and Edge Function inventory | Zero tracked migrations and zero Edge Functions returned. | Not proof of an empty database. Objects created outside migration history, grants, RLS, role ownership, extensions and default privileges are unverified. Earlier inventories are not current evidence. |
| Vercel team and project listing | Active Hobby team, one concurrent build configured; zero visible projects, listing exhausted. | No project-specific deployment, domain, routing, runtime, rollback or observability settings to validate. Build concurrency is not runtime capacity. Do not assume a new project inherits suitable controls. |
| Evidence not collected | No safely field-limited Auth configuration view was available. The assessment did not request a full configuration dump. Plan and usage, backup history, restore points, audit destination and live alert delivery were not provided by these reads. | Do not assume MFA is enforced, backups exist, logs are immutable, or the database is Free. Ask the owner for non-secret confirmations through the restricted review process, not screenshots of credentials. |

### Compatibility decisions

1. **Database and migration — conditional.** The local [001](../supabase/migrations/001_foundation.sql) creates roles, changes public-schema privileges and switches ownership context. [002](../supabase/migrations/002_access.sql) assumes that context. Supabase does not provide unrestricted superuser access [1](https://supabase.com/docs/guides/database/postgres/roles-superuser). Do not replay either file. Obtain a redacted existing-object and role matrix, reconcile namespace conflicts, and design a managed successor preserving a non-login owner, distinct runtime/issuer roles, restricted functions and tenant policies. Require independent review and an isolated forward/rollback rehearsal before any write request.
2. **Transport — not implemented.** [The local API](../services/api/foundation.py) requires a private socket. Prefer a bounded persistent ASGI service near the database. Validate certificate and hostname verification on a direct connection where networking permits; evaluate shared session pooling for an IPv4-only service. Shared transaction pooling does not support prepared statements and loses session-level state between transactions [2](https://supabase.com/docs/guides/database/connecting-to-postgres). Do not assume disabled statement caching proves compatibility. Verify timeouts, transaction-local session binding, cancellation and identity separation with the chosen mode.
3. **Sizing — illustrative, not a quota check.** Two pools per process imply 2–8 client connections. Two steady processes plus two during rollout imply 8–32 clients. Published Nano/Micro examples list 60 database connections, 200 pooler clients and a 15-connection default pool size [3](https://supabase.com/docs/guides/platform/compute-and-disk.md). These are different limits, not additive or all available to this application. Eight overlapping processes could demand 64 direct connections before provider and operator reserves. Begin sizing with a bounded process count; confirm actual capacity, per-role pool allocation, other consumers and QA15 budgets before selecting it.
4. **Identity — service available, integration unverified.** Supabase supports TOTP and distinguishes AAL1 from AAL2; enrollment alone is insufficient [1](https://supabase.com/docs/guides/auth/auth-mfa). Verify exact redirect origin, enrollment, verified email, sign-up policy, password controls, bot protection and revocation privately. Enforce current second-factor proof and independently establish fresh authentication time. Map issuer and subject server-side into the [purpose-specific assertion contract](#identity-provider-contract). Do not forward a generic access token or infer workspace rights from assurance level. Keep real sign-in disabled until tested.
5. **Hosting — reject Hobby for this commercial use.** Hobby is personal or non-commercial; review content-use terms before any upload [1](https://vercel.com/legal/terms). Pro is a candidate, not required if a different eligible host serves the static build. FastAPI on Vercel runs as one Python Function with concurrent invocations and limited shutdown time [1](https://vercel.com/docs/frameworks/backend/fastapi). That is not the persistent process model assumed by Step A. Prefer a stable origin serving static assets and `/api/` through a bounded API service. If using Vercel for web delivery, verify host/origin forwarding, private cache behavior, cookies, region and rollback. If considering Functions, re-evaluate entrypoint, dependencies, lifecycle, maximum concurrent pools and admission limits first.
6. **Recovery and monitoring — not proven.** Pro daily backups retain seven days; database backups do not restore Storage objects or custom role passwords [1](https://supabase.com/docs/guides/platform/backups). Daily snapshots alone cannot guarantee the proposed 15-minute RPO. Price PITR or an equivalent independently recoverable design, separate object/key/configuration recovery and a witnessed quarantine drill against the proposed four-hour RTO. Provider logs have plan-specific retention [3](https://supabase.com/docs/guides/observability/logs). Require a separate restricted integrity-preserving audit destination, an alert acknowledgement drill and redacted telemetry. A log drain by itself is not immutable storage.

### Monthly planning estimates

Public USD examples reviewed for this decision, not invoices, account entitlements, guaranteed totals or purchase authority. Assume one database project, one deploying seat where applicable, one illustrative API host and no extra usage. Reprice for actual region, taxes, exchange rate and usage. No trial assumptions.

| Scenario | Arithmetic | Indicative monthly subtotal |
|---|---|---:|
| Continue local development | No new service | $0 incremental |
| Small isolated sandbox, one origin | Supabase Pro with one Micro project $25 [3](https://supabase.com/kb/faqs/platform/database-only-cost) + $12 for a 2 GB Linux instance as a public price comparison only [1](https://docs.aws.amazon.com/lightsail/latest/userguide/amazon-lightsail-bundles.html) | $37 |
| Separate commercial frontend | Previous example + Vercel Pro $20 [1](https://vercel.com/pricing?amp=&amp=) | $57 |
| Seven-day PITR example | Supabase published Small example: $25 plan + $15 compute − $10 compute credit + about $100 PITR [1](https://supabase.com/docs/guides/platform/manage-your-usage/point-in-time-recovery), plus $12 API and $20 web | ~$162 |
| Same with one optional Supabase log drain | Previous example + about $60 before events and export traffic [1](https://supabase.com/docs/guides/platform/manage-your-usage/log-drains) | ~$222 |

The single instance is a cost comparator, not a measured capacity or high-availability design. Excludes redundant compute, patching/on-call labor, DNS, managed keys, email, immutable audit sink, monitoring, off-site backups, extra seats, additional environments and usage overages. Supabase Free is a comparison only: 500 MB database, potential inactivity pause and no included automatic backups [2](https://supabase.com/pricing?amp=&amp=). Vercel Hobby allowances do not override commercial restrictions. PITR and log drains are outside the Supabase spend cap [1](https://supabase.com/docs/guides/platform/manage-your-usage/point-in-time-recovery) [1](https://supabase.com/docs/guides/platform/manage-your-usage/log-drains). Do not budget against alerts alone.

### Next decision before implementation

1. **Owner evidence:** confirm the project's intended isolation, plan, compute class, current versus allowed connections, backup/PITR state and restore owner. Obtain only redacted Auth and schema/grant attestations; no private data or credential exports. Resolve the Realtime regional discrepancy before using it. Complete outstanding QA08 and independent C13 review.
2. **Architecture and finance:** choose one-origin versus split hosting, approved region, operator, recovery objectives, aggregate monthly ceiling and teardown date. Include backup, audit and key management costs. No upgrade recommended now. Record decisions against [I01–I04 and I08](KNOWN-ISSUES.md).
3. **Only after separate approval:** develop and rehearse the network adapter, MFA bridge, provider-specific migration and deployment package locally. No hosted calls implied. Review the exact candidate and rollback plan. A subsequent sandbox write grant must name the target, permitted changes, revision, budget, window, operator and rollback authority. Follow the [Step A checklist](#migration-and-operational-acceptance-checklist); no automatic production or Phase 2 transition.

## Step A local readiness

**C13 · 2026-12-21 · Local fix and preparation complete. Not approved for hosting.** A06 passed the compact retest; independent closure is pending. The specifications and checklist below are proposals, not installed services. Step B, provider selection, new spending, publication, hosted configuration, migration, deployment and Phase 2 remain outside this grant. C12 and earlier sections are historical evidence.

**Candidate:** branch `arena/5b41944c-saas-conversational-crm`, base `81c166b`, starting C12/H12 inventory `ed01fd97bed46af5d941125f4d02af62f045a911e30c1fad79977d57de3b282c`. Review the full working-tree inventory, not just the base commit. [Decisions](ARCHITECTURE-DECISIONS.md) · [QA08](../tests/security/README.md#compact-navigation-retest) · [Local reproduction](#local-remediation-c11)

### Local evidence

- **A06 / REQ-UI-001.** The new [browser regression](../tests/security/test_access.py) failed against the previous build at 1366px with a 47×48px button. [Compact navigation](../apps/web/src/style.css) now centers 48px controls within the existing 80px rail, leaving space for scrolling and focus outlines. [Workspace details](../apps/web/src/main.tsx) retains an accessible name when only initials are displayed. Actual button bounds were **48×48 CSS pixels** at 861, 900, 1024, 1280 and 1366px, also checked with a named draft.
- The automated journey covers expanded and collapsed sizing, overlap and overflow, keyboard opening, visible return focus, a short viewport and the 860→861px transition while the drawer is open. The test checks the actual inert state and Chromium accessibility tree, not just DOM presence. It checks that invalid names expose the reason as an accessible description. Six additional reduced-motion configurations repeated the nine C12 anonymous states, including forced colors and emulated touch, without observed page errors or measured overflow.
- Clean offline install, strict TypeScript and production bundle passed; the local preview rebuild matched byte for byte. The two existing Lucide directive warnings were nonfatal. Disposable PostgreSQL 17.12 / CPython 3.12.13 / Chromium 158: 3 initial + 3 restored + 12 access/browser executions passed (15 distinct methods). The bridge is synthetic, not live TLS or an identity provider.
- **Not established:** native 200% browser zoom, physical touch and passkeys, screen-reader speech, other engines, independent acceptance or operational readiness. Repeat [manual QA08](../tests/security/README.md#compact-navigation-retest) before acceptance. No hosted credentials, integrations or migrations were used.

### Hosted database adapter specification

**Proposed contract · REQ-TEN-001, SC02/09/10.** Preserve the existing [local factory and transaction boundary](../services/api/foundation.py); never convert its peer socket or `ssl=False` settings into network defaults. A future adapter must be selected explicitly at startup. Missing or mixed configuration must prevent hosted readiness, not silently switch modes. The current unconfigured preview stays locked.

| Lifecycle | Required behavior | Acceptance evidence for a future isolated target |
|---|---|---|
| Open | Accept approved endpoint, database, port, CA trust, pool mode, and two distinct workload bindings. Verify certificate chain and endpoint hostname. No credentials in URLs, browser builds, logs or source. Validate the server identity, expected schema revision and effective roles before marking ready. | Both pools establish with expected privileges. Wrong trust, unavailable role, incompatible schema or pooler mode keeps traffic closed. Close any partially initialized pool. |
| Authorize | Preserve the `of_api` equivalent for scoped reads, restricted profile updates and explicit runtime functions. Use the `of_identity` equivalent only for approved exchange, ceremony, provisioning and admission functions. Keep non-login object ownership, migration and recovery authority separate. No privileged runtime fallback. | Review effective grants, schema exposure, default privileges, function ownership and forced profile RLS against [001](../supabase/migrations/001_foundation.sql) and [002](../supabase/migrations/002_access.sql). Record actual restricted-role results for two tenants and all six roles. |
| Acquire and use | One checkout and transaction per unit of work. Bind the session verifier transaction-locally; resolve live principal, workspace, epoch and rights in the database. Keep directory pages read-only with matching view and no idle refresh. Commit changes with audit; no external calls while holding the transaction. | Sequential pool reuse, cancellation, role change, suspension, stale view, simultaneous edits, pagination and rollback match QA02–04. Confirm transaction-local settings with the selected pool mode; no session affinity assumed. |
| Bound capacity | Starting comparison only: two pools per process, each 1–4 connections, 2s runtime acquisition, 3s command, 2s statement, 750ms lock, 3s idle transaction, statement cache disabled. Verify which settings the target actually supports. | Count peak processes including overlap. Require `8 × peak processes + reserved connections ≤ approved capacity` at these maxima. Distinguish client and server limits. Confirm with agreed QA15 workload and queue/latency budgets; resize or block if insufficient. |
| Fail and drain | On timeout/cancellation roll back and release; discard uncertain connections. Never automatically replay an ambiguous write. Return a neutral failure with correlation ID; reconcile by authorized readback. Stop admission, drain in-flight work to an approved deadline, then close pools. | Witness outage, rotation, shutdown and reconnection with separate role bindings, bounded resource use, no duplicate edits and no private diagnostic values. |

### Identity provider contract

**Proposed upstream adapter · REQ-AUTH-001, SC01.** Keep the existing application assertion boundary. Choose the provider and canonical HTTPS origin only after compatibility review. A provider login alone is not a workspace grant.

1. **Enrollment and mapping.** Verify the upstream issuer, intended client, signature, expiry, verified account and MFA assurance under the approved provider contract. For a redirect flow require exact registered redirects, state, nonce and PKCE. Map the immutable issuer/subject pair to an internal subject UUID, not by email alone. Resolve membership, provisioning entitlement or invitation recipient server-side. Reject ambiguous mapping and missing proof. No self-selected role, caller-supplied tenant authority or automatic parent access.
2. **Exchange.** The trusted adapter supplies a one-use signed assertion to the matching same-origin POST route. Preserve EdDSA verification, exact issuer and single audience; UUID `sub`, `workspace`, `jti`; integer `auth_time`, `iat`, `exp`; `email_verified=true` and `amr` containing `mfa`. Authentication must be within 120 seconds, not in the future, and the assertion lifetime at most 120 seconds. Do not forward generic provider tokens as application assertions or store them in the UI.

| Intent | Route and audience | Required state and outcome |
|---|---|---|
| Sign in | `/api/session` · `omniflow-session` | Active membership and workspace; one new session or denial. |
| Provision | `/api/organizations` · `omniflow-provision` | Dedicated creation authority, unused workspace and validated version-1 profile; atomic owner, workspace, audit and session. |
| Accept | `/api/invitations/accept` · `omniflow-join` | Matching verified subject and current unexpired invitation; consume once with membership and session. |

3. **Session lifecycle.** On success issue the existing secure, HTTP-only, host-only, SameSite Strict cookie. Preserve 55-minute absolute lifetime, 15-minute idle cutoff and five-minute freshness for sensitive changes. A provider refresh is not fresh MFA. Confirm real callback/cookie behavior, top-level passkey origin and RP ID, user verification, logout, expiry and device removal. Keep support, recovery and fallback sign-ins disabled.
4. **Lifecycle evidence.** Specify key custody, approved rollover window, revocation source and propagation deadline before use. Current local trust is single-key; do not claim dynamic rollover. Verify issuer retirement, account disablement, membership loss, old-session invalidation, wrong audience, duplicate assertions and unavailable issuer behavior. No new session on uncertainty. Require private, minimal audit evidence and independently witnessed real-device tests.

### Environment and deployment requirements

These are configuration **categories**, not supported environment variables or instructions to provision. [AD-16](ARCHITECTURE-DECISIONS.md) remains proposed. No paid plan or cloud resources are authorized.

| Owner / boundary | Required inputs and controls | Missing or inconsistent |
|---|---|---|
| Release / build | Reviewed source inventory and dependency provenance, pinned build tools, hash-locked dependencies, SBOM, license notices, test receipts, signed web/API artifacts and compatible schema version. Build once; promote by digest. | Reject release. Governance-only CI is not an application build. |
| Platform / origin | Environment label, approved region, stable HTTPS host and proxy chain, certificate owner, relative `/api/` routing, private-response cache bypass, embedding restrictions, request limits, timeouts and shutdown budget. Only compiled public assets in the web root. | Do not route traffic. Preview is not the identity origin. |
| Data / identity | Separate environment-scoped runtime and issuer bindings, endpoint and CA, connection ceilings, schema revision, issuer trust bundle, canonical RP ID and approved callback list. No runtime DDL or automatic startup migration. | Refuse readiness; never reuse local peer authentication or an administrative account. |
| Key custodian | Approved broker workload, key references and region, scoped context, rotation/retirement owner, independent restore access. Validate durable version swap and rollback before storing any credential. | Keep credential operations off. No local wrapping fallback. |
| Operations / privacy / finance | Named primary and backup responders, restricted audit sink, telemetry retention and deletion owner, backup policy, budget approver, approved hard ceiling and expiry. Include operator metadata in privacy review. | No provisioning or ingestion. Authorized new expenditure remains zero. |

Require distinct liveness, readiness and external smoke checks. Liveness tests process health only. Readiness depends on approved configuration, usable restricted database bindings, schema compatibility and mandatory control availability; no private detail in public status. `/api/status` currently reports identity configuration only. Confirm bounded startup, graceful drain and rollback. No customer records, worker dispatch, external messaging, billing or AI. Never put secret values in client variables, repository files, issue logs or review packets.

### Migration and operational acceptance checklist

**Not executed.** Record each future result privately against target, revision, artifact and change digests, UTC time, actor, witness, evidence reference and disposition. An unchecked item is not a pass. Stop on target uncertainty, scope drift or any failed prerequisite.

- [ ] **Owner — local acceptance.** Complete manual QA08 and review exact candidate, affected controls, exclusions and private reporting route. Reconcile [open decisions](KNOWN-ISSUES.md); do not infer GATE-19 from test success.
- [ ] **Owner — Step B grant.** Separately authorize only named sandbox metadata, operator, purpose and expiry. Inventory region, edition, limits, permission model, pooler, schemas, backups, identity and expected costs. No private records, configuration writes or billing activation. Return the compatibility decision before requesting implementation.
- [ ] **Data reviewer — successor design.** Under a separate grant, prepare a target-specific additive migration with preconditions, affected objects, privileges, lock budget, application compatibility window and retirement criteria. Do not run the fresh-cluster scripts unchanged. Rehearse forward and rollback paths on an isolated representative copy and reconcile counts and rights.
- [ ] **Owner and rollback lead — write gate.** Record a separate target-specific authorization, execution window, spending limit, change digest, previous compatible build, recovery point, verified encrypted restore, available keys, operator and independent witness. Keep ingress and effects closed. No changes without a rollback path.
- [ ] **Operator — validation before traffic.** Check schema and grants, then restricted-role QA02–07 and dashboard reconciliation with synthetic fixtures. Verify edge TLS, MFA, actual cookie behavior, revocation, passkeys, key denial/rotation, alert receipt and redaction. Compare p95, error rates, pool pressure and recovery with agreed QA15 budgets. No data or audit discrepancy accepted.
- [ ] **Rollback lead — stop and recover.** On failed checks, stop admission and effects, drain, retain protected evidence and determine commit state. Revert the application only against a compatible schema. Otherwise restore separately with egress disabled, quarantine sessions and stale credentials, reconcile revocations, deletion markers, holds, audit and counts. Never replay uncertain effects or overwrite the only recovery point.
- [ ] **Operations and owner — witness and close.** Measure actual data loss and time to verified recovery against approved objectives (proposed 15-minute RPO and four-hour RTO). Require two-person reopening approval or keep closed. Verify sandbox teardown, grant expiry, retention and cost receipts. Production release and Phase 2 require separate decisions.

## Pre-infrastructure readiness review

**C12 · 2026-12-21 · Decision: do not connect hosted infrastructure.** Continue local work only. A06 is reopened for compact desktop navigation. Independent owner review is pending. The API, database installation and identity bootstrap are local fixtures, not a hosted configuration. No cloud inventory refresh, remote write, migration, real data, spending or release occurred. This review supersedes the readiness status below, not the historical test results.

**Reviewed candidate:** C11/H11, `arena/5b41944c-saas-conversational-crm`, base `81c166b`, 94-path working-tree snapshot `8721a0afac5e7f3cb93b1da778ef548b8097c31fb39f35f0a1d146ee77c871d9`. Only README was tracked; reviewing the base commit alone misses the candidate. C12 changes documentation only. Use [AD-16](ARCHITECTURE-DECISIONS.md), [open decisions](KNOWN-ISSUES.md), [QA evidence rules](../tests/security/README.md) and [gates](../agents/02-GATES.md) together. A local rerun is not independent assurance.

### What was verified

| Area | Evidence on C11 | Disposition |
|---|---|---|
| Build and inventory | Clean offline npm install with scripts disabled, strict TypeScript and Vite build. Distribution matched the running local shell byte for byte. Lucide directives ignored as previously recorded. Governance inventory and 13 regression tests passed. | Local PASS only. Trusted release build, SBOM, license/provenance review and application CI not demonstrated. |
| Data and access | Repeated the full [C11 procedure](#local-remediation-c11) on the clean bundle with CPython 3.12.13, private PostgreSQL 17.12 and Chromium 158. Three initial, three restored and twelve access/browser executions passed; 15 distinct methods. | Local PASS for scripted scope, including A01–05. No deployed TLS, device or issuer assurance. |
| Additional QA08 | Nine anonymous states per configuration: setup home, name dialog, desktop/mobile preview, compact rail or drawer, security, search, profile and reset. Chromium at 1280×900, 640×450 and 320×360 reflow, 390×844 and 844×390 emulated touch, 320×720 forced colors. Reduced motion enabled. No page exceptions or body/active-container horizontal overflow observed. | Inspected interactive roles had names; invalid name exposed a description and invalid state. Open drawer exposed a named dialog without background main. Sampled controls reported zero transition duration. These are not contrast, speech or physical-device results. |
| A06 · REQ-UI-001 | Collapse the left rail via Toggle navigation. Workspace details measures **47×48 CSS px** at 861, 900, 1024, 1280 and 1366px widths. Other measured rail buttons were 48×48. C11 measured the expanded state, not this one. | **FAIL against internal 48px minimum**; not a WCAG determination. See [I08](KNOWN-ISSUES.md) and [QA08 retest](../tests/security/README.md#compact-navigation-retest). |
| Zoom and assistive technology | Native zoom controls did not change the headless browser zoom. At visual viewport scale 2, layout zoom remained 1. The pointer journey timed out; a separate keyboard name/apply journey returned focus to Start/Continue setup. | Inconclusive for pointer scaling. Native 200% zoom, screen-reader announcement quality, physical touch, Firefox and WebKit NOT RUN. No accessibility certification. |

**A06 explanation and repair proposal:** [style.css](../apps/web/src/style.css) lines 113–126, 144–151 and 689–704 leave 80 − 32 padding − 1 border = 47px. The workspace button shares `min-width: 0` with identity content. Reserve a real 48px content track in compact mode and scope shrink behavior to inner content. Verify focus outlines, no adjacent overlap and no horizontal rail scrolling. Do not reduce the target or round the measurement. No application change in this review.

### Proposed first sandbox architecture

**Baseline for approval, not a provider selection.** One stable HTTPS origin serves the signed static build and routes relative `/api/` requests to a persistent Python ASGI service. Prefer one ingress over separate browser origins. Keep public preview and authenticated sandbox distinct. Permit only synthetic tenants, with isolated identities, database, keys, logs and budgets. Avoid a worker, external delivery, media ingestion, AI, realtime, billing or provider connection until separately authorized. No standing support or automatic recovery.

| Boundary and proposed owner | Current constraint | Evidence required before enabling it |
|---|---|---|
| Web → ingress → API · platform | [API](../services/api/foundation.py) checks an exact origin and host. The unconfigured export only serves the locked shell. Existing workflow is governance only. | Name canonical origin, trusted proxy chain and certificate owner. Preserve host, origin and cookies; disable shared caching of private responses and embedding of authenticated views. Agree edge request limits, timeout, dependency health, deployment rollback and log redaction. Validate actual browser cookies, redirects and logout in isolation. |
| API → managed PostgreSQL · data | `Trust.socket` requires a private local directory. Both pools use Unix sockets with `ssl=False`. A connection string swap is **not** a deployment path. | Separate hosted transport with certificate and hostname verification, rotation and restricted identities. Keep session context transaction-local on one connection. Prove cancellation, pooling, timeouts, idle expiry and revocation with actual runtime roles. Never give the browser direct database privileges. |
| Identity → admission · identity owner | Current trust accepts a configured verification key and purpose-specific MFA assertions. There is no managed enrollment, identity mapping or key rollover integration. | Review verified issuer, claims and subject mapping, invitation recipient binding and lifecycle for provisioning/join/login. Require MFA before data and fresh verification for sensitive effects. Test issuer rollover, deprovisioning, logout, expiry, origin/RP ID, physical passkeys and lost-device denial. Do not substitute a generic provider token. |
| API → key broker · key custodian | [ManagedBroker](../services/api/vault.py) expects an injected SDK contract. Rotation produces a verified candidate, not a durable replacement. | Approve regional key service, environment-specific workload identity, opaque context binding and independent administration. Rehearse unavailable-key denial, audited wrap/unwrap, atomic version swap, rollback and restore. Retain prior versions until recovery and deletion obligations are reconciled. No plaintext fallback. |
| Operations · on-call and privacy | Local request logs and database events are not an independent immutable audit store. A cold copy is not managed point-in-time recovery. | Approve restricted retention-locked destination, alert route, backup isolation, deletion/hold reconciliation and witnessed recovery. Record provider and processor terms, residency and operating costs before selecting a target. |

**Capacity check before selecting a plan:** the current service opens two pools per process, each min 1/max 4. For `N` simultaneously live processes including rollout overlap, allow **2N baseline and up to 8N application connections**, plus separate migration, monitoring and recovery headroom. This is a client-side ceiling, not a provider quota or throughput result. Confirm pooler mode and server limits, impose instance caps and agree load, p95 latency and error budgets before QA15. Process-local throttles do not establish a fleet-wide budget.

### Migration and rollback approval plan

1. **Inventory first, only after a distinct read grant.** Record target environment, region, edition, PostgreSQL version, grants, default privileges, exposed schemas, existing objects, migration history, pooler mode, backup features and restore owner privately. Stop on uncertain target, shared data or missing owner. No inventory was performed here.
2. **Design a hosted successor locally.** [001](../supabase/migrations/001_foundation.sql) creates roles and schemas and changes public-schema privileges. [002](../supabase/migrations/002_access.sql) assumes the guard role and changes constraints and grants. **Do not replay these disposable scripts on a managed project.** Map migration operator, non-login guard, runtime and issuer privileges explicitly. Review schema exposure, RLS, function grants, compatibility, locks and rollback with a second reviewer. Keep the directory API and client on matching versions.
3. **Rehearse before writes.** Require approved change digest, isolated representative clone, verified encrypted recovery point and restore rehearsal. Plan additive expansion, validation and compatible cutover before retirement. No destructive rollback or history rewrite. Obtain separate target-specific write approval with expiry and rollback authority before any hosted migration.
4. **Verify before opening traffic.** Compare expected schema and grants; rerun two-tenant/six-role tests, directory and invitation checks, concurrent edits, expiry, revocation, audit and recovery on synthetic data. Verify the actual edge and runtime identities. Stop for unexpected access, missing audit, incompatible client, failed restore or budget breach. Keep ingress closed, freeze changes, preserve restricted evidence, revert to the compatible prior build or restore an isolated copy, quarantine restored access and reconcile before two-person reopening.

### Operating conditions and owner decision

| Control | Required decision and proof | Stop condition |
|---|---|---|
| Monitoring · SC01/08/10 | Name primary and backup responders. Track denied actions, failed sign-in, 429/5xx, latency, pool pressure, key failures, audit continuity and backup age. Exercise an alert through acknowledgement and containment. Use route templates and correlation IDs only in general diagnostics. | Unexpected access, missing audit or key-policy discrepancy: stop affected traffic and invoke [incident procedure](../ops/README.md). No working escalation route means no onboarding. |
| Recovery · SC10 | Proposed core RPO ≤15 min, RTO ≤4 h, subject to owner approval. Demonstrate restore with egress disabled, independent keys, signed build and synthetic checkpoints. Measure loss from last recovered committed checkpoint and elapsed time to verified reopening. | Missing recovery point, unavailable keys, stale access, unapplied deletion markers or missed objectives block reopening. |
| Privacy · SC10 | For identity, device metadata, membership, audit, diagnostics and backups approve purpose, fields, processor, region, access, retention, deletion owner and hold exceptions. Even a synthetic sandbox may log operator identifiers. Record deletion and restore receipts under [privacy review](security/PRIVACY.md). | No customer data. Unresolved processor, transfer or retention terms block affected collection. Never place restricted evidence in this repository. |
| Cost · SC09 | **Authorized new spend: zero.** Require currency, monthly and daily limits, accountable approver and expiry. Include compute, database, backups, KMS, logs, network, previews, taxes and overages. Proposed warnings at 50/80%; block new discretionary work before projected cap, allowing for delayed metering. Reserve safety and retention costs first. | No cost enforcement, unknown commercial eligibility or unavoidable overage means no provisioning. Alerts alone are not a cap. Never discard audit or backups to meet it. |

**Decision order:**

1. **Local only:** correct A06 under explicit remediation approval, add the compact-state regression, repeat the full suite and complete the manual QA08 matrix. Independent owner compares the exact tree and artifacts, confirms private evidence routing, reviews applicable [controls](security/CONTROL-REGISTER.md) and records accept/return with reason. Changed inputs invalidate affected evidence.
2. **Read-only assessment, separately authorized:** specify the exact synthetic sandbox, allowed metadata, operator, region, purpose and expiry. No configuration, deployment, credentials in chat or billing activation. Return compatibility and cost evidence before requesting writes.
3. **Separate execution decision:** require approved revision and artifact digests, service list, origin, environment, roles, change window, budget ceiling, permitted operations, rollback owner, stop conditions and deletion deadline. A sandbox grant is not production, real data, publication or Phase 2 authority. GATE-12 incomplete, GATE-19 pending, GATE-20 not authorized. B01–22 remain open design conditions, not a count of confirmed defects.

## Local remediation C11

**2026-12-21 · All six audit findings implemented and retested locally. Independent closure pending. No hosted connection or Phase 2 approval.** Starting snapshot `b5c07eec6db3fc060657f47a1d805f4d305d60ad8bce0a39ea7670e033e1ec2f` (C10/H10). The audit below describes the earlier candidate, not the current test outcome. Review the entire inventoried working tree, not just Git HEAD.

| Finding | Change and observed retest |
|---|---|
| A01 · Directory | Separate invitation and member lists with Previous/Next. Owner and admin enumerated every expected entry once at 99, 100 and 101 members with 27 pending invitations; cancelling the last left 26. Separate workspace, ordinary member, mismatched view, malformed request and idle deadline checks passed. |
| A02 · Confirmation | Recipient and role are locked during review. Back enables edits. Keyboard submission, changes in both role directions, persisted recipient/role and subsequent cancellation passed in Chromium with 100 members. |
| A03 · Keyboard | Native dialog closes before DOM removal. Drawer moves focus inside, makes the shell inert and cycles in both directions. Escape, apply, search dismissal, navigation and heading focus passed at 320px. |
| A04 · Reconnection | Online events recheck access without assuming success. Failed and successful rechecks showed the expected status without a write. Manual retry remains available. |
| A05 · Names | UI explains invalid input via associated live text. After trimming, accept 1–60 Unicode code points excluding category C. Browser and API tested whitespace, joined emoji, a Marathi name and the 60/61 boundary. Joined emoji remain unsupported; input is not silently rewritten. |
| A06 · Targets | Shared 48px minimum. Chromium measured visible setup buttons and checked preview width at 320, 390, 900 and 1366 CSS pixels. No overflow observed on those checks. |

**Engineering checks.** Replaced numeric navigation and dialog lookups with typed keys. `noUncheckedIndexedAccess` and `exactOptionalPropertyTypes` now run on every web build. Both passed. Clean offline install and build matched the locally served bundle byte for byte; Lucide directive warnings remain nonfatal. Workspace routes and transaction handling are separate from application wiring. The runner separates restore and reservation checks and includes independent profile conflict/readback and UTC summary regressions.

**Reproduction.** Use the [sandbox procedure](#reproduce-in-a-disposable-sandbox). For the full run, before starting any preview, invoke `"$work/venv/bin/python" -B tests/security/run_local.py "$PG_BIN" --browser "$TOOL_DIR" "$work/web/dist"`. Use an isolated, reviewed test-only directory containing `node_modules/playwright-core` 1.65.0, `chromium` 158 executable and its Linux libraries in `lib/`. No install by the runner. Without the two browser paths and flag, browser verification is explicitly skipped. The browser driver is in [test_access.py](../tests/security/test_access.py); compiled assets and synthetic API traffic are intercepted locally. No live issuer or real cookies over a deployed TLS connection.

**Results.** Full run: three initial + three restored + twelve access/browser executions passed (15 distinct methods). Early test-driver failures from an ambiguous input locator and missing refreshed view on post-login readback were corrected in the harness; the service still requires a matching view. The isolated PostgreSQL runner uses fresh 001/002 only. The new directory contract replaces the prior combined team field; do not mix old clients or migrations with this build. Each page is a live read, not a point-in-time export. Restart from the first page to include new records sorting before an existing cursor.

**Next decision.** Owner reviews A01–06 and the exact candidate. QA08 remains partial: screen reader, physical touch, 200% browser zoom and other engines not verified. Reduced motion was enabled in the automated journey, not independently assessed. Application CI, real identity and key services, restricted operations, recovery objectives and B01–22 remain open. GATE-19 pending, GATE-20 not authorized.

## Pre-hosting audit

Historical C09 findings recorded at C10. See [C11 remediation](#local-remediation-c11) above for current local retest status.

**2026-12-21 · NO-GO for hosted connection or Phase 1 exit.** The local foundation passed its scripted checks, but administrators cannot see every pending invitation at the directory limit, the invite form can disagree with its confirmation, and keyboard navigation fails QA08. Fix these locally before requesting a hosted sandbox. This is a defensive control and functional review, not penetration testing, vulnerability discovery, independent sign-off or a finding that the system is secure.

**Reviewed candidate:** C09/H09, base `81c166b`, working-tree snapshot `57c5fe80ac0890cd33d5b200274c04a35ccb4ad9b69b764021116ac83e4b4558`. Only README was tracked; the other 93 files were local. A commit ID alone cannot reproduce this candidate. C10/H10 document the review, not fixes. Synthetic data only. No live identity, cloud inspection, external services, payment, deployment or Git publication.

### Open findings and retests

All six are observed, open and awaiting assignment and independent retest. Priorities reflect product impact, not security severity. Proposed owners are functions, not approvals. See the [QA contract](../tests/security/README.md) for evidence handling.

**A01 · High · QA03 / REQ-TEN-001 · Database, API and web.** A workspace with an owner and 99 ordinary members accepted a new invitation (204). One pending record existed, but the next workspace read returned 100 members and zero invitations. The directory therefore offered no cancellation action for that invitation. `supabase/migrations/002_access.sql:121–126` orders members before invitations and caps the combined result; `apps/web/src/Access.tsx:271–296` offers a limit notice but no next page. Provide independently pageable members and invitations with stable ordering, keeping the same workspace and role checks on every page. Retest at 99, 100 and 101 members with multiple invitations: enumerate each expected entry once, cancel the last invitation, reload and reconcile with stored state. Check owner, admin and ordinary-member views separately.

**A02 · High · QA03 / REQ-TEN-001 · Web.** As a verified synthetic owner, choose Read only → Review invite → change the still-editable selector to Supervisor. Confirm remains enabled. The review still says Read only and the saved invitation is Read only. The server honored the review, not the later edit; this is contradictory UI, not evidence of an unauthorized grant. `Access.tsx:183–265` keeps two copies of the selection. Freeze recipient and role until Back, or invalidate review on either edit. Test both fields, both change directions, keyboard submission and Back. Require a single unambiguous recipient and role matching the persisted invitation.

**A03 · High · QA08 / REQ-UI-001 · Web and accessibility.** Chromium 158 at 320×720: open Start setup, then Escape or apply a valid name. Focus moved to the document body. The search dialog also lost focus on dismissal. Open mobile navigation and press Tab: focus moved to Search settings behind the drawer. See `apps/web/src/main.tsx:178–186,455–500` and `style.css:777–805`. Restore focus to the opener or a logical successor; move focus into the overlay and keep the background inactive while open. Retest Tab, Shift+Tab, Escape, selection and dismissal with keyboard and screen reader, including when the opener changes.

**A04 · Medium · QA08 · Web.** Disconnect then reconnect the anonymous preview. Offline remained visible after one second; Check access restored the disconnected-service status. `main.tsx:300–334` handles offline and visibility but not an online transition for this view. Recheck status on reconnect, announce the actual result and retain manual retry. Simulate both reachable and unavailable service responses; never assume connectivity means authentication or resend a draft.

**A05 · Medium · QA01/08 · Web and product.** Enter `Family 👨‍👩‍👧` in setup. Apply becomes disabled with no explanation (`main.tsx:689–716`, Unicode category C includes joiners). Agree on the supported name policy across UI and API. Give an associated, announced reason and correction without discarding input. Retest supported multilingual names, joined characters, whitespace and the length boundary against the same policy.

**A06 · Medium · QA08 · Design and web.** At 320px, measured workspace edit 26×26, menu 36×36, search 36×38 and Start setup 162×44 CSS pixels. These miss the internal 48px target, not necessarily WCAG AA. See `style.css:271–315,480–484,805`. Enlarge interactive areas without overlap; verify hit areas, labels, wrapping and focus at each supported width and 200% zoom.

### Architecture and code quality

- **Keep the authority split.** The anonymous shell owns only draft state. `foundation.py` and `access.py` mediate verified sessions; the restricted database role and transaction-scoped workspace context govern reads and writes. The dashboard counts authorized events, not fabricated commerce metrics. Keep authorization in the service/database when breaking the combined workspace response into bounded collections. Test consistency across refresh, membership change and page transitions. No production capacity conclusion follows from tiny fixtures.
- **Reduce state coupling.** `main.tsx` combines navigation, modal indexes, draft state and synchronization in `App` from line 190. The configured strict build passed. In the isolated web copy, `./node_modules/.bin/tsc --noEmit --noUncheckedIndexedAccess --exactOptionalPropertyTypes` reported six diagnostics at four sites: icon components at 483/787, title at 689 and task at 692. These are additional compiler checks, not observed crashes. Replace parallel arrays with keyed typed definitions and explicit missing-state behavior. Require both checks and journey regressions without non-null assertions masking unknown keys.
- **Make failures attributable.** `services/api/foundation.py` combines application wiring and request policy; `tests/security/test_foundation.py:73` groups many independent expectations into one method. Separate request policy, session orchestration and persistence behind tested contracts; keep transaction affinity and the ordered restore fixture. Split regression assertions by scenario so one failure does not hide unrelated results. Add repeatable browser and boundary-size cases under separately approved tooling. The existing workflow checks governance, not the application.

### Evidence and limits

Reproduce the standard suite using the setup below. Additional observations used temporary local fixtures, not new repository tests. A successful fixture run means the observation completed, not that the product met its requirement.

| Check | Result on the reviewed candidate |
|---|---|
| QA14 / SC11 | PASS locally: 94-path governance check, 13/13 regression cases. Unstaged; no hosted enforcement or independent ledger attestation. |
| Build / SC08 | PASS locally: clean offline npm install with scripts disabled, configured typecheck and build. Output identical to prior local dist; Lucide directive warnings. Integrity fields on 72 npm records, 23 Python wheels matched locked versions and hashes. Not provenance, license, advisory or distribution clearance. |
| Standard database runner | PASS: CPython 3.12.13 and PostgreSQL 17.12, private socket. Three initial, three restored and five access executions, **eight distinct methods**. Repeated with clean locked dependencies and the local interpreter extensions. |
| QA01 / QA08 | Draft edit, preview, search, reset and reload passed. No body overflow observed at 320/390/900/1366px. QA08 FAIL (A03); A04–06 open. Screen reader, reduced motion, zoom, physical touch and other engines NOT RUN. |
| QA02 / SC01 | Local assertion, MFA, expiry, replay, throttle, logout and session checks passed. Chromium virtual passkey registration, logout, login, invitation and revoke cycle exercised through the bridge below. Real cookies over TLS, physical devices and issuer lifecycle BLOCKED. |
| QA03–04 / SC02 | Two workspaces × six roles, context, freshness, suspension and pooled-session checks passed for tested paths. Separate concurrent edit: 200 and 409; reload showed one increment, intended name and one edit event. Team workflow FAIL A01–02; not a complete role-by-action matrix. |
| REQ-DASH-001 | PASS in temporary fixture: seed eight UTC days, owner and member with distinct daily sign-in and edit counts. Seven returned days matched combined totals for owner and personal totals for member, excluding day eight. Other roles and clock transitions NOT RUN in this fixture. |
| QA05 / SC03 | PASS in memory: envelope round-trip, separate context changes rejected, simulated rotation contract. No live managed-key authorization, durable cutover or recovery proof. |
| QA06 / SC09 | PASS for competing holds, exact retry and changed amount/currency outcomes. No settlement, journal, reversal or actual billing. |
| QA07 / SC10 | Local rollback, cold-copy restart, counts and quarantine assertions passed. One timed run took 1.861 s from copy start through restored checks on the tiny fixture. Not a production recovery objective, backup validation or point-in-time restore. |
| QA09–13 / QA15 | NOT RUN: later-phase scenarios locked; workload, latency, recovery and cost budgets not agreed. No independent accessibility, performance or operational acceptance. |

**Test tooling caveat:** an extended browser run first lacked its local module path and later failed during bridge shutdown. A focused rerun completed A02 independently. Do not count that extended run as a pass or use the HTTPX bridge to certify browser cookie behavior. The temporary checks must become reproducible regressions before closure.

### Decision sequence

1. **Before a connection request:** resolve A01–06, repeat affected QA and the full local suite on one inventoried candidate, review compiler and test debt, and obtain independent review. GATE-12 fails; build and local functional evidence do not close GATE-07–11 or 16. Confirm restricted reporting privately. No live data, support access or automated recovery.
2. **Before any sandbox connection:** owner approves a specific target, region, runtime, cost ceiling, synthetic data policy, rollback and access plan separately. Require a trusted build, dependency inventory and provenance review. Define SC05 durable processing and SC08 media/egress boundaries or explicitly defer them with the corresponding effects disabled. Later-phase SC04/06/07 remain locked.
3. **Before Phase 1 exit:** demonstrate real issuer/MFA and device lifecycle, deployed role and migration compatibility, edge admission, managed keys, restricted immutable audit, alert delivery, retention and measured recovery under separately granted scope. Reconcile every applicable [control](security/CONTROL-REGISTER.md) and [blocker](security/BLOCKERS.md) with independent evidence. B01–B22 remain open design conditions, not 22 confirmed defects. GATE-19 pending; GATE-20 not authorized. No automatic Phase 2 transition.

## Earlier implementation handoff

**21 December 2026 · In progress, not accepted or released.** The user owns independent review, restricted evidence storage and private reporting. Confirm the private route outside the repository before sensitive work. Base `81c166b`, initial preflight matched the 77-path Stage 0D candidate; continuation matched the 90-path C08/H08 snapshot. [Decisions](ARCHITECTURE-DECISIONS.md) · [plan](PLAN.md) · [runbook](../governance/README.md) · [registry](INDEX.md)

## Review the preview

Open Workspace setup → Start setup → name → time zone → accent. Choose Preview to compare desktop and mobile, use Ctrl/Command K to find a setting, then Workspace profile → Reset draft. Reload discards the anonymous draft. Security & access explains the identity gate; the fourth step cannot be completed without a trusted identity adapter. No account creation, live data, sample KPIs, passwords or identity tokens in the UI. The default ASGI export is deliberately unconfigured for identity and database access. Only the unauthenticated static shell allows embedding for preview. Never attach personal data to the preview origin.

## What changed and what to verify

| Slice | Evidence in this checkout | Still required before acceptance |
|---|---|---|
| 1A–B · policy and tooling | Strict six-role baseline, owner review, precise local file policy; locked Linux Python wheels and npm graph | Independent source and license review, trusted runtime build, evidence channel drill, hosting plan, region and budget |
| 1C · REQ-AUTH-001 | A signed, one-use, short-lived MFA assertion is exchanged for a secure host-only cookie. Tested with ephemeral signing keys in process. No passwords or fallback users. | Real identity issuer, production passkey origin and devices, recovery policy, issuer key rotation, bot controls and revocation integration |
| 1D–E · REQ-TEN-001 | [SQL](../supabase/migrations/001_foundation.sql) and [API](../services/api/foundation.py) check live tenant, membership epoch, role, freshness and view context. Two tenants × six roles. | Independently verify provisioner, last-owner controls, tenant switch, all future resources, storage and worker boundaries |
| 1F · SC03 | [Envelope](../services/api/vault.py) binds workspace, connection, purpose and version to authenticated ciphertext. Test-only in-memory wrapping key. | Select and independently test managed KMS policy, rotation, rewrap, destruction and recovery. No credential endpoint or KMS configured. |
| 1G–H · SC09/10 | Strict profile model, write origin, request budgets, neutral errors, atomic audit and private reservation primitive. Offline rollback and cold-copy restore exercised. | Gateway and distributed controls, operational monitoring, immutable external audit, encrypted backup, retention and measured recovery drill. No journal, settlement or money movement. |
| 1I · F00/F01/F09/F13 | [Workspace UI](../apps/web/src/main.tsx) implements setup and preferences, not CRM metrics. V01/V04/V05/V26 inform hierarchy. | Real issuer and physical authenticator, keyboard and assistive review, all themes and channel metrics once approved |
| 1J · review | Local test evidence below; independent review assigned to owner | Human sign-off for exact candidate, [blockers](security/BLOCKERS.md) and phase exit evidence. No automatic Phase 2. |

## Local access matrix

The room for each identity is one explicit active membership in one unsuspended tenant. No parent, billing tier, support or operator override. A workspace has no authority to self-provision. The test administrator creates fixtures; additional workspaces require a dedicated signed provisioning grant. No anonymous tenant creation.

Role | Profile | Metadata-only activity | Change name, zone, accent
---|---|---|---
workspace_owner | Read | Tenant | Fresh MFA and version match
admin | Read | Tenant | Fresh MFA and version match
supervisor | Read | Own | Denied
sales_agent | Read | Own | Denied
content_manager | Read | Own | Denied
readonly | Read | Own | Denied

All other capabilities default to denied. No privileged role grants, provider keys, payments, support sessions, self-approval or automatic recovery. Narrow team and passkey operations are described below. No secret, customer content or raw assertion in audit. The runtime reads an RLS-protected profile and audited metadata via narrowly granted functions. Private membership and session tables are inaccessible to both login roles directly. The private guard owns definer helpers with fixed search paths. A compromised issuer or migration identity is outside this isolation guarantee. Do not reuse local peer authentication for a network database.

## Request contract

The unconfigured preview exposes only `/api/status` without authentication for API data. Configured deployments also have unauthenticated passkey sign-in ceremonies; they reveal no account directory. Static files are compiled public assets, not API responses. The trusted application factory requires an exact HTTPS origin, issuer, Ed25519 verification key and private local database socket. The identity adapter is not a general provider access-token endpoint. It must authenticate the human independently. Never submit credentials here or in public logs.

- POST `/api/session`: same-origin trusted adapter, EdDSA assertion, exact issuer and audience `omniflow-session`, UUID subject, workspace and unique assertion ID, verified email, MFA, issue/auth time and expiry. Two-minute maximum assertion lifetime. Recheck account and membership in the same transaction as consumption. Generic 401 for invalid identity. The default preview refuses writes with 503.
- GET `/api/workspace`: verified profile, effective role, freshness, per-session view identifier and latest 20 visible metadata events. No raw session ID. Invalidated on suspension or membership revision. Reads do not refresh idle timeout. Client clears private state on hidden/offline and rechecks while visible; no realtime revocation guarantee.
- PUT `/api/workspace`: body `name`, `zone`, `accent`, `version` only. `X-Omni-Context` must match the issued view, not a supplied tenant. Only fresh authorized edits persist. Stale version or view → 409, no mutation. Audit shares the transaction. Anonymous settings cannot be submitted as updates.
- DELETE `/api/session`: revoke current session and expire the cookie. Login-specific throttling is separate from sign-out. Idle limit 15 minutes, absolute 55 minutes, fresh verification under five minutes. No refresh or remembered login.
- Writes require exact origin, JSON, `X-Omni-Request: 1`, a 4 KiB body limit (16 KiB for passkey options and responses) and a five-second body deadline. Local single-process circuit breakers: 240 API requests and 20 login attempts per minute. These in-process limits supplement a shared DB identity budget; no production gateway, TLS termination or hosted protection is claimed.

## Access continuation · local only

[Access API](../services/api/access.py) · [migration 002](../supabase/migrations/002_access.sql) · [interface](../apps/web/src/Access.tsx) · [test cases](../tests/security/test_access.py)

- **Bootstrap:** the same-origin trusted identity adapter uses separate signed audiences `omniflow-provision` for POST `/api/organizations` (profile version 1), `omniflow-join` for POST `/api/invitations/accept` and `omniflow-session` for ordinary sign-in. Never accept the tenant or subject from a form. Creation commits tenant, owner, profile, audit and initial session together. Join consumes only the matching unexpired invitation for a verified subject. The system does not send external messages or enroll an unverified email address.
- **Team:** workspace owners and admins read POST `/api/team/page` with matching `X-Omni-Context`, `kind` (`members` or `invitations`) and optional `after` UUID. The read-only transaction does not extend idle time. Each list returns up to 25 `entries` in person UUID order and a `next` cursor or null. No directory data in GET `/api/workspace`. Invite by directory UUID or cancel via POST `/api/team`. The only invitation roles are supervisor, sales agent, content manager and read only. No self-invitation, administrative elevation or direct ownership changes. Owners can remove ordinary members. Epoch rotation invalidates old access, and a database trigger guards the final active owner. Pending invitations expire after 24 hours. Current writes require a fresh authenticated session and matching view. No email delivery, ownership transfer or self-service recovery.
- **Passkeys:** on a trusted top-level HTTPS origin, register only after recent verified sign-in. POST `/api/passkeys/register/begin` and `/finish` bind the two-minute one-use ceremony to the session view and a secure cookie. POST `/api/passkeys/login/begin` and `/finish` use a discoverable credential with required user verification, exact relying-party origin, active membership epoch and counter checks. The Yubico fido2 2.3.0 wheel is pinned with its PyPI digest (existing cryptography dependency, no smart-card extras). Keep its license notices in distributions. Passkey verification is not hardware attestation. Do not enable real enrollment until identity deprovisioning, key recovery policy, trusted domain and notification flows are independently established.
- **Devices:** POST `/api/devices/revoke` revokes another session of the same identity and workspace. Removing a passkey also ends other sessions. Session and key metadata is limited to the most recent 100 rows. Support impersonation remains off.
- **Dashboard:** seven UTC dates of sign-in and profile-edit counts from audit records, tenant-wide for owner/admin, otherwise personal. No CRM or sales metrics inferred. The local draft preview has navigable desktop and mobile layouts, but never displays protected records. Anonymous drafts are not registrations.
- **Operations:** database-backed fixed windows admit up to 60 operations per minute per ceremony class across instances. This is a coarse ceiling, not per-user fairness. Request diagnostics use correlation ID, route template, status and response-start duration only. Connect restricted monitoring and immutable retention before release. After a cold restore and before any traffic, the test operator runs `private.quarantine_restore()` to suspend tenants, invalidate membership epochs and sessions, and clear restored invitations and challenges. No automatic reactivation. Reconcile original revocations, member rights, funds and fresh identity proof before an independently authorized recovery.
- **Vault:** `ManagedBroker` accepts an externally configured KMS client and checks key identity, tenant, purpose and encryption context. `rotate` returns a verified versioned candidate without replacing the original. Tested only against isolated in-memory wrapping; no cloud client, hosted key policy, atomic storage swap or live key retirement has been configured.

## Reproduce in a disposable sandbox

From repository root with trusted Git, Node 22.12+, npm 10, CPython 3.12 on Linux x86-64 and reviewed PostgreSQL 17 binaries. Keep dependencies, bytecode, reports, build output and databases **outside** the checkout. Use a normal unprivileged user, clean environment and no real data. Set `PG_BIN` to an approved local PostgreSQL bin directory containing initdb, postgres and pg_ctl. Never point a SQL runner at a hosted service. The test runner creates its own temporary cluster with TCP disabled and OS peer mapping on a private Unix socket. No existing target argument is accepted.

```sh
python3 -I -B governance/check.py --base HEAD
python3 -I -B governance/test_check.py
work=$(mktemp -d)
cp -R apps/web "$work/web"
(cd "$work/web" && npm ci --ignore-scripts --no-audit --no-fund && npm run build)
python3.12 -m venv "$work/venv"
"$work/venv/bin/python" -m pip install --only-binary=:all: --require-hashes -r services/api/requirements.lock
"$work/venv/bin/python" -B tests/security/run_local.py "$PG_BIN"
OMNI_WEB_DIST="$work/web/dist" "$work/venv/bin/python" -B -m uvicorn foundation:app --app-dir services/api --host 127.0.0.1 --port 8080 --no-access-log --no-proxy-headers --ws none
```

Stop the local preview to roll back. Discard only the disposable build environment. Never reverse history or run destructive rollback on shared data. The two ordered migrations are a fresh-cluster rehearsal, not idempotent hosted DDL. For real data require independently verified backups, grants, migration review, recovery objectives and a separate target grant.

## Local evidence · 2026-12-21

- Node 22.22.3, npm 10.9.8, TypeScript 5.9.3, Vite 7.3.8 and React 19.3.1. `npm ci` without lifecycle scripts, typecheck and optimized build passed. Vite ignored two Lucide client directives; no server component pipeline. Local Chromium 158 with Playwright Core 1.65 checked widths 1366/900/390/320 without body overflow and exercised the 320px draft, locked identity, search and reset flow. No certification or physical device claim.
- Sandbox lacked Python 3.12 and PostgreSQL. An isolated CPython 3.12.13 test interpreter was built from the CPython tag, with SSL/hash extensions built using matching OpenSSL 3.0.20 headers and system libraries. This limited build is not a production runtime. Used hashed wheels installed outside the repository. PostgreSQL 17.12 binaries from `@embedded-postgres/linux-x64` 17.12.0-beta.19 (npm integrity checked, no lifecycle scripts). Test tooling and binaries are not application dependencies.
- [Suite](../tests/security/test_foundation.py) via [isolated runner](../tests/security/run_local.py): transaction rollback before install, restricted API sessions, invalid issuer/audience/expiry/assurance, replay rejection, paired isolation, wrong context, stale privilege, concurrent edits, logout, membership loss, suspension and pool reset. First run caught login-specific quota counting logout; fixed and rechecked both outcomes. Internal competing holds respect cap; amount and currency mismatch denied. This is not a payment system. Cold-copy restart verified profile and audit counts and invalidated restored sessions before serving. Envelope round-trip and context rejection passed. The test wrapping broker and signing key never enter the running preview.
- Package review here covers version selection, integrity and local testing, not full supply-chain assurance. Require independent provenance, SBOM, license notices, vulnerability monitoring and hosted validation before distribution. Keep provider actions, hosted settings, paid services and production deployment off.

### Continuation checks

Historical C09 run. The C11 browser driver and expanded test counts supersede the temporary harness described here.

The runner applies 001 then 002 after individual rollback rehearsals. It runs three unittest methods on the initial cluster, repeats those methods with the restored-state branch, then runs five additional access tests on the quarantined copy using new synthetic tenants. The shared-budget check uses only the isolated admission table. All ran locally. Separately, an ephemeral Chromium 158 virtual authenticator exercised the compiled UI through an in-process ASGI bridge and synthetic verified membership: dashboard → add passkey → logout → passkey login → invite → revoke key. The browser bridge used an isolated HTTPX cookie jar, not a live proxy, real device or production identity provider; it is not part of the committed runner. Re-run this journey manually on a trusted isolated deployment before sign-off. Public preview checks covered mobile draft actions and preview width at 320, 390, 900 and 1366 px. No independent security acceptance, accessibility certification, hosted action or Phase 2 work.
