# T · Project QA test plan and security review

## Step AM sustained and scale drills

**C57 · QA15.** Follow the [Step L isolation rules](#step-l-local-readiness-drill) on Linux. In the reviewed local environment run `"$PY" -B tests/security/run_local.py "$PG_BIN" --scale` once and `--soak` three times sequentially, stopping on failure. Each invocation builds a fresh cluster. Record only aggregate [results](../../docs/PHASE-1.md#step-am-sustained-local-validation). Do not run competing test suites or aim the harness at preview ports.

- Scale seeds two synthetic team fixtures at their 500-contact caps with 1,000 enquiries each. Step through 10/20/50 simultaneous offers using 2/4/10 signed owner sessions, then 20 sequential checks. Sample each burst separately, require the pool to return idle and re-read both workspaces within 60 s. This measures concurrency, not a sustained ten-user workload.
- Soak keeps the Step L workload. Record process RSS and high-water mark in KiB, live tasks and idle/total pool at warm-up end and every 400 measured requests. Retire completed task batches before renewal, retaining timing tuples. Renew through the normal exchange at 400 and 800. Include renewal reads in checkout, not route percentiles. Pool size may shrink as unused connections expire.
- Pilot, scale and soak now run the [interrupted receipt check](#step-al-local-measurements) after pending-work reconciliation. Only probe ends with pending work. Require exact committed identities, not just counts. Keep the real lease, stale-fence denial and 60 s timeout. Queue drain and interruption are separate from backup recovery.

## Step AL local measurements

Use the [Step L isolation procedure](#step-l-local-readiness-drill). Run `--probe` then `--pilot` sequentially per API revision with the same [instrumented harness](test_readiness.py). Compare the C55 and C56 workspace handlers only. Do not run anything else against the fixtures. [Results and limits](../../docs/PHASE-1.md#step-al-performance-and-recovery).

1. Record separate burst, warm-up and paced windows. `db_calls` lists distinct counts of explicit driver query methods per checkout, not nested SQL, transaction management or network trips. `hold_ms` spans acquire return to just before release. The observer labels tasks without logging queries, credentials or entity IDs.
2. Reconcile successful captures by tenant and ID. An initial baseline assertion saw 501 pipeline versus 500 intake: intake stops at transaction time, pipeline can see newer rows. Bound the live gap by newer committed captures, then require exact totals after traffic stops. Four gaps before, zero after in the matched pilots; equality during traffic is not guaranteed.
3. Pilot only, after timing: disconnect after durable receive, before acknowledgement. The initial harness exhausted its iteration limit because idle polls also count. Drain ready work, sleep until the database lease deadline without editing it and require maintenance within the 60 s drill timeout. Require stale acknowledgement rejection, exact tenant/entity facts and no unfinished work. Probe and soak check pending intent without this interruption.
4. Separately run ordinary browser, activation/desk and compatibility suites. In [access tests](test_access.py), revoke on another connection after activity is read. Expect 401 without controls, then a fresh exchange with empty reports. Keep admission exhaustion, cancellation, cold copy and checkpoint quarantine separate from the worker drill.
5. For the supplemental browser sample use the activation browser bridge, one owner, 500 synthetic captures across 100 references. Navigate to `/` five times in one page, clicking Enquiries after eight `.desk-toggle` controls appear. Use a document-start mutation observer and two animation frames after first matching control and `article.enquiry`, relative to navigation and captured click respectively. Check ten cards. This includes bridge overhead, not public network timing.

## Step AK device regression

**C55 · [Local customer shell](../../docs/PHASE-1.md#step-ak-device-and-keyboard-access) · QA08 / V02 / V32.** Use the extracted customer build and the [Step AH runner](#step-ah-pwa-verification) with the reviewed Chromium 158 tools, plus the ordinary and activation browser suites. No new engine or extension is required.

1. [Ordinary driver](test_access.py): at the 860 px breakpoint hide a focused rail item. Expect the navigation toggle, not the body, to receive focus. In 780 × 390 open Help from the drawer and check names and sampled contrast. Escape and Close must restore focus. In a name editor, Ctrl+K and Meta+K must leave its field and unsaved value intact. Repeat existing forced-color, role, palette, control and reduced-motion checks. DOM contrast samples exclude images, translucent layers and disabled controls.
2. [PWA driver](pwa.cjs): first Tab reveals **Skip to main content**. Enter focuses the main landmark. Simulate touch and the standalone browser flag, tap through Help and return to navigation. Rotate settings search through 320 × 420, 568 × 320, 844 × 390, 900 × 390 and 390 × 600. Override safe areas in CSS px: portrait top/bottom 47/34; landscape left/right 44/44 and bottom 21. Check horizontal overflow, dialog containment and visibility of the last keyboard result. Offline reload should focus the lock heading, a failed retry should preserve button focus, and re-entry should focus main without replaying a write.
3. Additional local spot check: in Chromium mobile emulation at device scale factor 2, open Help via touch at 390 × 844, 844 × 390, 320 × 568 and 568 × 320. Check layout overflow at normal scale, set the visual viewport scale to 2 via DevTools, verify the reported scale, reset to 1 and tap Close. Confirm focus returns to navigation and no write occurs. This is simulated pinch zoom, **not** native 200% browser zoom or full reflow verification.
4. Still required: independent keyboard, physical touch, real installation, cutouts and on-screen keyboards, native zoom, Firefox and WebKit, actual screen-reader speech and manual contrast review. No WCAG or release acceptance inferred.

## Step AJ CRM regression

**C54 · [CRM workflow](../../docs/PHASE-1.md#step-aj-crm-workflow) · V03.** Use a fresh customer build, the isolated `--activation` browser runner from Step Z and the ordinary `--browser` suite. No real contacts, hosted login or outbound requests.

1. In [test_contact_pipeline_roundtrip](test_activation.py), delay a contact search and check that old rows cannot be selected. Simulate a failed read, retry and choose the eleventh synthetic contact. Verify the shortcut is disabled while editing, then check the saved code, name and keyboard focus on Interest. A review is not a write.
2. Save a second enquiry, filter by priority, UTC window and search term, switch to Timeline and qualify it. Expect one creation and one advancement. Retry a failed list read, clear filters and return to the prior contact and search page. Verify both interests and their different stages through the API. Check visible controls for 48 px targets, overlap and overflow at 320, 390, 900 and 1366 px in the contact, prefilled form and filtered timeline states.
3. In the employee journey, show and hide stage history for the assigned row without offering manager-only contact filtering. In grace, reject new intake while retaining permitted contact edits. Repeat the ordinary role, deal, layout and [PWA checks](#step-ah-pwa-verification).
4. Local count comparison: on an empty fixture, open Enquiries, review and save one synthetic enquiry, then confirm qualification. Count only `/api/enquiries/page` calls at the test bridge through confirmed readback. C53 build: 5; C54 build: 3. The new browser case also asserts one list read per successful change. This does not measure total requests, time saved, production capacity or QA15. Physical touch, other engines and independent review are pending.

## Step AI account verification

**C53 · [Local account access](../../docs/PHASE-1.md#step-ai-local-account-access) · Y01–04.** Use the Step Z disposable `--activation` runner with browser tools and a newly extracted customer `web` build. Also run the ordinary profile and [separate worker checks](#step-ah-pwa-verification). Do not connect this adapter to a hosted issuer or shared database.

- [Issuer fixture](test_activation.py) supplies synthetic verified identities, fresh signed proofs and the independent-factor claim outside the page. It consumes the directory nonce, checks the recovery cutoff and looks up current memberships. The [adapter](../../ops/activation.py) fails closed without a directory or above 20 memberships, and checks each candidate with the existing exchange policy. Only a label, role and opaque selector reach the chooser. A selector is not a credential. The issuer resolves it against current membership before signing a workspace-specific session assertion. The session exchange checks the signed choice, generation and live policy. No extra app database privileges.
- `test_choices`: expect empty results for an unrelated account, reject injected tenant, weak proof, replay and changed choice. Suspend one tenant after listing; deny that exchange and keep the other selectable.
- `test_switch_recover_browser`: use virtual WebAuthn, sign out before switching, clear choices on a synthetic offline event, verify the new business and absence of the old label. Check the old session ended before revocation. Exercise loss of all factors without an unlock and separately confirm independent recovery. Check both businesses, passkey removal, stale proof denial and a fresh fixture sign-in after the cutoff. The bridge holds cookies outside Chromium; this is not an end-to-end provider or native installed-app test.
- Review real issuer enrollment, account recovery notifications, cross-tab behavior, physical authenticators, accessibility and hosted session invalidation independently before any acceptance. No hosted changes authorized.

## Step AH PWA verification

**C52 · [PWA handoff](../../docs/PHASE-1.md#step-ah-workspace-pwa) · QA08 / REQ-UI-001 / REQ-PRIV-001.** Use a fresh [customer package](../../ops/package.py) outside the checkout. Extract the inspected application archive; `DIST` is the extracted `web` folder. `TOOL_DIR` is the reviewed external Playwright Core installation with Chromium and its library directory. With the same local Node 22 toolchain run `node tests/security/pwa.cjs "$TOOL_DIR" "$DIST"`. No provider or account required. The [test](pwa.cjs) owns an ephemeral loopback origin and an isolated browser context, not a running CRM server. The separate ordinary and activation browser suites block workers by design; run those too.

1. Check the parsed manifest, PNG dimensions and Chromium installability diagnostics. The one-use prompt dismissal is synthetic. Inspect the [build](../../apps/web/vite.config.mjs) and [worker](../../apps/web/src/shell-worker.js): one cache, exactly `/`, manifest, two icons and fingerprinted JS/CSS. Installation requests omit credentials, reject redirects and enforce per-file integrity. No API, query URL, activation route or write may enter the cache.
2. Display a synthetic private workspace. Cut connectivity at the browser and test server, revoke access, reload and require the generic lock. A browser can report online while requests fail. Check the button at 320/390/900/1366 px, retry without connectivity, reconnect and verify denial without repeating the original write. Inspect the cache again.
3. Serve a changed worker with a corrupted icon; require a redundant worker and unchanged active cache. Then serve a valid revision, observe the waiting message, close the tab and reopen. Only the old workspace cache should disappear; retain unrelated storage.
4. **Independent checks pending:** real Android and iOS install and launch, desktop standalone windows, safe insets and rotation, keyboard and assistive technology, low storage, multiple tabs, browser restart, real network transitions and device removal. Exercise a signed-in session on a separately approved secure test origin before accepting V32. Never use live records or infer provider readiness from this fixture.

**AH local observations · 2026-12-29 workspace clock.** Chromium 158 reported no manifest or installability errors. The isolated worker journey passed, including rejection of a mismatched icon and preservation of an unrelated cache. The extracted unconfigured ASGI function also served all four new public assets with the expected types and no cookies; a 390 px browser opened Help, acquired a controller and reloaded into the lock offline. Separate regression runs: 113 ordinary, 22 activation, 14 desk and 22 compatibility tests passed, counting shared foundation runs once. The compatibility drill quarantined a restore with one intentional missing post-checkpoint capture; it is not production recovery proof. No native OS install or live identity verification performed.

## Step AE dashboard regression

**C49 · [Audit](../../docs/PHASE-1.md#step-ae-project-audit).** Use a fresh CRM package and [Step Z runner](#step-z-integration-verification) with browser arguments. The old C47 build failed the empty-queue check at 320 px (Refresh work 55 × 44). In [the browser suite](test_activation.py), `deskTargets` checks visible buttons, selectors, inputs and summaries at 320/390/900/1366 × 820 CSS px. Chromium can report layout rectangles for controls in closed details; use visibility, then test the expanded section separately. Reject small targets, overlapping boxes, off-screen horizontal bounds and page overflow. Measure native checkboxes by their associated clickable labels.

- Owner customization, editor, saved filters and employee editor; reopen as owner to inspect four permission controls. Click outside the checkbox indicator within the label and toggle by keyboard before saving.
- Grace editor, empty queue with Saved views expanded and failed queue with Retry refresh. Preserve [AC restrictions and readback checks](#step-ac-correction-checks), including exactly three writes for three saves.

**Local result:** 32 state/width combinations inside existing tests, not extra executions. 113 ordinary + 22 activation + 14 desk + 22 compatibility tests passed (six shared foundation runs counted once). Chromium with synthetic records is not physical touch, assistive technology, a second engine or independent sign-off. Use the [worksheet](#step-ad-reviewer-worksheet) with C49 evidence, not C47 package hashes. C49 engineering map: 82 paths, SHA-256 `3328165afb685bba53f1b449054970954cfcf9025de8d9ba0d9081aa09a7e4dc`.

## Step AD reviewer worksheet

**Blank handoff, C48.** Copy one row per case to the approved restricted review record. No external access authorized. Use the [current packet](../../docs/PHASE-1.md#step-ad-independent-acceptance-packet) and [AC checks](#step-ac-correction-checks), not historical sign-off fields. Do not enter personal identifiers, raw proofs, customer content or private artifact links here.

Case / requirement / role | Revision, profile and environment | Expected success and denial | Observed result and restricted evidence reference | Independent reviewer, UTC date, disposition | Correction owner and retest
---|---|---|---|---|---
___ | ___ | ___ | ___ | NOT RUN | ___

Use PASS only for witnessed evidence matching the agreed boundary. FAIL means observed deviation; BLOCKED means missing authority, prerequisite or evidence. Record exclusions separately with owner rationale and verification of absence. Recheck positives and denials after changes. Never count an exclusion as PASS.

1. **Custody · QA14.** Run the [governance procedure](../../governance/README.md) on the complete checkout. For C48 compare the C47 ledger prefixes: Changlog.md first 13,751 bytes SHA-256 `a770f270a6e637a3d611b6363cc628c1c6a763f280451b55bab25fc1a0ec44cf`; project_developement_history.md first 19,865 bytes `0fca71ce94b8e75d9a2e5b62820d8bb99103b554a94896ca728cedb8b8813de1`. Use the engineering-map method in [Step M](#step-m-independent-acceptance) with the packet counts and hash, not the old assertions. Check both package families separately; operator sorted relative file checksums digest `0d5302757831ec67ba6258aba91ff7633b680486562c96d849b3730f60a3c8c3`. Do not substitute the managed rehearsal for the disposable activation profile.
2. **Product · QA01–04.** Attach the 13 [screen decisions](../../docs/PHASE-1.md#phase-1-screen-decisions) and Step J workbook. Repeat in two workspaces with all six roles and revoked sessions. Inspect allowed responses as well as disabled controls. Use fresh owner authority for profile updates, not administrator access. Apply [C32](#c32-owner-review) to owner actions including exports and redaction; preserve legal holds and distinct V25 case voting. Repeat [AB](#step-ab-integrated-verification) from invitation to sale, failed renewal, grace, suspension and re-entry. Compare assignment, contact restrictions and history, not just total counts.
3. **Authentication and recovery.** Record each [Y01–16 case](#step-y-acceptance-cases) separately. Local claims and virtual passkeys are partial evidence only. Follow the [identity protocol](../../docs/TECH-SPEC-2026-2031.md#identity-and-owner-journey): wrong recipient, expired or reused invitation and wrong purpose must yield no access. Verify explicit claim, interrupted resume without duplication, separate session exchange, workspace switch cleanup, step-up and idle/absolute expiry. Test owner and employee separately. A removed employee cannot regain access through recovery or payment.
4. **Loss of device.** With a distinct enrolled factor, require equal-assurance reverification, verified-channel notice, invalidation of lost credentials, sessions and pending proofs across memberships, then fresh enrollment and login. Verify the old device stays denied and ownership unchanged. Without any factor, remain locked: no support, email-only or payment shortcut. Check neutral responses and throttling. Real issuer, enrollment, notifications, physical devices and all-factors-lost policy need separate decisions and evidence; do not use live accounts here.
5. **Security and finance · QA05–07.** Reconcile [each condition](../../docs/REQUIREMENT-TRACEABILITY.md#step-ad-security-evidence-map) with the original blocker register and affected controls. Review simulated receipts, duplicate suppression, private access expiry, deletion and hold outcomes. Record contradictions; do not promote disposable results to production claims.
6. **Physical QA08.** For every applicable row use physical touch on iOS/Safari with VoiceOver and Android/Chrome with TalkBack, plus desktop keyboard and screen reader. Record OS, device, engine, assistive versions, orientation and native zoom. Check 320/390/900/1366 CSS px, 200% zoom, reflow, reduced motion, forced colors, every accent, focus order/return, labels, spoken status and error recovery. Require WCAG 2.2 AA, project 48 × 48 targets, normal text 4.5:1 and applicable large text and controls 3:1. Repeat offline, reconnect and revoked-access paths. Geometry or screenshots alone cannot pass.
7. **Operations · QA15.** Obtain written [budget agreement](../../docs/PLAN.md#step-ad-budget-decisions) first. Retain per-run measurements, incident timeline, independent restore comparison, stop decisions and two-person reopening evidence. For QA09–13 record applicable checks or verified exclusions against the [full matrix](#project-qa-test-matrix).

### AD-01 measurement record

**Observed 2026-12-29, disposable workspace clock.** Chromium 158.0.8127.0, height 820 CSS px, reduced motion, service workers blocked. Served archived C47 HTML, script and stylesheet through local request interception only. Supplied synthetic fresh trial owner workspace, empty queue, no saved views and no other network requests. Wait for the empty queue, open Saved views, read visible enabled button, select, summary and input bounding rectangles inside `.desk`. No source edits, database or backend behavior under evaluation.

Widths | Controls below 48 px high (13 of 17 per width)
---|---
320 and 390 | Nine buttons at 44; Task status, Work stage and Saved views at 40; View name at 42.
900 and 1366 | Same thirteen controls at 40.

After a separately authorized fix, repeat with populated queues, open editor, saved filters, Customize, Permissions, employee and grace states. Measure both dimensions and verify actual hit regions, labels, keyboard use, no overlap, clipping or horizontal page scroll. Attach AB-01/02 retests including failed readback and exactly one write per save.

**Private decision form:** snapshot ___ · screens accepted ___/13 · explicit exclusions ___ · conditions reviewed ___/22 and still open ___ · identity ___ · QA08 ___ · QA15 ___ · privacy/finance ___ · unresolved returns ___ · independent owner, date, rationale and decision ___. Missing required evidence means RETURN, never release permission.

## Step AC correction checks

**C47 · [Handoff](../../docs/PHASE-1.md#step-ac-corrective-implementation).** Use a fresh offline CRM build with the [Step Z command](#step-z-integration-verification) including both browser arguments. The two new [activation tests](test_activation.py) share the existing Chromium-to-ASGI bridge. No browser credentials or service calls outside the fixture. The C46 reproduction describes the previous build, not the expected result now.

Case | Procedure and expected result
---|---
`test_ac_grace_browser` | Start a mapped trial with a contact and member. Simulate a paid term, fail the renewal, authenticate in grace. Inspect the disabled queue and intake at 390 and 320 px, then desktop deal history, role, transfer, profile and passkey controls. Remove the member, verify invitations stay disabled with a seat free, revoke another session, edit the contact and restrict it. Verify the old session and new intake are denied, contact count remains one and the update persists. Suspend, settle and check stale-session denial. Fresh sign-in must restore intake; create a second contact.
`test_ac_readback_browser` | Hold workspace and queue requests separately after a real save. Require pending status and locked editing without premature success. Interrupt the next queue fetch. Require Unavailable, no stale refreshing label, one read retry and no extra write. Interrupt workspace readback on a third save. Require the private dashboard to disappear, reconnect and verify exactly three named views, in order, with three write requests.
`test_activation_browser` and [desk tests](test_desk.py) | Retain the owner-to-agent journey, 900 px saved-filter replay, task completion, sale, scope, two-workspace isolation, assignment and concurrency checks. Run ordinary browser and compatibility suites separately. Count the common six foundation executions once.

The grace UI follows the existing [authorization rules](../../ops/activation.py). A missing service phase in the ordinary CRM does not create a grace state. Confirm policy denials through the API separately from button availability. The read interruption checks exercise committed writes with lost readback, not automatic replay of an unknown write outcome.

## Step AB integrated verification

**C46 · [Audit and disposition](../../docs/PHASE-1.md#step-ab-integrated-phase-1-audit).** Reuse the non-root disposable [activation command](#step-z-integration-verification) with the compiled CRM. No existing database or live account. The [desk suite](test_desk.py) adds `test_ab_subscription_to_sale`. Its setup runs the signed platform, mapping and activation fixture. Compare one item ID through assignment, denied move, follow-up, close and subscription transitions. The owner sees `mine=false`, the employee `mine=true`; compare pre/post-cure records for the **same** principal. An initial assertion comparing different principals failed on that expected distinction. The revised assertion verifies both projections, not just totals.

[Browser case](test_activation.py): configure, save Today and await both the refreshed count and result. Reload; require three open enquiries before applying Today, then the exact due status and only MAP3 at 900 px. Verify the separate employee’s MAP4 completion. The AA review viewer itself was checked at 1366/390/320; image reflow is not a substitute for the live browser case. The injected audit error in the rollback test is expected.

**AB-01 reproduction (additional disposable browser check, not counted in the passing suite):** activate a new trial without contacts. Use the test platform to advance, invoice and simulate payment for cycle one, then advance, invoice and simulate failure for cycle two. Enter again as the owner and confirm grace. Open pipeline, enter a synthetic code, name and interest, Review enquiry → Save enquiry. Observed an enabled form, HTTP 403, a verification prompt and zero contacts after refresh. Retest after correction: no futile submit, correct explanation, server denial on direct request, existing permitted edits still work, and only an eligible fresh session can resume intake.

**Interpretation for this revision:** QA03 profile changes require a fresh workspace owner, not an administrator. For Step J V12–15, exports and redaction use [C32](#c32-owner-review), not historical second-manager steps. V25 case votes remain separate. QA01–07 have local evidence only. The ordinary cold copy predates activation. The compatibility exercise quarantined one deliberately missing post-checkpoint capture; it does not prove bound-workspace recovery. QA08 remains open for manual checks. QA14 requires the pre-edit inventory and both exact ledger prefixes. QA15 has no agreed workload and recovery budgets; no new capacity trial. QA09–13 remain deferred.

## Step AA workspace verification

**C45 · Local only.** Use the [Step Z command below](#step-z-integration-verification) with the newly built CRM, not the earlier distribution. In the opt-in profile, [test_activation.py](test_activation.py) verifies rollback and installation of 019 and 020; [test_desk.py](test_desk.py) follows in the same disposable cluster with new synthetic accounts. No hosted endpoint, production key, payment, public signup or external dispatch. [Owner review](../../docs/PHASE-1.md#step-aa-business-dashboard-and-employee-workspace).

Area | What to reproduce
---|---
Work queue | Schedule a past due day, filter overdue and high priority, move work, complete, review recent history. Reject stale, duplicate, out-of-range, malformed and concurrent writes. Day boundaries use the workspace zone. Test today's bucket with the database clock.
Configuration | Save stage names and pin, reject conflicting changes, reject invalid numeric contact edits through the existing endpoint, retain personal saved views across login without sharing them. Confirm no direct API table access or identity execution grant.
Authority | Compare two accounts, suspend one, restrict a contact, deny read-only access, revoke an employee permission and reauthenticate, remove an employee during an outstanding task, preserve history on reassignment. Block assigning on administrator intake. Exercise linked and unlinked supervisor assignments via the original deal endpoint, revoke and restore permission, unlink and deny stale writes.
Plans | Disable Reports and verify no team aggregate. Simulate failed paid renewal: existing work readable, configuration and changes denied. Check Z seat, downgrade and restriction tests separately.
Browser | On the actual compiled CRM and signed local ASGI harness, review the three synthetic customer records, edit stage and template settings, schedule a high priority quote and save the due-today filter. Verify one dashboard survives refresh, then use a passkey and invite a second user. That user sees only their assigned work, schedules and completes it, then inspects history. Check document width at 1366, 390 and 320 CSS pixels. Supervisor access is tested at API/database level, not with a physical device.

Run ordinary `--browser`, managed compatibility, governance and repeat package checks separately. No standalone load, incident restore, assistive technology, native zoom, real delivery or independent approval evidence is implied.

## Step Z integration verification

**C44 · Local only.** [Handoff](../../docs/PHASE-1.md#step-z-local-workspace-provisioning) · [Contract](../../docs/TECH-SPEC-2026-2031.md#step-y-authentication-and-subscription-handoff). With the approved offline tools and compiled CRM outside the checkout, run the [disposable runner](run_local.py) as a non-root Python 3.12+ process: `python -B tests/security/run_local.py PG_BIN --activation TOOL_DIR DIST`. Use the same tool locations as the ordinary `--browser` run. Omitting both browser arguments skips the browser case. Do not pass an existing database or hosted credentials.

The runner initializes a fresh peer-only cluster, verifies foundation and cold copy, then [the profile suite](test_activation.py) checks 019 rollback before installing it. Run the ordinary browser and compatibility suites separately. Signed synthetic assertions and cookies remain in the local ASGI test clients. Browser routing serves actual assets and API responses, not an Internet listener. A deliberate audit failure returns a neutral 500 and must leave no new tenant. Distinguish this denial test from a failed test run.

Y scope | Local assertions | Still required
---|---|---
01–03 | Issuer proof and purpose, default provisioning denied, expired sessions, independent recovery with two workspaces, stale login refusal, virtual passkey registration and login. | Real issuer enrollment and replacement, physical device and lost-all-factors review, switching and notification evidence.
04–07 | Concurrent duplicate application, mismatched preferences, recipient and expiry, interrupted claim, audit rollback, simulated invoice activation and waiver. | Notification provider, actual payment delivery and reconciliation, interruption across separate stores.
08–11 | Sales employee joins and is removed, last seat race, replaced invite refusal, unmapped limits, disabled modules, over-seat remediation, two retained contacts over a one-contact limit, concurrent final contact. | Repeat all six roles on every integrated surface. Reconcile upgrades and legacy plan adoption independently.
12–14 | Paid renewal grace, unpaid trial and waived-term denial, service suspension in A while B remains usable, stale proof and queued-work fence, cancellation and no repeat trial. | Scheduler delay, paid-through cancellation, mixed workload, live streams and restoration.
15–16 | Deny conflicting transfer, missing mapping and direct runtime table access. | No positive transfer or automatic attachment implemented. Independent approval, outage and restore testing remain mandatory.

For each observed failure preserve the original receipt and check the mapping before retrying. The initial test fixture name collision was corrected; the browser now waits for the occupied-seat result instead of an unreliable network-idle signal. Check the 320 px claim, mobile employee review, separate sessions and 1366 px owner dashboard manually as well. These cases supplement, not replace, the specification below.

## Step Y acceptance cases

**C43 · Proposed tests, not executed.** [Contract and role matrix](../../docs/TECH-SPEC-2026-2031.md#step-y-authentication-and-subscription-handoff). Extend QA02–04, QA06–08 and QA14–15 after separate implementation authority. Use isolated synthetic A and B, the same person with different roles, a second recipient, a deterministic UTC clock, two competing requests and a worker paused before commit or dispatch. No external delivery or provider calls. Verify decisions at the service and data boundary, not just the UI.

Case | Exercise | Required result
---|---|---
Y01 · Identity | Complete MFA, then repeat with expired, reused, wrong-purpose and platform assertions. Try legacy provision without a binding. | Valid identity alone has no CRM rights. No tenant, session or member created on denial. No privileged token accepted by the customer exchange.
Y02 · Session | Cross proof, freshness, idle and absolute deadlines; change workspace during a slow read and reconnect offline. | Fresh challenge when needed, no idle extension by polling, old responses discarded. No cached private page, cross-tenant session or automatic replay.
Y03 · Recovery | Lose one device, then simulate loss of all enrolled factors. | Equivalent assurance required. Revoked credentials, challenges and old sessions fail in both businesses. No email-only reset, owner substitution or support unlock.
Y04 · Trial | Concurrent enrollment, lost response, duplicate event and notification retry. | One reserved pair, one initial invitation intent, one trial clock. No data access before acceptance. Identical retry returns the same outcome; changed payload conflicts.
Y05 · Recipient | Claim with wrong subject, expired challenge, superseded recipient or different account. Reissue and accept twice. | No disclosure to the wrong user. Only one authorized consumption; no new trial. A valid claim creates exactly one active owner after verified acknowledgement.
Y06 · Crash | Interrupt before and after local creation, after acknowledgement and before activation. Suspend during retry. | No partial login. Resume by receipt only. Exactly one tenant, profile and owner. Suspension wins and no duplicate charge occurs.
Y07 · Purchase | Test checkout return, partial receipt, full payment, fee waiver with usage still due, full credit and replay. | Only verified current-cycle coverage of the whole liability activates. Waived value is not collected cash. One financial posting per effect; no duplicate invitation.
Y08 · Authority | Exercise all six roles, platform staff, agency and reseller on the same A resource. Change the member role with an export or job waiting. | Match the matrix, including direct owner controls. No inherited tenant rights. Stale epoch fails on read, collect and dispatch. Denials leave B unchanged.
Y09 · Seats | Race two invitations for the last seat. Cancel, expire or demote the inviter before acceptance. Attempt admin promotion by admin. | At most one reservation, no seat drift, no privilege escalation or stale acceptance. Owner remains protected.
Y10 · Mapping | Try Starter 101, Team 1,001, missing seat policy, unsupported module and valid mapped versions. | Unsupported contracts refused, never clipped or relabeled. Valid plan does not bypass team scope, owner-only actions or consent.
Y11 · Downgrade | Change Team 143 contacts to Starter 100, reduce seats below usage, then remediate. Race two inserts with one slot left in a separate fixture. | Preserve data and holds. No new contact while over limit, no stale export. Owner selects retained members. Exactly one final slot consumed in the race. Upgrade never restores removed access.
Y12 · Expiry | Cross trial end, unpaid open invoice, eligible renewal failure, repeated failure and the exact grace deadline with scheduler stopped. | No grace by default. Only eligible prior paid-term renewal enters limited grace. No clock extension. At the exclusive deadline deny ordinary access.
Y13 · Suspension | Suspend A while a stream, support lease, prepared export and worker are active. Pay while an independent service block remains. | Fence A, close private access and reject stale effects. B continues. Payment cannot clear a service block. Recovery requires fresh sessions and never revives old grants.
Y14 · Cancellation | Compare scheduled and effective cancellation, late payment, archive and reactivation. | Paid access respects the agreed cutoff. Cancel does not erase data. No stale-cycle unlock, second trial or duplicate binding. Archived account remains blocked.
Y15 · Ownership | Link an existing tenant, attempt conflicting mapping, interrupt transfer, then accept as the verified successor. | Conflicts quarantined. No second tenant, no ownerless interval, no prior owner access after cutover. Support links and invitations cannot cross the transfer.
Y16 · Outage | Lose policy source, audit store or acknowledgement; reorder revisions and attempt rollback with pending work. | No stale expansion or fallback. Refuse access on uncertainty, preserve shutdown capability, reconcile receipts and leave pending effects fenced until reviewed.

Independent reviewer: record candidate digest, case, initial and final state, clock, actor class, permitted and denied outcomes, redacted receipt counts, observed result and restricted evidence reference. Require a positive control in B alongside every A denial. Repeat after restore and pooled connection reuse. Missing consumers, unresolved policy choices or absent independent evidence block acceptance.


## Failure and recovery checks

**Review guidance, not test results.** Apply relevant cases to the affected journey alongside existing QA requirements. Use authorized isolated fixtures only. Compare the user-visible state, authoritative record and downstream effects before interruption and after recovery. Include one unaffected role or workspace as a control where applicable.

Condition | Required observation
---|---
Missing configuration or failed read | Capability unavailable; no invented data, zero count, connected state or success. Verify a genuine empty result is distinguishable from failure.
Session expiry, revoked membership or uncertain entitlement | Deny the affected action at the server, clear inaccessible views and prevent late responses from restoring them. Recheck current authority on return.
Saved write, interrupted readback | Distinguish confirmed persistence from stale presentation. A read retry must not repeat the write. Check the record after reload.
Unknown payment or delivery outcome | Preserve the pending reference. Reconcile against authoritative evidence before any authorized retry. Do not infer success or failure from a timeout.
Duplicate submission or conflicting edits | Verify one effect per intent, preserve distinct legitimate requests and expose conflicts without silently overwriting newer state.
Offline, workspace switch or reconnect | No private cache exposure, automatic dispatch or replay. Reauthorize before showing fresh private data; compare the restored view with current scope.

For each relevant case, identify the observable failure, recovery proof and remaining uncertainty. Missing evidence stays open. Do not weaken a denial or replace a failed dependency with a success stub to pass a check.

## Existing review procedure

Proposed acceptance protocol, not executed tests. Every change, including generated code, requires an independent human reviewer. Agents may never certify themselves. For every relevant [blocker](../../docs/security/BLOCKERS.md) record ID, approved path and revision, line range, invariant, owner, environment, expected and observed result, restricted evidence reference, reviewer and date. Missing evidence = blocked, not passed.

## Every changed line, including deletions

1. Compare requested behavior to actual diff, including hidden files, generated output, lockfiles, policy changes and removed checks. Explain each hunk and its callers. Reject unrelated edits, obfuscation, placeholders and nonfunctional controls.
2. Label origin, data class, destination, actor and authority on each path. Trace identity through every async hop. Check membership, object and field permissions before read, before write and again before effect. Review error paths, cancellation and defaults with equal care.
3. Check units, rounding, timezones, lengths, typed schema, encoding, ownership, retention and redaction. Review nulls and unknown enums. No raw external text in instructions, active markup, SQL, command, log or error details.
4. Identify transaction scope, concurrency, retries, deduplication, irreversible effects and recovery. Require explicit handling of incomplete state; no silent catch, success before commit or blanket fallback. Check timeout, memory, queues, cost and downstream limits.
5. Verify UI, API, database, worker and provider contracts together. Missing migrations, grants, capabilities, event consumers or approved scopes block. Resolve AI mistakes at the shared policy layer, add regression evidence, re-review affected callers and re-run all gates. Never fix by weakening a test or suppressing a warning.

## Evidence matrix for future authorized implementation

- Two synthetic tenants × six roles × read/create/update/delete plus export, support and delegation. Compare approved and denied outcomes against [plan](../../docs/PLAN.md) on API, DB, storage, WS, jobs, search and MCP. Include revoked, suspended, absent and stale context. Verify no unintended records, charges, audit content or data disclosures. Use actual restricted identities, never privileged editor results.
- Require F/D/U/W/M/L/O proof in [registry](../../docs/INDEX.md) as applicable. Use isolated fixtures, deterministic clocks and provider sandboxes, not live customer actions. Capture recovery after cache loss, delayed delivery, concurrent changes, offline transitions, duplicate settlement and model uncertainty. Compare expected audit, outbox and ledger counts with final provider receipt.
- Check confirmed authorization, no PII, local links, design accessibility, old log byte prefixes, full file inventory and no generated debris. No release on failed, skipped, unexpectedly empty or stale checks. No known unresolved security defect may ship. Record limitations and next reviewer.

## Supply chain and future change

- Review publisher, registry, license, maintenance, transitive diff, lifecycle scripts, native builds, Python startup hooks, model provenance and component generators. Frozen integrity-checked lockfiles, hashed wheels and digest-pinned images. Default 72-hour cooling period for ordinary new dependencies at resolution, not a substitute for review. Urgent patches require independent expedited approval. Never execute unknown install hooks with credentials.
- Separate ephemeral unprivileged build and release environments. Fork jobs read-only without secrets, privileged triggers, persistent checkout credentials, shared writable caches or deployment access. Pin actions and nested dependencies to reviewed full commit IDs. Restrict egress. Short-lived workload identity bound to approved environment, revision and job only. Protected reviews for authorization, infra, policies and both append-only logs. The [0D workflow](../../.github/workflows/governance.yml) covers repository integrity only, not hosted enforcement, application CI or publication assurance.
- Require verified dependency inventory, secret hygiene, static quality checks, workflow review, license review, signed SPDX/CycloneDX SBOM and signed build provenance tied to revision and artifact digest. Verify signer, builder and digest before promotion; retain rollback image independently. Never equate a signature with safe behavior.
- Monitor vendor and dependency advisories daily, review grants and quotas monthly, refresh threat model quarterly and on trust-boundary changes. For unknown threats limit blast radius via service isolation, minimal egress, independent keys, fail-closed switches and tested rollback. Contain credible active risk immediately; assign remediation deadline, validate replacement and recovery before reopening. [Operations](../../ops/README.md)

## Cross-reference proof format

For transferred requirements, link the [external decision](../../docs/security/REFERENCE-REVIEW.md) ID to the relevant local blocker or journey, authorized role, tenant boundary, expected receipt, observed result and reviewer. Example (proposed, not tested): G01 + B12 → two distinct requests and a retry → two durable enquiries, one per original event. No external test name or pass count constitutes local evidence. Include [secret handling](../../docs/security/SECRET-HANDLING.md) coverage for all review artifacts.

## Project QA test matrix

**Plan only · 2026-12-21.** Start every new run at NOT RUN. Historical [Phase 1 evidence and setup](../../docs/PHASE-1.md) are not a pass for a new revision. Map each case to the [requirements](../../docs/REQUIREMENT-TRACEABILITY.md) and [screen inventory](../../docs/SCREEN-AND-JOURNEY-INVENTORY.md). P2–P4 cases are planning only until separately authorized.

### Run sequence

1. QA records the exact snapshot, scope, affected roles, environment, owner and dependencies. Use synthetic records only. Prepare two isolated workspaces with all six roles. Keep private results outside this repository. Stop if the target is shared, hosted or uncertain.
2. On each authorized change run governance, build and relevant smoke checks; then exercise changed paths, denial cases and downstream regressions. Before phase exit repeat every applicable case against the same candidate. Use the [isolated runner](run_local.py) for local PostgreSQL and [foundation suite](test_foundation.py) for API and database scenarios. Manual checks supplement, not replace, executable evidence.

Case / requirement | Setup and action | Expected outcome and proof
---|---|---
QA01 · P1 · REQ-UI-001 | Fresh anonymous tab: set name, timezone and color; switch previews, search settings, reset and reload | Preview reflects choices. Reset clears the draft; reload shows no private content. No account or database mutation.
QA02 · P1 · REQ-AUTH-001 | Compare verified synthetic login with missing MFA, expired or reused assertion. Reach login throttle, then sign out. | Only valid assertions create sessions. Login throttle does not prevent logout. Subsequent private read is denied.
QA03 · P1 · REQ-TEN-001 | For each role read profile and activity, attempt edit, switch context, suspend membership and reuse a pooled connection | Compare with the Phase 1 matrix. Only freshly verified admins and owners edit. No foreign activity, stale access or unintended write.
QA04 · P1 · REQ-TEN-001 | Submit two permitted profile changes from one revision, reload and inspect audit | One update and one conflict; persisted version increments once, with one matching audit entry.
QA05 · P1 · SC03 | Round-trip isolated envelope; vary workspace, connection, purpose and version separately | Only original context succeeds; no plaintext or key material in reports.
QA06 · P1 · REQ-PAY-001 | Race holds above a shared limit, retry the winner and change amount or currency | Only one hold consumes capacity. Exact retry is idempotent. Mismatches fail. Not proof of payment settlement.
QA07 · P1 · REQ-OPS-001 | Rehearse migration rollback and cold restore in a disposable cluster | Rollback leaves no new schema. Restored counts match; invalidate old sessions before serving. Record elapsed time and gaps.
QA08 · P1 onward · REQ-UI-001 | Test at 320/390/900/1366 px, 200% zoom, keyboard, screen reader, reduced motion, offline and reconnect | No lost actions or focus traps. Dialog close restores focus; status is announced. Private views clear and no draft auto-sends. Record browser, device and assistive technology separately.
QA09 · P2 · REQ-META-001 / REQ-INBOX-001 / REQ-INBOX-002 | Cancel onboarding, retry inbound delivery, take over, reconnect and let reply eligibility expire | No false connection, duplicate thread entry or resumed automation. Free text locks on expiry. Verify receipts.
QA10 · P2 · REQ-CRM-001 / REQ-CAST-001 | Repeat one enquiry and add a distinct enquiry for the same contact; withdraw campaign consent before dispatch | Preserve both distinct intentions once. Suppressed recipient receives nothing; reconcile audience and cost.
QA11 · P3 · REQ-AI-001 / REQ-AI-002 / REQ-FLOW-001 / REQ-TOOL-001 | Withdraw a source, propose an unreviewed skill, dry-run a flow and change a previously reviewed action | No retrieval of withdrawn content, self-promotion, dry-run effects or reuse of stale approvals.
QA12 · P4 · REQ-VISIT-001 / REQ-SOC-001 / REQ-PRIV-001 | Conflict a calendar slot, interrupt an upload and withdraw call consent | No false booking, duplicate upload or call. Reconcile provider receipts separately from notifications.
QA13 · P4 · REQ-SHOP-001 / REQ-PAY-001 | Return from checkout, then deliver duplicate verified sandbox receipts | Pending until verified; exactly one balanced settlement for the matching order, currency and merchant.
QA14 · All · REQ-HIST-001 | Compare inventory and ledger prefixes with the trusted prior candidate; inspect paired additions | No missing files or altered prior bytes. Dated new entries match. Test rejection only on isolated copies.
QA15 · Before rollout · SC08/09/10 | Agree workload, latency, error, queue-age and recovery budgets before isolated load and interruption tests | Record actual percentiles, error rate, backlog recovery and reconciliation. Missing budgets block acceptance; no invented thresholds.

### Defects and sign-off

Record **case ID · requirement/control · snapshot · environment · actor · steps · expected · actual · status · restricted evidence reference · defect ID · owner · retest date · independent reviewer**. Use [gate statuses](../../agents/02-GATES.md). For unavailable features record BLOCKED or NOT RUN, never PASS. Add cases for every affected requirement not covered above.

Stop immediately for isolation, unauthorized effect, secret exposure, financial integrity or data loss concerns; use [private escalation](../../ops/README.md). Triage other defects by impact, assign an owner, reproduce in isolation, add regression coverage, retest the fix and dependent cases, then obtain independent closure. No phase exit with unresolved applicable failures, unreviewed exclusions or missing evidence. Owner review is separate from release authorization.

### Phase 1 access regression extensions

For QA02/03/07 run [access tests](test_access.py) through [the disposable runner](run_local.py) and the [manual browser journey](../../docs/PHASE-1.md#continuation-checks). Verify a fresh verified owner can enroll a passkey, sign out and return; credential removal must prevent subsequent login. Compare expired, cancelled, wrong-recipient and accepted invitations, revocation and final-owner protection. For QA07 require quarantine before opening restored data. For REQ-DASH-001 reconcile seven UTC days against authorized event rows for both owner and member; missing business data remains unavailable. Record virtual authenticator, real device and hosted verification separately.

### C11 remediation regression contract

Run [the full local suite](../../docs/PHASE-1.md#local-remediation-c11) with `--browser` for A01–06. A skipped browser case is NOT RUN, not a pass. Keep tooling outside the checkout. No hosted endpoint or real identity.

- QA03: enumerate both directory kinds at 99/100/101 members and 27 invitations. Assert stable UUID ordering, complete results, independent cursors, final cancellation, unchanged idle timestamp and role/view boundaries. In the browser move to member page two, review an invitation, verify both fields lock, use Back to change both, then compare the confirmed and persisted choice. Cancel and check both the UI and a fresh API read.
- QA01/08: exercise keyboard entry and dismissal, both drawer boundaries, script and emoji input, offline/reconnect with unavailable and available service, no unintended writes, target sizes and preview widths. Repeat on physical devices with assistive technology and zoom before acceptance. Verify the opener or a logical successor receives focus.
- QA04 / REQ-DASH-001: verify the winning edit by rereading the version and audit count. Seed eight UTC days, then compare seven daily counts for owner and ordinary member separately.

### Compact navigation retest

QA08 / REQ-UI-001 · A06 reopened in [C12](../../docs/PHASE-1.md#pre-infrastructure-readiness-review). From a fresh local tab at 861, 900, 1024, 1280 and 1366px, use Toggle navigation to collapse the desktop rail. Measure the actual Workspace details button inside the rail, not the header avatar or icon. Require at least 48×48 CSS px for each visible rail button without clipping, overlap or horizontal scroll. Repeat expanded and across the 860/861 breakpoint. Verify names, focus indicators, Enter, Escape and return focus. [C13](../../docs/PHASE-1.md#step-a-local-readiness) added this regression to [the browser driver](test_access.py). Run with `--browser`; check fractional button bounds and return focus, then the 860→861px drawer transition at 420px height with forced colors. Verify the inert shell and accessibility-tree main landmark change together. Validate the announced name-error description in the tree, then perform the manual speech check separately.

Before acceptance repeat setup, validation, drawer, search, access status, reconnect and reset with native 200% browser zoom and pointer and keyboard input. Record actual engine, OS, zoom and device, then repeat on Firefox, WebKit and physical touch devices. With a screen reader confirm spoken names, dialog entry/exit, error association, status changes and focus restoration. Confirm visible focus and readable state in forced colors and reduced motion. Record each combination separately. Accessibility-tree inspection, viewport resizing and pinch scaling do not replace these runs.

### Step C compatibility extensions

Run the [separate standalone suite](test_compat.py) as well as the original runner with browser mode. Use the [isolated procedure](../../docs/STEP-C.md#reproduce-offline); the additional server is temporary, TLS-only on IPv4 loopback for runtime roles. It takes only a local PostgreSQL binary directory. Check the managed package rollback and namespace collision, role matrix, pooled cancellation, issuer and MFA proofs, missing bindings, unavailable controls, preview 503 readiness and separate liveness. Compare two offline release candidates and independently inspect the archive allowlist and manifest. No live issuer, network pooler or provider entitlement is tested. Missing independent evidence remains blocked.

### Step E local regression gate

Follow the [Step E handoff](../../docs/PHASE-1.md#step-e-free-tier-runtime-and-local-remediation) as well as the original browser-enabled runner. Require all 22 standalone methods without skips. Check 50/80% thresholds independently, unknown and stale usage, four active dispatches plus one refusal, changed role limits, read-only transition, two overlapping instances and rejection of a third. Verify cancellation resets state, uncommitted work rolls back on immediate disconnect, revoked exchange authority fails, and restored managed state remains quarantined with audit and holds intact. Compare both archives and verify the disconnected entrypoint. No hosted performance, recovery or security sign-off is implied.

### Step F · CRM and final local evidence

Use [Step F](../../docs/PHASE-1.md#step-f-functional-completion-and-local-qa) with browser mode and the separate TLS suite. Require 3 + 3 + 15 and 22 executions. Check 003 rollback, managed-v2 rehearsal, scoped search after page one, matching and conflicting retries, stage races, stale context, fresh proof, removal/rejoin and cross-tenant denial. Compare dashboard and saved settings to independent API readback. The 20-read concurrency sample is diagnostic only; QA15 still needs agreed budgets. CRM tests do not count as QA10 channel acceptance. Record QA08 manual results separately.

### Step G · local product gate

Follow [Step G](../../docs/PHASE-1.md#step-g-remaining-product-functionality). Require 3 + 3 + 21 executions including the Chromium journey and 22 standalone compatibility methods. Check the new transfer, expiry, consent, hold, deal revision, team masking, quota and operator regressions in [access tests](test_access.py). Reconcile restored journal and consent rows, clear pending decisions, preserve suspension and do not reopen. Compare both archives, all four artifact digests and the new 10/13 member lists. Record independent manual checks and production evidence separately.

### Step H · acceptance preparation (supersedes earlier counts)

Run the [Step H checklist](../../docs/PHASE-1.md#independent-acceptance-checklist) against a fresh build. Expect 3 initial + 3 restored + 22 access/browser executions and 22 standalone managed methods. A skipped browser journey blocks the review.

- QA03: [workspace matrix](test_access.py) uses the same people and contact code in two tenants. Compare assignment and masked projections, export denials, foreign transitions, persisted state and post-logout denial for every role. Repeat after membership or team-scope changes.
- QA07: [managed quarantine](test_compat.py) must preserve legal hold, restriction, consent, journal and balances, invalidate all three membership epochs, clear delegated links and pending decisions, revoke access and remain suspended.
- QA08: induce unavailable list after selecting Qualify. No stale confirmation or interest may remain. Recheck open versus terminal deals and return focus from details. Review a valid import after malformed JSON. The test-only second manager approves through the API. Deliver the first export normally, delay the next response until offline lock, reconcile two consumed events with only one download, and verify no automatic retry. Use only synthetic inputs; never publish download contents or traces.

### Step I · local review (supersedes earlier counts)

Require 3 + 3 + 26 executions **with** Chromium and 22 compatibility methods against the [current candidate](../../docs/PHASE-1.md#step-i-product-gap-closure-and-ui-completion). Compare exact-code and period filters with scoped intake totals. Verify owner requests, independent approval, stale and revoked contexts, conflicting versions, simulation caps and both receipt classes. Reconcile restored agency aliases, console history and invalidated client state. Verify operator summary separation and distinct approver; the fixture tests the handler, not a staffed terminal installation. Inspect both review archives: platform console excluded, 10 portable and 13 function members, managed-v4 separately hashed. No approval inferred from tests.

## Step J screen workbook

**All boxes await an independent person.** Use the [decision packet](../../docs/PHASE-1.md#step-j-independent-verification-and-final-acceptance-review), [32-screen inventory](../../docs/design/SCREENS.csv) and [role baseline](../../docs/PLAN.md). These 13 rows cover every P1 design ID; the other 19 are gated below. Testing a substitute is not acceptance of the missing original screen. Record PASS, FAIL, BLOCKED or NOT RUN, reference the exact candidate and note any scope decision separately. A missing protected environment is BLOCKED; never create an insecure login or connect a provider to finish a case.

**Set up:** use only an isolated, authorized, resettable fixture. Start disconnected, then use verified synthetic sessions, two workspaces with the same code but different names, the six roles, an explicitly linked supervisor and reader, two agents, one unlinked case and two distinct managers. Use separate browser profiles. The standard automated bridge uses an in-process cookie jar; it does not establish an interactive identity service. For each case compare UI, authorized readback and event counts; verify denials create no unintended effect. Close browser contexts, remove synthetic downloads and dispose of the cluster after reconciliation. No raw evidence in the public checkout.

| Done | ID / surface | Run and verify | Negative or recovery step |
|---|---|---|---|
| [ ] | V26 · Onboarding | Anonymous: name, zone, accent, preview and reset. Check no tenant created. In a verified fixture confirm only the selected workspace. | Reload before verification, reject missing MFA, replay and wrong purpose. Real enrollment remains a separate gate. |
| [ ] | V01 · Dashboard | Owner, agent and supervisor: compare 1/7/30 UTC days and priority against fixture records. Open each card and compare exact IDs, daily table and counts. | Restrict one contact and refresh. Check it leaves the report. Reader and content manager get no unmasked analytics. Missing channels are unavailable, not zero. |
| [ ] | V02 · Command menu | Open visible search and keyboard shortcut, navigate and dismiss with Escape. Verify focus returns. Repeat as non-manager. | Change workspace or remove membership. No unauthorized destinations, stale profile, search results or private previews. Settings search is not global CRM search. |
| [ ] | V03 · CRM | Capture twice with the same intent then a new intent. Expect two enquiries. Test exact code versus longer prefix, second-page search, fields, linked history, stage and assignment. | Race revisions; one succeeds. Try closing an open deal, unlinked reassignment and unavailable refresh during review. No stale action. Check Back and focus. A visit must never be booked. |
| [ ] | V04 · Settings | Owner: preview all accents, change zone, review a name and up to eight aliases. Confirm saved version. Check independent team and invitation pagination. | Duplicate alias, stale edit, cancelled invite, admin agency edit, self-elevation and last-owner loss must fail. `.test` preview cannot activate DNS/TLS or provision a child. |
| [ ] | V05 · Security | Confirm current session, enroll and use a virtual passkey, review other devices, cancel and then revoke. Check independent activity readback. | Stale proof, revoked credential and removed member must not regain access. Repeat on real authenticator before accepting physical-device support. |
| [ ] | V12 · Key inventory | Managers inspect label, scope, state, expiry, checks remaining and history. Non-managers see no console. | Revoke and attempt another simulated check. No usable key, credential value or customer data is issued. Actual authentication and rotation not covered. |
| [ ] | V13 · Key request | Owner requests one read scope; review locks fields. Another fresh manager approves once. Compare matching and mismatched simulated scopes. | Reject self-approval, concurrent duplicate approval, expired review, stale revision and eleventh check. Confirm cancellation creates no request. |
| [ ] | V14 · Webhooks | Approve separate fixed receipt and rejection simulators. Use an allowed synthetic event. Check state and pause. | No URL input, outbound connection or automatic dispatch. A pending, expired or paused record cannot run. Revoke before requesting again. |
| [ ] | V15 · Delivery history | Compare outcome classes, timestamp and reference against the console log and latest-100 window. Confirm a rejected simulation is not actual delivery. | Reload after interruption. Check no duplicate attempt, raw body, headers or automatic retry. No live replay authority. |
| [ ] | V24 · Wallet and controls | Fresh owner reconciles available, held, settled, cap and journal. Compare concurrent holds, exact retry, mismatched amount and release twice. | Admin and stale owner must not see balances. A released operation cannot be reserved again. Pending top-ups and live settlement are not delivered. |
| [ ] | V25 · Operator access | [Step N](#step-n-operator-review) · submit a synthetic case and obtain two independent votes. Verify alias, case, resource and duration. | No requester vote or reviewer read. End access, confirm expiry and inspect case history. |
| [ ] | V32 · Offline recovery | Lose connectivity during a confirmed export response; clear private UI, reconnect, reverify and reconcile. Check two consumed collections and only one download in the paired scenario. | Hide the tab, revoke access and return. Never replay a submission, reveal prior records or re-download a consumed export. Installed offline PWA support not established. |

**Cross-screen cases also required:** exercise contacts → consent evidence → edit name → regrant → restrict → second-manager redaction with and without a legal hold. Compare retained code, receipts and redacted fields. Validate duplicate/over-quota import rollback, ten-minute versioned export, independent approval, withdrawal, expired approval and removed reviewer. Verify review and cancellation in Team, personal versus workspace Activity, compact rail and drawer, Help, Preview and sign-out. Run [QA08 and the budget review](../../docs/PHASE-1.md#proposed-acceptance-budgets) separately. A reviewer must record device, OS, browser, theme, zoom, assistive technology and accessible result for each affected flow.

**Later screens · NOT RUN:** P2 V06–11, V16, V27–28, V31 (inbox, coexistence, approval and mobile); P3 V21–22 (AI and flow); P4 V17–20, V23, V29–30 (provider permissions, content/ads, commerce, calendar and voice). Keep every associated gate closed. Reconcile with QA09–13 only under separate authorization.

## Step J replay notes

1. Use the [offline build steps](../../docs/STEP-C.md#reproduce-offline). Check the full 109-path inventory with the repository checker first. Independently verify the engineering subset below and the four release artifact hashes against the [frozen record](../../docs/PHASE-1.md#frozen-candidate-and-rerun). Verify manifests against their own complete inventories, `managed-v4` and `release_authorized: false`. The report changes the inventory, not the artifact bytes. Compare the previous ledger prefixes, never rewrite or regenerate them.
2. Inspect tar members before extraction. Expect only regular non-executable files, no duplicate or absolute paths, traversal or symlinks. Compare names and content hashes to both manifests. Compare portable `web/` with function `public/`, six Python modules with source and `requirements.txt` with the lock. The terminal, tests and SQL are not app assets. In a new private directory, copy portable `api/` as `services/api/`, copied `tests/security/`, `supabase/`, the operator handler and the inert settings template at their original relative paths. Run both disposable test commands from that directory against extracted `web/`, not another local build. Keep `-B`, no external DB argument or provider credentials. Count the browser test explicitly, not skipped methods.
3. In the extracted function directory use in-process ASGI, no runtime bindings. GET `/`, `/api/health/live`, `/api/status` → 200 with identity unavailable on status. `/api/health/ready` → 503, `/api/workspace` → 401. `/foundation.py`, `/requirements.txt`, `/vercel.json` → 404. Require no-store on all eight. This is not a CDN test.
4. Supplemental Chromium check (temporary driver, not part of the 75): use the [access fixture](test_access.py) and its serialized browser bridge with each of the 12 signed-in sessions from the role matrix in a new browser context. Use only workspace GET and enquiry/console read POSTs. Compare enabled navigation and exact rendered row counts with the [role observations](../../docs/PHASE-1.md#requirements-and-role-reconciliation); verify hidden labels and actions in the masked view. Check manager wallet heading and request form differences. Resize to 320 px, check body width, transition offline and require locked setup with no private article, console or overview. Sign out the fixture between cases. This is an independent replay procedure, not a substitute for a human session.

Run from the repository root after validating the file inventory. This fingerprint deliberately excludes narrative and the two ledgers, **not** implementation, tests, packaging or policy code. Check the ledger prefixes separately as shown.

```sh
python3 -I -B - <<'PY'
import hashlib, json, subprocess
from pathlib import Path
sha = lambda b: hashlib.sha256(b).hexdigest()
paths = subprocess.check_output(['git','ls-files','-co','-z']).decode().rstrip('\0').split('\0')
roots = ('apps/web/', 'services/api/', 'supabase/', 'ops/', 'governance/', 'tests/security/', '.github/')
selected = {n:sha(Path(n).read_bytes()) for n in paths if n.startswith(roots) and not n.endswith('.md')}
assert len(paths) == len(set(paths)) == 109 and len(selected) == 35
assert sha(json.dumps(selected,sort_keys=True).encode()) == '25517139ba101f95c8ee03cbeebbc9048298fd83575e1333f5675f0202ca19eb'
assert sha(Path('Changlog.md').read_bytes()[:5909]) == 'd0980abefb492d5b80f0190de051ae89cb10b8fa3a950cf2ea1f7d1f4752c0ab'
assert sha(Path('project_developement_history.md').read_bytes()[:8800]) == '277b9c9c7b4808b648a869f9465d8c63917e873eca3d00f6379b399f4aba5606'
print('C21 engineering inputs and ledger prefixes verified')
PY
```

## Step K queue drill

Use the same isolated non-root toolchain and browser command as the Phase 1 run, not an existing database. Run `run_local.py` with `--browser` and the built web directory; omitting it skips browser proof. [Harness](run_local.py) creates a private socket and peer map, rehearses 001–006 and runs [11 event cases](test_events.py) before access tests. Run [compatibility](test_compat.py) separately for fresh managed-v5, including cold recovery. Compare the [artifact list](../../docs/PHASE-1.md#k-artifact-identity) and member hashes across two clean offline builds. Verify `worker.tar` contains only `local.py` and the asyncpg line of the reviewed lock. Do not start a listener or attach a hosted worker.

- Inside the disposable fixture only, `local.py SOCKET --limit 100 --polls 0` drains a bounded batch. Both lanes must match the database registry. Expect counts only. A stopped process is not evidence of rollback. Check the tenant report before restarting; a missing worker delays work, it does not lose the receipt.
- Use `console.py SOCKET WORKSPACE queues` as a separate operator. Check suspension, pending age, expired leases, terminal counts and projected totals. Use `--ticket` with the last dead ticket for the next page (20 rows). Keep identifiers private. Stop on any unexpected role, state, duplicate effect or cross-tenant observation. For an overdue lease, run the consumer again in isolation and verify reconciliation or a fresh fence. Never edit the database to force a retry outside test fixtures.
- Inspect cause and original deadline first. For one eligible dead ticket only, `request-replay --ticket T --revision N` follows the socket and workspace arguments. A different authorized login must reread `queues` and use `approve-replay` with the **new** revision. On timeout reread; never assume failure or submit repeatedly. Decline by withholding approval. Review expiry does not extend work lifetime. Escalate a second dead result, unknown authority or uncertain effect; no bulk retry, direct state repair or payload replacement.
- Synthetic tests use session authorization for operator identities, real peer worker connections, forced disconnects and controlled database timers. No external target. Independent reviewer: repeat with interleaved tenants and inspect state, revision history, denied operations and post-restore cancellation. Record only redacted counts and the inventory digest in the private review route. Unattended scheduling, alert delivery, capacity and real operator identity assurance are untested.

## Step L local readiness drill

Use the reviewed CPython 3.12+ environment, pinned libraries, PostgreSQL 17 binaries and browser tools from the earlier local runs. Only [run_local.py](run_local.py) creates the socket and peer mapping. **Do not supply database addresses, access a shared service, remove admission controls or substitute a production data set.** Never publish raw test output. Confirm the [Step L inventory and results](../../docs/PHASE-1.md#step-l-performance-accessibility-and-operational-readiness) before comparison. The author-run sample is not independent approval.

```sh
# Run from the project root, with the approved dependencies already available.
"$PY" -B tests/security/run_local.py "$PG_BIN" --probe
"$PY" -B tests/security/run_local.py "$PG_BIN" --pilot
for run in 1 2 3; do
  "$PY" -B tests/security/run_local.py "$PG_BIN" --soak || exit 1
done
"$PY" -B tests/security/run_local.py "$PG_BIN" --browser "$TOOL_DIR" "$DIST"
"$PY" -B tests/security/test_compat.py "$PG_BIN"
python3 -I -B governance/test_check.py
python3 -I -B governance/check.py --base HEAD --json
```

**Workload.** [Readiness](test_readiness.py) runs instead of the normal event/access suites, not in place of their evidence. Each invocation starts a new cluster. The probe uses 20 sequential requests; the short pilot uses 10 s warm-up and 50 s measured. Full runs offer 120 warm-up then 1,200 measured requests at 500 ms intervals. Repeat sequentially for clean host isolation; to reproduce the C24 contention environment start three separate processes 20 s apart, never sharing socket, role sessions or database. Only use bounded, local ASGI clients. Session renewal uses the ordinary signed exchange and context read every 400 measured offers, not a timer reset in SQL. Those setup calls count against admission but not the four workload routes. Pool checkout samples include the renewal reads. Warm-up, burst and paced windows are separate. Record all failures including throttles; stop on any cross-tenant mismatch, unsafe state or test failure.

**Interpretation.** Identify method, host contention, route count, status distribution, nearest-rank p50/p95/p99 in ms and issuance lag. Timings include in-process request construction through buffered body receipt, not WAN, render or human input. Pool wait includes connection establishment. Both workspaces contain six roles; four independent owner sessions generate paced CRUD traffic. The separate `test_concurrent_role_isolation` exercises all six roles with 12 simultaneous clients, checks masked and rejected projections and reverses ordering each round. Keep the 50-offer burst out of paced SLOs; investigate pool waits before any increase in concurrency. A thrown timeout fails the run rather than disappearing from the denominator.

**Queue and incident exercise.** The two local peers resolve 1,000 queued stage events before the HTTP sample. Verify 500 facts in each workspace and 2,000 completed lane transitions. Age is measured from the outbox insert to the corresponding stage fact, including fixture preparation. The HTTP phase leaves new work pending on purpose; reconcile that count with committed captures before disposal. For a before/after comparison, use separate clean temporary copies with the same probe, constraints and SQL, swapping only the reviewed worker source. Never change production policy to improve a score.

1. Operator reads `queues` as in the [queue drill](#step-k-queue-drill). `age-review` flags oldest pending/leased work at 30 s and `backlog-escalate` at 300 s using the report's whole seconds. These are point-in-time warnings, **not** the percentile or drain-time calculations. Include delayed retries in triage. `lease-overdue` requires receipt reconciliation. `dead-letter` requires cause review, not automatic replay. `workspace-suspended` means do not resume. Record restricted counts, observation times and the inventory digest. Escalate suspected privacy or ledger discrepancies immediately through the private owner route. No alert is transmitted.
2. In [event tests](test_events.py), observe clean → age warning → overdue/escalation → controlled consumer drain → single fact → suspended. No monitoring read may cause an effect. In [managed tests](test_compat.py), hold four admissions and verify the fifth gets a non-cacheable 503; release, reconcile all four and require fresh readiness and status 200 within 60 s. A liveness response alone never authorizes traffic.
3. The recovery test shuts down the disposable source, fingerprints regular files, verifies a cold copy, restarts **only the original**, commits one later synthetic capture, then declares the simulated incident. Stop the source and reverify the restore copy before applying socket-only settings. Account for the lost capture, contact and queue intent. Quarantine, check retained records, revocations, holds and balances and verify no work starts. A hash mismatch, unexplained loss or ability to dispatch blocks recovery. Destroy the fixture even on failure. No reopening, direct state repair or automatic replay. The in-memory digest list is not a signed backup and the same-host sandbox is not a disaster recovery site.

**Accessibility.** [Chromium journey](test_access.py) checks accessible names, keyboard disclosure of daily report data, palette selection, forced-color labels, field boundaries and selected visible DOM text/placeholder colors. Compare computed opaque sRGB foreground/background luminance without rounding thresholds. Exclude disabled/inert content, background imagery, translucent layers and hidden controls. Confirm separately with human checks of gradients, text clipping, native zoom at 200%, reading order, speech and live regions, touch and another browser engine. Record the actual device and assistive technology plus task-level outcome using the [screen workbook](#step-j-screen-workbook). Automated results never substitute for these checks.

## Step M independent acceptance

**C25 is a review candidate only. No reviewer has signed below.** Use the [current decision and artifact hashes](../../docs/PHASE-1.md#step-m-final-scope-reconciliation-and-acceptance-closure) instead of historical line numbers, versions and totals. Do not check these boxes in the frozen checkout. Record decisions privately with the inventory SHA-256, artifact hashes, reviewer role, date, environment, exact case, expected/observed outcome, PASS / FAIL / BLOCKED / NOT RUN, restricted evidence reference, owner and retest date. Do not include credentials, personal identifiers or raw traces. Never let the author approve their own work.

- [ ] **Maintainer · QA14:** obtain the complete 113-path checkout, not just `git diff`. Recheck the [governance runbook](../../governance/README.md), both history prefixes, fingerprint below, dependencies, artifact membership and two offline builds in new directories. Compare `manifest.json` inventories to the checker and all five artifact hashes to C25. Reject an authorized-release flag, unexpected file or mismatch. A digest does not authenticate an author.
- [ ] **Product and design · QA01:** for each of the [13 screen rows](#step-j-screen-workbook) record delivered boundary, original design gap, implement or explicitly revise, accountable owner and test outcome. V25 is BLOCKED as designed. Confirm the terminal cannot open support access. Missing real systems must not be simulated as successes.
- [ ] **QA · QA08:** repeat V02 with visible search and Control/Command+K, keyboard-only. Start inside the search field; test no matches, one match and several. Move with Up/Down and Tab. Enter must reach the page heading. Escape must restore focus. Check actual speech for counts and empty results. Verify inaccessible results never appear after unlink, revocation or tenant switch. Complete zoom, reflow, contrast, real-device and second-engine steps in the [L drill](#step-l-local-readiness-drill).
- [ ] **Identity and data · QA02–04:** repeat all six roles in both workspaces. Inspect raw authorized responses independently of the DOM, not just hidden buttons. Compare same-code contacts, masked and linked scopes; revoke between review and submit, and verify old sessions, assignments and stale browser views confer no authority. Check pooled context cleanup, forced policies, grant inventory, version races and last-owner controls.
- [ ] **Security and finance · QA05–06:** review each B01–B22 against the [original register](../../docs/security/BLOCKERS.md) and C25 SC01–11 disposition. Verify synthetic vault isolation, purpose and version binding, unavailable key behavior, holds, receipts and balanced release. No live connection, settlement or approval inferred. Require separate evidence for each unavailable control.
- [ ] **Operations and privacy · QA07/QA15:** witness the [queue drill](#step-k-queue-drill), cold recovery, denied admissions and re-entry. Reconcile one deliberate post-checkpoint loss, revoked grants, legal holds, budgets and suppressed work. Stop on any unexplained difference. Require approved latency, burst, error, backup and recovery objectives; repeat the long workload independently. Validate the incident route, staffing, retention and two-person reopening outside this rehearsal. Do not reopen this fixture.
- [ ] **Independent owner · 1J:** reconcile all returns, verify exact inventory after review, then record ACCEPT LOCAL MILESTONE or RETURN with rationale. Do not approve with missing evidence. QA09–13 stay locked to their phases. GATE-19 and release authority are separate decisions.

**Reproduce the C25 engineering fingerprint** after the full checker passes. Run at the root with trusted local Python, including untracked files. The engineering subset deliberately includes worker sources and excludes Markdown; use the full snapshot for narrative, ledgers and reference assets. The following inventory checks detect missing IDs, not semantic acceptance.

```sh
python3 -I -B - <<'PY'
import csv, hashlib, json, re, subprocess
from pathlib import Path
sha = lambda b: hashlib.sha256(b).hexdigest()
paths = subprocess.check_output(['git','ls-files','-co','-z']).decode().rstrip('\0').split('\0')
roots = ('apps/web/', 'services/', 'supabase/', 'ops/', 'governance/', 'tests/security/', '.github/')
selected = {n:sha(Path(n).read_bytes()) for n in paths if n.startswith(roots) and not n.endswith('.md')}
assert len(paths) == len(set(paths)) == 113 and len(selected) == 39
assert sha(json.dumps(selected,sort_keys=True).encode()) == 'd50831047113904bb705bc8d98044b3f828e44d2b8b2488a823f77dcfc82c06b'
assert sha(Path('Changlog.md').read_bytes()[:6889]) == 'da2209a7b48d0bcf4bb23be7ff1acfa57bbef0fc4de1ecd52804c97eeb3bedf4'
assert sha(Path('project_developement_history.md').read_bytes()[:10000]) == 'cd88baa88933197a5c28096ec1b98312ba46b326e6b2c80c3242d0a036f44e8e'
doc = Path('docs')
packet = (doc/'PHASE-1.md').read_text().split('## Step L performance')[0]
for file,pattern,count in [('REQUIREMENT-TRACEABILITY.md',r'REQ-[A-Z]+-\d{3}',21),
                           ('FEATURE-REGISTRY.md',r'F\d\d',14),('security/CONTROL-REGISTER.md',r'SC\d\d',11)]:
    ids = re.findall('^'+pattern, (doc/file).read_text(), re.M)
    assert len(ids) == len(set(ids)) == count and set(ids) == set(re.findall(pattern,packet))
blocks = re.findall(r'^(\d\d) (?:Critical|High) ',(doc/'security/BLOCKERS.md').read_text(),re.M)
assert len(blocks) == 22 and {'B'+b for b in blocks} == set(re.findall(r'B\d\d',packet))
rows = list(csv.DictReader((doc/'design/SCREENS.csv').read_text().splitlines()))
p1 = {r['id'] for r in rows if r['phase']=='P1'}
assert len(rows)==32 and len(p1)==13 and p1==set(re.findall(r'V\d\d',packet))
assert p1==set(re.findall(r'^\| \[ \] \| (V\d\d)',Path('tests/security/README.md').read_text(),re.M))
print('C25 inputs and coverage verified, not acceptance')
PY
```

## Step N operator review

Use the [M checklist](#step-m-independent-acceptance) with **119 paths, 45 engineering inputs** and the [N evidence](../../docs/PHASE-1.md#step-n-secure-platform-operator-interface-and-v25-completion) instead of the historical C25 fingerprint and missing V25 disposition. Recompute `selected` as above through its assignment, then hash `json.dumps(selected,sort_keys=True).encode()` with SHA-256. Check C25/H25 against `STEP_N_INPUT`. No other screen disposition changes.

- [ ] Maintainer: use the same non-root Python, PostgreSQL 17, offline npm cache and browser toolchain. From the checkout run `python -B tests/security/run_local.py PG_BIN --browser BROWSER_DIR BUILT_CRM_WEB`. This builds V25 separately inside the temporary harness. Without browser arguments both operator browser cases are skipped. `python3 -I -B ops/package.py --operator NEW_EXTERNAL_DIRECTORY` makes review assets only, not a login or deployment. Compare two builds and confirm the five CRM artifacts match C25. Repeat compatibility, governance and extracted smoke checks.
- [ ] Security: inspect `test_cases.py` with `ops/cases.py` and 007. Use only synthetic fixtures. Test wrong issuer, tenant, actor, case, replay, expired proof, stale view, concurrent votes, denial, suspension, restore and direct table permissions. The browser bridge maps each context to an in-process authenticated test client; it does not certify browser cookie transport, DNS, TLS, staff enrollment or trusted MFA delivery.
- [ ] Product: in three isolated contexts submit once, back out of confirmation, approve once per reviewer, verify no read before vote two. Only the original requester session sees counts. End from another context; confirm the next read fails and the display clears on refresh. Repeat with expiry and no client. Verify actor, ordering and no payload in history. Review both database events and the limited UI window.
- [ ] QA08: independently inspect keyboard order, focus after transitions, live announcements, native 200% zoom, physical touch, contrast, high contrast, reduced motion, another engine and screen-reader speech. Record viewport, assistive technology, expected/actual result, evidence and reviewer. Do not sign off on Chromium automation alone.
## Step O independent review sheet

Use with the [decision report](../../docs/PHASE-1.md#step-o-independent-acceptance-and-final-readiness). Copy to a restricted review record, **not** this checkout. Do not enter credentials, personal data or raw traces. Each row starts NOT RUN for independent UAT. Record the exact inventory, artifact digests, reviewer role, date, environment, fixture and expected versus observed behavior. Record **scope** (as designed / bounded alternative accepted / return) separately from **result** (PASS / FAIL / BLOCKED / NOT RUN). Missing features are not successful tests. For each return add a private evidence reference, owner and retest date.

Run both columns of the [screen workbook](#step-j-screen-workbook) for each row. These are the decisive observations; use [operator review](#step-n-operator-review) for V25. Where an authenticated or multi-actor surface cannot be exercised independently on the isolated harness, mark BLOCKED and request a supervised fixture. Do not introduce a login bypass, hosted tenant or real credential.

| ID | Required observation | Scope | Result | Evidence / retest |
|---|---|---|---|---|
| V01 | Role-scoped totals and time boundaries match records, not a global count. | — | NOT RUN | — |
| V02 | Keyboard selection reaches the heading; dismissal restores focus and forbidden results never appear. | — | NOT RUN | — |
| V03 | Duplicate capture has one effect. Assignment changes invalidate old visibility. | — | NOT RUN | — |
| V04 | Preview is not publication. Stale or unauthorized edits cannot change the profile. | — | NOT RUN | — |
| V05 | Review revocation from a second session. A revoked session cannot resume. | — | NOT RUN | — |
| V12 | Inventory exposes metadata only and rejects unauthorized reads. | — | NOT RUN | — |
| V13 | Separate fresh manager reviews exact terms. No usable provider key is issued. | — | NOT RUN | — |
| V14 | Receipt and rejection are simulations with no external send. | — | NOT RUN | — |
| V15 | Outcome and reference agree with the restricted log without revealing payload. | — | NOT RUN | — |
| V24 | Owner can reconcile journal and holds; no settlement or real credit. | — | NOT RUN | — |
| V25 | Only original requester session reads counts after two votes. End and timeout each stop new reads. | — | NOT RUN | — |
| V26 | Anonymous preview and reset do not create a tenant. | — | NOT RUN | — |
| V32 | Cut connectivity during collection; no private view, duplicate download or automatic retry. | — | NOT RUN | — |

**Manual QA08:** for every applicable row attach keyboard path, visible focus/return, speech transcript without private values, contrast, 48×48 CSS pixel targets, 320/390/900/1366 widths, native 200% zoom, reduced motion, offline return, physical touch and a second engine. For V25 confirm that countdown changes do not drown out announcements and expiry removes the snapshot. Emulation does not substitute for these checks.

**QA15 agreement before testing:** record target hardware, tenant sizes/skew, role and route mix, concurrent sessions, sustained and peak arrival rates, duration, burst size, per-route p95/p99 and error limits including throttles, queue age and drain, admissible data loss, recovery start/end events, on-call owner and two-person reopening authority. Leave unagreed fields BLOCKED. Repeat the [load and interruption drill](#step-l-local-readiness-drill) under agreed conditions with independent witnesses. Do not reopen the disposable fixture.

**Decision record:** exact snapshot ___ · product dispositions ___/13 · human QA08 ___ · security and privacy ___ · capacity ___ · recovery ___ · outstanding returns ___ · owner decision and rationale ___ · date ___. Any gaps mean RETURN. A local acceptance is neither release approval nor authorization to begin another phase.

### Reconcile C26 with the C27 review packet

First run the [governance procedure](../../governance/README.md). Use this read-only check at the repository root on the complete C27 checkout. It removes only the two report inserts in memory and reads the three prior prefixes, then compares **all** paths with the original C26 inventory. The current governance snapshot must also match the separately supplied C27 handoff; this reconstruction alone cannot authenticate the new text. Reject any mismatch. Do not use the older C25 script on C27.

```sh
python3 -I -B - <<'PY'
from pathlib import Path
import hashlib, json, subprocess
names = subprocess.check_output(['git','ls-files','-co','-z']).decode().rstrip('\0').split('\0')
files = {p: Path(p).read_bytes() for p in names}
def fingerprint(items):
    hashes = {p: hashlib.sha256(data).hexdigest() for p,data in items.items()}
    return hashlib.sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()
roots = ('apps/web/', 'services/', 'supabase/', 'ops/', 'governance/', 'tests/security/', '.github/')
inputs = {p:b for p,b in files.items() if p.startswith(roots) and not p.endswith('.md')}
if len(names)!=119 or len(files)!=119 or len(inputs)!=45 or fingerprint(inputs)!='5482a9669fe60ca1277ee3fe3e7e25a4403187d6920df8bcb53ed15b8dd4deae':
    raise SystemExit('STOP: candidate inputs changed')
for p,n in [('Changlog.md',7476),('project_developement_history.md',10768),('tests/security/README.md',46774)]:
    files[p]=files[p][:n]
for p,marker in [('docs/PHASE-1.md',b'## Step N secure platform'),('docs/PROJECT-STATE.md',b'**23 December 2026')]:
    data=files[p]
    files[p]=data[:data.index(b'\n\n')+2]+data[data.index(marker):]
if fingerprint(files)!='f58be3320b0f0ebbab54dd02ed075f117915798683103dd7b55af652e5323093':
    raise SystemExit('STOP: C26 reconstruction mismatch')
print('C26 inventory and engineering inputs match; no acceptance inferred')
PY
```

## Step P V26 retest

C28 replaces the C27 candidate. Use the [current checker](../../governance/README.md), not the historical C25/C27 fingerprint assertions. Rebuild the web client and run the full local suite with browser mode, then the separate compatibility suite. Check the [current handoff](../../docs/PHASE-1.md#step-p-workspace-draft-and-custom-color) and match the package inventory to the full checkout. Keep the Step O feedback sheet private; record the new revision and do not treat historical captures as current acceptance evidence.

1. On a disconnected fresh tab expect 0 of 3. Apply a synthetic workspace name, then explicitly apply Asia/Kolkata. Check that only two tasks are complete. Enter `#FFDA00`, confirm and check the exact avatar color, readable controls and 3 of 3 in the checklist and preview. Verify the mobile preview and repeat with the native picker.
2. Choose **Continue to settings**. Check focus in V02, type “profile”, press Enter on the result and reset the draft. Confirm 0 of 3 again. Recheck after reload. No setup action issues a write. Checking verification must still deny private access, never present a successful sign-in or block navigation back to settings.
3. Check empty, short, non-hex and eight-digit inputs; Apply stays disabled. Cancel a change; the old color remains. Try both light and dark accents, keyboard-only use, forced colors, native zoom and screen-reader feedback. Confirm workspace-wide scope before saving in the verified fixture, restore a preset, and check stale versions and restricted roles cannot write. Record observed defects separately from automated results.

## C29 onboarding retest

Use the [redesigned V26](../../docs/PHASE-1.md#step-p-v26-onboarding-redesign) instead of the older sequential setup instructions. Record feedback privately against the current snapshot.

1. In disconnected Overview enter a synthetic name and choose a time zone. Compare both preview layouts. Check empty and invalid names cannot finish. No need to visit identity verification.
2. Try one of the four original colors and a new one. Switch from Palette to Color picker. Drag on the field, then use keyboard arrows on each slider. Check HEX, device picker and preview agree. Try black, white, `#FFDA00`, invalid digits and an incomplete value. Check readability, keyboard focus, zoom, physical touch and speech separately.
3. Select **Finish setup** and verify the completion heading, three values and **3 of 3 complete**, including inside the restricted review frame. Edit, change a color, cancel and verify the last confirmed color remains. Test reset and reload. Confirm no write or authorized session. Continue to settings and verify focus lands in search. Use only a synthetic verified fixture for saving changes via Appearance; cancel first and verify no update, then save a custom value and verify after reload.

## C30 design retest

Use the [current candidate](../../docs/PHASE-1.md#step-p-dashboard-and-developer-review). On 8080 retest V26 using the C29 steps. The temporary 8091 guide labels disconnected interaction and read-only synthetic captures separately. Save notes before reloading. No customer data or credentials. Verify actual interactions only in an authorized isolated fixture; screenshots cannot establish functionality.

1. V01 compare Line/Bars, keyboard arrows and Home/End, single-day, empty filter and daily table. Match totals to the same UTC period and stage counts. Drill into won deals.
2. V03 switch List/Kanban/Timeline on one page. Compare IDs, masking, actions, local dates and page counts. Inspect the network for no additional requests on switches. Check keyboard focus, narrow stacking and zoom.
3. V12/13 inspect the review deadline, scope and lifetime. Try self-approval, active deletion and stale revisions (must fail). Revoke a synthetic key, cancel deletion, then confirm as a fresh owner. Verify inventory removal, no old label in log, retained events and no repeat deletion. Check admin, other tenant and webhook denial.
4. V14/15 simulate and pause a destination. Verify history as owner and administrator, denial as supervisor. V24 check Team export requester and separate reviewer; no departmental reporting relationship required. Check that the named roles are understandable.
5. Record build, role, viewport, expected versus actual and redacted defect reference on the Step O sheet. Keep design feedback separate from UAT and test the full current candidate before sign-off.

## C31 owner review

Use [C31 boundaries](../../docs/PHASE-1.md#step-p-assigned-approvals-and-contact-files) and a matching full inventory. Review V01 sign-ins, V13 reviewer selection, V24 file preview and approved download, V32 offline lock in the temporary guide on 8091. Only disconnected pages are interactive; 8080 remains disconnected. Never enter credentials or real contacts. Keep separate notes on design and verified functionality.

- In isolated browser mode compare daily Bars/Line, keyboard Home/End, activity table and workspace vs personal visibility. Verify changing either chart does not affect the other or make network requests. Check touch, narrow layout, zoom and screen-reader output manually.
- Use a Team fixture, upload a small UTF-8 CSV with header `reference,label`. Try quoted commas, escaped quotes, non-Latin labels, duplicate references, bad headers, oversized and invalid files. Verify preview only until confirm; check rollback, no inferred consent, one-time JSON or CSV collection, spreadsheet formula safety and interruption after commit.
- Assign a reviewer for each export/key/webhook. Deny missing, foreign, self, unassigned, removed/rejoined or stale reviews. Test the selected person while signed into another workspace and after switching back. Check that pending export records are absent for unrelated members. Keep proof of consent distinct from reviewer approval.
- V25: use only disposable socket fixtures. Require the workspace owner ticket before a platform request. Verify the case ID, tenant, owner membership generation, single platform designation, two votes, expiry and closure. Check both new admission and already-active sessions. No public ticket endpoint or customer impersonation. Review non-support maintenance privileges separately.
- V05: use synthetic signed authenticator proofs only. Check email-only and stale proofs are denied. Live enrollment, recovery and authenticator hardware remain untested. Offline: verify private panels clear, interrupted downloads stay suppressed and reconnect rechecks before showing records. Do not treat a warm offline page as installability or offline startup evidence.

## C32 owner review

Use the [current handoff](../../docs/PHASE-1.md#step-p-direct-owner-operations). In the temporary guide at 8091 compare V24 Change role and Direct export, V13 activation, V12 revocation/deletion and V14 simulation. Synthetic captures are read-only. Only the disconnected workspace is interactive. Do not enter credentials or customer data.

- With one synthetic Team owner, prepare a consented export without another reviewer. Collect CSV or JSON once. Verify duplicate collection, expiry, stale membership, withdrawn consent, admin cancellation and cross-tenant attempts fail. Old reviewer inputs and approve commands must be rejected.
- Review a simulation, edit, activate, inspect history and revoke. Only the creating owner can mutate it. Verify admin read-only access, other tenant invisibility, revision conflicts and post-revocation key-only deletion. No network delivery.
- Assign an administrator and change a member’s role. Check old sessions, outstanding invitations and scope links. Verify non-owners cannot elevate themselves, overwrite the workspace profile, cancel invitations, override team visibility or permanently redact a restricted contact. Test legal holds and protected owner membership.
- Repeat bounded API parsing, malformed files, consent and output checks. Repeat passkey and trusted MFA tests, owner-ticket expiry and offline interruption. Future source connectors, private offline storage and arbitrary custom permission sets are not implemented. Require independent review on the matching full snapshot.

## Hybrid authority acceptance

**C34 · Planned checks, not executed product tests.** Use the [SA matrix](../../docs/REQUIREMENT-TRACEABILITY.md#super-admin-delivery-matrix) and [technical boundary](../../docs/TECH-SPEC-2026-2031.md#hybrid-platform-authority). Start with synthetic tenants A and B, a person in both, distinct business owners, scoped staff, an agency assigned only to A and a designated platform owner. Record exact revision, role, target, expected and observed result, evidence location and independent reviewer. No real support entry or money movement is authorized.

1. **SA-01/06/09/10:** try a workspace session at the platform portal and the reverse. Deny cross-tenant search, queued work, realtime, exports and cached records. Revoke staff permissions and unlink the agency during a session. Confirm C32 owner operations still need no external approver.
2. **SA-05/07:** platform metadata management works without a ticket. Routine private access without a live matching owner ticket fails. Reject expired, closed and wrong-workspace tickets. Verify user preview cannot write, send, export or elevate itself. Test separate confirmed edits, stale revisions, session exit and immediate loss of access on workspace change. Check keyboard and mobile banner, countdown and exit.
3. **SA-05/07 incident exception:** reject ordinary support reasons. For a documented security or recovery incident, verify restricted scope, fresh authentication, expiry, affected-owner notification and independent review. Check no access survives closure. Reconcile both identities and outcomes in the protected log. Test mandatory audit failure and record missing notifications as failures.
4. **SA-02/03/08/11/13/14:** repeat provisioning after interruption, transfer ownership, preview a plan change and roll back a targeted flag and template. Verify overrides, exactly one workspace, retained owner, correct notice audience and no access through suspended accounts.
5. **SA-04/12/16/17/18:** simulate duplicate and out-of-order receipts, incorrect merchant, refund, dispute, usage correction, grace period, reactivation and cancellation. Compare settlement, invoice, entitlement and dashboard totals by currency. Ensure no duplicate charge or provisioning, no subscriber sales counted as SaaS revenue and no deletion on cancellation.
6. **SA-15:** restore only A into quarantine. Check revoked access remains closed, no effect is replayed, holds survive, ledger differences block reopening and B is unchanged. Measure recovery against separately agreed objectives.

## Step Q verification plan

**Proposed, not run against an implementation.** Extend the [hybrid cases](#hybrid-authority-acceptance) with [Q01–Q14](../../docs/PLAN.md#portal-map-and-review-frames) and [coupon contracts](../../docs/TECH-SPEC-2026-2031.md#workspace-coupon-lifecycle). Reuse the two-workspace fixture. Record the authorized revision, initial and final state, denial, audit and independent reviewer per case. Stop on any cross-workspace effect.

Package | Exercise | Required evidence
---|---|---
1 · Q01/10/14 | Try each coupon operation as customer owner, member, agency, delegated finance, technical staff, revoked platform owner and support session. Try direct commands as well as navigation. | No option, list, quote, grant, mutation or queued effect. Current Super Admin alone can authorize without another person. No designation or stale authentication fails closed. Check protected denial records.
2 · Q03–06/09 | Change A's plan version or target after quote; substitute B's subscription or a mixed-workspace line. Try blank, zero, negative, non-finite and above 100. | Reject, require fresh preview, no charge or privilege change. On ₹5,000, 10%, 12.5% and 100% reduce eligible fee to ₹4,500, ₹4,375 and ₹0. Test minor-unit ties with approved rounding policy.
3 · Q11–13 | Try to reach coupons while viewing as a user or during an elevated incident. Close ticket mid-action, expire grant, switch workspace, lose audit sink, restore old backup. | No commercial action in private mode. No stale write, residual view, resurrected grants or revived discounts. Verify both identities, affected-owner notice and review evidence.
4 · Q06–08 | Race duplicate confirmation, overlapping coupons, revoke versus renewal, invoice retry, delayed event, plan change and cancellation. Retry with changed body. | At most one approved version per applicable term, one consumption per period and no duplicate posting. Stale changes fail. Verify one-cycle return to full price, bounded duration, ongoing revocation and preserved history.
4 · Q07/08 | Test fully waived invoice and waived base with ₹200 non-eligible usage and no tax. Retry provisioning, refund and settlement. | First: zero due, no charge, payout, fake receipt or dunning. Second: ₹200 due, not waived. Entitlements applied once. No refund beyond actual payment. B unchanged.
5 · Q02 | Compare plan mix, discounted totals, refunds and settled revenue with independent ledger fixtures by period and currency. | No double-counted discounts, customer sales, private CRM records or missing-as-zero values. Verify restricted staff projections.
All | Keyboard-only and touch journeys, screen reader, narrow and large text, light/dark/forced colors, network loss during confirmation, refresh and re-entry. | Focus and status announcements, always-visible target and exit, no stale data or offline replay. Recover unknown outcome via receipt, not blind resubmission.

## Step R platform verification

Use the existing local `run_local.py PG_BIN --browser TOOL_DIR DIST` procedure with the reviewed tools outside the tree. [Portal tests](test_portal.py) run against [013](../../supabase/migrations/013_platform.sql) after rollback, application and local cold-copy restart. Synthetic proofs use ephemeral test keys and a distinct platform issuer, audience and origin. The Chromium bridge keeps signed assertions and session cookies outside browser scripts; it exercises the actual HTML, styles, JavaScript and ASGI actions, not a real authenticator, network deployment or provider login. Test fixtures reset only the disposable platform tables. Do not connect to an existing database.

- Deny unprovisioned or disabled subjects, customer and case proofs, wrong epochs, stale or replayed MFA, malformed or ambiguous commands, substituted views and wrong origins. Check both supported factor claims, host cookie attributes, no-store and framing policy.
- Verify independent database grants, inaccessible CRM and case schemas, no tenant selector, no owner delegation or coupon command. Compare two tenant IDs. Race competing owner updates. Confirm a single winning revision and a conflict, then grant, narrow and revoke staff rights. Confirm expired sessions, designation loss and old proofs cannot restore access.
- Inspect owner and personal event projections and deny history without permission. Force audit insert denial and verify no change commits. In Chromium check cancellation, expiry field removal for revocation, mobile and desktop layouts, dark theme, offline clearing and logout. Review access controls independently before broader use.
- **Original plan — see Step S below for partial evidence; Package 4 not run:** for each duration at 10%, 12.5% and 100%, reject direct deletion before revocation, by nonowners, in support mode, on a mismatched workspace or with a stale revision. Cancel leaves a revoked coupon intact. Confirm removes only that definition from the Super Admin account. Verify search, caches, delayed jobs, retries, provider reconciliation and backup restoration cannot revive it. Compare posted invoices and immutable audit evidence before and after deletion; no invented receipt, automatic refund or extra invoice. Test concurrent deletion and renewal with a pending settlement.

## Step S business verification

Repeat the [Step R procedure](#step-r-platform-verification) with the updated [portal tests](test_portal.py) and disposable [014](../../supabase/migrations/014_business.sql). The privileged fixtures are local only. The test runner does not connect to an existing database or obtain a hosted identity. This section supersedes the earlier absence of a coupon command for the Super Admin only.

- Use two synthetic accounts. Deny an unknown or unverified owner. Assign, transfer, rename, suspend, reactivate and archive. Check the second account is unaffected and an archived account cannot be reactivated. No destructive workspace command.
- Publish another price version, preserve old assignments, switch one contract and check quotas, trial and feature projections. Check global, plan and account restrictions including removal without expanding another layer. Link and unlink an agency; edit reseller terms. Test template pinning and publication of an older configuration as a new version. Check selected audience, excluded suspended workspace, schedule, expiry and retraction.
- For each coupon duration, authorize 100%, amend to 10%, 12.5% and 100%, compare integer subunits, reject overlap, direct deletion, cross-account revocation or deletion and contract switching while active. Revoke, preview, confirm deletion and reject replay. Inspect empty coupon table and retained security events. Reject malformed rates and durations. A ₹5,000 base at 0.0001% tests half-paisa rounding.
- Staff must not read the directory or confirm a review. Reject changed amount, target, reason, wrong session view, expired proof, replaced review or stale revision. Race duplicate confirmations and force audit failure. Check no direct helper execution. The browser journey includes real ASGI previews and confirmations, cancellation of permanent deletion, responsive layout and the original security flow.
- Pending: cross-system identity and session enforcement, real customer-side authorization, private support isolation in Package 3, provider/ledger and restore suppression in Package 4, accessibility review and independent UAT. No inference from screenshots to production security.

## Step T support verification

Use the existing disposable `run_local.py PG_BIN --browser TOOL_DIR DIST` procedure with the reviewed external tools. [Support tests](test_support.py) follow the platform suite on the restored cluster. The same user belongs to two separate synthetic workspaces, each with its own owner. The local fixture maps two service accounts independently of workspace membership. No real credentials, public listener, normal CRM package or hosted database is involved.

- **Owner and operator boundaries:** reject ordinary members, another owner, substituted accounts, private access without a ticket, a second live request, unassigned staff, writes from preview, mode switching, and commerce or staff commands within the lease. Close during preview and staged repair. Verify the next request is denied and the owner can inspect the actor and outcome. Check expiry, changed member rights, stale target revision, designation loss and service suspension.
- **Incident:** reject routine reasons and staff initiation. Confirm the owner alone sees the notice for the affected workspace; exercise acknowledgment. Deny duplicate references and self-review. Confirm only the independently assigned reviewer can inspect the limited timeline and record post-closure review. A synthetic marker does not verify external incident validity or notification delivery.
- **Recovery:** compare the quarantined value with a sealed snapshot after changing the local source. Confirm live values in both workspaces remain unchanged. Reject mismatched workspace copies, changed integrity evidence, holds, changed commercial configuration and altered confirmation targets. Force audit denial and confirm the protected mutation rolls back.
- **Browser:** separate Chromium contexts for owner, platform owner and assigned reviewer. Exercise opening, preview countdown, exit, confirmation, owner closure with automatic clearing, incident acknowledgment, backup, quarantine and review. Sessions remain in ASGI test clients. Narrow views are layout checks only. Human accessibility, second engine, independent security and UAT remain open.

Before expanding access, independently verify authorization on each new resource, revocation under distributed concurrency, notification failures, duty separation, access evidence retention, real backup protection and isolated recovery objectives. No release or private customer support follows from these tests.

## Step U billing verification

Use the same disposable `run_local.py PG_BIN --browser TOOL_DIR DIST` invocation as Step T. Do not point it at a hosted database. [Billing tests](test_billing.py) use Step R proofs, a private peer and synthetic workspaces. The [Chromium portal journey](test_portal.py) continues from Step S through Subscriptions, Coupons, Invoices and Settlements. All signing material is ephemeral. Review the [rules](../../docs/TECH-SPEC-2026-2031.md#step-u-simulation-rules).

1. Check no-trial provisioning is closed until verified activation, concurrent duplicate confirmation yields one invoice, and renewals do not create another invitation. Check plan changes in both directions, failure, grace, suspension, recovery, cancellation and no repeat trial.
2. Review a full waiver: no collection, failure, refund or fabricated settlement. Check once, two cycles and ongoing, decimal rounding, expiry, stale approval, cancellation, revocation, hold, deletion and preservation of posted amounts. Test each meter, duplicate samples, reversal and residual charge.
3. Inject an interrupted delivery, foreign signature, changed merchant, currency, account and amount. Check re-delivery posts once, unauthorized roles cannot call the receipt writer and the peer cannot delete history. Verify credit, refund cap, held dispute, release, chargeback, negative settlement and a mismatch followed by a corrected payout.
4. Browser reference: ₹5,000 waived, then ₹5,000 + ₹200 usage + ₹936 tax. After failure and suspension, verify ₹6,136 collected and ₹122.72 fee. Reject ₹6,000 payout, post ₹6,013.28 once, inspect journal and recheck at 320px. No real merchant, provider or bank event is evidence here.

## Step V analytics verification

Use the disposable `run_local.py PG_BIN --browser TOOL_DIR DIST` procedure only. [Billing tests](test_billing.py) share the isolated ASGI/Chromium bridge with [portal tests](test_portal.py). [Support tests](test_support.py) verify ticket counts without ticket content and deny a report request in private mode. No real accounts or connections. Compare with the [metric definitions](../../docs/TECH-SPEC-2026-2031.md#step-v-reporting-rules).

1. Reject stale views, staff, untrusted fields, reversed, invalid or overlong dates and direct receipt-role execution. Force an audit failure and check no report succeeds. Check the response omits CRM identity, member settings, invoice IDs and invitation references.
2. Reconcile waived and annual plans, repeat cycles, overdue debt, payout mismatch, corrected payout, refunds, clawbacks and estimates. Compare totals with posted journal transfers and monthly rows. Verify one-day inclusivity, cancellation followed by reactivation, unknown cost version and empty denominators.
3. Chromium: five enrolled workspaces, two plans, 11 invoices and 1,500 voice minutes. Check ₹6,500 MRR, ₹78,000 ARR, ₹29,488.20 settlement and 96.29% estimated contribution margin. Inspect the monthly table, filter by plan, state and name, expand five invoices, exercise 320px layout, invalid and empty periods, reset and dark mode at 768px. Disconnect and verify the report clears. Recheck manually with assistive technology and independent reviewers before acceptance.

## Step W integration verification

Use the pinned disposable `run_local.py PG_BIN --browser TOOL_DIR DIST` procedure only. Never connect this rehearsal to a provider or existing database. [Migration checks](test_foundation.py) verify rollback, reapplication and the owner function grant. [Integrated browser and API cases](test_support.py) use the actual portal and owner assets with test ASGI clients, not a public privileged server. [Financial checks](test_billing.py) use synthetic signed receipts. Review [remaining scope](../../docs/PHASE-1.md#remaining-scope-and-production-readiness) separately.

1. Start from an authenticated platform owner, assigned reviewer, Maple Studio and Indigo Labs. Verify the workspace selector, enrollment and single invitation. Choose 100% once, verify ₹0 and no payment, cancel deletion with Escape, then confirm permanent deletion separately. Check the adjustment survives in invoice history. Pay and settle the next renewal. Assert the second workspace has no invoice, analytics matches two cycles and the first owner cannot access the other workspace.
2. In the same browser journey open a repair ticket from the separate owner, inspect read-only mode, confirm one operator change, then close from the owner during preview. Verify clearing, incident notice, acknowledgment, sealed recovery to quarantine, assigned review and revocation of the reviewer’s session. Check the platform audit and the owner history. Verify billing controls fit 320, 390, 540, 768, 900, 1024 and 1366 CSS pixels; check destructive review focus and Escape. These checks do not constitute manual QA08.
3. In independent API tests, stage a repair in grace and confirm suspension from another platform session. Preview alone leaves the lease intact. Commit removes it, rejects a stale apply and denies new tickets and incidents. Payment allows a fresh ticket, not the old one. Verify a pre-support coupon review cannot be confirmed during or after a private grant without fresh review.
4. Block recovery on unpaid settlement and mismatch. Stage a restore after reconciliation, then post a refund and matching clawback in another session. Require refusal at commit and on a new attempt with the stale copy. Verify no live write. Block permanent archival during disputes, missing payouts and negative settlement balances. Block deletion of a coupon with an unresolved payout mismatch, then allow it after correction.
5. Interrupt delivery, deny a processor-fee posting and verify the receipt and payment both roll back. Retry with two signed deliveries for the same instruction over two peer connections. Require exactly one recorded effect and one duplicate, one provisioning receipt and a consistent report. Verify protected receipt and journal roles, workspace separation, no private-mode commercial actions and no direct owner-wrapper bypass.
