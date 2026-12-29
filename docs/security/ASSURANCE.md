# S · Threat model and control crosswalk

Assume a fallible operator, malicious input, compromised dependency, stale permission, provider outage and unreliable model. Protect tenant confidentiality, authorized action, funds, availability and reconstructable history. Use [registry IDs](../INDEX.md) below; each owner's proof is mandatory. Never treat a checklist as certification.

Boundary / harm | Prevent | Detect → contain | Proof
---|---|---|---
Public edge → account / automation abuse | MFA, quotas, verified recovery | Login and OTP anomalies → throttle and suspend | F
Agency → workspace / disclosure | Live grants, RLS, scoped storage | Denials and export volume → isolate account | D U
File or provider → parser / malware | Quarantine, no-network isolation | Scan backlog → stop promotion | F O
Webhook → worker / lost or duplicated effects | Verified durable receipts | Queue age and unmatched receipts → park and reconcile | W
Model → tools / unauthorized action | Scoped proposals, human approval | Policy mismatch → pause automation | M
Checkout → wallet / balance drift | Verified settlement, balanced journal | Daily variance → freeze and reconcile | W O
Dependency → release / artifact integrity | Frozen graph and isolated build | Provenance mismatch → reject artifact | T
Support → customer / insider misuse | Just-in-time dual grant, expiry | Independent access audit → revoke | D O
Backup → service / stale permission | Isolated recovery | Restore discrepancy → keep closed | L O

## Verification targets

[ASVS 5.0.0 pinned edition](https://github.com/OWASP/ASVS/tree/v5.0.0_release/5.0/en): minimum applicable L2, L3 target for identity, tenant separation, vault, privileged operations and funds. Chapter routing below is not the requirement-level assessment. Before release record every applicable versioned requirement ID, level, owner, evidence, reviewer, result and justified exclusions.

Chapters | Evidence route
---|---
V1 Encoding and Sanitization · V2 Validation and Business Logic | F input/output and W transition proof
V3 Web Frontend Security · V4 API and Web Service · V5 File Handling | U browser, F inventory and quarantine
V6 Authentication · V7 Session Management · V8 Authorization | F identity, D matrix and U revocation
V9 Self-contained Tokens · V10 OAuth and OIDC | F issuer and partial grants, M resource consent
V11 Cryptography · V12 Secure Communication | D rotation and F verified endpoints
V13 Configuration · V14 Data Protection | T deployment review, L lifecycle
V15 Secure Coding and Architecture · V16 Security Logging and Error Handling | B closure, T review, O evidence and F fallback
V17 WebRTC | If browser calling: require authenticated signaling, room membership, media encryption, expiring relay access, microphone permission and teardown proof; otherwise document exclusion

[CASA](https://appdefensealliance.dev/casa/casa-tiering): keep a separate assessor-issued edition, tier and requirement matrix. Blueprint v2.1.1 / ASVS 4.x assumptions require reconfirmation; never transpose V numbers. Link consent demo, data flow, scope justification, policies, remediation, retest, assessor acceptance and renewal date. Missing assessment where required blocks access.

[Web 2025](https://owasp.org/Top10/2025/) A01 D/F, A02 F/T, A03 T, A04 D, A05 F, A06 B/S, A07 F, A08 W/T, A09 O, A10 F/O. [API 2023](https://owasp.org/API-Security/editions/2023/en/0x11-t10/) API1/3/5 D, API2 F, API4/6 W/F, API7 F, API8/9 T/F, API10 W/F.

[LLM 2026](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10) planning map: 01 untrusted context M1; 02 disclosure L/D; 03 agency M3–4; 04 supply T; 05 poisoning M2; 06 consumption M3; 07 accuracy M2; 08 hidden context M1; 09 retrieval M2; 10 output F/M3. [Agentic 2026](https://genai.owasp.org/) ASI01 goal M1, 02 tools M6, 03 privilege D/M3, 04 supply T, 05 execution M5, 06 memory M2, 07 delegation M3, 08 cascades M3–5, 09 trust M4, 10 rogue behavior M4/O. Confirm taxonomy releases at assessment.

[MCP guidance](https://cheatsheetseries.owasp.org/cheatsheets/MCP_Security_Cheat_Sheet.html) thematic mapping, not beta IDs: credentials and scope F/D; tool integrity and context M1/6; invocation and consent M3/4; execution and dependencies M5/T; transport F/M6; telemetry O. Require evidence for each client and server version.
