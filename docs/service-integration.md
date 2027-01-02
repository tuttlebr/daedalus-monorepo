# Developing across Daedalus services

The Kubernetes workflow runs the loop in an offline OpenShell worker.
Local chat keeps the loop in the Rust backend. In both modes the backend
streams model requests through Switchyard and calls authorized tools
directly. This guide describes the source contract. See
the [cluster map](cluster-architecture.md) for the last verified deployment.

The [connector policy](service-connections.md) has a separate
[permission service](../submodules/daedalus-agent/docs/connector-permissions.md)
and clients for chat, schedules and retention. The service calls below
describe the direct integrations.

Run [`./scripts/review-connectors.sh`](../scripts/review-connectors.sh) from
the monorepo root with Python 3.12 and the [Agent connector dependencies](../submodules/daedalus-agent/connectors/requirements.txt).
Select a candidate or pass the directory containing `tests.md` and `bundle/`.
The script checks the report against the release, displays each connector's
interactive and unattended results and saves your assessment in `review.json`.
Press Enter to keep a decision or `q` to resume later.

Run `./scripts/review-connectors.sh --resume` to open the last saved unsigned
review. To choose a different draft, append its candidate directory. Type
`ALL` to accept all 44 results together, including any groups you previously
blocked, or `r` to review by connector. Accepting a denial confirms that the
operation stayed blocked. Once all results pass, choose an expiry and type
`SIGN` to sign and verify offline. Run without flags to verify a signed release.

To revise a signed review, run `./scripts/review-connectors.sh --renew`.
Select the original candidate. Press Enter to review the groups again, or
type `e` to retain the verified verdicts and change only the expiry. Enter
a lifetime in days or a date in `YYYY-MM-DD` format at midnight UTC. The
script writes a separate candidate and prints its path. Sign the new
review with `SIGN`. Deploying it is a separate step. Changes to bindings,
policy or builds require new evidence.

Before stopping a workload, [verify the signed release offline](../submodules/daedalus-agent/docs/connector-permissions.md#verify-before-stopping-a-workload)
with the exact authority image planned for deployment. The check covers all
44 decisions even when the first rollout uses one connector operation.

## Deploy the connectors

On the configured operator host, run `make deploy` from the monorepo root.
The target handles two separate Helm releases in the `daedalus` namespace.
For each one it uses the most recently signed local review. It checks all
44 decisions, test evidence, deployed images, the exact binding and the
reviewed network rules. It stops on an invalid signature or a changed
target. A second run with the same verified inputs keeps the Helm revision.

| Command | What it does |
| --- | --- |
| `make deploy-check` | Check signed releases and live prerequisites without applying a release or issuing a credential. |
| `make prepare-github` | Check the public monorepo's current remote main commit and prepare a private GitHub review. |
| `make deploy` | Resume a pending GitHub review on a terminal, verify signatures, install or renew the selected releases and check each new deployment with a read. |
| `make deploy CANDIDATE="$candidate"` | Select exactly one private candidate directory, including for a staged renewal. |
| `make connector-status` | Read each deployed target once or recover its outstanding receipt. Use `CANDIDATE` to select one. |

For a pending GitHub review, inspect the repository ID, commit and
receiver in the terminal. Use `ALL` to accept all test results or `r` to
review the groups. Choose the expiry, type `SIGN` and unlock the owner key
locally. Leaving the review unsigned stops the command before deployment.
You can also sign separately with `./scripts/review-connectors.sh --resume`.
Each signature covers only the resources in that review.

The [K1 chart](../submodules/daedalus-agent/helm/connector-k1/README.md)
reads one backend Deployment by UID. The [G1 chart](../deploy/connector-g1)
reads the additions and deletions for one commit in the public monorepo.
The authority uses a release-specific bearer to reach the receiver. The
receiver validates that exact request, checks both repository IDs and
requests public data from the pinned GitHub API address without passing
on the bearer. A new commit or changed address needs a fresh review.
Neither release changes chat, repair, HTML delivery or memory routing.

### Set up the operator host

Use Python 3.12 with the Agent connector requirements, PyYAML, Helm 3,
kubectl, the pinned Agent checkout and Context's local `.env`. The owner
review tool maintains `~/.config/daedalus/connector-release/trust.json`
and the encrypted owner key. Keep them on the operator host. Put
`deployment.json` in that same directory, with the independently selected
Kubernetes context and the absolute path of the K1 operator directory.
Keep directories at mode `0700` and files at `0600`. For an existing
installation retain its caller files, database key location and tickets.

```json
{"context":"your-approved-context","k1_work":"/absolute/private/k1"}
```

The [preparation guide](connector-preparation.md) describes how to build
a candidate from private inputs. For GitHub, start with a signed K1
candidate so `make prepare-github` can reuse the verified owner and image
digests. Preparation chooses an unused address in the cluster's Service
range and validates the exact Service with a server-side dry run. The
address is allocated only at installation. The receiver certificate and
operator files live under
`${XDG_STATE_HOME:-$HOME/.local/state}/daedalus-co-design/connector-g1`.
Back up this directory and the K1 operator directory privately.

On first installation the script installs the access rules, checks
effective permissions, creates separate host and enrollment callers, a
database key and a retained journal claim, then enables one authority.
Helm receives configuration and Secret names. The six signed files, public
trust and receiver credentials are mounted separately. The GitHub receiver
stores a hash of its credential. Its TLS certificate lasts a year.
Caller registrations last 30 days. A GitHub registration lasts up to
30 days or the signed expiry, whichever comes first. Run `make deploy`
during the final day of a registration to rotate it without changing the
binding. If a Secret update is interrupted, rerun the same command to
finish it. Use `make prepare-github` for a new TLS identity before the
certificate expires. A changed identity requires a new signature.

### Recover a connector rollout

An upgrade saves the prior Helm values, manifest and an online SQLite
backup under the private operator directory. Helm rolls back a failed
upgrade. A failed read check restores the previous revision when no ticket
is outstanding. If dispatch may have occurred, keep the ticket, claim and
key. Run `make connector-status` against that release to fetch the receipt.
If the receipt remains unresolved, reconcile it against the authority
journal before attempting another deployment. To restore a settled earlier
release, select its still-valid candidate explicitly with `CANDIDATE`.

## Verify a connector status read

The [K1 chart](../submodules/daedalus-agent/helm/connector-k1/README.md) runs
the permission service independently of the chat workflow. Use the
[operator command](../scripts/connector_status.py) from a trusted terminal
with access to the selected Kubernetes context. The private deployment
directory contains the signed `bundle/`, plus separate `callers/host.token`
and `callers/enrollment.token` files. Supply the trusted public key file
separately. Keep the directory owner-only and each token file at mode 0600.

```bash
python3 -I -B scripts/connector_status.py "$work" --context "$context" --trust "$trust"
```

The command checks the target UID and release, enrolls a short-lived
Pod-bound credential and submits one status request. It checks the receipt
against the Deployment and disconnects. An unresolved `k1-ticket.json`
changes the next invocation to receipt recovery only. Preserve the ticket
and investigate the journal before attempting another read.

## Follow a tool-backed answer

```mermaid
sequenceDiagram
    participant UI as Frontend and stream worker
    participant Agent as Trusted Agent backend
    participant Worker as OpenShell worker
    participant Gateway as Switchyard
    participant Judge as Decision service
    participant Model as Answering provider
    participant Tool as Context or Sandbox API
    UI->>Agent: Authenticated chat request (SSE)
    Agent->>Agent: Prepare memory, history and allowed tools
    Agent->>Worker: Run instructions, history and filtered tools
    Worker->>Agent: Request a model turn
    Agent->>Gateway: History and available tool schemas
    alt Blended automatic route
        Gateway->>Gateway: Evaluate recent history locally
    else Automatic route with a task classifier
        Gateway->>Judge: Classify the whole task
        Judge-->>Gateway: Category or fallback signal
    end
    Gateway->>Model: Request with selected target defaults
    Model-->>Gateway: Streamed response with tool call
    Gateway-->>Agent: Model stream
    Agent-->>Worker: Model stream
    Worker->>Agent: Proposed tool call
    Agent->>Agent: Check tool arguments, scope and approval
    Agent->>Tool: Validated, authorized tool call
    Tool-->>Agent: Result and source or execution metadata
    Agent-->>Worker: Model-visible result
    Worker->>Agent: Request continuation
    Agent->>Gateway: History including tool result
    Note over Agent,Gateway: The continuation carries the serving target
    Note over Gateway: Stage evaluates the result. A task classifier reuses the target.
    Gateway->>Model: Continue on the resulting target
    Model-->>Gateway: Streamed answer
    Gateway-->>Agent: Answer events
    Agent-->>Worker: Answer events
    Worker-->>Agent: Stream events and finish
    Agent-->>UI: Complete after worker teardown
```

The backend supplies credentials and checks approvals. One run can retrieve
a document from Context, use the v1 API to run a program in an OpenShell
sandbox and include both results in the next model call. On this site,
even a text reply requires worker launch and teardown. Measure preparation,
broker startup, Switchyard streaming and verified teardown separately. Compare with a
direct request using the same model, history, instructions and tool schemas.

The frontend authenticates users, admits jobs and stores chat state in Redis.
Stream workers consume backend SSE, persist output and notify the browser over
WebSocket. The frontend's optional OpenAI/Anthropic compatibility API enters this
same queue and executes Agent tools when using the `daedalus` application alias.
Its optional `daedalus-model` alias forwards inference without the Agent loop.
Direct clients of Switchyard's `/v1` API must execute any tool calls the model returns.
See the [Agent request path](https://github.com/tuttlebr/daedalus-agent/blob/main/docs/architecture.md#request-path)
and [compatibility API](https://github.com/tuttlebr/daedalus-agent/blob/main/docs/compatibility-api.md).

## Connect the model path

Configure the Agent's selected workflow and backend environment together:

| Agent setting | Role when using Switchyard |
| --- | --- |
| `TOOL_CALLING_LLM_MODEL_BASE_URL` | Gateway API root reachable from the backend, ending in `/v1` |
| `TOOL_CALLING_LLM_MODEL_MODEL` | `daedalus` for the automatic route |
| `TOOL_CALLING_LLM_MODEL_API_KEY` | Credential field used by the Agent client; upstream provider keys belong to Switchyard |
| `llms.<name>.api_type` in workflow YAML | `responses` or `chat`, matching the intended client protocol |
| `workflow.model_profiles` | Lists allowed explicit client choices |

Configure the Agent client for the selected gateway. Supply upstream
provider credentials to Switchyard through the
`api_key_env` references in its selected configuration. A direct-provider Agent
setup instead needs that provider's actual credential. Frontend application API
keys authenticate a different API and should not be sent to the gateway.

Switchyard owns routing. An interactive client can choose a public alias
with `model_profile`. The full workflow allows `low`, `high` and `max`.
The Agent forwards the choice as `daedalus/<profile>`. Omitting the field
leaves chat and summaries on `daedalus`. The minimal local workflow has no
profile list. A skill load never changes the requested name.

Select a root `routes_*.toml` file in Switchyard and follow its includes.
The [public aliases](../submodules/daedalus-switchyard/config/routing/aliases.toml)
and [workload routes](../submodules/daedalus-switchyard/config/routing/workloads.toml)
are separate from automatic classification. A scheduled execution uses
`daedalus/autonomy` on the main Agent connection. Plan previews and direct
compatibility requests use the main model. Configure target selection and
fallback in Switchyard. Keep provider-specific reasoning settings separate.

**Upgrade Switchyard first.** Confirm that every replica serves the new
workload names before upgrading the Agent and Hindsight. Older callers
continue to work through the retained public aliases. Older gateway replicas
cannot serve the new names. Roll back both callers before reverting the
gateway. Preserve `AUTONOMOUS_LLM_MODEL_BASE_URL` and
`AUTONOMOUS_LLM_MODEL_API_KEY` for Kubernetes MCP when removing the
obsolete model override.

The [blended profile](../submodules/daedalus-switchyard/routes_blended.toml)
uses the [stage router](../submodules/daedalus-switchyard/config/routing/stage.toml).
Automatic requests start on `low`. The local worker serves
[`OBLITERATUS/Inkling-2-Mini-OBLITERATED`](cluster-architecture.md#model-routing-weights-and-gpu-execution)
under the existing name `thinkingmachines/Inkling-2-Mini`.
Repeated tool timeouts or a local availability failure can switch the
request to `high`. OpenRouter receives the conversation and tool results
for both `high` (Mistral 5 Nano) and explicit `max` (Mistral 5 Flash).
On blended, the scheduled and background memory routes select the local
target with no hosted fallback. A manual `low` choice has the same locality
on this profile. The Agent echoes a selection only from the gateway's
`x-model-router-selected-model` response header on automatic continuations.
Stage re-evaluates each request. Decision profiles can use that receipt to
continue the same run on another replica.

The blended profile enables `fallback_on_not_found` on the local client.
When Dynamo is reachable but its model is still registering, a generation
request can return HTTP 404 before the first event. With the matching
[Switchyard patch](../submodules/daedalus-switchyard/patches/model-not-found-fallback.patch),
automatic requests can then use `high` without repeating the local call.
An explicit alias or a request referring to a stored response or conversation
keeps the 404. Upgrade the image and routes together. To diagnose an empty
answer, match the Agent's first model call to the gateway status by correlation
ID and check whether the Agent received a stream event.

An opening event can precede a long wait for the answer. On managed
Responses streams the Agent requests `x-daedalus-progress: 1`. Switchyard
forwards that opt-in only to clients with `dynamo_progress = true`. The
[Inkling frontend](../submodules/daedalus-dynamo/runtime/inkling-2-mini/README.md)
reports the first generated token count and subsequent increases at most
once per second, including during private reasoning. A frame contains
only `{"type":"daedalus.generation","output_tokens":42}`.

Each attempt starts a new count. An increase renews the model inactivity
timer and the local interactive chat timer. The Agent keeps these frames
out of answers and usage. A socket keepalive cannot establish generation,
and a terminal response is still required. A wait before the first token
can still expire. Deploy Switchyard's image and blended profile together.

After a successful tool call, check the
Agent's [inactivity limits](../submodules/daedalus-agent/docs/operations.md#timeouts-and-tool-concurrency)
and `post_tool_stream_activity` for the longest gap. Compare the same period
with the serving worker's prefill, generation and waiting requests. Check
the completed tool results and the next model input separately. The Agent
can omit a duplicate MCP text block from that input while keeping both
representations in the activity event.

An interrupted answer can also follow a completed model stream. Check
`model_call_failed` and `model_retry_scheduled` for `malformed_tool_arguments`.
After a successful tool result, interactive chat can ask the model to
correct a rejected batch once. The Agent retains the earlier results,
discards all proposals in the rejected batch and checks each fresh call.
For a confirmed context overflow, the Agent can instead archive large
read-only MCP results in the user's Redis cache and give the model an exact
[retrieval reference](../submodules/daedalus-agent/docs/long-running-workflows.md#context-during-a-run).

The other shipped profiles use the [Nemotron classifier](../submodules/daedalus-switchyard/config/decision/nemotron.toml)
and [task policy](../submodules/daedalus-switchyard/config/routing/four-category.toml).
Switchyard checks the Decision API's model and context, fits the classification
prompt and reuses the served tier across task continuations. On those profiles,
images and classifier failures go to the configured default. The answering
model receives the full request. Use the [classifier checks](../submodules/daedalus-switchyard/docs/standalone-decision-routing.md#check-a-routing-change)
only with a Decision profile. Test Stage with tool sequences and fresh requests
in the same conversation.

For a Dynamo-backed target, trace the configured base URL to the shared
inference gateway or the model's frontend Service. Match its served model ID
and release to the resolved recipe before comparing runtime settings or stream
behavior. [Dynamo model recipes](https://github.com/tuttlebr/daedalus-dynamo/blob/main/docs/model-recipes.md)

Gateway generation responses are SSE, including when a direct caller omits
`stream` or sends `false`. Use a streaming client. The Agent's frontend
compatibility API can aggregate a completed Agent run into a non-streaming
response; that is a separate consumer-facing contract. Provider-affinity headers
come from the selected gateway client configuration. The agent supplies routing
identity separately from the provider affinity setting and the per-attempt
correlation ID.

The Agent's source verifier also calls the configured model. Set `api_type`
to `chat` for a Chat-only endpoint. The default is `responses`. When testing a
provider, send a correction after a provisional verdict and confirm the next
Agent turn sees the [completed answer](https://github.com/tuttlebr/daedalus-agent/blob/main/docs/responses-accumulation.md#text-responses-for-python-tools).

The Create workspace submits an authenticated job to the Agent frontend
at `/api/images/jobs`. The frontend checks ownership and capacity in Redis
and calls the Agent's `/v1/images/generate` or `/v1/images/edit` endpoint.
Create runs outside the chat worker. It uses the configured image generation
or augmentation provider directly. The browser polls the job, then reads
the selected output through the authenticated generated-image route.

Create uses streaming Responses to prepare an optional image brief. When the main
model endpoint serves only Chat, configure a Responses endpoint with the
[image prompt settings](https://github.com/tuttlebr/daedalus-agent/blob/main/builder/visual_media/README.md).
Check the prompt sent to the image service against the saved image context.
An exact prompt bypasses this step. Failed planning leaves a visible warning.
For a lost submission response, use the browser's submission ID to look up
the existing job. A partial image ID only identifies a preview. Confirm
the completed event or finished JSON response, the job's final IDs, and
the [History outcome](https://github.com/tuttlebr/daedalus-agent/blob/main/frontend/RELIABILITY.md#image-history-and-job-leases)
before considering a second request.

For an automation preview, match the Agent's `model_forward_started` event
with `origin=autonomy_plan` to Switchyard by correlation ID. Then check the
frontend validation result. It can accept a single complete JSON draft after
a short introduction. Saving requires a separate request and a fresh check
of the selected tools.

For scheduled tasks, compare the tool list after connection with the saved
rule. The Agent filters discovery results and enforces the budget at dispatch.
Match the backend run ID to the worker's `run_committed` event for the saved
status. A completed model request can yield a partial outcome. If a report
arrives before a required read after a write, the Agent can offer scoped
verification reads before requesting a fresh report. Count the writes at
the destination and check the later read. For memory, compare the recalled
facts with the intended changes. The worker checks the report against the
task it started. If only the public result is invalid, the next model turn
can replace it while the Agent keeps the findings. A missing or blank note requires
a valid correction. Verify the scheduled follow-up as well as the model's
response. See [report validation](https://github.com/tuttlebr/daedalus-agent/blob/main/docs/autonomy.md#validation).

For [scheduled feedback](../submodules/daedalus-agent/docs/autonomy.md#how-scheduled-work-learns),
the frontend stores the owner's rating on the completed run in that account's
Redis state. The worker reads it when claiming a later matching task. A
runtime `autonomy_report_correction` event also records a report issue even
when the worker commits a successful result. Check the next claim and the
rule revision before diagnosing stale advice. This path has no dependency
on Hindsight retention.

For missing stories in an [interactive briefing](../submodules/daedalus-agent/docs/tool-correctness.md),
check the Agent’s RSS discovery and web search calls separately. The Python
feed tool fetches the selected feeds and sends their entries to the configured
reranker. A successful batch can contain an empty or unavailable feed.
If ranking fails, discovery returns entries in feed order. Check the
publication dates and the article reads that followed before attributing
a gap to model selection or rendering.

For a standard daily edition, compare `briefing_feed_candidates` with the
`stories` and `feed_headlines` counts in `briefing_rendered` for the same
run. The Agent carries recent ranked links through renderer retries. The
renderer removes links already cited in the edition and limits “From your
feeds” to four publishers. These headlines appear separately from stories
based on article reads. Focused and steered requests skip this supplement.

For a stalled [interactive briefing](../submodules/daedalus-agent/docs/operations.md#timeouts-and-tool-concurrency),
compare the Agent's `briefing_stream_activity` event with the same model call
in Switchyard and the serving frontend. A successful stream opening can
precede a long gap between tool argument updates. Check the terminal response
for the rendered edition or sourced text and verify that a retry kept the
completed reads.

On each required briefing repair, Switchyard carries the named renderer
choice and `parallel_tool_calls=false` to the selected provider.
The Agent counts unreadable arguments and schema rejections separately
from the six validation attempts available to each HTML delivery tool.
For a staged page, `sandbox_html_response_tool` reports how many file
checks remain. The model can correct the file in the same workspace.
Check `briefing_renderer_retry` and `briefing_text_fallback` separately.
After a final read or schema rejection, the Agent can use the remaining
evidence for one text-only answer without repeating the research.

If the reader received text, look for `tool_batch_rejected` before the first
renderer call. The Agent can correct a redundant masthead, an empty lead
image and misplaced fantasy rows before dispatch. Check for
`briefing_envelope_normalized`, then verify the renderer result and the
closing HTML tag. The [renderer contract](../submodules/daedalus-agent/docs/tool-correctness.md)
describes which conflicts still require a corrected draft.

For [personal schedules](../submodules/daedalus-agent/docs/autonomy.md#personal-scheduling),
the Agent chart assigns logins and tool lists. The signed-in user enables
their custom tasks separately. Verify that the private planner sees the
restricted catalog and that the worker enforces it for imported tasks too.
Use the second login with the browser closed, then reopen Chat and check
the notice, saved result and acknowledgement. The primary account keeps its
own built-in schedule. Route selection and memory retention grant no permission
to run background work.

## Connect the information layer

Each Context service has its own API. Generate their settings from the Context root.

```bash
make render-agent-env
```

The output contains endpoints, model IDs and readiness policy. Merge those values
into the Agent deployment and provision credentials separately. When the Agent
Helm chart enables retrieval, translate the generated Milvus/readiness values
into `retrieval.*`; generic backend environment overrides cannot replace them.
The [Agent operations guide](https://github.com/tuttlebr/daedalus-agent/blob/main/docs/operations.md#runtime-configuration)
lists the exact mapping.

### Curated search

Context publishes sources and refreshes shared domain collections. A refresh
discovers URLs or published PDFs, extracts and chunks content, embeds documents,
and writes to Milvus. The Agent's domain retriever resolves a configured domain
to its collection alias, embeds the query, searches Milvus, and optionally reranks
the candidates before returning passages and source metadata to the model.

Query and document embeddings must share the model revision and vector space,
including role/prefix handling, dimensions, normalization and truncation. Use
Context's `stack/rag-schema.yaml`, component lock and collection contracts when
changing either side. An embedding change can require a new collection generation;
service deployment alone does not re-embed stored documents.

The [retriever profile](../submodules/daedalus-context/nemotron-retriever/chart/values-daedalus.yaml)
opts both model servers out of vLLM usage reports and Hugging Face Hub telemetry.
Keep those settings when replacing the Helm `extraEnv` lists. Model downloads
and local health checks remain available.

The Agent uses `/rerank` and `results[].relevance_score`; NIM-compatible clients
use `/v1/ranking` and `rankings[].logit`. Scores are raw logits. The Rust domain
retriever preserves vector order if reranking fails or exceeds its search
deadline. Source identifiers survive in the tool result so the model can cite
the retrieved evidence. Existing search can continue while ingestion is down,
although new or refreshed content will be unavailable.

### Private uploads and memory

Private uploads use Agent-owned document APIs, user scope, collection metadata
and object storage. They can share NV-Ingest, embeddings and Milvus with curated
retrieval, but Context's refresh scheduler does not own their lifecycle.
Configure `NV_INGEST_HOST` and `NV_INGEST_PORT` for Agent ingestion; setting only
`NV_INGEST_ENDPOINT` is insufficient. Keep `EMBEDDING_MODEL` and
`EMBEDDING_NIM_MODEL_NAME` aligned: the latter identifies the embedding space in
upload metadata.

The Agent derives a bank from the authenticated user and calls Hindsight
directly for recall and retention. During interactive preparation it keeps
memory reads that finish before the shared deadline. Autonomous requests skip
automatic memory injection. Explicit memory tools report failed reads and
writes to the Agent's [loop guard](https://github.com/tuttlebr/daedalus-agent/blob/main/docs/tool-correctness.md).
If an autonomous write loses its response, the reservation prevents a replay.

The [Agent's page rules](../submodules/daedalus-agent/builder/nat_helpers/src/nat_helpers/hindsight_page_rules.json)
keep the strongest task match and allow one scoped preference to accompany it.
Historical questions start page search and fact recall together. The Agent
sends `rerank_limit=64` for automatic low-budget recall. Hindsight applies the
lower ceiling and batches long local reranking requests. Check the evidence
returned inside the chat deadline as well as the
[full page bodies](../submodules/daedalus-hindsight/docs/constellation-automation.md).
When both lack evidence that the underlying facts contain, check the
[summary definition](../submodules/daedalus-hindsight/tools/hindsight-mental-models/daedalus-agent-profile.json).
Repeat the full refresh and check adjacent topics before accepting a change.

For a missed preference, compare the [first six API and Agent facts](../submodules/daedalus-hindsight/docs/constellation-automation.md#facts-only-paraphrase-check)
on the same paraphrases. The [REST adapter](../submodules/daedalus-hindsight/docker/recall_intent.py)
can add a topic cue to an unfiltered request that prefers observations and
accepts all three fact types. The original question stays in the same search.
Review the actual returned text, especially a correction near the end of an
observation. In the Agent, the complete payload shares a 6,000-character
limit. When an explicit search asks for briefing health preferences,
the memory tool keeps the requested result count and skips unrelated topics.

The Agent also starts parallel recall for targeted questions about
corrections and current preferences. It carries event dates and
retires cached session briefs after explicit changes. The
[Hindsight API image](../submodules/daedalus-hindsight/docs/local-text-routing.md#reusing-nemotron-computations)
can reuse numeric model outputs while reading current records on every
request. An observation linked to a fact it replaces can take that fact's
position before the token limit applies. To check a change, repeat the
question after correcting a fact and inspect the next model request.

For a direct preference read the Agent derives the bank from the authenticated
identity. It never accepts a bank ID from the prompt. The API checks for
the active version of an explicit instruction and for a unique fresh page
in that bank. A missing or ambiguous mapping, failed refresh or unavailable
endpoint falls back to search. For a mixed task the Agent reads its ranked evidence and
scoped preferences in parallel under the same deadline. Use the [preference contract](../submodules/daedalus-hindsight/docs/daedalus-agent-integration.md#current-preferences-and-summary-reads)
to trace a correction, withdrawal or expired exception.

The Hindsight deployment installs [the version table and trigger](../submodules/daedalus-hindsight/scripts/preferences.sql)
before the Agent starts using the feature. A structured explicit write
supersedes the same identity, scope and key in one database transaction.
Versions refer back to the retained document. Recheck older summaries
when a current fact changes and keep authorization in the application.

Hindsight owns the API images and database.
Context can deploy Hindsight and supply its embedding and reranking services.
Before enabling memory, check the model for each Hindsight role against the
selected gateway routes. The chart sends `daedalus/hindsight_retain`,
`daedalus/hindsight_consolidation` and `daedalus/hindsight_refresh` for
background text operations. Interactive reflect and vision use `daedalus`.
Check every reachable provider, including fallback. An operation's reasoning
setting alone cannot enforce locality. Redis chat
history, Milvus documents and Hindsight memory have separate retention rules.
[Hindsight integration](https://github.com/tuttlebr/daedalus-hindsight/blob/main/docs/daedalus-agent-integration.md)

### Infrastructure tools

The Agent connects directly to Kubernetes and UniFi MCP servers using their
configured endpoint and bearer token. Workflow exposure filters and approval
policies control which tools the Agent can call; server permissions still apply.
Large tool groups can advertise a `__connect` entrypoint and expose their full
authorized schemas after discovery.

Context marks Kubernetes inspection tools as read-only in MCP discovery.
The Agent applies its own task and approval policies independently. A cluster
task can use `getRolloutStatus` to verify the workload after a restart. Both
Agent clients redact exact echoes of request credentials in tool results.

Check a mutation's returned result and relevant resource state before retrying.
The Agent distinguishes tool errors, JSON-RPC errors and uncertain transport
outcomes, and does not automatically replay uncertain mutations. The resulting
tool output goes into the next model request through Switchyard.

### GitHub repositories

Configure `GITHUB_PAT` for the [Agent workflow](../submodules/daedalus-agent/backend/tool-calling-config.yaml)
to connect to GitHub's remote MCP server.
Keep the `X-MCP-Tools` header and the local `include` list in sync. Chat starts
with `github_mcp_server__connect`. Pull request search is available, while
creation and merge are excluded.

For an edit, use `fork_repository` if needed, then `create_branch` on the fork.
Check the fork owner and branch before approving a commit. Use
`create_or_update_file` for one file or `push_files` for a single commit
across files. Each write needs separate approval. When the result is saved,
the approving tab resumes the task in a new chat job. If the chat was closed
or the next job could not start, use **Continue task** under the latest
GitHub result. Verify the commit on the new branch. The token and repository
rules determine whether GitHub accepts the operation.

### Place lookups

In chat, `geocoding_mcp_server__connect` loads two read-only tools from the
in-cluster geocoding service over Streamable HTTP. The
[Agent workflow](../submodules/daedalus-agent/backend/tool-calling-config.yaml)
controls which operations are available. The geocoding deployment manages
the network policy that allows the backend to reach the MCP server on TCP
port 8000.

`find_places` returns GeoJSON points for addresses, cities and landmarks.
Pass the first coordinate as `longitude` and the second as `latitude` to
`reverse_geocode`. A nearby result is approximate. Keep the OpenStreetMap
attribution when displaying results.

## Connect execution and artifacts

Choose the API according to the work:

| | Synchronous v1 | Exploration v2 |
| --- | --- | --- |
| Agent tool | `llm_sandbox_tool` | `sandbox_exploration_tool` |
| Configuration | `LLM_SANDBOX_BASE_URL`, `LLM_SANDBOX_API_KEY` | `EXPLORATION_BASE_URL`, `EXPLORATION_GRANT_KEY` |
| Request | Synchronous command with optional staged/collected files | Submit a run, then poll its status |
| Identity | Service authentication and an opaque workspace ID | Signed owner/conversation/profile grant |
| Persistence | Optional files in one pod until expiry or replacement | Accepted file snapshots in object storage; metadata in PostgreSQL |

OpenShell 0.1.14 runs general v1 commands and v2 experiments. The private
broker launches command workers and isolated Agent workers. The exploration controller
launches durable jobs directly through the gateway.
For a staged upgrade, install clients that accept both `bubblewrap` and
`openshell` on v1 discovery before changing the executor. Preserve the v1
Service, bearer key, routes and workspace identity. Install the private
broker with the exploration stack before the v1 adapter. Deploy the matching
Agent worker digest there before enabling `agentWorker.enabled` on the backend.
See [worker rollout and rollback](../submodules/daedalus-sandbox/docs/exploration-operations.md#worker-rollout-and-rollback).

With `agentWorker.enabled: true`, the backend opens the broker connection
during preparation. It checks tool scope before passing the task to an offline
worker. The worker parses model replies and proposes calls. The backend
selects Switchyard, authenticates each tool request and owns publication.
In either mode, a generated command gets its own
workload. Only a standalone `render-html` request selects an offline WebKit
Pod. The private broker authenticates that Pod over mutual TLS and waits for
its UID to disappear before allowing the workspace update. Correlate previews
by request ID and Pod UID. Live Firefox sessions stay on the signed browser
service. For isolated loops, match the worker request ID in the backend's Phoenix span to the
broker's sandbox ID and deletion result. If the supervisor trace relay is
enabled, use the same ID to find its worker span. Keep command request IDs
distinct from exploration run IDs and per-call Switchyard IDs.

V1 discovers `/v1/commands` (an alias of `/v1/capabilities`) and executes
`POST /v1/execute`. The Agent's `list_commands` reports the lower of the
service and Agent timeout limits. Prefer `argv` with staged files. Offline `check-*` and `lint-*`
wrappers use image-owned settings and require dependencies to be staged; they
do not install packages. Check `exitCode`, timeout and truncation fields to
decide whether the work succeeded. The default isolated network also applies
to programs such as `curl`.

For v1, compare the command result with the next model receipt. A failed
command must carry an error on the original call ID. A targeted read needs
one matching file. A truncated preview can still be useful. The service
collects files even after a command fails, so the Agent checks the exit
code and timeout before uploading a complete file. Verify zero publisher
requests after either failure and a single upload for a successful
`publish_file` call.

The Agent's Python briefing renderer stages its resources with the v1
render command and collects HTML with the subsequent validation command.
Both calls use the same trusted workspace. Check the validation report
and exact file path before delivery.

V2 runs offline Python/data experiments in fresh OpenShell runtimes.
During restore, [`Runtime.stage`](../submodules/daedalus-sandbox/exploration/runtime.py)
groups small files into bounded archives. Session generations and mutation
idempotency keys protect file updates. Recovery restores accepted files.
Process memory is lost. If a run started and its outcome is uncertain,
cleanup marks it lost without replay.
There is no automatic fallback between v1 and v2.
See [Sandbox architecture](https://github.com/tuttlebr/daedalus-sandbox/blob/main/ARCHITECTURE.md).

For either API, the Agent checks the returned bytes and calls the frontend's
authenticated artifact publisher. Configure `DAEDALUS_ARTIFACT_PUBLISH_URL`,
the internal credential and Agent object storage alongside the sandbox connection.
The Agent returns a link only after validating the publisher's successful
response. A server error or unreadable receipt can follow a completed upload.
The Agent reports the uncertainty without repeating the upload.

### Check a saved automation’s browser and document

Release the Sandbox browser with `follow` support before updating the Agent backend,
autonomy worker, frontend and workflow together. Keep the existing browser
endpoint, signing key and website sign-in route. A previous worker or frontend
can still use the text report. An older browser cannot follow navigation
references from the new scheduled menu.

For a [website lookup](../submodules/daedalus-agent/docs/autonomy.md#check-a-website),
check that the saved rule names `browser_tool`. Both the owner relay and the
worker derive the tab scope from the authenticated account and saved revision.
Use a disposable site to verify navigation, private sign-in and a subsequent
**Run Now**. Confirm another task cannot resume the same tab. Check the
value visible after clicking, as a successful request alone cannot establish
that the site granted access.

For an HTML daily summary, trace `briefing_renderer_tool` through the
validated report and the worker’s `autonomy_document` event. The worker
commits the page and its run together. The frontend fetches the page by
run ID only when viewed. Compare the rendered page in the dashboard and
fullscreen with the tool’s output. A short text report is expected alongside
the page. A rejected report must leave no accessible document.

For a custom page, compare the workspace used by the native sandbox writer
and the Python HTML collector. They must agree for one signed-in user and
execution ID. A retry with a new run ID must start with a different workspace.

### Use websites from Chat

The interactive browser uses Firefox in a separate worker. Install the [browser release](https://github.com/tuttlebr/daedalus-sandbox#interactive-browser)
before updating the Agent backend, frontend and workflow together. Both
services derive their browser signing key from the sandbox credential.
Use HTTPS for Chat. No user password belongs in deployment configuration.

Ask the agent to open a public page and describe the task. It can search a
site, follow links, use menus, choose options and fill forms. Plain text
lookups can still use the scraper. Tell the agent which site and details
it may use before it fills a form. The site can read fields immediately.

The agent can submit forms directly when you ask it to. To inspect a form
before sending, ask for a review. Choose **Review website action** above
the message box. Check the site, any separate destination, the button or link
and the visible fields. **Approve once** lets Firefox click the control
and asks the agent to check the result. The site may still need an email
confirmation or another step. **Cancel action** closes the tab.

The review expires after two minutes. If the page changed, ask for a new
review. If a response was lost, check the site before repeating the action.
Website scripts can also react to ordinary interactions. Use an intercepted
fixture when testing submissions. Verify an actual form receipt separately
from the click.

Firefox waits for automatic website checks. For research the agent can
try another public source. If you need to finish a check yourself, choose
**Finish website check** above the message box. Confirm the site address
in the private view. After the check, choose **Return to agent**. For a
click-only check, Chat lets you share the page so the agent can continue
where you left off. If you type privately, sign in or change sites, Firefox
opens a fresh tab with the site’s cookies when you return control.

An older worker rejects the new operations. Keep the Agent workflow and
images together when rolling back and restore them before the worker.
Replacing the worker ends open tabs.

### Sign in from Chat

In an existing chat, ask the agent to open the HTTPS login page. Choose
**Website sign-in** beside the message box. If the chat has no open tab,
enter a public address such as `example.org/login`. Firefox opens it in the
sandbox with the agent paused. Omit query parameters and private links.

Check the displayed origin and enter credentials only in the dialog.
Chat sends the encrypted form outside the model request and chat queue.
The worker posts standard forms directly to that origin. For supported
JavaScript forms, Chat asks for permission on each attempt because the
site's scripts and identity provider can receive the credentials.
Allow 10 to 15 seconds for a scripted login. Reopen the dialog after
switching sites. **Check again** reads the current page without repeating
a submission.

The private view posts each command and frame refresh to
`/api/chat/website-sign-in`. Keep that exact path separate from chat starts
in any proxy in front of Chat. The [Agent chart](../submodules/daedalus-agent/helm/daedalus/templates/config-nginx.yaml)
uses the API rate and burst settings with a separate per-IP counter.
When a request is throttled, wait briefly and choose **Refresh** in private
view, or **Reconnect** if the first frame has not arrived.

If a form stays open, the site requests a code or the worker cannot confirm
a handoff, Chat opens the private view. You can also choose
**Open private view** before submitting. The worker blocks agent access
to the tab.

Check the displayed address. The site's scripts and sign-in provider can
read your input. Click the site's field, enter the value below the page
and choose **Fill password** or **Fill code**. Dots indicate a nonempty
field. **Password filled** confirms the field kept the value you entered.
Click the site's own button to sign in. Use **Keyboard** for Tab or Enter.
Chat checks for delayed changes. **Refresh** checks again.

**Hide** keeps the agent paused. Reopen the key in the same chat within
five minutes to resume with the same cookies and page storage.
**Discard tab** ends the session.

On the original site, choose **Return to agent**. The worker opens a
clean tab with the cookies that match the original host. It preserves
their path restrictions. Local storage, session storage and cookies
specific to a separate identity provider stay behind. The agent checks
access before continuing. Sessions end after five minutes of inactivity,
30 minutes total, or a worker restart. [Supported forms](https://github.com/tuttlebr/daedalus-agent/blob/main/frontend/README.md#website-sign-in)

## Develop and check a change

Start from the component that owns the behavior, then test its immediate consumer.
The repositories provide different local checks:

| Repository | Useful starting check | What it covers |
| --- | --- | --- |
| Agent | `make help`, then the focused checks in its contributor guide | Rust, Python, frontend and built backend contracts |
| Switchyard | `python3 -m unittest discover -s tests -v` | Route composition and gateway contracts; HTTP tests need `SWITCHYARD_TEST_BINARY` |
| Context | `make validate-context` | Stack contracts, contract tests and seven owned charts without cluster access |
| Sandbox | `python3 -m unittest discover -s tests -v` | V1 server/tooling and deployment contracts; v2 database tests use a separate disposable database |
| Hindsight | `make validate` | Pinned chart, environment overrides, storage, recovery and routing contracts |
| Dynamo | `make check-recipe "$recipe"` | Lints and renders the selected recipe, including its inherited values |

For a model transport change, exercise the built Agent through the built gateway
with a synthetic provider, including a tool continuation and a terminal error.
For retrieval, use a known query and expected source passage through the Agent's
tool. For sandbox work, stage a small program, check its result, then publish and
download a generated artifact.

Use `x-request-id` and Agent model-call logs to trace a model attempt. A gateway
retry may reuse that ID, while another Agent attempt receives a new one. Keep
MCP session IDs, ingestion job IDs, sandbox execution IDs and exploration run IDs
as their own identities. See [Agent runtime logs](https://github.com/tuttlebr/daedalus-agent/blob/main/docs/operations.md#runtime-logs).

## Find the failing connection

Use the last successful step to narrow a problem before changing configuration:

| Symptom | Start with |
| --- | --- |
| Chat is queued but never reaches the backend | Frontend admission, Redis queue and stream-worker logs |
| Routing finishes but no model event arrives | Join `model_call_started` to Switchyard by correlation ID. Check the selected provider and compare the effective `DAEDALUS_LLM_TIMEOUT` with the Agent's 30-minute run deadline. Stream keepalives can continue while the provider is silent. |
| A stream opens after tools and times out before any text | Check `post_tool_stream_activity` and the [provider path](#connect-the-model-path). Compare input size, time in the queue and the gap between provider events. |
| Backend is ready but model calls fail | Effective model URL, API type, alias and gateway/provider credentials |
| Stage switches to the recovery model after successful commands | Check the served target, look for negated timeout text in tool output and check the configured hold period |
| A Decision profile always falls back | Decision-service discovery, tokenizer and classifier deadline |
| A direct gateway client expects JSON but receives events | Consume SSE, or use the Agent compatibility API's non-streaming run response |
| Curated search works but new documents do not appear | Refresh Job completion, source status, NV-Ingest and collection generation |
| Curated search works but private uploads fail | Agent upload settings, user-scoped collection metadata and object storage |
| Sandbox execution succeeds but the file cannot be downloaded | Collection completeness, frontend publication response and authenticated download |
| An MCP mutation loses its connection | Inspect the resource state before deciding whether another mutation is needed |

`/health` on Switchyard does not call the classifier or answering
provider. To check sandbox execution, run a command through the Agent. After a
repair, repeat the task that failed.

## Deploy a connected stack

Deploy from each owning repository. Agent, Switchyard, Sandbox and Context
build and publish the selected images they maintain. Hindsight reconciles its
pinned chart and checks database storage. Dynamo takes a values file and builds
images when its recipe calls for them. Configure the models,
Context components and sandbox APIs your workflow needs. A classifier profile
also needs its decision service. Then give the
Agent their endpoints and credentials. Select Context dependencies explicitly.
Its Compose file defines images for the Kubernetes deployment.

For a [Dynamo Operator upgrade](../submodules/daedalus-dynamo/README.md#upgrade-the-dynamo-operator),
keep the model release in place. The operator reconciles existing graphs and
their adapters. Recreating a graph changes which operator defaults it inherits.
Check the served IDs, context limits and tool continuation through Switchyard
and the Agent after the controller rollout.

Update both ends of each network connection: backend egress and provider ingress,
including their actual namespaces, labels and ports. Service environment variables
do not generate those policies. Preserve existing NodePorts, ingress routes and
ordinary LAN clients when changing an installation. The Agent chart's exploration
integration also requires its signer Secret even before the first tool call.

Use the owner's deployment guide for backups and rollout verification. Agent
runs live in the backend process, v1 files live in sandbox pods, and v2 accepted
files live in durable storage; a rollout has different recovery consequences for
each. Corpus publication and collection refresh are separate data operations.
Switchyard deployment includes real provider capability calls, so a local config
review should use its offline tests rather than `make deploy` or `make test`.
