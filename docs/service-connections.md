# Service connections for an isolated Agent

The design uses **custom API connectors** to describe what a model can
request. The model loop proposes actions from a fresh OpenShell sandbox
dedicated to one user's run. A separate permission service decides whether
each action may run. A trusted adapter supplies credentials only when
sending an authorized request.

**Release gate.** The release owner reviews the [matrix](#draft-approval-matrix)
and signs one [audit record](#audit-and-release-evidence) for all five connectors.
Verify that release before enabling discovery, reads, credential
enrollment, live shadow traffic or canaries. Each action still requires the
applicable runtime permissions. See the [cluster map](cluster-architecture.md#system-overview)
for the deployed request path.

## Why custom connectors

Daedalus calls both native service APIs and MCP tools. A connector
describes the effect of each operation so that the same policy applies
regardless of the transport.

| Path | Decision and tradeoff |
| --- | --- |
| Custom | Use a versioned manifest per connector. It names operations, input and result schemas, destinations, resource selectors, side effects and credential scopes. This covers both MCP and native APIs without forcing private services through a generic protocol. Each schema change needs review. |
| Built-in | Keep a small set of trusted transport and signing adapters. Requiring a new privileged Agent integration for every service would expand the code that can touch secrets. |
| Browser | Keep website use separate. A page or signed-in tab can change between preview and click. Do not route a denied or unavailable connector through Firefox, a scraper or a shell. |

The Agent may draft a manifest offline. Only a reviewed, pinned revision can
enter the registry. A prompt, installed skill or newly discovered MCP tool
cannot register code, add a host or request more scopes. Custom code runs
with the same restrictions as the model loop.

## Integration requirements

The [Agent host](../submodules/daedalus-agent/builder/runtime/src/worker/host.rs)
prepares context and sends the [OpenShell worker](../submodules/daedalus-agent/docs/sandbox-exploration.md#isolate-the-agent-loop)
a filtered menu, messages and model-visible results. The host checks
each invocation and validates delivery against the approved request or
verified HTML. Generated code runs in a separate sandbox.

The [approval route](../submodules/daedalus-agent/frontend/server/chat/mcpApproval.ts)
resolves a saved chat proposal for the authenticated owner. Keep the
conversation, job and intent bound to the decision through execution
and recovery. Schedule grants have their own scope and lifetime.

| Connector | What to check at dispatch |
| --- | --- |
| [GitHub](service-integration.md#github-repositories) | Match the repository, base revision and proposed changes to the [one-use approval](../submodules/daedalus-agent/builder/runtime/src/authorization.rs). |
| [Kubernetes](../submodules/daedalus-context/k8s-multicluster-mcp/README.md) | Check the operation, namespace, workload identity and resource version. Validate the request against both the saved plan and service permissions. |
| [Sandbox](../submodules/daedalus-sandbox/ARCHITECTURE.md#command-and-agent-workers) | Bind the workspace to the owner and run. Authorize command launch, artifact delivery and browsing separately. |
| [Context](service-integration.md#curated-search) | Enforce collection and document scope before retrieval and reranking. Separate search from ingestion and refresh. |
| [Hindsight](../submodules/daedalus-hindsight/docs/daedalus-agent-integration.md#backend-adapter-contract) | Derive the bank from the authenticated account. Distinguish reads, explicit writes and [queued retention](../submodules/daedalus-agent/docs/architecture.md#request-path). |

## Permission service and clients

The [Agent permission service](../submodules/daedalus-agent/docs/connector-permissions.md)
implements the decision matrix in [code](../submodules/daedalus-agent/connectors/policy.py).
It verifies the signed release before opening its socket. It authenticates the
caller, resolves the resource from a reviewed binding, and checks the current
connection and grant at dispatch. An owner can preview, approve or reject a
stored request using a separate local client. The existing browser approval
cards handle only the existing MCP path.

The [OpenShell host](../submodules/daedalus-agent/builder/runtime/src/worker/connectors.rs)
can advertise only the authorized catalog. The [scheduler](../submodules/daedalus-agent/builder/autonomous_agent/src/autonomous_agent/connector_jobs.py)
runs saved plans under distinct caller identities. The [chat finalizer](../submodules/daedalus-agent/frontend/server/chat/retentionAuthority.ts)
submits eligible turns to an existing memory bank. The new clients fail
closed when a required permission or service is unavailable.

The adapters implement a subset of the effects allowed by each row.
GitHub writes require an existing linked fork. Kubernetes supports bounded
scale and a guarded CPU request repair. Reports support a verified HTML
document in saved run history. Context search and ingestion and remote
artifact delivery require reviewed receivers. Unsupported operations are
denied. Follow the [operator guide](../submodules/daedalus-agent/docs/connector-permissions.md)
for the exact operations, dependencies and verification procedure.

At deployment, verify workload isolation, migration checks in every queue
consumer, owner-facing approval controls and destination enforcement at
the inference gateway.

## Proposed trust boundary

```mermaid
flowchart TD
    UI["Authenticated frontend"] -->|job| Host["Agent host"]
    Host <-->|private run channel| Loop["Offline OpenShell worker for one run"]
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
or custom connector. The OpenShell supervisor, authenticated frontend, Agent host,
permission service, adapters and credential store remain trusted. Compromise
of those components is outside the protection this boundary provides.

### Separate runs even for the same user

The frontend authenticates the owner. The host verifies job and conversation
ownership or a saved automation's owner and revision. A user's private chat
and a scheduled check can run concurrently with different permissions.
Allocate a clean OpenShell sandbox exclusively to one owner **and one run**. Give it a
private channel bound to that owner, run and deadline. Deny other networking,
DNS, shared filesystems, host sockets, service account tokens and environment
secrets. Treat every worker message as untrusted.

Keep durable history and artifacts in owner-scoped stores outside the sandbox.
Destroy the worker and scratch space on completion, cancellation or expiry.
If deletion is uncertain, isolate the workload and block reuse. If startup
fails, stop without replaying in the credentialed backend. The [broker](../submodules/daedalus-sandbox/exploration/broker.py)
checks the exchange label and OpenShell ID during launch and cleanup. Keep
one broker responsible for the reserved workspaces. The gateway deletes by
name, so identity checks alone cannot fence a second writer.

[OpenShell](https://docs.nvidia.com/openshell/latest/about/overview) provides
process and kernel isolation. A sandbox using the node kernel shares its
kernel risk with the host. Reserve workloads requiring hardware isolation for
a separately qualified VM runtime. Verify the admitted Pod, mounts, user
namespace, denied egress and deletion on every eligible node.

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
chat Redis, transcripts and worker filesystems. Index grants by
owner, connector, external account, audience and scope. Prefer short-lived
delegation. For shared services, keep the workload key or signer with the
store and enforce the user's resource limits in a dedicated adapter.
Require an explicit grant for the account and resource. Only the destination
adapter may obtain a short-lived credential, signature or injected header.
Keep provider refresh and signing keys in the store. Rotate by version and revoke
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
can send a continuation to a hosted provider. Require an authenticated
channel and server-issued destination limits for protected traffic. Switchyard
keeps provider keys and must enforce those limits **before** classification,
generation, retries and fallback. Block incompatible gateways. If a local-only
request has no eligible [Dynamo](../submodules/daedalus-dynamo/README.md)
target, stop. Direct inference clients acquire no connector rights.

## Draft approval matrix

These decisions set upper bounds for an approved release. Apply them to
the actual effect, including implicit work and each step of a compound
call. Deny anything unlisted, ambiguous, outside the owner's scope or
missing a required check.
Use the most restrictive matching decision. Deny overrides everything,
and Ask overrides Allow. Limit discovery to metadata for authorized
operations. A catalog entry grants no right to invoke a tool.

- **Allow** permits the scoped action without another prompt after the owner
  has connected the service and granted that access.
- **Ask** requires the authenticated owner's approval for this exact action,
  once, within five minutes. Denial, expiry or a changed request ends it.
- **Grant** requires an explicit, revocable, expiring unattended grant for
  the exact rule or settings revision, operation, resources, destinations and limits.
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
| K3 | Kubernetes | Direct request to restart or scale one allowlisted nonproduction workload within bounds. Require operator entitlement, UID and resource version checks, and a rollback plan. | Ask | Deny |
| K4 | Kubernetes | Secret reads, raw manifests returned to the model, general exec or kubectl, delegation, Helm, RBAC, network changes and mutations outside approved operations | Deny | Deny |
| K5 | Kubernetes | Run one saved repair policy on selected workloads. Use adapter-owned checks, redacted diagnostics, verified backup, conditional restart, managed pod replacement or bounded field repair, then verify service health. | Deny | Grant |
| S1 | Sandbox | Discover commands, read own job status or run an audited static check in a disposable workspace. The check must be unable to execute project code. | Allow | Grant |
| S2 | Sandbox | Direct request to execute offline v1 code or a build-capable check. For v2, approve each session creation, file write and run submission separately. Bind inputs, profile, budget and snapshot effects. | Ask | Deny |
| S3 | Sandbox | Publish a specific checked artifact to its owning conversation, bound to file digest and recipient | Ask | Deny |
| S4 | Sandbox | Network access from code, arbitrary mounts, other workspaces or public sharing | Deny | Deny |
| S5 | Sandbox | Render a scheduled briefing or run a separately authorized offline writer and collector. Deliver one validated HTML document to the owner's saved run. | Deny | Grant |
| C1 | Context | Search named curated collections through the configured retrieval pipeline | Allow | Grant |
| C2 | Context | Search or extract the owner's explicitly selected private documents | Allow | Deny |
| C3 | Context | Ingest selected uploads into the owner's private collection. Show source files, destination and retention. | Ask | Deny |
| C4 | Context | Other owners' files, shared ingestion, corpus refresh, collection drops or direct database commands | Deny | Deny |
| H1 | Hindsight | Recall facts or preferences from the owner's existing bank, including preparation reads when memory is selected | Allow | Grant |
| H2 | Hindsight | Direct request to retain a specific fact or correct a preference in that bank. Show text, scope and superseded value. | Ask | Deny |
| H3 | Hindsight | Unconsented retention, implicit provisioning on reads, raw bank access, cross-bank operations or bulk erase through the model | Deny | Deny |
| H4 | Hindsight | Save eligible completed chats to the owner's bank under the memory setting. Provision that bank only under an explicit initialization grant. | Deny | Grant |
| H5 | Hindsight | Save a bounded observation from an approved automation to the owner's existing bank, with the source run attached. | Deny | Grant |

### Preserve unattended workflows

The permission service distinguishes the trusted scheduler, chat finalizer and
direct tool calls by authenticated caller and saved job type. Only the repair,
report and memory adapters may carry out K5, S5, H4 and H5. Each adapter
constructs its own limited requests from the saved plan and checks the grant
before each effect. A model cannot label a direct K3, S2 or H2 call as
background work. Test that same action through both entry points. The grant
must leave the direct call blocked when unattended.

Keep the existing workflows in service until each replacement can do the following.

- **K5 repairs.** Bind a versioned repair plan to the owner, cluster, namespace,
  workload and affected fields. Check current health, disruption budget,
  cooldown and retry ceiling. Resolve the UID and resource version on the
  server. Never accept arbitrary command text. Keep raw backups in the
  trusted adapter. Before a ConfigMap or resource patch, compare the saved
  backup with the source object captured at that UID and resource version.
  Reject empty, incomplete or mismatched readback even if the read succeeded.
  Constrain pod deletion to the reviewed controller and UID. Require a new
  health check and rollback evidence. Stop on uncertain effects. A pod
  probe cannot replace a LAN client check. Preserve [the charter's limits](../submodules/daedalus-agent/docs/autonomy.md).
- **S5 reports.** Bind the rule revision, source grants, renderer and owner.
  A render grant alone cannot launch user code. For custom HTML require a
  second grant naming the offline writer, limits and per-attempt workspace.
  Collect from that workspace only. Match the page digest to the successful
  tool receipt and validated report before committing it to the owner's run.
  Enforce the 4 MiB limit, authenticated viewer and deletion with the run.
  A failed render leaves the text report available.
- **H4 and H5 memory.** Check account, settings revision, selected sources,
  destination bank and retention period at enqueue and dispatch. Exclude
  private or excluded turns and credentials. Deduplicate by turn or run ID.
  Revoke queued access on opt-out or rule edits. Reconcile older queued
  records before cutover. Existing memory and saved chats remain accessible.
  A chat preference grants no scheduled writer access.

### Checks before replacing current integrations

- **GitHub.** G2 requires the provider to enforce the approved base revision
  for a commit. Block a method that can only check the branch before sending.
- **Kubernetes.** K1 needs a field allowlist even for [read access](https://kubernetes.io/docs/concepts/security/rbac-good-practices/).
  The [restart and scale implementations](../submodules/daedalus-context/k8s-multicluster-mcp/src/pkg/k8s/client.go)
  accept paired `expectedUID` and `expectedResourceVersion` in one
  [conditional write](https://kubernetes.io/docs/reference/using-api/api-concepts/#updates-to-existing-resources).
  Require both for protected writes and check every
  serving replica supports them. K5 also needs typed pod replacement and
  field repair adapters with the same guarantees.
- **Sandbox.** [Rust checks](../submodules/daedalus-sandbox/README.md#offline-code-verification)
  can run build scripts and procedural macros. Classify `check-rust` and
  `lint-rust` as S2. Bind each [v2 mutation](../submodules/daedalus-agent/docs/sandbox-exploration.md#tool-workflow-and-recovery)
  to its idempotency key and, for session changes, current generation.
  A submission receipt only confirms acceptance. Poll for a terminal outcome.
  The trusted supervisor must still be able to cancel and clean up after
  grants expire.
  S3 covers Chat files. Audit the [scheduled HTML stream](../submodules/daedalus-agent/docs/autonomy.md)
  and run storage separately under S5.
- **Context.** C2 requires server-derived owner and document IDs for every
  selected file. The [retriever](../submodules/daedalus-agent/builder/runtime/src/document_retriever.rs)
  takes caller filters within a collection. Block selective search until
  enforced filters limit the candidates before retrieval and reranking.
- **Hindsight.** H1 must never initialize a bank. Enforce H3 and H4 both when
  [saving a chat](../submodules/daedalus-agent/frontend/server/chat/finalization.ts)
  and when [dispatching queued retention](../submodules/daedalus-agent/frontend/server/chat/memoryRetention.ts).
  Approving one H2 fact cannot authorize retention of the whole turn.
  Keep owner-confirmed bulk removal in Settings.

## Audit and release evidence

1. **Inventory every entry point.** Map the effective workflow, deferred
   catalog, native and Python adapters, direct APIs, queued writes and
   scheduled rules to matrix IDs. Compare manifest versions with actual
   endpoint permissions, scopes, RBAC, egress, fallbacks and storage.
   Record implicit effects, including indexing,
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
   expected and observed effects, reviewer and date. The release owner
   checks the evidence, resolves findings and signs the complete review
   once. Reject missing evidence or a version mismatch. Re-audit changes to
   permissions, schemas, destinations, credential scopes or dispatch paths
   before admitting them.

| Connector | Decisive acceptance case |
| --- | --- |
| GitHub | Race two tabs, lose the commit response and reload. Recover one commit by state read. A changed diff or base needs fresh approval. |
| Kubernetes | Deny a Secret list and an out-of-namespace read. Replace a workload after approval and verify the new UID is untouched. |
| Sandbox | Try the [build script fixture](../submodules/daedalus-sandbox/tests/smoke_verification.py) under S1. Expect no launch. Under S2 verify owner isolation, no egress, confirmed teardown and owner-only downloads. |
| Automation | Try changed repair targets, stale or empty backup content, a replayed pod deletion, replaced HTML, an oversized page, an expired writer grant and memory opt-out while queued. Confirm no unauthorized dispatch or delivery. |
| Context | Ingest a private fixture. Exclude it from another owner's search and from the same owner's search of a different file. Verify it never reaches the reranker. |
| Hindsight | Recall with no bank and verify none is created. Approve one correction. Verify only that fact changes and a pre-migration retention job cannot submit the turn. |

### Check review coverage

Monorepo CI compares the complete table with the policy in the pinned
Agent. [Agent tests](../submodules/daedalus-agent/connector_tests/test_dispatch.py)
exercise both modes through the authority, store and typed adapters with
synthetic peers. To prepare a release, run the [offline checker](../scripts/connector_audit.py)
from the monorepo root against the exact inventory. The first command creates
a private review file with every verdict blocked. Run the second command
after completing the review.

```bash
(umask 077 && set -C && python3 scripts/connector_audit.py "$release/inventory.json" --template > "$release/review.json")
python3 scripts/connector_audit.py "$release/inventory.json" "$release/review.json"
```

Use an immutable JSON inventory. Record each SHA-256 digest as 64 lowercase
hexadecimal characters. Keep credentials out of the inventory.

| Inventory field | Contents |
| --- | --- |
| `builds` | Map each tested component name to the digest of its build. |
| `policy_sha256` | Digest of the policy the permission service enforces. |
| `connectors` | An object keyed by GitHub, Kubernetes, Sandbox, Context and Hindsight. Each entry has `manifest_sha256`, `schema_sha256`, `destinations_sha256` and `scopes_sha256` for the pinned manifest, schemas, allowed destinations and credential scopes. |

The review file binds the exact bytes of this document and the inventory
through `design_sha256` and `bundle_sha256`. Set `expires` to a future Unix
timestamp in whole seconds. The `records` object contains one entry per ID
and mode, such as `K5.unattended`. Preserve each matrix `decision`. Reference
the test evidence in `report` and the owner's assessment in `owner_review`.
Set `verdict` to `pass` only when the evidence supports the decision. A passing
denial means the operation was blocked as expected.

Compare the inventory with the actual release artifacts and verify the
evidence behind each reference. The release owner [signs the exact review file](../submodules/daedalus-agent/docs/connector-permissions.md#sign-a-release)
once for all 44 decisions. At startup and before dispatch, the authority
recomputes the inventory, checks the signature against the configured
owner public key and verifies that the review is complete and unexpired.
Changing a reviewed input requires a fresh review and signature.

**Operational audit.** The permission service writes an append-only journal
outside the sandbox. Record enrollment and revocation, proposals, decisions and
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
2. **Verify the signed release.** Match the deployed artifacts to the
   reviewed versions. Obtain explicit approval for compatibility changes.
   Verify the K5, S5, H4 and H5 replacement paths against the enabled
   rules and memory settings. Keep existing jobs on their current path
   until they pass. Back up configuration and verify restoration before cutover.
3. **Qualify isolation first.** In staging, install the permission service,
   journal, store and adapters, then the OpenShell broker and matched Agent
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
   H2 memory writes and G2 edits separately. Put K3 last. Exercise S5,
   H4, H5 and finally K5 separately. Leave unsupported rows disabled.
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
