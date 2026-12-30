# Agent lookup · paths relative to repository root

Start with A → K → START → RULE → I → PS → H + C → P → B → T → GATE → ROUTE. Then follow related IDs. Owners are accountable functions to assign, not claims of staffing. Phase means first required use; rules carry forward. Registry maintenance is mandatory, including for itself. If an entry or owner is missing, resolve before handoff.

ID / document | Purpose | Owner · phase | Read before | Update trigger | Related
---|---|---|---|---|---
A [AGENTS.md](../AGENTS.md) | Authority and stop rules | Maintainer · all | Every task | Approved mandate change | I T C H
K [docs/security/SECRET-HANDLING.md](security/SECRET-HANDLING.md) | Agent output, artifacts and disclosure | Security · all | Resource access or packaging | Credential, tool or release change | A D O T
E [docs/security/REFERENCE-REVIEW.md](security/REFERENCE-REVIEW.md) | External pattern decisions and F/G crosswalk | Architecture + product · P1 | Adopting agent or journey patterns | Source revision or policy decision | B K M U T
I [docs/INDEX.md](INDEX.md) | Routing and ownership | Maintainer · all | Planning | Any document/path/owner change | A P
R [README.md](../README.md) | Original repository identity | Maintainer · all | Orientation | Approved project intro | A I
P [docs/PLAN.md](PLAN.md) | Product audit, hierarchy, development roadmap and release checklist | Product · P1 | Scope or entitlement design | Phase decision or contract change | B D U
B [docs/security/BLOCKERS.md](security/BLOCKERS.md) | Blueprint corrections and release conditions | Security · P1 | Reusing any design | New decision or verified closure | D W F M T
D [supabase/migrations/README.md](../supabase/migrations/README.md) | Isolation, grants and key lifecycle | Data security · P1 | Schema, storage or pool work | Data path or role change | F T O
F [services/api/README.md](../services/api/README.md) | Identity, edge and input controls | API lead · P1 | Exposing routes or integrations | New surface or identity provider | D W M
W [services/workers/README.md](../services/workers/README.md) | Delivery, money, jobs and channel policy | Integrations · P1 | Any async or paid effect | Provider, rate, retry or event change | D M L O
M [services/agents/README.md](../services/agents/README.md) | Model, retrieval, flow and tool limits | AI safety · P3 | Import, routing or automation | Model, tool or policy change | F W T
L [docs/security/PRIVACY.md](security/PRIVACY.md) | Data use, consent and legal gates | Privacy lead · P1 | Collection, transfer, removal or notice | Law, purpose, region or vendor change | O W M
S [docs/security/ASSURANCE.md](security/ASSURANCE.md) | Threat and standards crosswalk | Security · P1 | Threat review and assessment | Boundary or standard revision | B T L
T [tests/security/README.md](../tests/security/README.md) | QA plan, security review, Step J screen workbook and replay | QA + security · P1 | Editing or releasing | Control, tooling or evidence change | S B O
O [ops/README.md](../ops/README.md) | Containment, evidence and recovery | Incident commander · P1 | Operational change or incident | Drill, incident or dependency change | L D T
U [apps/web/README.md](../apps/web/README.md) | Browser, PWA and realtime contract | Web lead · P1 | UI, socket or cache work | Interaction or browser policy change | F X B
X [docs/design/OmniFlow.html](design/OmniFlow.html) | Offline journeys, tokens and research | Design · P1 | Any surface or copy change | Approved design or provider change | P U M W
C [Changlog.md](../Changlog.md) | Change ledger | Contributor · all | Every change | Append dated change only | A H
H [project_developement_history.md](../project_developement_history.md) | Decision trail | Contributor · all | Every task | Append dated progress only | A C

Neither ledger may ever be edited, renamed, reformatted or deleted. Corrections only as appended addenda. Operational evidence belongs in restricted storage, not these logs.

## Stage 0 · extended lookup

Baseline 2026-12-21. This registry doubles as document metadata: each row names the governing path, owner function, first use, read/update conditions and cross-references. Root rules and user mandates remain binding. Stage 0 procedures retain manual decisions alongside the scoped 0D checks below. PS and KI are observations to reconcile; E and X are references; product, role, journey and technology targets are proposed unless a decision explicitly states otherwise. Security documents define minimum constraints, not implemented protections. Record revisions via C/H and material supersession via AD. New IDs must be unique. Retain one canonical source per rule.

ID / document | Purpose | Owner · phase | Read before | Update trigger | Related
---|---|---|---|---|---
START [agents/00-START-HERE.md](../agents/00-START-HERE.md) | Bootstrap and interrupted-work recovery | Coordinator · 0A | Every session or reassignment | Startup, checkpoint or recovery change | A K I PS RULE
RULE [agents/01-CONSTITUTION.md](../agents/01-CONSTITUTION.md) | Priority, GOV rules, rights and ownership | Maintainer · 0A | Accepting or delegating work | Explicit mandate or responsibility change | A AD GATE
GATE [agents/02-GATES.md](../agents/02-GATES.md) | Lifecycle, evidence, retries and acceptance | QA · 0A | Planning and verification | Gate or evidence change | T PK SC
PK [agents/templates/WORK-PACKET.md](../agents/templates/WORK-PACKET.md) | Brief, impact, plan, criteria, verification, handoff and incident forms | Coordinator · 0A | Scoping or handing off work | Evidence or reporting change | START GATE O
REV [agents/skills/REVIEW.md](../agents/skills/REVIEW.md) | Independent review lenses | Review lead · 0A | Selecting reviewers | Trust boundary or sign-off change | GATE T SC
PS [docs/PROJECT-STATE.md](PROJECT-STATE.md) | Current working snapshot and next decision | Coordinator · 0B | Every task or resume | Verified status or ownership change | P C H KI
MP [docs/MASTER-PRODUCT-SPEC.md](MASTER-PRODUCT-SPEC.md) | Product intent, users and exclusions | Product · 0B | Product or feature scope | Approved outcome change | P FR J
TS [docs/TECH-SPEC-2026-2031.md](TECH-SPEC-2026-2031.md) | Identity and subscription handoff, candidate stack, invariants and review horizons | Architecture · 0B | Technology decisions | Compatibility or vendor change | DM AD SC
FR [docs/FEATURE-REGISTRY.md](FEATURE-REGISTRY.md) | Feature IDs and phase slices | Product · 0B | Adding or changing capabilities | Scope or delivery milestone | MP TR P
TR [docs/REQUIREMENT-TRACEABILITY.md](REQUIREMENT-TRACEABILITY.md) | Requirement-to-proof register | QA · 0B | Acceptance or closure | Evidence, status or dependency changes | FR SC J
DM [docs/DEPENDENCY-MAP.md](DEPENDENCY-MAP.md) | Module reading routes and affected consumers | Architecture · 0B | Any boundary change | Producer, consumer or contract change | TS TR ROUTE
AD [docs/ARCHITECTURE-DECISIONS.md](ARCHITECTURE-DECISIONS.md) | Mandates, baselines and open decisions | Maintainer · 0B | Resolving conflicts or revising contracts | Material decision or supersession | RULE TS KI
KI [docs/KNOWN-ISSUES.md](KNOWN-ISSUES.md) | Additional open issues and decision owners | Product · 0B | Triage or phase entry | New issue, closure or stale evidence | B AD TR
J [docs/SCREEN-AND-JOURNEY-INVENTORY.md](SCREEN-AND-JOURNEY-INVENTORY.md) | Atlas frames, roles, transitions and recovery | Design · 0B | UI and workflow changes | Screen or behavior change | X U TR E
SC [docs/security/CONTROL-REGISTER.md](security/CONTROL-REGISTER.md) | Control owners, blockers and proof | Security · 0B | Control review or release | Rule, evidence or threat change | B S T GATE
ROUTE [agents/workflows/ROUTES.md](../agents/workflows/ROUTES.md) | Task categories and required reads | Coordinator · 0C | Classifying every request | New task type or adopted rule | DM PLAY START
PLAY [agents/workflows/PLAYBOOK.md](../agents/workflows/PLAYBOOK.md) | Fifteen task procedures and exit conditions | Delivery lead · 0C | Executing a selected workflow | Procedure or acceptance change | ROUTE GATE PK REV

## Visual references · 2026-12-21

For T09 use VI first. The HTML board embeds the preview bytes for offline viewing; the individual files below are the visual sources. The CSV supplies per-image metadata and filenames relative to `docs/design/`. All samples are proposals, not build instructions or permissions.

ID / document | Purpose | Owner · phase | Read before | Update trigger | Related
---|---|---|---|---|---
SB [docs/design/Scope-Board.html](design/Scope-Board.html) | Offline preview, annotations and source notes | Design · pre-P1 | UI study | Visual or interaction change | VI X J U
VI [docs/design/SCREENS.csv](design/SCREENS.csv) | Machine-readable visual index | Design · pre-P1 | Screen lookup | Image, journey or constraint change | SB J FR TR
VB [docs/design/Overview.webp](design/Overview.webp) | All studies on one billboard | Design · pre-P1 | Layout comparison | Set or art change | SB VI
V01 [docs/design/boards/V01.webp](design/boards/V01.webp) | Dashboard & main menu | Design · P1 | F01 study | Art revision | VI SB J
V02 [docs/design/boards/V02.webp](design/boards/V02.webp) | Command menu | Design · P1 | F13 study | Art revision | VI SB J
V03 [docs/design/boards/V03.webp](design/boards/V03.webp) | Pipeline & subtabs | Design · P1 | F03 study | Art revision | VI SB J
V04 [docs/design/boards/V04.webp](design/boards/V04.webp) | Settings navigation | Design · P1 | F09 study | Art revision | VI SB J
V05 [docs/design/boards/V05.webp](design/boards/V05.webp) | Security & sessions | Design · P1 | F00 study | Art revision | VI SB J
V06 [docs/design/boards/V06.webp](design/boards/V06.webp) | WhatsApp · desktop | Design · P2 | F02 study | Art revision | VI SB J
V07 [docs/design/boards/V07.webp](design/boards/V07.webp) | WhatsApp · tablet | Design · P2 | F02 study | Art revision | VI SB J
V08 [docs/design/boards/V08.webp](design/boards/V08.webp) | WhatsApp · mobile inbox | Design · P2 | F13 study | Art revision | VI SB J
V09 [docs/design/boards/V09.webp](design/boards/V09.webp) | WhatsApp · mobile reply | Design · P2 | F02 study | Art revision | VI SB J
V10 [docs/design/boards/V10.webp](design/boards/V10.webp) | Window closed · dark | Design · P2 | F02 study | Art revision | VI SB J
V11 [docs/design/boards/V11.webp](design/boards/V11.webp) | Broadcast approval | Design · P2 | F10 study | Art revision | VI SB J
V12 [docs/design/boards/V12.webp](design/boards/V12.webp) | API key inventory | Design · P1 | F08 study | Art revision | VI SB J
V13 [docs/design/boards/V13.webp](design/boards/V13.webp) | API request drawer | Design · P1 | F08 study | Art revision | VI SB J
V14 [docs/design/boards/V14.webp](design/boards/V14.webp) | Webhook destinations | Design · P1 | F08 study | Art revision | VI SB J
V15 [docs/design/boards/V15.webp](design/boards/V15.webp) | Webhook delivery drawer | Design · P1 | F08 study | Art revision | VI SB J
V16 [docs/design/boards/V16.webp](design/boards/V16.webp) | Meta · WhatsApp setup | Design · P2 | F02 study | Art revision | VI SB J
V17 [docs/design/boards/V17.webp](design/boards/V17.webp) | Google · permissions | Design · P4 | F09 study | Art revision | VI SB J
V18 [docs/design/boards/V18.webp](design/boards/V18.webp) | YouTube · content menu | Design · P4 | F06 study | Art revision | VI SB J
V19 [docs/design/boards/V19.webp](design/boards/V19.webp) | YouTube · upload window | Design · P4 | F06 study | Art revision | VI SB J
V20 [docs/design/boards/V20.webp](design/boards/V20.webp) | Meta · ad review | Design · P4 | F06 study | Art revision | VI SB J
V21 [docs/design/boards/V21.webp](design/boards/V21.webp) | AI draft review | Design · P3 | F04 study | Art revision | VI SB J
V22 [docs/design/boards/V22.webp](design/boards/V22.webp) | Flow Studio | Design · P3 | F05 study | Art revision | VI SB J
V23 [docs/design/boards/V23.webp](design/boards/V23.webp) | Orders & receipts | Design · P4 | F07 study | Art revision | VI SB J
V24 [docs/design/boards/V24.webp](design/boards/V24.webp) | Wallet & billing | Design · P1 | F11 study | Art revision | VI SB J
V25 [docs/design/boards/V25.webp](design/boards/V25.webp) | Operator access | Design · P1 | F12 study | Art revision | VI SB J
V26 [docs/design/boards/V26.webp](design/boards/V26.webp) | Workspace onboarding | Design · P1 | F00 study | Art revision | VI SB J
V27 [docs/design/boards/V27.webp](design/boards/V27.webp) | Meta review walkthrough | Design · P2 | F02 study | Art revision | VI SB J
V28 [docs/design/boards/V28.webp](design/boards/V28.webp) | One-reply decision | Design · P2 | F02 study | Art revision | VI SB J
V29 [docs/design/boards/V29.webp](design/boards/V29.webp) | Google Calendar · conflict | Design · P4 | F03 study | Art revision | VI SB J
V30 [docs/design/boards/V30.webp](design/boards/V30.webp) | Voice · consent denied | Design · P4 | F04 study | Art revision | VI SB J
V31 [docs/design/boards/V31.webp](design/boards/V31.webp) | Quick Compose | Design · P2 | F13 study | Art revision | VI SB J
V32 [docs/design/boards/V32.webp](design/boards/V32.webp) | Offline recovery | Design · P1 | F13 study | Art revision | VI SB J

## Stage 0D · repository automation

ID / document | Purpose | Owner · phase | Read before | Update trigger | Related
---|---|---|---|---|---
RUN [governance/README.md](../governance/README.md) | Commands, scope, limits and review | Maintainer · 0D | Every task | Policy change | A GATE T
BASE [governance/baseline.json](../governance/baseline.json) | Frozen pre-0D inventory | Security · 0D | Scope comparison | Never rewrite history | RUN C H
CHECK [governance/check.py](../governance/check.py) | Local integrity checks | Maintainer · 0D | Trusted verification | Approved scope change | RUN BASE
REG [governance/test_check.py](../governance/test_check.py) | Isolated regression cases | QA · 0D | Handoff | Checker change | CHECK T
HOOK [governance/pre-commit](../governance/pre-commit) | Optional index gate | Maintainer · 0D | Commit preparation | Git workflow change | CHECK REG
CI [.github/workflows/governance.yml](../.github/workflows/governance.yml) | PR integrity check definition | Maintainer · 0D | Publishing policy | Runner or workflow change | CHECK REG K

## Phase 1 · local foundation only

ID / document | Purpose | Owner · phase | Read before | Update trigger | Related
---|---|---|---|---|---
LOCAL [docs/PHASE-1.md](PHASE-1.md) | Step J decision record, frozen evidence, requirement and blocker review | Owner · P1 | Phase review | Scope or evidence | PS TR T
API [services/api/foundation.py](../services/api/foundation.py) | Trust, sessions, workspace endpoints | API · P1 | Identity | API contract | F D LOCAL
ENV [services/api/vault.py](../services/api/vault.py) | Broker envelope boundary | Security · P1 | Secret lifecycle | Broker contract | K D
PY [services/api/requirements.lock](../services/api/requirements.lock) | Hashed wheels | Build · P1 | Local Python runs | Reviewed dependency update | API T
DB [supabase/migrations/001_foundation.sql](../supabase/migrations/001_foundation.sql) | Disposable PostgreSQL only | Data · P1 | Isolated rehearsal | Data contract | D API
LOAD [tests/security/test_readiness.py](../tests/security/test_readiness.py) | Isolated performance, saturation and backlog measurements | QA · P1 | Capacity review | Workload change | PG LOCALWORK T
PG [tests/security/run_local.py](../tests/security/run_local.py) | Unix socket test lifecycle | QA · P1 | Local rehearsal | Runner change | DB QA
QA [tests/security/test_foundation.py](../tests/security/test_foundation.py) | Synthetic identity, role, vault, restore checks | QA · P1 | Handoff | Policy change | T API PG
AHM [apps/web/public/manifest.webmanifest](../apps/web/public/manifest.webmanifest) | Standalone CRM identity | Web · P1 | Install | Identity change | WEB AHI AHL
AHI [apps/web/public/icon-192.png](../apps/web/public/icon-192.png) | Workspace icon | Design · P1 | Install | Icon change | AHM
AHL [apps/web/public/icon-512.png](../apps/web/public/icon-512.png) | Large and maskable icon | Design · P1 | Install | Icon change | AHM
AHU [apps/web/src/Pwa.tsx](../apps/web/src/Pwa.tsx) | Install prompt, updates and offline lock | Web · P1 | App lifecycle | State change | UI AHS AHT
AHS [apps/web/src/shell-worker.js](../apps/web/src/shell-worker.js) | Static shell only | Web · P1 | Cache changes | Offline policy | AHU AHB
AHB [apps/web/vite.config.mjs](../apps/web/vite.config.mjs) | Pin public shell bytes | Build · P1 | Web build | Asset boundary | AHS PACK
AHT [tests/security/pwa.cjs](../tests/security/pwa.cjs) | Isolated worker regression | QA · P1 | Offline changes | Cache or install | AHU AHS T
WEB [apps/web/index.html](../apps/web/index.html) | Web entry | Web · P1 | Shell change | Assets | U UI
UI [apps/web/src/main.tsx](../apps/web/src/main.tsx) | Workspace setup | Web · P1 | Workspace changes | Interaction | U J LOCAL
CSS [apps/web/src/style.css](../apps/web/src/style.css) | Responsive layout | Design · P1 | UI changes | Theme | UI X
PKG [apps/web/package.json](../apps/web/package.json) | Web dependency and build inputs | Build · P1 | Build | Toolchain | LOCK T
LOCK [apps/web/package-lock.json](../apps/web/package-lock.json) | Frozen npm resolution | Build · P1 | Build | Dependency change | PKG T
TSC [apps/web/tsconfig.json](../apps/web/tsconfig.json) | Strict TypeScript settings | Build · P1 | Build | Toolchain | WEB T
ACCESS [services/api/access.py](../services/api/access.py) | Local passkey ceremonies and access changes | Identity · P1 | Account changes | Authentication or permission change | API DBX AT
DBX [supabase/migrations/002_access.sql](../supabase/migrations/002_access.sql) | Disposable access and recovery migration | Data · P1 | Local rehearsal | Role or recovery contract | DB ACCESS AT
TEAM [apps/web/src/Access.tsx](../apps/web/src/Access.tsx) | Security, directory and scoped access metrics | Web · P1 | Workspace UX | Identity or metrics change | ACCESS UI U
AT [tests/security/test_access.py](../tests/security/test_access.py) | Provisioning, directory, devices, admission, metrics and optional Chromium regressions | QA · P1 | Handoff | Access lifecycle change | PG DBX ACCESS

## Phase 1 · Step C local compatibility

ID / document | Purpose | Owner · phase | Read before | Update trigger | Related
---|---|---|---|---|---
COMPAT [docs/STEP-C.md](STEP-C.md) | Local runbook, status, acceptance and rollback | Owner · P1 | Compatibility review | Contract or evidence | LOCAL T AD
NET [services/api/managed.py](../services/api/managed.py) | Sandbox quotas, verified TLS, bounded role pools and readiness | API · P1 | Database adapter | Transport change | API D CFG
IDP [services/api/identity.py](../services/api/identity.py) | Provider proof verification and one-use application assertion bridge | Identity · P1 | Upstream integration | Identity proof or policy | F API NET
DDL [supabase/managed/assemble.py](../supabase/managed/assemble.py) | Offline managed migration candidate generator | Data · P1 | Schema change | Reviewed SQL changes | D DB DBX LEAD DATA WORKSPACE
CFG [ops/sandbox.example.toml](../ops/sandbox.example.toml) | Inert settings template without credentials | Operations · P1 | Configuration review | Adapter change | NET O K
PACK [ops/package.py](../ops/package.py) | Offline portable and function review archives, no deployment | Build · P1 | Artifact preparation | Input or release contract | CHECK PY DDL CFG
CT [tests/security/test_compat.py](../tests/security/test_compat.py) | Disposable TLS, identity, quota, lifecycle and restore tests | QA · P1 | Step C rehearsal | Managed contract | NET DDL IDP T
CRM [apps/web/src/Enquiries.tsx](../apps/web/src/Enquiries.tsx) | Authenticated enquiry intake, search and stage review | Web · P1 | CRM change | Scope or journey | TEAM API LEAD
LEAD [supabase/migrations/003_enquiries.sql](../supabase/migrations/003_enquiries.sql) | Local contact and enquiry policies, receipts and history | Data · P1 | CRM schema | Rights or fields | DBX DDL CRM

## Phase 1 · Step G local product

ID / document | Purpose | Owner · phase | Read before | Update trigger | Related
---|---|---|---|---|---
PRODUCT [apps/web/src/Product.tsx](../apps/web/src/Product.tsx) | Contact details, decisions, deal progress and workspace controls | Web · P1 | Product journey | UI or rights change | CRM TEAM ACTIONS
ACTIONS [services/api/product.py](../services/api/product.py) | Validated scoped product routes without operator authority | API · P1 | Product API | Field or authorization change | API DATA AT
DATA [supabase/migrations/004_product.sql](../supabase/migrations/004_product.sql) | Local product, quota, approval and internal journal routines | Data · P1 | Schema work | Data or policy change | D LEAD DDL ACTIONS

## Phase 1 · Step I local interfaces

ID / document | Purpose | Owner · phase | Read before | Update trigger | Related
---|---|---|---|---|---
CONSOLE [apps/web/src/Console.tsx](../apps/web/src/Console.tsx) | Intake dashboard, brand and synthetic developer reviews | UI · P1 | Workspace UI | Reporting or simulation | TEAM ACTIONS WORKSPACE
WORKSPACE [supabase/migrations/005_workspace.sql](../supabase/migrations/005_workspace.sql) | Local reporting, client lifecycle and operator summary | Data · P1 | Schema work | Permission or storage | DATA DDL ACTIONS
TERMINAL [ops/console.py](../ops/console.py) | Peer-only plan review and aggregate reconciliation | Operations · P1 | Operator review | Role or quota | WORKSPACE O T

## Phase 1 · Step K disposable event processing

ID / document | Purpose | Owner · phase | Read before | Update trigger | Related
---|---|---|---|---|---
QUEUE [supabase/migrations/006_events.sql](../supabase/migrations/006_events.sql) | Stage outbox, receipt, leases, projection and review | Data · P1 | Queue change | State or privilege | W D DDL TERMINAL
LOCALWORK [services/workers/local.py](../services/workers/local.py) | Restricted socket-only local consumer | Workers · P1 | Consumer review | Queue contract | W QUEUE PACK
WORKTEST [tests/security/test_events.py](../tests/security/test_events.py) | Isolated worker and interruption tests | QA · P1 | Local worker run | Recovery or retry | QUEUE LOCALWORK T

## Phase 1 · Step N synthetic operator rehearsal

ID / document | Purpose | Owner · phase | Read before | Update trigger | Related
---|---|---|---|---|---
OWNEROPS [supabase/migrations/012_owner_actions.sql](../supabase/migrations/012_owner_actions.sql) | Direct workspace owner operations | Data · P1 | Workspace authority | Delegation policy | REVIEWERS WORKSPACE CT AT
REVIEWERS [supabase/migrations/010_reviewers.sql](../supabase/migrations/010_reviewers.sql) | Assign same-workspace reviewers | Data · P1 | Approval changes | Review policy | RETIRE WORKSPACE CT AT
RETIRE [supabase/migrations/009_key_retirement.sql](../supabase/migrations/009_key_retirement.sql) | Owner removal of revoked keys and retained audit references | Data · P1 | Key retirement | Lifecycle change | D DDL CT WORKSPACE
ACCENT [supabase/migrations/008_profile_color.sql](../supabase/migrations/008_profile_color.sql) | Profile accent format, named or hex | Data · P1 | Workspace appearance | Profile schema | D DDL CT
TICKET [supabase/migrations/011_owner_ticket.sql](../supabase/migrations/011_owner_ticket.sql) | Local owner-ticket gate | Data · P1 | Operator rehearsal | Support authorization | CASEDB CASEAPI
CASEDB [supabase/migrations/007_cases.sql](../supabase/migrations/007_cases.sql) | Socket-only case state, expiry and audit | Data · P1 | Case changes | Role or policy | QUEUE CASEAPI
CASEAPI [ops/cases.py](../ops/cases.py) | Separate operator ASGI boundary | Operations · P1 | Operator verification | Case or identity contract | CASEDB CASEUI
CASEHTML [ops/v25/index.html](../ops/v25/index.html) | Isolated HTML entry | UI · P1 | Operator build | Browser shell | CASEUI PACK
CASEUI [ops/v25/src/main.tsx](../ops/v25/src/main.tsx) | V25 request, review, termination and history | UI · P1 | Operator UI work | Access or presentation | CASEAPI CASECSS
CASECSS [ops/v25/src/style.css](../ops/v25/src/style.css) | Operator layout and accessibility | UI · P1 | Visual checks | Breakpoints or palette | CASEUI
CASEQA [tests/security/test_cases.py](../tests/security/test_cases.py) | Case grant and browser tests | QA · P1 | Rehearsal | Access contract | CASEDB CASEUI PG

## Phase 1 · Step R platform security rehearsal

ID / document | Purpose | Owner · phase | Read before | Update trigger | Related
---|---|---|---|---|---
PLDB [supabase/migrations/013_platform.sql](../supabase/migrations/013_platform.sql) | Socket-only platform identities, grants and audit | Data · P1 | Authority review | Session or role change | PLAPI PLQA
PLAPI [ops/portal_api.py](../ops/portal_api.py) | Independent platform assertion and command boundary | Operations · P1 | Portal work | Identity or action change | PLDB PLUI
PLHTML [ops/portal/index.html](../ops/portal/index.html) | Platform security shell | UI · P1 | Local review | Browser contract | PLUI PLCSS
PLUI [ops/portal/main.js](../ops/portal/main.js) | Session, staff and security history | UI · P1 | Portal changes | Access or interaction | PLAPI PLHTML
PLCSS [ops/portal/style.css](../ops/portal/style.css) | Responsive platform controls | UI · P1 | Browser checks | Layout or themes | PLHTML PLUI
PLQA [tests/security/test_portal.py](../tests/security/test_portal.py) | Synthetic platform and browser checks | QA · P1 | Local rehearsal | Portal change | PLAPI PLDB

## Phase 1 · Step S business administration

ID / document | Purpose | Owner · phase | Read before | Update trigger | Related
---|---|---|---|---|---
BIZDB [supabase/migrations/014_business.sql](../supabase/migrations/014_business.sql) | Isolated service catalog, review and coupon lifecycle | Data · P1 | Commercial design | Scope or pricing change | PLDB PLAPI PLQA
BIZUI [ops/portal/business.js](../ops/portal/business.js) | Workspaces, pricing, discounts, partners and features | UI · P1 | Portal review | Controls or review contract | PLUI PLAPI BIZDB

## Phase 1 · Step T isolated support and recovery

ID / document | Purpose | Owner · phase | Read before | Update trigger | Related
---|---|---|---|---|---
SUPDB [supabase/migrations/015_support.sql](../supabase/migrations/015_support.sql) | Owner tickets, restricted display preview, recovery and review | Data · P1 | Authority review | Support or identity change | BIZDB PLAPI SUPQA
SUPOWNER [ops/owner_support.py](../ops/owner_support.py) | Test-only workspace owner entry point | API · P1 | Local owner rehearsal | Session contract | SUPDB SUPHTML
SUPHTML [ops/owner/index.html](../ops/owner/index.html) | Owner support page | UI · P1 | Workspace tests | Portal layout | SUPCLIENT PLCSS
SUPCLIENT [ops/owner/support.js](../ops/owner/support.js) | Owner tickets, notices and history | UI · P1 | Owner review | Support workflow | SUPOWNER SUPHTML
SUPADMIN [ops/portal/support.js](../ops/portal/support.js) | Access modes, incidents, restoration and review | UI · P1 | Support rehearsal | Scope or mode change | PLAPI SUPDB PLUI
SUPQA [tests/security/test_support.py](../tests/security/test_support.py) | Synthetic support and recovery fixtures and browser checks | QA · P1 | Local verification | Identity or authority change | SUPDB SUPCLIENT SUPADMIN

## Phase 1 · Step U simulated subscription billing

ID / document | Purpose | Owner · phase | Read before | Update trigger | Related
---|---|---|---|---|---
BILLDB [supabase/migrations/016_billing.sql](../supabase/migrations/016_billing.sql) | Local subscription state, meter, invoice and merchant ledger | Data · P1 | Billing review | Pricing or reconciliation changes | BIZDB BILLAPI BILLQA
BILLAPI [ops/sim_billing.py](../ops/sim_billing.py) | Signed local simulation and restricted receipt peer | API · P1 | Payment tests | Event or trust changes | BILLDB PLAPI BIZUI
BILLQA [tests/security/test_billing.py](../tests/security/test_billing.py) | Local subscription and reconciliation checks | QA · P1 | Commercial verification | Billing behavior changes | PLQA BILLAPI BILLDB

## Phase 1 · Step V platform analytics

ID / document | Purpose | Owner · phase | Read before | Update trigger | Related
---|---|---|---|---|---
RPTDB [supabase/migrations/017_reporting.sql](../supabase/migrations/017_reporting.sql) | Local transition history and commercial projection | Data · P1 | Analytics review | Authority or state change | BILLDB RPTAPI
RPTAPI [ops/reporting.py](../ops/reporting.py) | Cohorts, recurring value, reconciliation and estimates | API · P1 | Metric review | Formula or period change | RPTDB BILLQA PLAPI
RPTUI [ops/portal/reporting.js](../ops/portal/reporting.js) | Super Admin analytics, date filters and workspace details | UI · P1 | Dashboard checks | Reporting workflow change | RPTAPI PLUI PLQA

## Phase 1 · Step W integrated Super Admin QA

ID / document | Purpose | Owner · phase | Read before | Update trigger | Related
---|---|---|---|---|---
WINT [supabase/migrations/018_integration.sql](../supabase/migrations/018_integration.sql) | Local subscription revocation, settlement checks and recovery binding | Data · P1 | Cross-package review | Authority, billing or recovery change | SUPDB BILLDB RPTDB SUPQA BILLQA

## Phase 1 · Step Z disposable activation profile

ID / document | Purpose | Owner · phase | Read before | Update trigger | Related
---|---|---|---|---|---
ZDB [supabase/migrations/019_activation.sql](../supabase/migrations/019_activation.sql) | Isolated contract projection, claim and session fences | Data · P1 | Activation rehearsal | Identity, billing, quota or lifecycle | D WINT ZAPI ZQA
ZAPI [ops/activation.py](../ops/activation.py) | Local signed proof boundary and entitlement checks | API · P1 | Synthetic activation | Claim or session policy | ZDB ZUI ZQA
ZUI [ops/owner/activate.html](../ops/owner/activate.html) | Owner entry | UX · P1 | Setup | Onboarding change | ZJS ZCSS ZAPI
ZJS [ops/owner/activate.js](../ops/owner/activate.js) | Review, claim and resume | UX · P1 | Setup | Identity or claim state | ZUI ZQA
ZCSS [ops/owner/activate.css](../ops/owner/activate.css) | Responsive owner entry | UX · P1 | Setup | Layout or contrast change | ZUI ZJS
ZQA [tests/security/test_activation.py](../tests/security/test_activation.py) | Disposable activation integration suite | QA · P1 | Activation review | Binding, policy or UI change | ZDB ZAPI T

## Phase 1 · Step AA work dashboard

ID / document | Purpose | Owner · phase | Read before | Update trigger | Related
---|---|---|---|---|---
AAD [supabase/migrations/020_desk.sql](../supabase/migrations/020_desk.sql) | Scoped queues, access limits and templates | Data · P1 | Local dashboard work | Scope, assignment or policy | ZDB AAF AAT
AAF [ops/desk.py](../ops/desk.py) | Activation-only dashboard operations | API · P1 | Dashboard review | Inputs and permissions | ZAPI AAD AAT
AAU [apps/web/src/Desk.tsx](../apps/web/src/Desk.tsx) | Role-specific follow-ups and configuration | UX · P1 | Workspace review | Dashboard journey | AAF AAC AAT
AAC [apps/web/src/desk.css](../apps/web/src/desk.css) | Responsive dashboard presentation | UX · P1 | Workspace review | Layout and accessibility | AAU
AAT [tests/security/test_desk.py](../tests/security/test_desk.py) | Activated workspace scenarios | QA · P1 | Dashboard acceptance | Scope, workflow or permission | AAD AAF AAU
