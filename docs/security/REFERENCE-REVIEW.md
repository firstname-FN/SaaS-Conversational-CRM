# Realtor Estates → OmniFlow: what belongs here?

**21 December 2026 · Documentation comparison only · No controls verified at runtime**

Keep the Google blueprint’s product scope and OmniFlow’s stricter approval policy. Adopt the reference’s evidence labels, secret-handling discipline and versioned AI review process. Do not import its deployment targets, automatic writes, industry defaults or reported pass results. The highest-priority additions are agent work boundaries and secret handling **before Phase 1**, not a new runtime service.

## Scope and evidence

Compared the previously reviewed Google Doc (OmniFlow Sovereign CRM master blueprint, particularly §§1–4 and the backend/worker examples) using the [phase plan](../PLAN.md), [22 open design blockers](BLOCKERS.md) and [registry](../INDEX.md). This is not a fresh comparison against subsequent Drive revisions. B01–B22 below refer to the numbered rows in that register; external F and G IDs are separate. The original blueprint is product intent, not proof of implementation.

Pinned [Realtor Estates snapshot](https://github.com/Sushil-B2/Realtor-Estates/tree/d24c4e986b5b619a3656d7c016a2e5079156d74f) from the supplied branch. Read 06, 47 and 51; reviewed selected sections of 05 and the agents library, including the G01–G12 summary. No source-code assessment, running external scripts, validation of vendor claims or reproduction of reported results. “Shipped” and “10/10” are external authors’ statements, not evidence for this project.

Reference | Google blueprint → earlier local output | Inclusion decision
---|---|---
[agents/](https://github.com/Sushil-B2/Realtor-Estates/tree/d24c4e986b5b619a3656d7c016a2e5079156d74f/agents) · vision map lines 123–135, modernization §§12–14, screen inventory §3, design patterns §4 | Broad build mandate → AGENTS + registry + offline atlas already distinguish plans from releases | **Adopt now:** explicit work card, claim labels, one writer and independent reviewer. Use G checks below; do not create a competing document hierarchy.
[05 · Technology](https://github.com/Sushil-B2/Realtor-Estates/blob/d24c4e986b5b619a3656d7c016a2e5079156d74f/docs/05-TECH-SPEC-2026-2031.md) §§3–5, 9, 11, App. C | Managed Postgres, API, workers, vault → D/F/W/T already cover service boundaries | **Adapt:** control-to-evidence record and AI inventory. Do not transplant its single-process deployment, release dates, database version, phase numbers or forecasts.
[06 · AI workforce](https://github.com/Sushil-B2/Realtor-Estates/blob/d24c4e986b5b619a3656d7c016a2e5079156d74f/docs/06-AI-AGENT-SPEC.md) §§1–11 | Multi-agent routing, RAG and MCP → M requires human-approved effects | **Adapt P3:** narrow roles, versioned skills and evaluation. Reject automatic writes and approval exceptions. Voice remains P4.
[47 · Hardening](https://github.com/Sushil-B2/Realtor-Estates/blob/d24c4e986b5b619a3656d7c016a2e5079156d74f/docs/47-ZERO-TRUST-SECURITY-HARDENING-F01-F10.md) | Blueprint examples → open B register | **Map individually** below. No imported self-test endpoint, findings count or severity ratings.
[51 · Secret handling](https://github.com/Sushil-B2/Realtor-Estates/blob/d24c4e986b5b619a3656d7c016a2e5079156d74f/docs/51-ZERO-SECRET-LEAKAGE-PLAYBOOK.md) | Vault/BYOK → D covers storage; earlier instructions were less specific about agent outputs and packaging | **Adopt now:** [handling contract](SECRET-HANDLING.md). Never use the other project’s deployment identifier, scripts or secrets. Agent instructions are not access controls.

## F-01 through F-10 · requirement comparison

“Keep” means the earlier local design already addresses the objective, not that it works in production. “Adapt” identifies additional criteria. “Conditional” requires a feature decision. Owner letters resolve through the registry.

47 ID | Disposition / phase / owner | Local requirement and future evidence
---|---|---
F-01 | Keep · P1 D · B04–07 | Retain KMS envelope encryption and request-scoped reads. Do not substitute a shared application root or optional isolation flag. Prove pool reuse, process restart and rotation preserve separation; no process-wide tenant collection.
F-02 | Keep · P1 F · B19 | One approved outbound broker for AI gateways, media and imports. Reject redirects by default. Where a provider requires a signed download redirect, separately authorize the destination without forwarding original credentials. Demonstrate destination policy and bounded streaming.
F-03 | Adapt · P1 W · B12/14 | Missing verifier means no processing. Use provider-specific authenticated freshness where available; custom contracts must authenticate time and event identity. A fixed ten-minute cache cannot replace durable business idempotency. Show duplicate delivery returns the appropriate provider acknowledgment after commit, without a second effect.
F-04 | Adapt · P1 F/W · B18/22 | Budget header/body time, concurrency and queue depth separately for browser, verified webhook and streaming traffic. Demonstrate bounded saturation, explicit retry guidance and preserved receipts. Never coalesce distinct customer enquiries as page views.
F-05 | Adapt · P3 M/U · B15/20 | Minimize and redact identifiers before inference. Render model responses as inert content without automatic external image fetches. Prove synthetic restricted fields stay out of provider payloads and previews make no remote requests. Prompt labels are not authorization.
F-06 | Conditional · P2 F/L | Public lead forms are not a committed new module. If approved, require accessible submission, deliberate purpose choice, server-verified form context, independent abuse limits and a receipt. Form authenticity is not marketing consent. Demonstrate unchecked consent creates no marketing permission.
F-07 | Conditional · P1 D/L · B06 | Only if exact-match encrypted lookup is justified: separate tenant- and purpose-bound keyed indexes from encryption keys. Document normalization and equality leakage, limit access, version and retire old indexes after migration. Prove equivalent contacts in separate tenants remain unrelated. Never deduplicate events by contact identity.
F-08 | Adapt · P1 F · B19 | Keep quarantine and isolated content disarm. Bound aggregate expanded size, pages, pixels and processing time, not just individual streams. Unknown or incomplete scan stays private. Require promotion receipt before preview, OCR or RAG.
F-09 | Adapt · P1 U/F · B18 | Deny framing for identity, MFA, consent, billing, approvals and support. Only separately approved non-sensitive previews may allow exact HTTPS parents. Verify effective browser response policy including errors. No wildcard trust for custom domains.
F-10 | Keep · P1 T | Review direct and transitive dependencies, install behavior, build tools and artifact provenance across Python and web. Require reproducible frozen install and matching release inventory; exact npm versions alone are insufficient.

## Where the reference changes the product decision

- **Authority (06 §§3–4):** the table allows automatic writes and conditional outbound approval, while the diagram routes outbound to review. OmniFlow chooses the safer intersection: only approved scoped reads and non-mutating checks can be automatic. Compliance passing makes an action eligible for review, not authorized. A voice qualification may propose a visit, never book or send on its own. See [M](../../services/agents/README.md).
- **Distinct records (05 §3.3 vs G01):** the same contact can request two properties. Contact matching, event deduplication and outgoing intent IDs are different operations. One buyer, two unique enquiries and a delivery retry must yield one authorized contact association, two enquiries and no duplicate effect.
- **Data lifecycle (05 §§4.2, 9; 06 §6):** never destroy a shared tenant key to erase one person. Verify removal of that person’s derivatives independently of other records, backups and justified holds. Do not import blanket seven-year evidence or twelve-month recording retention, fixed calling windows, discount authority or generic legal claims. Follow [L](PRIVACY.md) and [O](../../ops/README.md); an initial notice without delay must not wait for a later detailed reporting deadline.
- **Recovery (05 §9.3):** hourly backup intervals alone do not establish our proposed 15-minute RPO. Require measured recovery including logs, object versions, credentials and pending effects. An unavailable model can offer a manual draft, never trigger automatic fallback delivery.
- **Roadmap (05 §§10–11):** vendor dates, prices, named models and future protocols remain unverified. Record owner, adoption trigger, compatibility evidence, rollback and retirement date before changing any dependency. No external phase numbering overrides P1 → P2 → P3 → P4.

## G01–G12 · transfer to the existing design atlas

These are proposed acceptance conditions, not observed OmniFlow defects. [External design conditions](https://github.com/Sushil-B2/Realtor-Estates/blob/d24c4e986b5b619a3656d7c016a2e5079156d74f/agents/design-references/02-patterns-and-screen-specs.md#L43-L63) → [local offline atlas](../design/OmniFlow.html). No new screen or provider integration authorized.

IDs | Atlas anchors / owner | Future acceptance decision
---|---|---
G01, G04 | crm, visit · D/W | Preserve separate requests and full structured fields. Reject excessive length visibly before save; no silent truncation.
G02, G05 | inbox, dashboard · U/W | Every enquiry has an owner or named unassigned queue. Disconnected means “Not sent”; queued, simulated or failed work cannot stop the real-response clock. No simulator in production. Decide which provider receipt counts before publishing SLA metrics.
G03, G07 | mobile, states · U | Offline writes stay out of scope. Preserve an authorized in-memory draft on recoverable failure; no persistent private cache by default. Refresh, new tab and expired sessions require fresh access checks and a safe return path.
G06 | crm · F/D | Search the authorized dataset, not just the loaded page. Verify a permitted result beyond row 200 and ensure counts exclude inaccessible records. Label approximate totals.
G08, G10 | security, approval · L/M | Consent starts unchecked, versioned and purpose-specific. No override role implied by a plan, owner or operator. Neither approval nor a privileged role cancels suppression.
G09, G11, G12 | visit, approval · W/U | Store instant plus named timezone. Proposed → pending → confirmed only on verified booking; cancellation and reschedule require explicit receipts. Show equivalent buyer and agent times. Notification delivery is separate from the booking.

## Recommended handoff

1. **Before P1:** assign real reviewers and a private incident channel. Confirm identity architecture, resource boundaries, evidence storage, retention and capability matrix. Use [T](../../tests/security/README.md) for proof; missing evidence remains blocked.
2. **Before P2:** settle the first-response definition, public form scope, approved consent copy and contact/enquiry semantics. Rehearse the G decisions with synthetic records only after authorization.
3. **Before P3/P4:** approve the model inventory, skill promotion thresholds and rollback owner, then channel-specific legal and provider rules. No tenant data pooling, self-promotion or authority expansion.

The 22 original blocker IDs remain open and unchanged. This comparison supplements their acceptance criteria without treating ten external controls or twelve UX conditions as additional confirmed defects.
