# Screen and journey inventory · design only

Links open the corresponding [atlas](design/OmniFlow.html) frames. F IDs are [features](FEATURE-REGISTRY.md), not external hardening IDs. Use the role constraints in [P](PLAN.md), the evidence conditions in [E](security/REFERENCE-REVIEW.md) and the [web contract](../apps/web/README.md). A visible button is not permission.

Frame / feature | Actor and transition | Stop, failure or recovery state
---|---|---
[Workspace](design/OmniFlow.html#shell) F02 | Member selects authorized queue → thread → inspector | Restore focus and queue position; no old workspace data after switch
[Onboarding](design/OmniFlow.html#onboard) F00 | Owner verifies identity → selects workspace → connects | Recovery without account enumeration; no premature invitations
[Signup](design/OmniFlow.html#signup) F02 | Owner checks eligibility → provider grant → verified account | Cancellation preserves previous link; history off absent consent
[Dashboard](design/OmniFlow.html#dashboard) F01 | Owner filters → inspects source → opens queue | Missing data unavailable; no fabricated KPI
[Inbox](design/OmniFlow.html#inbox) F02 | Assigned teammate requests takeover → waits → drafts | Lock send while pending, show collision and in-flight status
[Expiry](design/OmniFlow.html#expiry) F02 | Agent checks window → selects approved template → fills fields | Preserve draft; unavailable template blocks free-form fallback
[Approval](design/OmniFlow.html#approval) F02/F10 | Reviewer checks account, recipient, payload, schedule and cost → approves once | Edit or expiry invalidates; decline means no effect
[CRM](design/OmniFlow.html#crm) F03 | Sales finds contact → inspects enquiry → moves stage | Menu alternative to drag; preserve position on conflict
[Visit](design/OmniFlow.html#visit) F03 | Sales checks slot and zone → reviews invitation → verifies booking | Conflicting slot offers alternatives; unknown result waits
[AI](design/OmniFlow.html#ai) F04 | Supervisor approves sources → reviews cited draft | Missing evidence routes to human; review is not takeover
[Voice](design/OmniFlow.html#voice) F04 | Authorized caller checks permission → approves capped call → inspects receipt | Missing permission blocks; missing artifact never redials
[Flow](design/OmniFlow.html#flow) F05 | Builder connects typed steps → dry run → version review | Invalid graph blocked; list alternative to canvas
[Broadcast](design/OmniFlow.html#broadcast) F10 | Marketer freezes recipients → previews quote → dual review | Remove opt-outs, pause on cap; added recipients require review
[Social](design/OmniFlow.html#social) F06 | Editor selects channel → drafts → reviews scheduled publication | Reconcile interrupted upload; ads stay paused until activation
[Commerce](design/OmniFlow.html#shop) F07 | Authorized operator verifies item → reviews link → opens order | Browser return pending until verified settlement
[Keys](design/OmniFlow.html#keys) F08 | Delegate chooses scope and expiry → step-up → rotation/revocation | Reveal only through trusted interface, no URL credentials
[OAuth](design/OmniFlow.html#oauth) F08/F09 | Admin checks origin and purpose → grants → reviews result | Partial grant disables missing actions only
[Settings](design/OmniFlow.html#settings) F09 | Owner previews brand → proves DNS → verifies TLS | Retain default domain until ready; roll back on lost proof
[Billing](design/OmniFlow.html#money) F11 | Owner inspects reserve → confirms top-up → sees settled receipt | Pending or disputed funds unavailable; cap unchanged
[Security](design/OmniFlow.html#security) F00/F09 | Member enrolls factor → manages sessions → reviews audit | Recovery requires equivalent proof; withdrawal stops pending marketing
[Operator](design/OmniFlow.html#admin) F12 | Operator opens case → dual review → timed support | Expiry ends access; no standing data rights
[App review](design/OmniFlow.html#review) F02 | Authorized reviewer follows isolated asset → receipt → disconnect | Demonstrate decline and deletion with no review bypass
[Mobile](design/OmniFlow.html#mobile) and [Compose](design/OmniFlow.html#quick) F13 | Member reauthenticates → selects destination → drafts | Static shell offline, no automatic send
[Exceptions](design/OmniFlow.html#states) all | Identify empty, loading, restricted, conflicting, uncertain or paused state | Explain next safe action, preserve authorized context, never claim false success

For every changed journey include long labels, missing data, permission loss mid-task, keyboard focus, non-drag operation, mobile re-entry, reduced motion, light/dark/brand contrast, error announcement and cancellation. Record manual review and unresolved barriers. These states are requirements, not verified UI behavior.

## Visual handoff · proposed studies

Open the [32-screen scope board](design/Scope-Board.html) or the [single WebP billboard](design/Overview.webp). For targeted lookup read [SCREENS.csv](design/SCREENS.csv) first rather than processing embedded image data. Match the `atlas` fragment above or filter `feature`, then inspect the `webp` path relative to `docs/design/`. `related_requirement` is a constraint to consult, not a claim of complete coverage. V IDs identify illustrations, not decisions. Never treat a visible capability as a grant. Phase indicates earliest design slice, not availability of all example data, controls or integrations.

- Workspace: V01–05, V26. WhatsApp desktop → tablet → mobile: V06–10. Mobile compose and offline recovery: V31–32. Approval and campaigns: V28, V11.
- API and webhook tabs → drawers: V12–15. Meta onboarding, review and ads: V16, V27, V20. Google consent, YouTube and Calendar: V17–19, V29. Only Meta and Google are depicted as external channel providers.
- AI review, flow, orders, wallet, separate operator console and voice consent: V21–25, V30. These are independent examples, not a shared active session.

When changing a design, reconcile the atlas, row, WebP, embedded preview, billboard and registry. Preserve IDs; keep synthetic examples offline. No implementation or device validation is implied.
