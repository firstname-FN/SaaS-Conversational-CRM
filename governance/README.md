# Stage 0D · repository governance

**Current scope:** the [local Phase 1 grant](../docs/PHASE-1.md) supersedes the original governance-only lock. Preserve the 0D baseline and C06/H06 through C25/H25 and the C27/H27, C29/H29, C30/H30, C31/H31, C35/H35, C36/H36, C37/H37, C38/H38, C39/H39, C40/H40, C43/H43 and C44/H44 input registered checkpoints. The owner reviews independently; no approval is inferred by the checker. Read the [mandates](../docs/ARCHITECTURE-DECISIONS.md), [startup](../agents/00-START-HERE.md), [handling rules](../docs/security/SECRET-HANDLING.md) and [gates](../agents/02-GATES.md). Routes T02 and T12; A2/A4. The maintainer owns policy; QA and an independent human reviewer must verify the exact snapshot. No model can supply its own approval.

## Start and handoff

Use trusted local tooling only. Inspect policy, workflow and checker changes before running them. From the repository root with Git and Python 3.11+ (standard library only):

```sh
python3 -I -B governance/check.py --base HEAD
python3 -I -B governance/test_check.py
python3 -I -B governance/check.py --base HEAD --json
```

- Exit 0 means the selected mechanical checks passed, **not** that any manual gate passed. Any other exit blocks this handoff as accepted. Record the aggregate snapshot identifier, command, base revision, date, task, authority, changed paths, limitations and reviewer in the [work packet](../agents/templates/WORK-PACKET.md). Never publish candidate content, secret fingerprints or restricted evidence. Recheck after any edit.
- For a candidate already staged under separate Git authority, run `governance/pre-commit` directly. The [hook](pre-commit) checks the exact staged bytes and modes against the complete worktree, then runs the tests. Partial staging intentionally fails. Existing Git hooks are not replaced, enabled or bypassed. No staging, commit or push is performed by any command above.
- For an already committed change, replace HEAD with the full trusted **pre-change** commit ID. HEAD is appropriate only for checking pending edits. Without `--base`, only the frozen ledger checkpoints and paired format are enforced, not later Git history.

## What is enforced

| Boundary | Evidence and stop rule |
|---|---|
| GATE-03 | [Baseline](baseline.json) captures 71 original paths and file digests, including documents absent from the initial README-only commit. The successor permits the six governance additions, 86 named local Phase 1 files (including seven Step AH, five Step AA, six Step Z, one Step W, three Step V, three Step U, six Step T, two Step S, six Step R, five Step P, six Step N, one Step L, three Step K, three Step I, four access-continuation, three Step G, two Step F and seven [Step C](../docs/STEP-C.md) paths) and explicit documentation paths. The workflow, hook and governance regression suite are pinned to the 0D snapshot. Reject missing or extra files (including ignored files), links, non-regular files, unexpected modes, oversized inputs and protected content drift. Keep temporary output outside the tree. |
| GATE-06 (partial) | Reject private-key headers, long literal bearer headers and password-bearing PostgreSQL/Redis URLs in text without printing a match. Not comprehensive detection. Stop for private review; never paste suspected material into a work packet. |
| GATE-10 / 17 | Registry IDs and paths must be unique and complete. Check the project's inline Markdown links, simple heading anchors, HTML IDs, atlas, CSV, image bytes, feature and requirement references, gate, route and blocker inventory. Not a general Markdown parser, browser test or online URL monitor. |
| GATE-11 | [Rejection tests](test_check.py) use isolated synthetic mutations; real ledgers are never changed. |
| GATE-18 | Preserve exact ledger checkpoints and trusted Git prefixes. Require dated sequential C/H entries, nonempty bodies, matching dates and a new pair for changes against an established Git baseline. A correction is a new entry. |
| GATE-19 / 20 | Output stays pending / not authorized. No flag to grant approval, release, deploy or unlock a phase. Missing independent review blocks acceptance even when checks are green. |

## Deployment boundary and recovery

The [PR workflow](../.github/workflows/governance.yml) is a repository definition only. It requests read-only contents, checks out the PR merge candidate at full history with checkout v7.0.1 pinned to its commit, disables persisted credentials, checks against the PR base and runs tests. No privileged trigger, application build, uploaded artifact or deployment step. It has not run here. A runner executes candidate code; the workflow and policy themselves are changeable. This is not an independent trust root, secret scan, dependency audit, sandbox guarantee or protected branch rule.

Before publishing or activating anything, obtain separate authority, independently review pinned dependencies, isolate runners and limit egress, protect policy and ledger paths, assign human reviewers, require trusted checks and test a rejected candidate. Do not disable existing Git hooks. A local hook can be skipped. No Git settings were modified.

On failure stop, preserve evidence privately and compare to the last independently reviewed snapshot. Do not automatically restore, delete, edit history, regenerate the baseline or relax the gate. Escalate any suspected historical divergence. Correct only authorized working changes, rerun both commands and return for review. For newly authorized scope, review an explicit successor policy against the previous trusted revision before adding files; retain the original checkpoints. The current allowlist covers only the named Phase 1 slice; not future modules, compiled files or an authorization to deploy.
