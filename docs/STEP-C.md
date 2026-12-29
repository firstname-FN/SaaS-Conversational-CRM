# Step C · Local hosted-compatibility engineering

**Current revision:** [Step I](PHASE-1.md#step-i-product-gap-closure-and-ui-completion) uses five pinned migrations, fresh managed-v4, ten portable and thirteen function members. Do not compare new builds to the historical hashes or use earlier role assumptions.

**Historical contract:** [Step E](PHASE-1.md#step-e-free-tier-runtime-and-local-remediation) replaces the sandbox pool sizes, shutdown behavior, required bindings and output inventory. The offline commands below also build the disconnected function archive.

**C15 · 2026-12-21 · Local rehearsal only.** This candidate adds a verified TLS transport, provider proof bridge, offline migration assembly and review bundle. No hosted settings, hosted SQL, deployment, external identity, spending or Phase 2 authority. The [Step B assessment](PHASE-1.md#step-b-read-only-infrastructure-assessment) is historical. C14/H14 starting inventory `7863c962652a883bd710c18f664fd7c97e529bacd95421d5f431b3ca45d332ad`, base `81c166b`; review the complete tree, not just the initial commit. [Registry](INDEX.md) · [gates](../agents/02-GATES.md) · [QA](../tests/security/README.md)

## Tested locally

| Check | Result | Limit |
|---|---|---|
| PostgreSQL 17.12, Python 3.12.13, Chromium 158 | 18 executions passed: 3 initial, 3 restored, 12 access/browser. The packaged web files matched the existing local build byte for byte. | 15 distinct methods; simulated authenticator, not physical hardware. |
| Managed compatibility | 12 tests passed, including TLS on both pools, untrusted CA rejection, missing issuer binding, cancellation cleanup, startup refusal, control loss, grant checks, replay denial and six roles in each of two workspaces. | Direct loopback only. Session pooler configuration inspected, not connected. |
| Offline packaging | Node 22.22.3 and npm 10.9.8, strict typecheck and Vite build passed with two nonfatal Lucide directive warnings. Application SHA-256 `1c939a31044857abe74e1bf0aaa4d8bdb8d929a8bbe7643f76f4ddb4f87cb02a`; SQL `a9aa195a86d714845aede58edb6f5853e9ea12951a8334e5466361408ea92a7e`. | Same-toolchain reproducibility only. Compare final manifest inventory to the governance output, not the historical C14 input. |

## Reproduce offline

Use a clean unprivileged Linux environment with the [reviewed toolchain](PHASE-1.md#reproduce-in-a-disposable-sandbox), preinstalled hash-locked Python wheels, approved OpenSSL CLI, PostgreSQL 17 binaries, Node 22 and the audited npm cache. No external database arguments or provider values. Keep all output outside this repository. Set `PY` to the isolated Python 3.12 interpreter, `PG_BIN` to the directory of the three reviewed PostgreSQL executables and `TOOL_DIR` to the [browser fixture directory](PHASE-1.md#local-remediation-c11). From the repository root:

```sh
set -eu
python3 -I -B governance/check.py --base HEAD --json
python3 -I -B governance/test_check.py
work=$(mktemp -d)
python3 -I -B ops/package.py "$work/first"
python3 -I -B ops/package.py "$work/repeat"
diff -rq "$work/first" "$work/repeat"
# Inspect the ten expected portable archive members and manifest before extracting this local build.
tar -tf "$work/first/application.tar"
mkdir "$work/check"
tar -xf "$work/first/application.tar" -C "$work/check"
"$PY" -B tests/security/run_local.py "$PG_BIN" --browser "$TOOL_DIR" "$work/check/web"
"$PY" -B tests/security/test_compat.py "$PG_BIN"
```

**Build outputs.** [Packager](../ops/package.py) checks the inventory before and after assembly, builds only the named web inputs with offline npm and lifecycle scripts disabled, then writes a deterministic, unsigned tar of three web assets plus six API modules and the hashed requirements lock. The SQL candidate and inert settings template are separate files, never served by the static root. The JSON manifest records the input snapshot, SHA-256 member and artifact hashes, revision and `release_authorized: false`. It does not include dependencies, attestations, signing keys or approval. Discard partial output on failure. Do not publish this archive, supply credentials to builds or expose the parent directory. Only `web/` is public content. Retain reviewed digests in independent restricted storage before any future promotion.

## Deployment template · design only

Fill in only after separate authorization. This is a review form, not a platform configuration. The placeholder settings in `ops/sandbox.example.toml` cannot enable a deployment.

| Field | Required value before routing |
|---|---|
| Target and release | Named isolated sandbox, approved region, owner, expiry, cost ceiling and independently signed SHA-256 inventory. Runtime and dependency image digest pending. |
| Ingress | One canonical HTTPS origin, exact host preserved. Route `/api/` before static content to a private persistent ASGI process. Disable private caching, request-body logging and untrusted forwarding headers. Serve only `web/` for static assets. |
| Runtime | Factory `foundation.create` with explicit managed trust, lifespan enabled and no privileged fallback. Provide separate workload bindings at runtime, not through client variables. Operator wrapper and live integrations not supplied. |
| Admission | Require schema `managed-v1`, mandatory controls and readiness 200 before serving. Remove from rotation on failure. Verify through an independent same-origin smoke test. Liveness alone must not route traffic. |
| Replacement | Cap old plus new processes to the reviewed budget. Remove ingress, finish in-flight work, then allow up to five seconds per pool to drain. Record compatible previous artifact and tested recovery point before any rollout. |

## Contracts and evidence boundaries

**Transport · REQ-TEN-001 / SC02.** Default `foundation:app` remains an unconfigured shell. The existing local `Trust` factory still uses private Unix sockets. [ManagedTrust](../services/api/managed.py) is a separate, explicit input to [create](../services/api/foundation.py); it is never selected based on ambient URLs. [Settings template](../ops/sandbox.example.toml) is parsed by `Settings.load(path)` and intentionally cannot connect. Production, unknown keys, transaction mode, mixed suffixes and client-budget overflow are rejected. The client budget must cover `2 × pool_max × peak_processes` including rollout overlap, after reserving operational capacity. It is a configuration check, not fleet enforcement.

A future approved composition must supply an absolute CA path, application verification key, asynchronous per-role secret binding and mandatory control check. TLS requires hostname validation, explicit trust anchors and TLS 1.2 or higher. Direct and session naming are distinct. Both roles use separate bounded pools with statement caching disabled. Startup requires the expected effective role, basic permission separation, forced profile RLS and `managed-v1`; either missing binding or a failed control prevents startup. Exit drains both pools. Transaction-local session lookup, membership, version checks and audit stay in the original API. No automatic write retries. Real pooler suffix syntax, server settings, CA lifecycle, peak capacity, failover and production controls remain unverified.

**Migration · REQ-TEN-001 / REQ-OPS-001.** [Generator](../supabase/managed/assemble.py) has no connection or execution path. It checks both source hashes before combining only the reviewed application bodies into a single transaction. Review changes to [001](../supabase/migrations/001_foundation.sql) or [002](../supabase/migrations/002_access.sql) before repinning; never update hashes just to pass. It omits local account creation, public-schema changes and global default privilege changes. It requires PostgreSQL 17, a dedicated `of_guard` non-login owner with temporary database CREATE rights, a non-runtime operator permitted to assume that role, and two pre-bound NOINHERIT logins `of_api` and `of_identity`. Require clean dedicated roles, reviewed privileges, no role inheritance chains and unused `private` and `crm` namespaces. Default function access is revoked within the new schemas before commit. No provider-owned objects are altered. Stop on conflicts; do not adopt an existing namespace. This is a **fresh-install candidate**, not an upgrade, Supabase CLI migration or permission to apply it.

**Identity · REQ-AUTH-001 / SC01.** [IdentityBridge](../services/api/identity.py) is a server-side component, not an HTTP token exchange endpoint. A trusted upstream operator must supply a pinned ES256 P-256 key set, dedicated application signing key and live authorization resolver. Verify the configured `/auth/v1` issuer, authenticated audience and role, non-anonymous subject, session UUID, AAL2 and a TOTP event less than two minutes old. A refreshed `iat` is not a second-factor event. Only this input profile is supported. Unknown and retired keys fail closed; no network discovery. A provider assertion does not supply CRM rights.

The resolver must independently confirm session and account status, verified email, revocation, canonical subject mapping, exact workspace, intent, expiry and stable single-use operation UUID. Do not allocate a new operation merely because a request was retried. Provision requires an explicit creation grant; join requires a matching invitation. The signer produces an EdDSA assertion bound to one of the [three existing purposes](PHASE-1.md#identity-provider-contract), with expiry bounded by the proof, MFA time and grant. Database exchange consumes the operation within the same transaction. There is **no live resolver, OAuth callback, provider enrollment, secret broker or deployed signing service** here. Real credential custody, rotation, phishing-resistant step-up for privileged operations and provider revocation propagation require separate review. No support or automated recovery.

**Health · REQ-OPS-001.** GET `/api/health/live` reports process response only (200). GET `/api/health/ready` reports a boolean only (200 or 503), no identifiers, error detail or private records. No body required; query parameters rejected; same API origin/host and request budget as applicable, no-store responses and route/status diagnostics. Readiness requires a running configured lifespan and bounded role probes; managed mode additionally checks revision and the injected control check. The public preview correctly stays **not ready**. `/api/status` remains the configuration hint, not a readiness probe. A readiness response is not traffic enforcement. Gate traffic at ingress, reserve and bound probe capacity, and separately verify dependency failure handling before deployment.

## Rehearsal and rollback

The original runner stays socket-only. The separate [compatibility suite](../tests/security/test_compat.py) creates a fresh private directory and independent cluster with a loopback-only ephemeral TLS port, transient self-signed test certificates and two synthetic SCRAM bindings. Private peer-authenticated setup provisions fixtures. The migration runs as a non-superuser, rehearses rollback, installs, refuses namespace collision, and relinquishes temporary setup grants. The suite uses no external server, real user or hosted identity. Run it only in an isolated environment with loopback permitted. Standard unittest discovery is not a substitute for its standalone command. Stop on any skip, timeout, unmatched digest or unverified target.

On local failure, halt the rehearsal, discard only disposable outputs and keep the unconfigured preview. No destructive down script: transactional rollback covers **pre-commit** only. After commit, use a prior compatible build or an independently restored, isolated recovery point; quarantine sessions, reconcile access, audit, deletion and holds, verify keys and require independent reopening. Follow the [operational checklist](PHASE-1.md#migration-and-operational-acceptance-checklist).

## Independent acceptance checklist

Record reviewer, exact tree and package hashes, test environment, expected and observed results, UTC time, restricted evidence reference and return/accept decision. The author cannot sign off. Unchecked means pending.

- [ ] Inspect seven newly registered paths, guard changes, preserved ledger prefixes, full source diff, release provenance, licenses, SBOM and signed build process. Compare two independent offline packages.
- [ ] Confirm private escalation and operator boundaries. Reconcile effective grants, existing objects, pooler behavior, limits and migration permissions against redacted provider evidence. Confirm no target conflict or public schema exposure.
- [ ] Review the actual upstream claim model, key custody, trusted resolver, one-use operations, enrollment, offboarding, physical passkeys, callback and fresh verification. Repeat two-tenant, six-role tests on an approved representative isolated target.
- [ ] Complete manual QA08 including native zoom, screen readers, physical devices and multiple engines. Verify signed builds, readiness-driven routing, capacity, cancellation, alerts, key service and isolated recovery against agreed QA15 objectives.
- [ ] Approve region, processor/privacy terms, retention and deletion, commercial eligibility, monitoring and hard spend limits. Reconcile [open decisions](KNOWN-ISSUES.md) and [controls](security/CONTROL-REGISTER.md). Require a new target-specific grant before live access, any write or deployment. GATE-19 pending, GATE-20 not authorized. Phase 2 locked.
