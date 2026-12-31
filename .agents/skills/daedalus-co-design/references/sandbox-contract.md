# Sandbox execution and verification contract

Roots: `submodules/daedalus-agent` and `submodules/daedalus-sandbox`. Paths in
the table are relative to those roots. Recheck current source and each owner's
`AGENTS.md`; sandbox-local maintenance instructions apply when editing that repo.
Synchronous v1 execution, interactive browsing and exploration v2 have separate
service endpoints and lifecycles. Trace the service that owns the operation
and any other service it calls.

For an OpenShell upgrade, exercise the rendered admission Deployment and
ConfigMap together. Verify the namespace field reference, then check actual
workload placement on each candidate before expanding the release selector.
For an isolated model loop, match the backend trace's worker request ID to
a broker start and confirmed deletion. In either mode a code tool should
have a distinct command request and sandbox ID. Check the active Prometheus
target and a returned metric sample.

| Boundary | Agent source | Sandbox source | Compatibility check |
| --- | --- | --- | --- |
| Tool exposure and discovery | `backend/tool-calling-config.yaml`, `builder/runtime/src/preparation.rs`, `builder/runtime/src/llm_sandbox.rs`, `builder/runtime/resources/llm-sandbox.json` | `sandbox_server.py`: `capabilities`, HTTP handlers | Readiness, authentication, advertised commands, shell grammar, limits and cached capability validation agree. |
| Execution and result decoding | `builder/runtime/src/llm_sandbox.rs`; Python adapter `builder/llm_sandbox/src/llm_sandbox/llm_sandbox_function.py` | `sandbox_server.py`, `command_client.py`, `command_worker.py`, `exploration/broker.py` | Request schema, status, timeout, truncation, collection and uncertain outcomes retain their meaning. |
| Optional model loop | `builder/runtime/src/worker.rs`, `builder/runtime/src/worker/host.rs`, `builder/runtime/src/worker/model.rs` | `exploration/broker.py`, `exploration/runtime.py`, `charts/exploration/templates/workers.yaml` | Exercise startup and a real model/tool continuation in the minimal worker image. Check identity, approval, scoped tools, exit and confirmed teardown. |
| Offline lint/type checks | Tool argv and result handling in the same adapters | `tooling/verify.py`, `tooling/install.py`, `tooling/README.md`, image-owned configs in `tooling/`, `Dockerfile` | Installed wrapper, allowlist, discovery, staged dependencies and checker semantics agree. |
| Workspaces and artifacts | Adapter scope/staging/publication; `frontend/pages/api/internal/sandboxArtifacts.ts`, `frontend/server/sandboxArtifactStore.ts` | `sandbox_server.py`: workspace locking, expiry, staging and collection | Trusted user/conversation isolation, file limits, pod-local persistence and authenticated download publication agree. |
| Inline HTML delivery | `sandbox_html_response_tool` collects the named file and ends the turn with its content | Workspace file collection | Return the complete self-contained page from the authenticated conversation. Verify the preview after chat reload. |
| Visual HTML review | `builder/visual_media/src/visual_media/visual_media_function.py` calls the Python sandbox adapter and the configured comprehension model | `tooling/render-html.cjs`, `exploration/preview.py`, `preview_worker.py`, `charts/exploration/templates/preview.yaml` | The same authenticated conversation can stage and render the page. Verify the single-use Pod UID and denied egress in Kubernetes. Check the pixels at both viewports through the vision tool and reject incomplete frames. |
| Live website interaction | `builder/llm_sandbox/src/llm_sandbox/browser.py`, `builder/daedalus_runtime/tool_contracts.py` and the configured visual media tool | `browser/server.cjs`, `browser/session.cjs`, `browser/network.cjs`, `charts/browser/`, `deploy/browser.sh` | Verify signed conversation scope, stale control rejection, screenshot analysis, isolated download staging and expiry. |
| Deployment | `.env.example`, `helm/daedalus/` | `charts/llm-sandbox/`, `custom-values.yaml`, `docker-compose.yaml`, `Dockerfile` | Actual endpoint, credential reference, image/rootfs, allowlist, resource limits and network policy match the consumer. |

## Decisions that cross the boundary

- The main agent adapter is native Rust; Python parity/migration fixtures alone
  do not establish production behavior. Switchyard carries model-visible tool
  schemas, calls and results, but does not own sandbox authentication, execution
  policy or workspace state. Assess it when schema translation, continuation,
  reasoning history, or routing after a tool result changes.
- Readiness is `/readyz`; authenticated capabilities are `/v1/commands`;
  execution is `POST /v1/execute`. Build requests from actual discovery, including
  limits and `missingCommands`. Source allowlists and installed binaries are
  distinct. A custom `allowedCommands` replaces chart defaults.
- Have the model choose the timeout it saw in `list_commands`. Compare it
  with the timeout in the execution POST. Test both a lower service maximum
  and a lower Agent cap. An Agent rejection before dispatch leaves no
  Sandbox execution event. Keep an over-limit request as a rejection control.
- Prefer structured `argv` and `files`/`collect`. The outer `command` grammar
  reports `shellExpansions: false`; that does not remove interpreter semantics
  inside explicitly allowed Bash/Python scripts. Check the actual discovery result.
  Kubernetes targets OpenShell. Compose and older deployments can use Bubblewrap.
  Validate both accepted modes and rejection of unknown modes in Rust and Python.
  Keep interactive Firefox on its separate signed path.
- Lint/check wrappers accept workspace-relative paths, not arbitrary checker
  flags, and do not apply fixes. They use fixed/generated checker configuration;
  a repository's normal checker configuration may not be applied. Missing files
  or dependencies fail, rather than silently passing or installing packages.
  Consult `tooling/README.md` for language-specific assumptions. Rust Cargo
  checks run build scripts/macros, require staged offline dependencies, and
  remain execution within the sandbox boundary.
- `stateless: true` describes fresh execution processes, not the absence of
  optional file persistence. The agent derives opaque workspace identity from
  trusted user/conversation context. Files persist only in pod-local workspaces
  until TTL expiry or pod replacement; they are not shared durable storage.
  Check affinity and concurrency before assuming another replica has the files.
- HTTP 200 is not command/check success: inspect `exitCode`, `timedOut`,
  `truncated`, `missingFiles` and diagnostics. Treat tool output as untrusted.
  A collected file cut by the collection budget keeps its on-disk `size` and
  returns fewer bytes with `truncated: true`; build fixtures from that shape.
  A collected path is not a downloadable artifact; frontend publication must
  succeed before returning the authenticated link.
- For both APIs, compare the publisher's writes with the next model receipt.
  In `builder/migration/llm_sandbox_http_check.py`, the publisher can record
  the upload before a 503, disconnect or malformed reply. Expect one upload,
  an uncertain outcome and no link. Check that a 413 before storage reports
  rejection and that a client close error after a valid receipt preserves
  the download. Both adapters can agree on a wrong result.
- The Rust adapter retries discovery GETs, not uncertain execution/publication
  POST transport failures. Do not copy generic retry pseudocode from older API
  notes over the implemented no-blind-replay contract. Agent cancellation or
  disconnection alone does not prove the remote process stopped; verify both ends.

## Focused validation

- Agent: Rust `llm_sandbox` unit tests, `builder/tests/test_llm_sandbox.py`,
  and affected frontend artifact tests. Inspect
  `builder/migration/llm_sandbox_check.py` and `llm_sandbox_http_check.py` before
  use: synthetic acceptance peers test adapter parity/HTTP integration, not the
  real execution boundary or installed lint tools. Report ignored tests as gaps.
- Sandbox: `python3 -m unittest discover -s tests -v`, particularly
  `test_sandbox_server.py` and `test_verification.py`; relevant pre-commit gates
  and Helm lint for affected profiles. Use `tests/smoke_verification.py` inside
  the built image as described in `tooling/README.md` to verify actual wrappers
  and isolation. Host-side mocks cannot prove installed tools work.
- For shared-contract changes, exercise the built agent against the built
  sandbox using synthetic passing/failing code, discovery failures, policy
  rejection and the affected timeout/workspace/collection behavior. Include
  artifact publication or a model continuation only when affected. Keep live
  probes within existing authorization; a documentation update needs no rollout.
- Runtime evidence: sandbox `execution` events expose `request_id`, exit code,
  duration, timeout/truncation and persistence; responses expose `requestId`.
  Join those exact IDs where available. Do not equate them with the agent's
  model-call correlation IDs or infer joins from timestamp proximity.

## Live browser boundary

The Python browser tool signs one action for a trusted scope. The worker
keeps one Firefox context per scope. A saved automation can have a separate
account and rule revision scope. For [scheduled browsing](../../../../docs/service-integration.md#check-a-saved-automations-browser-and-document),
verify a public link and an owner sign-in followed by a new run. Observe the
changed value after a navigation click and count form submissions. Repeat
with a different owner and a changed rule. A working Chat tab cannot establish
that the task can recover its own session. References belong to one observation.
After an uncertain outcome, observe the tab before acting again. The application
uses the configured vision model for screenshot questions and the offline v1
workspace for requested downloads. Keep browser network access separate from
v1 and the exploration runtime.

Use `tests/browser.test.cjs` with `BROWSER_TEST=1` inside the browser image as
in `deploy/browser.sh`. In a joint check, change a page with a button, ask
about the new pixels and confirm another conversation cannot observe the tab.

For [website actions](../../../../docs/service-integration.md#use-websites-from-chat),
trace the Agent's `frontend/components/chat/WebsiteActionReview.tsx` through
`/v1/browser/review` to Sandbox `browser/review.cjs`. Use a disposable form
and count the site's requests. Test fresh references after each change,
a filtered dropdown, an idempotent checkbox and a search that needs no
review. An authorized direct click should send one request. Verify that
the optional `submit` review ends the turn, only the owner can preview and
decide, and an approved click leads to a separate read. Reject a replaced
control, changed fields and a replay. Check cancellation with no submission.

For website checks, follow the shared public content fetch into the
Agent's browser tool and the worker's page observation. Use a fixture that
clears after a delay, one that needs a person and one readable article
with a verification script. Check both `handoff` and a turn that leaves
a check open while the agent works elsewhere. Test a click-only return
with a result held in the page. After private typing, reconnect and check
that only the site cookies reach a fresh tab. Confirm no replay at the site.

For [website sign-in](../../../../docs/service-integration.md#sign-in-from-chat),
exercise the Chat dialog with synthetic fields. Include the [front proxy](learning.md#l081-trace-private-browser-requests-through-the-chat-proxy)
and enough private updates to exceed the chat burst. Check a throttled
refresh without replaying a command. Verify one POST to the approved
origin, session cookies on the following GET and a protected action through
the Agent. A form receipt cannot prove a login. Check the model input and
saved chat for accidental disclosure. Reject an expired or changed form and
a different conversation. Keep sign-in operations out of the model schema.
Reopen twice on one site, then switch sites in the same conversation.
Check for a fresh key, the current origin and empty fields. Include a
scripted popup with a separate identity service. Verify per-attempt consent
and that only cookies survive the site's login document. A visible password
field alone cannot establish that the key icon will work.

For private view, test a late verification prompt, a page that keeps the
password field open and manual entry from the start. Check that normal
browser actions fail while the user controls the tab. Reopen the dialog,
reject a stale frame and confirm that discard sends no chat message.
Use a disposable password to check the field before and after filling.
The private image must stay masked. Verify that Chat distinguishes a match
from a delayed clear or a shortened value. Keep the dot count constant.
After handoff verify a protected action and check that neither the login
document nor the code appears in a model request or saved chat.

Start with no tab and open a public HTTPS page through the owner's dialog.
Verify isolation before the first observation, rejection of private links
and a fresh key on reconnect. Test both a direct POST and a scripted form
that leads to a code prompt. Replace the field before filling and verify
that no input reaches its replacement. Check that passive updates cannot
keep an unattended session alive.

Check the Agent's tool receipts as well as the answer. For execution metadata
changes, test both the [router and briefing renderer](learning.md#l076-test-the-same-tool-receipt-through-routing-and-rendering).
Keep timing, exit status and truncation independent. The offline
`render-html` test cannot establish live browser access.

## Exploration v2 boundary

- Agent `builder/runtime/src/exploration.rs` and
  `builder/daedalus_runtime/exploration.py` consume the shared
  `builder/runtime/resources/exploration.json` schema. Sandbox `exploration/`
  owns the API, PostgreSQL metadata, snapshot storage and OpenShell controller.
  Consult its `docs/exploration-api.md` and `docs/exploration-architecture.md`.
- The agent signs short-lived grants from trusted user/conversation scope. The
  service validates signature, audience, issuer, profile and scope; v1's shared
  API key and workspace ID do not authorize v2. Switchyard receives tool schemas
  and results but owns neither grants nor job execution.
- Authenticated capability discovery advertises a static contract and does not
  acquire the global metadata mutation lock or verify storage. Check `/readyz`
  separately. Discovery must remain responsive while mutations/snapshot writes
  hold that lock; success is not evidence of job admission or execution health.
- V2 mutations use idempotency keys and generation checks. Retry an uncertain
  service mutation with the same key and arguments; do not apply v1's blanket
  no-replay rule to a keyed v2 request. Agent artifact publication is outside
  that service ledger and requires separate integrity/publication handling.
- Submission returns a run ID, not completion. Cancellation remains nonterminal
  until runtime cleanup is confirmed. Recovery marks ambiguous started runs
  LOST without replay; file checkpoints are not process checkpoints. Proposed
  lessons remain scoped evidence and never change agent policy automatically.
- Use `tests/exploration/test_contract.py` with a disposable PostgreSQL instance,
  never production. Agent `builder/migration/exploration_http_check.py` exercises
  built adapter registration, grants and publication against synthetic peers;
  it does not prove OpenShell isolation or real controller cleanup. Verify the
  built service and host runtime separately when affected and available.
