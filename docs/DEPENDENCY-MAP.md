# Dependency map and document adoption

Select **all** matching rows, union their [registry IDs](INDEX.md) with the [task route](../agents/workflows/ROUTES.md), then inspect both producers and consumers. This is a proposed dependency map, not evidence of deployed services.

Change | Mandatory reads | Authoritative decision → consumers to reconcile
---|---|---
Sign-in, team or tenant | P F D U K | Verified identity + membership revision → API, RLS, sockets, jobs, tools and support
Dashboard or reporting | U D W L J | Scoped durable receipts → aggregates, search, response clock and exports
Meta and inbox | F W U D L J | Account mapping + inbound time + thread owner → eligibility, composer, jobs, echoes and costs
Campaigns | W M L F J | Consent + approved audience + quote → scheduling, suppression, cap, reconciliation
Contacts and pipeline | D F L U J | Workspace records + assignment → import, search, timeline, stage, export and deletion
AI and RAG | M D L K S | Reviewed source ACL and model policy → ingestion, retrieval, citations, memory and revocation
Flow or MCP | M F W D | Tool contract + live rights + approval → graph version, worker, provider and audit
Voice or booking | M W F L U | Consent + verified account and slot → dial, recording, event, deal, follow-up
Google and social | F W L K | Granted scopes per external identity → refresh, upload, comments, schedule and disconnect
Payment or commerce | W D F O | Verified merchant/order and journal → reservation, settlement, refund, dispute and reports
Domains and branding | U F D X | Verified host and tenant → auth origin, certificates, theme, consent and removal
Operator or incident | O L D K F | Explicit support grant or emergency stop → queue, access, recovery and audit
Schema, storage or files | D F W L O | Data classification, ownership and lifecycle → projections, cache, retention, cleanup and restore
UI and PWA | U X J F SB VI | Typed state and capability → accessibility, local drafts, re-entry and failure behavior
Release or dependency | T S K O AD | Reviewed revision and provenance → environments, observability and rollback

For each changed edge log producer, field/semantic revision, old and new consumers, compatibility window, failure behavior and evidence. Example: changing a message status requires updating provider mapping, stored transitions, websocket schema, bubble display, dashboard and billing classification together. If a required consumer is outside scope, stop at the contract proposal.
