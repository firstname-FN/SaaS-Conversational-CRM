# OmniFlow Sovereign CRM · product baseline

**Proposed product contract.** Consolidates the earlier master blueprint, local corrections and [reference decisions](security/REFERENCE-REVIEW.md). It is not scope approval. The [feature register](FEATURE-REGISTRY.md) defines phase slices, [requirements](REQUIREMENT-TRACEABILITY.md) define observable outcomes and [plan](PLAN.md) governs roles and sequencing.

## Users and boundaries

The product helps teams turn authorized customer conversations into accountable follow-up without losing ownership, consent or financial records. Platform operators govern subscriptions, health, partner metrics and support through a separate plane. Agencies provision branded workspaces without inheriting access to child records. Individual users receive explicit memberships. The six proposed workspace roles are workspace_owner, admin, supervisor, sales_agent, content_manager and readonly. Consult P for their exact proposed minimum rights. A role is not a subscription, a subscription is not consent, and an AI assistant is not a human approver.

## Core customer journey

1. Owner establishes identity, workspace and team. Verified domains and branding never replace trusted identity or provider consent. Connections require account ownership and granted scopes.
2. Receive an eligible enquiry, preserve its original intent, resolve the contact within the workspace and assign to a visible queue. A repeat buyer can have several enquiries. Connect the contact, channel account, thread and opportunity without merging distinct events.
3. A permitted teammate inspects history and current owner. Human takeover suspends automation durably. Recheck window, sender, purpose and cost at dispatch. Show pending, failed and confirmed outcomes separately.
4. Sales qualifies the opportunity. A slot suggestion is not a booked visit. Calendar confirmation, CRM stage transition and customer notification are separate effects with separate receipts. Site visits illustrate one vertical, not a universal CRM stage.
5. Optional specialist assistance drafts from permitted evidence. Automation can organize tasks but never override an approval, opt-out, tenant limit or takeover. Marketing and paid operations require separately reviewed intent and budget.
6. Operators reconcile provider outcomes, charges and disputes. Users can inspect access, revoke integrations and exercise privacy rights. Recovery must restore restrictions before any pending work resumes.

## User experience and measures

Executive dashboard by default; customizable two-level navigation across nine modules. Broadcast is an extension; platform administration is separate. Narrow screens prioritize Inbox, Deals, AI Alerts and Quick Compose as a draft destination. Keep non-AI paths usable. The [journey inventory](SCREEN-AND-JOURNEY-INVENTORY.md) specifies transitions, including missing-data and disconnected states.

Measure unassigned queue age, first real response, duplicate outcomes, successful handoffs, verified bookings, cost variance and accessibility barriers. Define denominators and event sources before reporting. Show unavailable rather than zero when data is missing. No performance or approval guarantees.

## Out of scope by default

No unofficial channels, scraping, silent model learning, self-authorized effects, general-purpose credential sharing, production fixtures, implied cross-tenant access, automatic offline dispatch or customer-facing n8n CE workflow hosting. Public lead funnels, persistent private offline storage and industry-specific automation require separate decisions. Commercial prices, provider availability and legal applicability must be reconfirmed, not copied from reference material.
