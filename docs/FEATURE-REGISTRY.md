# Feature registry · scope, not a shipping list

**C56 · F01 / F03.** [Grouped workspace reports](PHASE-1.md#step-al-performance-and-recovery) preserve scoped projections and live revocation checks. No new capabilities or customer limits.

**C55 · F13 / V02 / V32.** [Device and keyboard access](PHASE-1.md#step-ak-device-and-keyboard-access) adds a navigation bypass, dialog and rotation focus recovery, inset-aware sizing and offline retry feedback. No change to workspace rights or the offline cache.

**C54 · F03 / V03.** [CRM workflow](PHASE-1.md#step-aj-crm-workflow) adds returning-contact intake, search return, combined pipeline filters and per-enquiry stage history in the follow-up queue. Existing role and plan limits apply.

**C53 · F00 / F13.** [Account access](PHASE-1.md#step-ai-local-account-access) connects local owner setup, team entry, passkeys, switching and lost-device recovery. The disposable identity fixture is not a registration service.

**C52 · F13 / V32.** [Workspace PWA](PHASE-1.md#step-ah-workspace-pwa) covers local standalone launch configuration, installation guidance, locked offline state and reconnect. Not private offline editing or alert delivery.

**C45 · [AA](PHASE-1.md#step-aa-business-dashboard-and-employee-workspace):** F00/F01/F03/F09/F11/F13 local dashboard and role restrictions, task history, typed templates, workspace navigation and usage on an activated account. No channel, payment execution or offline private data.

**C44 · [Step Z](PHASE-1.md#step-z-local-workspace-provisioning):** F00/F03/F09/F11/F12/F13 connect a mapped local contract to one workspace with separate owner and employee entry. V05/V24/V26 and CRM controls remain local. No new customer channel or live provisioning authority.

**C42 · [Step X product coverage](PLAN.md#product-coverage):** Eight features have bounded local behavior including simulations. Six lack the core module. See the [delivery sequence](PLAN.md#prioritized-delivery-sequence) for dependencies, not new authority.

**C41 · [Step W](PHASE-1.md#step-w-integrated-super-admin-qa):** F00/F01/F11/F12/F13 local cross-package exercise. A visible workspace filter connects commercial views; private support entry invalidates pending business reviews. Recovery checks workspace billing without restoring money or privileges. Not a new customer screen or hosted integration.

**C40 · [Step V](PHASE-1.md#step-v-platform-analytics):** F01/F11/F12 platform-only reporting: subscription state, plans, trial conversion, churn, invoice cohorts, usage and estimated contribution. Separate from the workspace dashboard. No subscriber sales, private ticket details or financial write permission from the report.

**C39 · [Step U](PHASE-1.md#step-u-simulated-subscription-billing):** F11/F12 local platform subscriptions, usage and balanced merchant journal. No subscriber commerce, wallet, invitation delivery, provider or bank access. F01 platform reporting remains pending.

**C38 · [Step T](PHASE-1.md#step-t-isolated-support-and-recovery):** F00/F12/F13 exercise isolated support grants, visible modes, scoped changes and synthetic restore verification. A separate owner entry point uses current CRM authority but is not distributed with the CRM. No real tenant session, message access, contact access or live restore.

**C37 · [Step S](PHASE-1.md#step-s-local-business-administration):** F09/F12/F13 local service administration includes workspace metadata, plans and price versions, revocable discount terms, partner links, feature restrictions, defaults and scheduled notices. F11 amounts are previews only; no coupon consumption or settlement. No subscriber records or customer delivery.

**C36 · [Step R](PHASE-1.md#step-r-platform-trust-foundation):** F00/F12/F13 add a separate local assertion boundary, staff grants and security history. No CRM membership or hosted sign-in. F12 coupon requirements now include all three durations, full waiver and optional permanent deletion after revocation. Coupon execution remains out of scope.

**C35 · [Step Q](PLAN.md#step-q-design-review):** F12 reserves workspace coupon management to the Platform Super Admin. F11 applies approved percentage adjustments through 100% without counting waived fees as receipts. Design only.

**C34 approved scope, not delivery:** [SA-01 through SA-18](PLAN.md#approved-capabilities) extend the features below. F12 covers the separate platform console, staff, lifecycle, diagnostics and reporting; F00 covers identity and isolation; F09 covers plan-controlled customization and agencies; F11 covers merchant billing and reconciliation; F13 covers visible session boundaries. See the [per-capability mapping](REQUIREMENT-TRACEABILITY.md#super-admin-delivery-matrix). V25 is not a full Super Admin portal.

Every row is **proposed unless noted**. F00, F01 (access and scoped pipeline), F03 ([Step G](PHASE-1.md#step-g-remaining-product-functionality) contacts and deals), F08 ([Step I](PHASE-1.md#step-i-product-gap-closure-and-ui-completion) metadata and simulations only), F09, F11 (internal journal only), F12 (plan and quota controls) and F13 have [partial local evidence](PHASE-1.md), not release approval. Review the 13 P1 screen dispositions in [Step H](PHASE-1.md#step-h-final-product-audit-and-acceptance-preparation) before acceptance. [Step K](PHASE-1.md#step-k-durable-event-infrastructure-and-reliability-completion) adds local F03 stage processing and F12 operator evidence only, not F02 messaging. [Step L](PHASE-1.md#step-l-performance-accessibility-and-operational-readiness) adds F12 queue triage and F13 contrast/forced-color checks. [Step M](PHASE-1.md#step-m-final-scope-reconciliation-and-acceptance-closure) records current P1 limits and V02 keyboard coverage; V25 was absent at M. [Step N](PHASE-1.md#step-n-secure-platform-operator-interface-and-v25-completion) adds separate synthetic F12 access review, not production support. X is an illustration, not a working feature. Phase is earliest eligible slice, not permission. Resolve owner letters through [INDEX](INDEX.md); compare [requirements](REQUIREMENT-TRACEABILITY.md) and [screens](SCREEN-AND-JOURNEY-INVENTORY.md).

ID | Feature and primary user | Phase / owner | Scope boundary
---|---|---|---
F00 | Identity and tenant foundation · all | P1 F/D | Membership, assurance, field rights, revocation and private keys
F01 | Dashboard · owners and teams | P1 U; P2–4 metrics | Freshness, role-filtered KPIs and waiting queues; partner telemetry belongs to operators
F02 | Omnichannel Inbox · sales/supervisors | P2 U/W; P4 voice/email | Official Meta connection, history, assignment, takeover, channel-specific composer, delivery states
F03 | CRM & Pipelines · sales | P1 D/U; P4 calendar | Contacts, custom fields, enquiries, deals, import/export, stage history; booking separate
F04 | AI Workforce · supervisors | P3 M; P4 voice | Scoped chat specialists, router, RAG, skill review, eligible voice assistance
F05 | Flow Studio · authorized builders | P3 M/W | Typed DAG, reviewed triggers, waits and error exits; provider-native flow publishing separately gated
F06 | Social & Ads · content manager | P4 W | Calendar, YouTube, comments and CTWA drafts; publishing and ad activation separate
F07 | Commerce · authorized operators | P4 W | Store sync, catalog, orders and hosted payment; no implicit wallet credit
F08 | Developers & MCP · delegated developers | P1 F for API controls; P3 M for tools | Scoped API keys, webhooks, audit, consent and remote MCP
F09 | Settings & White-Label · owners | P1 F/U; connections per phase | Team, branding, DNS/TLS, OAuth, privacy and billing settings
F10 | Broadcast Campaigns · marketers | P2 W | Approved templates, immutable audience, suppression and spend checks
F11 | Wallet and billing · owner | P1 D/W; P4 payment rails | Reservation and ledger before paid use; live settlement only after provider approval
F12 | Platform governance · operator | P1 O/F | Plans, quotas, CMS, partner and health views, time-limited support, emergency stops
F13 | Mobile PWA · workspace members | P1 U; tabs follow features | Shell, safe re-entry, drafts and alert navigation; no private offline persistence by default

C32: [direct owner operations](PHASE-1.md#step-p-direct-owner-operations) supersede assigned reviews for F03 exports and F08 simulations. F00/F09 role selection is bounded to supported roles. F02/F04 automatic acquisition and F13 persistent offline features remain [roadmap items](PLAN.md#owner-customization-and-ingestion-roadmap).

On change preserve IDs. Record proposed → approved → implemented → verified → released separately per slice with decision, revision, evidence, reviewer and target. Mark retired or blocked with reason. Never promote a whole feature because one slice passed.
