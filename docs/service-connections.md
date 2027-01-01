# Service connections for an isolated Agent

**Design proposal · Draft approval matrix · Audit pending**

Choose **custom API connectors** for Daedalus. Run the model loop in a
fresh VM dedicated to one user's run. The loop proposes actions. An independent
permission service decides whether each action may run. A trusted adapter
supplies credentials only when sending an authorized request.

**Release gate.** Keep the proposed path off until the [matrix](#draft-approval-matrix)
passes the [audit](#audit-and-release-evidence) for all five connectors.
The gate covers discovery, reads, credential enrollment, live shadow traffic
and canaries. An operator's rollout approval cannot substitute for the audit.
The existing integrations run independently. Neither a redeploy nor the
optional OpenShell worker implements this design.

## Why custom connectors

[Meta's Muse design](https://muse.ai/blog/security-and-safety-for-ai-agents-our-approach-with-muse)
separates the agent, credential storage and Sentinel's permission decisions.
Daedalus can use that separation with its existing service APIs.

| Path | Decision and tradeoff |
| --- | --- |
| Custom | Use a versioned manifest per connector. It names operations, input and result schemas, destinations, resource selectors, side effects and credential scopes. This covers both MCP and native APIs without forcing private services through a generic protocol. Each schema change needs review. |
| Built-in | Keep a small set of trusted transport and signing adapters. Requiring a new privileged Agent integration for every service would expand the code that can touch secrets. |
| Browser | Keep website use separate. A page or signed-in tab can change between preview and click. Do not route a denied or unavailable connector through Firefox, a scraper or a shell. |

The Agent may draft a manifest offline. Only a reviewed, pinned revision can
enter the registry. A prompt, installed skill or newly discovered MCP tool
cannot register code, add a host or request more scopes. Custom code runs
with the same restrictions as the model loop.

## What changes from today

The [cluster map](cluster-architecture.md#system-overview) describes the Rust
backend running the loop with service credentials. The optional
[OpenShell worker](../submodules/daedalus-agent/docs/sandbox-exploration.md#isolate-the-agent-loop)
already moves model decoding and tool proposals into an offline process per
run. Its [host](../submodules/daedalus-agent/builder/runtime/src/worker/host.rs)
still prepares context, holds keys and performs I/O. A separate sandbox for
generated code protects a different part of the request.

| Current path | Control to preserve or gap to close |
| --- | --- |
| [GitHub MCP](service-integration.md#github-repositories) | The workflow uses a deployment personal access token (PAT). Fork, branch and file writes each require [one-use approval](../submodules/daedalus-agent/builder/runtime/src/authorization.rs). The approving tab can resume from a saved result. A per-user MCP session alone does not narrow that token. |
| [Kubernetes MCP](../submodules/daedalus-agent/backend/tool-calling-config.yaml) | The full workflow sets `k8s_mcp_server` to `auto_approve` for its include list, including mutations, Helm and command tools. This can apply to unattended work. [Server flags and RBAC](../submodules/daedalus-context/k8s-multicluster-mcp/README.md) independently limit what exists and can run. |
| [Sandbox](../submodules/daedalus-sandbox/ARCHITECTURE.md#command-and-agent-workers) | V1 uses a shared bearer and a host-derived workspace. V2 uses signed owner, conversation and profile grants. Command launch, artifact delivery and live browsing have separate checks. |
| [Context](service-integration.md#curated-search) | The Agent queries embeddings, Milvus and reranking directly. Agent-owned private uploads can share these services and NV-Ingest with curated collections. A search grant must not authorize ingestion or refresh. |
| [Hindsight](../submodules/daedalus-hindsight/docs/daedalus-agent-integration.md#backend-adapter-contract) | The Agent derives a bank from the authenticated account and uses a service key. Preparation reads, explicit memory tools and [queued retention after chat](../submodules/daedalus-agent/docs/architecture.md#request-path) all need coverage. Bank initialization can write during an apparent read. |

## Proposed trust boundary

```mermaid
flowchart TD
    UI["Authenticated frontend"] -->|job| Host["Agent host"]
    Host <-->|private run channel| Loop["Fresh VM for one user and run"]
    Host <-->|proposal and filtered result| Gate["Permission service"]
    UI <-->|preview and decision| Gate
    Gate -->|decision and receipt| Audit["Audit journal"]
    Gate <-->|one operation and receipt| Adapter["Trusted outbound adapter"]
    Adapter <-->|scoped credential or signature| Store["Credential store"]
    Adapter <-->|service call| Service["Connector destination"]
    Adapter <-->|model turn| Gateway["Switchyard"]
    Gateway <--> Provider["Eligible local or hosted provider"]
```

Assume that an attacker controls the loop through a document, tool response
or custom connector. The VM supervisor, authenticated frontend, Agent host,
permission service, adapters and credential store remain trusted. Compromise
of those components is outside the protection that VM isolation provides.

### Separate runs even for the same user

The frontend authenticates the owner. The host verifies job and conversation
ownership or a saved automation's owner and revision. A user's private chat
and a scheduled check can run concurrently with different permissions.
Allocate a clean VM exclusively to one owner **and one run**. Give it a
private channel bound to that owner, run and deadline. Deny other networking,
DNS, shared filesystems, host sockets, service account tokens and environment
secrets. Treat every worker message as untrusted.

Keep durable history and artifacts in owner-scoped stores outside the VM.
Destroy the VM and scratch space on completion, cancellation or expiry.
If deletion is uncertain, isolate the workload and block reuse. If startup
fails, stop without replaying in the credentialed backend. The Sandbox broker
needs a qualified VM-backed runtime to provide these guarantees.

### Separate dispatch from the Agent

Run the isolated host and leaf tools under identities with no connector
credentials or access to legacy queues. Restrict host egress to the broker,
control services and authorized application storage. Only the permission
service can instruct an adapter to dispatch. Apply the gate to discovery,
preparation, Rust and Python tools, [approved calls](../submodules/daedalus-agent/builder/runtime/src/authorization_routes.rs),
scheduled jobs, publication and deferred writes. Enforce separation with
network policy, service authentication and storage permissions.

### Keep secrets outside the loop

Enroll through authenticated Settings or a provider callback outside chat.
Encrypt credentials under separate account keys. Isolate the store from
chat Redis, transcripts and VM disks. Index grants by
owner, connector, external account, audience and scope. Prefer short-lived
delegation. For shared services, keep the workload key or signer with the
store and enforce the user's resource limits in a dedicated adapter. Never
inherit a deployment PAT as a user's grant. Only the adapter for that
destination may obtain a short-lived credential, signature or injected header.
Keep refresh and signing keys inside the store. Rotate by version and revoke
on disconnect, invalidating pending approvals, sessions and queued access.
See [MCP security guidance](https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/security_best_practices).

## Trace one action

1. **Resolve the request.** The worker supplies a tool name and typed inputs.
   The host adds identity and run scope from the channel. The permission
   service resolves a pinned manifest, fills defaults, canonicalizes arguments
   and checks the concrete destination, resource and effect. Reject extra
   fields, raw URLs, headers, credential selectors and unknown operations.
   A remote read-only hint cannot weaken policy. If the permission service,
   store or current policy is unavailable, fail closed.
2. **Decide before any service call.** Intersect the audited policy, user's
   current connection, task bounds, data destinations and service permissions.
   For an approval, stop and send a server-generated preview directly to the
   owner. Show the account, operation, exact target, data or diff, impact and
   expiry. Only an authenticated owner action in the trusted UI counts.
   Preserve the [compatibility API handoff](../submodules/daedalus-agent/docs/compatibility-api.md#approvals-and-oauth)
   to the saved conversation without executing the call. API keys and chat
   text cannot approve. Unattended work, including **Run Now**, cannot prompt.
3. **Bind and dispatch once.** Store the exact request server-side. Bind a
   one-use decision to owner, run, conversation or rule revision, connector
   and policy versions, credential version, operation, destination, resource
   version, argument digest, expiry and nonce. At dispatch the adapter checks
   the method, resolved peer, port, path and decoded body. Reject redirects.
   The permission service rechecks ownership, grants, versions, expiry and
   cancellation, then atomically consumes the decision and records intent.
   Only the adapter that wins this transition can attach credentials and
   send. Require atomic service-side preconditions for mutable targets.
   See [OWASP's transaction authorization guidance](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).
4. **Return evidence.** Filter the response to allowed fields, remove secrets,
   cap size and bind the receipt to the owner and call ID. Return it through
   the host. Only the owner can retrieve saved results. A lost response after
   dispatch means an unknown outcome. Keep the approval spent, reconcile
   through an authorized status or state read and block a second attempt
   while the effect is unknown. A delivery retry reads the receipt.

For example, approving a GitHub branch does not approve a commit. A resumed
job can read the saved branch result. It must show the exact files and base
revision for a new decision. If the branch moved, require a new preview.

### Keep data restrictions through the next turn

Assign permitted destinations at intake, before preparation. The trusted
host intersects those permissions for every input the worker sees. Carry
the resulting restrictions with summaries, history, artifacts, receipts,
cached results and queued jobs. Reject missing scope. Enforce it for search
queries, embeddings, reranking and Hindsight background processing too.

The [blended automatic route](../submodules/daedalus-switchyard/README.md#blended-automatic-routing)
can send a continuation to a hosted provider. The existing gateway accepts
calls without a caller bearer key. For protected traffic, require an
authenticated channel and server-issued destination limits. Switchyard
keeps provider keys and must enforce those limits **before** classification,
generation, retries and fallback. Block incompatible gateways. If a local-only
request has no eligible [Dynamo](../submodules/daedalus-dynamo/README.md)
target, stop. Direct inference clients acquire no connector rights.

## Draft approval matrix

Every row is **unaudited and disabled for the proposed path**. These are
upper bounds after release. Apply them to the actual effect, including
implicit work and each step of a compound call. Deny anything unlisted,
ambiguous, outside the owner's scope or missing a required check.
Use the most restrictive matching decision. Deny overrides everything,
and Ask overrides Allow. Limit discovery to metadata for authorized
operations. A catalog entry grants no right to invoke a tool.

- **Allow** permits the scoped action without another prompt after the owner
  has connected the service and granted that access.
- **Ask** requires the authenticated owner's approval for this exact action,
  once, within five minutes. Denial, expiry or a changed request ends it.
- **Grant** requires an explicit, revocable, expiring unattended grant for
  the exact rule revision, operation, resources, destinations and limits.
  Revalidate at every dispatch. A chat approval never creates a grant.
- **Deny** blocks dispatch. A schedule cannot answer a prompt or inherit the
  interactive user's authority. Report the blocked step without queuing it.

| ID | Connector | Action and maximum scope | Interactive | Unattended |
| --- | --- | --- | --- | --- |
| G1 | GitHub | Read or search within selected repositories and refs. Constrain the search before sending it. | Allow | Grant |
| G2 | GitHub | Fork a selected repo into the owner's account with `fork_repository`. On the fork, use `create_branch`, `create_or_update_file` or `push_files` for a new work branch. Show source, destination, base SHA and diff as applicable. | Ask | Deny |
| G3 | GitHub | Protected branch or workflow changes, PR creation or merge, administration, secrets or deletion | Deny | Deny |
| K1 | Kubernetes | Read selected status fields, events or metrics for named workloads in one authorized cluster and namespace | Allow | Grant |
| K2 | Kubernetes | Bounded, redacted pod logs for a named container and time window | Ask | Deny |
| K3 | Kubernetes | Restart or scale one allowlisted nonproduction workload within bounds. Require operator entitlement, UID and resource version checks, and a rollback plan. | Ask | Deny |
| K4 | Kubernetes | Secret reads, raw manifests, exec, arbitrary kubectl, delegated agents, Helm changes, delete, RBAC, network or production mutations | Deny | Deny |
| S1 | Sandbox | Discover commands, read own job status or run an audited static check in a disposable workspace. The check must be unable to execute project code. | Allow | Grant |
| S2 | Sandbox | Execute offline v1 code or a build-capable check. For v2, approve each session creation, file write and run submission separately. Bind inputs, profile, budget and snapshot effects. | Ask | Deny |
| S3 | Sandbox | Publish a specific checked artifact to its owning conversation, bound to file digest and recipient | Ask | Deny |
| S4 | Sandbox | Network access from code, arbitrary mounts, other workspaces or public sharing | Deny | Deny |
| C1 | Context | Search named curated collections through the configured retrieval pipeline | Allow | Grant |
| C2 | Context | Search or extract the owner's explicitly selected private documents | Allow | Deny |
| C3 | Context | Ingest selected uploads into the owner's private collection. Show source files, destination and retention. | Ask | Deny |
| C4 | Context | Other owners' files, shared ingestion, corpus refresh, collection drops or direct database commands | Deny | Deny |
| H1 | Hindsight | Recall facts or preferences from the owner's existing bank, including preparation reads when memory is selected | Allow | Grant |
| H2 | Hindsight | Retain a specific fact or correct a preference in that bank. Show text, scope and superseded value. | Ask | Deny |
| H3 | Hindsight | Automatic turn retention, implicit provisioning, raw bank access, cross-bank operations or bulk erase through the model | Deny | Deny |

### Where current adapters fall short

- **GitHub.** G2 requires the provider to enforce the approved base revision
  for a commit. Block a method that can only check the branch before sending.
- **Kubernetes.** K1 needs a field allowlist even for [read access](https://kubernetes.io/docs/concepts/security/rbac-good-practices/).
  The [restart and scale implementations](../submodules/daedalus-context/k8s-multicluster-mcp/src/pkg/k8s/client.go)
  patch by name. Keep K3 blocked until a single [conditional write](https://kubernetes.io/docs/reference/using-api/api-concepts/#updates-to-existing-resources)
  rejects both a replacement workload and an intervening version change.
- **Sandbox.** [Rust checks](../submodules/daedalus-sandbox/README.md#offline-code-verification)
  can run build scripts and procedural macros. Classify `check-rust` and
  `lint-rust` as S2. Bind each [v2 mutation](../submodules/daedalus-agent/docs/sandbox-exploration.md#tool-workflow-and-recovery)
  to its idempotency key and, for session changes, current generation.
  A submission receipt only confirms acceptance. Poll for a terminal outcome.
  The trusted supervisor must still be able to cancel and clean up after
  grants expire.
  S3 covers Chat files. [Scheduled HTML delivery](../submodules/daedalus-agent/docs/autonomy.md)
  uses a separate stream and remains denied on this path pending review.
- **Context.** C2 requires server-derived owner and document IDs for every
  selected file. The [retriever](../submodules/daedalus-agent/builder/runtime/src/document_retriever.rs)
  takes caller filters within a collection. Block selective search until
  enforced filters limit the candidates before retrieval and reranking.
- **Hindsight.** H1 must never initialize a bank. Enforce H3 both when
  [saving a chat](../submodules/daedalus-agent/frontend/server/chat/finalization.ts)
  and when [dispatching queued retention](../submodules/daedalus-agent/frontend/server/chat/memoryRetention.ts).
  Approving one H2 fact cannot authorize retention of the whole turn.
  Keep owner-confirmed bulk removal in Settings.

## Audit and release evidence

1. **Inventory every entry point.** The Agent maintainer and each service
   owner map the effective workflow, deferred catalog, native and Python
   adapters, direct APIs, queued writes and scheduled rules to matrix IDs.
   Compare manifest versions with actual endpoint permissions, scopes, RBAC,
   egress, fallbacks and storage. Record implicit effects, including indexing,
   snapshots and memory processing. Resolve omissions or explicitly deny them.
2. **Exercise the matrix offline.** Use two synthetic owners, mock services,
   disposable stores and a counted outbound transport. For each row test both
   columns, a valid request and an out-of-scope variant. Expect zero sends
   for pending, denied, stale or revoked requests and exactly one authorized
   effect for a successful mutation. Compare the preview, wire request,
   service state, receipt, next model input and owner-visible result.
3. **Challenge the boundary.** Race two approvals and cancellation. Change an
   argument, resource version, rule or credential after preview. Simulate
   injected instructions, a redirect, a lost response, a crash after dispatch,
   teardown failure and unavailable policy, store or audit services. Run
   concurrent jobs for one owner with different scopes. Resume a local-only
   result while the local target is unavailable. Verify zero hosted requests,
   cross-run leaks, duplicate effects or secrets in logs and prompts.
4. **Record the verdict.** Keep a private review record per ID and mode with
   the matrix revision, manifest and policy digests, tested builds, fixtures,
   expected and observed effects, residual risks, reviewer and date. Require
   the service owners and a security reviewer to resolve findings and sign
   off the complete matrix. The release check must reject missing evidence
   or a version mismatch. Re-audit changes to permissions, schemas,
   destinations, credential scopes or dispatch paths before admitting them.

| Connector | Decisive acceptance case |
| --- | --- |
| GitHub | Race two tabs, lose the commit response and reload. Recover one commit by state read. A changed diff or base needs fresh approval. |
| Kubernetes | Deny a Secret list and an out-of-namespace read. Replace a workload after approval and verify the new UID is untouched. |
| Sandbox | Try the [build script fixture](../submodules/daedalus-sandbox/tests/smoke_verification.py) under S1. Expect no launch. Under S2 verify owner isolation, no egress, confirmed teardown and owner-only downloads. |
| Context | Ingest a private fixture. Exclude it from another owner's search and from the same owner's search of a different file. Verify it never reaches the reranker. |
| Hindsight | Recall with no bank and verify none is created. Approve one correction. Verify only that fact changes and a pre-migration retention job cannot submit the turn. |

**Operational audit.** The permission service writes an append-only journal
outside the VM. Record enrollment and revocation, proposals, decisions and
reasons, approver, dispatch, completion, denial, expiry and reconciliation.
Use timestamps, pseudonymous owner and target IDs, run and operation IDs,
matrix ID, policy version, keyed request digest and receipt reference. Keep
prompts, bodies, raw arguments, tokens, bank IDs and file contents out.
Limit access to designated reviewers, audit reads and set a retention and
deletion period before sign-off. Alert on unmatched dispatches, attempted
replay and missing outcomes. If intent cannot be durably recorded, do not
send. If completion cannot be recorded, quarantine that operation for
reconciliation.

## Migration and rollback

1. **Before audit, stay offline.** Inventory existing consumers, permissions,
   schedules and client paths. Build only isolated prototypes with synthetic
   credentials and fixtures. Complete the full audit above.
2. **Require a separate release decision.** Obtain operator approval for the
   reviewed versions and explicit user approval for compatibility changes.
   K3 and K4 would stop automatic repairs, S2 would interrupt reports that
   run code, and H3 would stop automatic retention. Agree on replacements or
   keep affected users on their existing path. Back up configuration and
   verify restoration before cutover.
3. **Qualify isolation first.** In staging, install the permission service,
   journal, store and adapters, then the VM-backed broker and matched Agent
   worker. Test text-only chat, cancellation, teardown and provider failure.
   Compare latency and resource use with the existing path. Verify protected
   content stays on eligible routes even when the preferred model fails.
4. **Cut over one owner.** Pause admission, drain jobs, close pending
   approvals and reconcile delayed writes. Move the account to the isolated
   queue and advance a server-owned migration version. Require every consumer,
   including legacy workers, to check it at dispatch and reject stale jobs.
   Block cutover if any consumer can bypass this check. Never fall back to
   legacy dispatch for a migrated account.
5. **Canary one operation at a time.** Enroll fresh scoped credentials.
   Start with C1 and S1, then G1, K1 and private C2 and H1
   reads. Add K2 log review, S2 execution, S3 publication, C3 ingestion,
   H2 memory writes and G2 edits separately. Put K3 last. Review unattended
   grants independently. Leave unsupported rows disabled.
6. **Expand only on evidence.** Recheck isolation, decisions, audit coverage,
   actual effects, latency and client functionality after each stage. Preserve
   LAN access, fixed NodePorts, ingress and service routes. Verify authenticated
   requests from an ordinary non-node LAN client. Update durable and live
   configuration together and refresh the cluster map after verified changes.
   Retire obsolete credentials only after the last dependent client migrates.

On an unauthorized send, leaked data, missing audit event, uncertain isolation
or client regression, stop new admissions for the affected scope. Revoke
grants, drain or fence workers and reconcile outstanding effects. Restore
the last approved configuration and repeat the client checks. If restoration
would bypass a protection, keep that path disabled pending explicit review.
Rollback cannot undo a remote write.
