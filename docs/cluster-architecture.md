# Daedalus on Kubernetes

Each Agent run uses an offline OpenShell worker for the model loop.
The Rust backend authorizes tools and sends requests through Switchyard's
Responses API. The blended profile starts automatic requests on
local Inkling. A retry or continuation can send the conversation and tool
results to OpenRouter. Selecting `low` in Chat uses Switchyard's local
`daedalus/low` alias. Scheduled work and memory processing have their own
[workload routes](../submodules/daedalus-switchyard/config/routing/workloads.toml).

## System overview

```mermaid
flowchart TD
    client["Browser"] --> edge["NGINX · NodePort"]
    subgraph app["Application · daedalus"]
        edge --> web["Next.js frontend and WebSocket server"]
        web <-->|chat jobs, manual runs and saved results| redis[("Redis · jobs, leases and chat state")]
        redis -->|claim job| stream["Stream worker"]
        stream -->|open SSE request| agent["Trusted Rust backend"]
        web <-->|website review, checks and private sign-in| agent
        stream -->|persist output| redis
        auto["Python autonomous worker"] <-->|scheduled tasks, reports and HTML| agent
        auto <-->|queued tasks, leases, results and documents| redis
        agent -->|chat, scheduled tasks and tool results| router["Switchyard"]
        agent -->|archive and reopen completed evidence| redis
        agent -->|loopback| python["Python leaf tools"]
    end
    router -->|high and explicit max| hosted["OpenRouter"]
    router -->|low| model["Dynamo frontend and vLLM · daedalus-dynamo"]
    agent --> info["Context retrieval, Hindsight memory and MCP services"]
    agent -->|workspace files and commands| sandbox["v1 API · llm-sandbox"]
    sandbox -->|isolated execution| broker["Private worker broker · daedalus-exploration"]
    broker -->|fixed render-html| preview["Single-use offline WebKit Pod"]
    agent <-->|private run channel| broker
    broker -->|commands and Agent workers| shell["OpenShell 0.1.14 gateway"]
    shell --> loop["Offline Rust loop per run"]
    python -->|render or collect staged HTML, stage downloads| sandbox
    python -->|signed browser actions| browser["Firefox browser worker · llm-sandbox"]
    browser -->|HTTP and HTTPS via local proxy| public["Public websites and identity providers"]
    browser -->|controls, text, checks, reviews and requested frames| python
    python -->|viewport screenshot and question| vision["Configured vision model"]
    agent -->|signed grants| explore["Exploration API · daedalus-exploration"]
    explore -->|offline exploration jobs| shell
    agent -->|OTLP spans| traces["Phoenix · phoenix"]
```

The frontend queues chat requests in Redis. A stream worker opens an SSE connection to the Agent and saves its output. The browser receives updates over WebSocket. [Agent request path](https://github.com/tuttlebr/daedalus-agent/blob/main/docs/architecture.md)

For iOS Home Screen installs, the [frontend](../submodules/daedalus-agent/frontend/README.md#updating-branding-icons)
embeds the light and dark wing PNGs in the HTML. Safari can read the selected
icon from the page without a separate download. Browsers can still request
the manifest and icon files through [NGINX](../submodules/daedalus-agent/helm/daedalus/templates/config-nginx.yaml),
which lets them revalidate the root Apple touch icons on each request.

[Create](service-integration.md#connect-the-model-path) runs each job in the
frontend process.
The browser submits a job to `/api/images/jobs` and polls for progress.
The frontend checks the account's Redis records and calls the Agent API
at `/v1/images/generate` or `/v1/images/edit`. The Python image service
can request a brief through Responses before it sends the prompt and
any edit inputs to the configured image provider. Exact prompts skip
the brief. The browser reads previews and originals through the
authenticated image route. If the frontend restarts during a job,
check its status and History before submitting again.

The autonomous worker runs the primary account's schedule while the browser
is closed. It holds a per-account Redis lease and saves the outcome before
publishing a status update. Chat uses that signal to fetch counts of custom
tasks that need verification and changes to results the signed-in user follows.
The reference deployment assigns only the primary account. The chart also
supports [personal scheduling](https://github.com/tuttlebr/daedalus-agent/blob/main/docs/autonomy.md#personal-scheduling)
for additional logins with operator-selected tools and individual consent.

When a user selects [**Run Now**](https://github.com/tuttlebr/daedalus-agent/blob/main/docs/autonomy.md)
on a saved custom automation, the frontend queues one run in Redis for that
rule and revision. Repeated requests share the queued or running task. The
worker can run it outside its usual time window while still enforcing pauses,
verification holds and tool permissions. The next scheduled start stays in
place even if the manual run overlaps it.

For a custom task that produces a validated HTML page, the Agent sends
the completed report and the page separately over the worker’s event stream.
The worker commits the document and its run together in Redis. The dashboard
loads the page by run ID when the user opens the result. The frontend checks
the signed-in account, retained run and document digest before serving the
page. The text report remains available if the page expires.
[Automation document delivery](service-integration.md#check-a-saved-automations-browser-and-document)

When a task tries to finish before checking a write, the Agent closes write
access and offers authorized reads of the affected services within the
remaining budget. It checks the new report against the worker's schema.
For example, after a memory write the Agent can recall facts from Hindsight
to compare with the intended change. If the effect remains uncertain, the
worker holds that custom task for review. The dashboard shows the full public
result. Later worker requests use an excerpt of each earlier result.

The frontend saves feedback on a finished attempt in the account's
`autonomy:<user>:charter:state` Redis key. When the worker claims another
matching task, it includes recent ratings, corrections and outcomes in the
model request. A custom automation must still have the same rule revision.
The frontend and worker share access to the Redis keyspace and enforce account
boundaries in application code. Hindsight uses a separate memory bank for
each authenticated account. [Scheduled feedback](../submodules/daedalus-agent/docs/autonomy.md#how-scheduled-work-learns)

When a user asks for advice and the model chooses tools automatically, the
Rust Agent can ask it to reconsider a lookup before contacting the service.
Switchyard carries the `scope_review` result back to the model with the
original call ID and `executed: false`. The model can request the lookup
again with a fresh ID. The usual validation and approval checks apply.
Autonomous work skips this review. [Tool dispatch](https://github.com/tuttlebr/daedalus-agent/blob/main/docs/tool-correctness.md#enforcement)

Before the first model call, the [home workflow](../submodules/daedalus-agent/backend/tool-calling-config.yaml)
selects recent history with a budget of 50 messages and 320,000 estimated
tokens. It keeps the latest message intact. Instructions, tool definitions
and output also need room in the selected model's context window.

In interactive chat with automatic tool choice, the Agent keeps the activity
event intact when a successful MCP result contains the same object as plain
text and structured data. It sends one copy to Switchyard. A Responses
stream can open before the model finishes private reasoning. After a
successful tool call, the backend allows up to 120 seconds between events
until the first answer text. The first event and subsequent text still use
the [60-second limit](../submodules/daedalus-agent/docs/operations.md#timeouts-and-tool-concurrency).
Generated text, reasoning or tool arguments renew the local Agent's
30-minute interactive run timer. WebSocket and SSE keepalives preserve
the connection independently.

When a serving target declares its context window, Switchyard returns that
capacity with the response. The Agent uses it and the model's reported input
usage to budget later calls. The full workflow archives completed reads in the
user's Redis tool-output cache under pressure. A model can reopen an exact
document or sandbox result by reference. Large read-only MCP results can
also be archived after an explicit context rejection. The live workflow selects the
deterministic policy. [Agent context policy](https://github.com/tuttlebr/daedalus-agent/blob/main/docs/long-running-workflows.md#context-during-a-run) · [Gateway target metadata](https://github.com/tuttlebr/daedalus-switchyard/blob/main/docs/standalone-decision-routing.md)

The v1 API sends general commands and offline checks to fresh OpenShell
sandboxes. It keeps accepted workspace snapshots on the serving API pod.
Set the destination with `LLM_SANDBOX_BASE_URL` or override `base_url` on the
workflow tool.

The Agent's Python briefing renderer sends its resources with the render
command. A separate validation command collects the HTML from the same v1
workspace. The Agent checks both reports and the collected file before
returning the briefing.

For visual review, the Agent stages the site in that workspace. Its Python
visual media tool calls the standalone `render-html` command. The broker sends
the files to a single-use WebKit pod with no egress. The tool sends the
screenshot to the configured vision model and returns observations and layout
measurements to the Agent. When the user requests the page itself, the HTML
response tool collects the standalone file for the chat preview.
[HTML review and delivery](https://github.com/tuttlebr/daedalus-agent/blob/main/builder/visual_media/README.md#review-a-sandbox-site)

For live websites, the [Agent browser tool](https://github.com/tuttlebr/daedalus-agent/blob/main/builder/llm_sandbox/src/llm_sandbox/browser.py) signs each action for the current account and either a chat or an approved automation. The [browser worker](https://github.com/tuttlebr/daedalus-sandbox/tree/main/charts/browser) runs in its own pod. Its init container derives a signing key from the sandbox Secret. Each chat or saved automation revision has its own temporary Firefox tab. After each action it waits briefly for page updates and returns fresh control references from the main page and visible frames. When a link requests a new tab, the Agent can use the returned URL to open it in the current tab. The Agent sends requested screenshots to the vision model and stages explicit downloads in the offline workspace. The worker's local proxy checks destination addresses and its Cilium policy permits DNS and public web traffic. Browser state expires on idle or pod replacement.

A [saved task](https://github.com/tuttlebr/daedalus-agent/blob/main/docs/autonomy.md#check-a-website) with `browser_tool` can read a page, ask about a screenshot and follow links or navigation controls by reference. The browser worker checks the live control before clicking. The owner handles form entry and sign-in. The frontend checks the saved rule and account permissions on every private command. **Return to agent** releases the tab. **Run Now** starts a fresh check using the same rule revision.

In Chat, Firefox can submit searches and authorized forms directly. An optional [website review](service-integration.md#use-websites-from-chat) pauses the agent before a final click. The worker holds the HTTPS control and form state for two minutes. Chat checks ownership and retrieves the site, button or link and visible fields through the Agent API. The review ID stays out of model requests. Approval lets the worker recheck the target and click once. Chat queues a follow-up so the agent can report what the site confirmed. Cancellation closes the tab.

For website checks the browser waits in the current tab. The agent can try another source or offer **Finish website check** in Chat. Chat also recognizes a remaining check in the latest browser result. The owner uses the private view to take control. After a click-only check on the same site, the owner can return the current page. The worker invalidates the old controls, and the agent can read the result without repeating the original action.

[Website sign-in](service-integration.md#sign-in-from-chat) goes from Chat or the selected automation through the [NGINX gateway](../submodules/daedalus-agent/helm/daedalus/templates/config-nginx.yaml), the frontend and the Agent API to Firefox in the sandbox. Each private command and frame refresh uses `/api/chat/website-sign-in`. NGINX counts these requests separately from chat starts so the owner can resume the chat after sign-in. For a Chat request the frontend verifies ownership of the conversation. The owner can use the open tab or enter a public HTTPS address if there is no tab. In the latter case, the worker locks the new tab before navigation.

For supported forms, Chat encrypts the credentials with a fresh key from the worker and binds them to the displayed origin. The worker submits standard forms directly to that origin. JavaScript forms need consent on each attempt because the site's scripts and sign-in provider can receive the credentials.

The worker blocks agent access while the owner controls the tab or a login needs another step. Private commands and masked page images travel encrypted through the same API. The owner can reconnect, discard the tab or return control on the original site. After private typing, a change of site, a detected password or code field, or a private sign-in, the worker opens a clean tab with matching cookies. It drops the previous document and its local and session storage. Chat sends a fixed follow-up message through the queue so the agent can check access and resume the task.

For durable work, the Agent sends a signed grant to the exploration API.
The exploration stack uses an admission service, an Agent Sandbox controller,
the OpenShell runtime and PostgreSQL for job metadata. Before execution the
controller restores the accepted snapshot into a fresh sandbox. It groups
small files into bounded archives and transfers large files in ordered chunks.
[Exploration architecture](https://github.com/tuttlebr/daedalus-sandbox/blob/main/docs/exploration-architecture.md)

For the [isolated model loop](service-integration.md#connect-execution-and-artifacts),
the broker launches a matching OpenShell worker for each run, including
text replies. It confirms teardown before the host releases the final
stream frames. The backend filters the tool menu and checks each proposal.
MCP approvals carry the conversation, job and intent IDs.

Chat, automated repairs, scheduled HTML delivery and chat memory use the
direct service integrations. The separate [K1 release](../submodules/daedalus-agent/helm/connector-k1/README.md)
handles an [operator status read](service-integration.md#verify-a-connector-status-read)
for the backend Deployment. The [permission service](../submodules/daedalus-agent/docs/connector-permissions.md)
checks the signed [connector matrix](service-connections.md#draft-approval-matrix),
calls the Kubernetes API and saves a receipt in its persistent journal.
The operator compares that receipt with the current Deployment status.
The monorepo [deployment command](service-integration.md#deploy-the-connectors)
checks the owner signature, application images and access rules before
upgrading the connector's standalone Helm release. The operator enrolls a
short-lived Pod-bound token for the named Deployment and disconnects after
checking the receipt.

The [public GitHub receiver](../deploy/connector-g1) is a separate,
source-only option for a signed commit metadata read. Its authority has
its own journal and connects to the receiver over TLS. Only the receiver
can contact the reviewed GitHub API address. Chat continues to use the
existing GitHub integration.

The v1 API calls the cluster-only broker at `exploration-workers` on TCP 8443.
Each command, preview and startup check opens a fresh TLS channel. This lets
the next request reach a replacement broker. The client never automatically
replays a command whose outcome is uncertain.
A generated command gets its own OpenShell sandbox. Only a standalone `render-html`
request goes to a single-use WebKit Pod with no egress. The broker verifies
teardown before a result can replace the previous workspace snapshot. Live
Firefox sessions keep their own Service and authorization.

The `daedalus.ai/exploration-qualified=openshell-0.1.14` selector admits
`daedalus-01`, `daedalus-02` and `daedalus-04`. Kubernetes can schedule new
commands, durable jobs and WebKit previews on any of the three
nodes. The broker and gateway each have one replica. A node failure can
interrupt a running sandbox or lose a v1 pod's local workspace.

Requalify a node after changes to its kernel, container runtime, networking,
workload images or admission policy. The previous 0.1.4 selector matches no
nodes. Before a downgrade, verify that a worker meets the older runtime's
requirements and restore its matching label.

## Model routing, weights and GPU execution

```mermaid
flowchart TD
    router["Switchyard · stage router"] -->|high · Mistral 5 Nano| hosted["OpenRouter · mistral/eu"]
    router -->|explicit max · Mistral 5 Flash| hosted
    router -->|low · thinkingmachines/Inkling-2-Mini| front
    lb["MetalLB · L2 announcement"] --> gw
    subgraph serving["Local serving · daedalus-dynamo"]
        gw["agentgateway · inference Gateway"] -->|thinkingmachines/Inkling-2-Mini| front
        gw -->|catalog route| catalog["Model catalog"]
        front["NVIDIA Dynamo CPU frontend"] -->|TCP requests| worker["vLLM · OBLITERATUS Inkling-2-Mini"]
        worker -->|tensor parallelism of 2| gpu["2 × NVIDIA L40S"]
        mx["ModelExpress"] --> mxredis[("Redis")]
        mx -->|stage original Inkling snapshot| cache[("Shared NFS model cache")]
        front -->|mount| cache
        worker -->|verify GGUF and read support files| cache
    end
```

The [stage router](../submodules/daedalus-switchyard/config/routing/stage.toml)
starts automatic requests on `low` and examines the recent tool history on
each continuation. Repeated timeouts can switch the target to `high`. The router
does not hold that choice for later calls. The Agent keeps its conversation
cache key. It marks timely sandbox commands with `Within time limit: True`
so Stage can distinguish them from timeouts. If the local target is
unavailable, the automatic route can also fall back to `high`. This includes
an HTTP 404 before streaming while the Dynamo frontend waits for a worker
to register. Requests carrying `previous_response_id` or `conversation` keep
the 404 because the missing resource could be stored provider state.

The Agent forwards an explicit user choice as a [public alias](../submodules/daedalus-switchyard/config/routing/aliases.toml).
Choosing `high` or `max` sends the request, including attached tool definitions
and results, to OpenRouter. Chat without a selection and interactive plan
previews use the automatic route. Loading a skill leaves the selection intact.

The backend identifies scheduled runs as `daedalus/autonomy` on the same
Switchyard connection. Switchyard's [workload routes](../submodules/daedalus-switchyard/config/routing/workloads.toml)
select `low` for these runs and the three background Hindsight operations.
In the blended profile each stays on local Inkling, including on retries.
An unavailable local model fails the request.

Other profiles can use the [Decision API](../submodules/daedalus-switchyard/config/decision/nemotron.toml)
for classification. The active blended route bypasses classification.
Deploy the classifier before selecting a profile that requires it.

The [blended profile](../submodules/daedalus-switchyard/config/llms/blended.toml)
streams all three tiers over the Responses API. OpenRouter serves Mistral 5
Nano for `high` and Mistral 5 Flash for `max`. Both enable reasoning and
restrict provider selection to `mistral/eu` with provider fallback disabled.

The `low` target calls the Dynamo frontend directly with the serving name
`thinkingmachines/Inkling-2-Mini`. It defaults to `high` for
`chat_template_kwargs.reasoning_effort`. The inference Gateway routes that
same name to the frontend and sends model listings to the catalog.
Both Switchyard and the catalog report a 524,288-token context window.
[Dynamo integration](../.agents/skills/daedalus-co-design/references/dynamo-contract.md)

The CPU frontend reports the generated token count for each opted-in
Responses stream. Switchyard enables this on the blended local client.
The Agent can then recognize progress while Inkling buffers its reasoning.
The [stream contract](service-integration.md) keeps these counts out of
user messages and token accounting. After a frontend rollout, wait for
`thinkingmachines/Inkling-2-Mini` on the frontend's own `/v1/models`
endpoint before testing generation. The pod can become ready while discovery
is still running.

The worker loads the text weights from
[`OBLITERATUS/Inkling-2-Mini-OBLITERATED`](https://huggingface.co/OBLITERATUS/Inkling-2-Mini-OBLITERATED/tree/c36a0ec6815b53feb95be185bdab6fac0241bcc0).
It caches the pinned GGUF on the shared volume and verifies its SHA-256 at
each start. ModelExpress stages the original Inkling snapshot for the model
configuration, tokenizer, chat template, image processor, vision encoder
and speculative draft. The release serves a single model without a LoRA.

The frontend discovers workers through Kubernetes, sends requests over TCP and uses ZeroMQ for events. Dynamo Operator 1.8.0 runs in `dynamo-system` and reconciles the Inkling graph in `daedalus-dynamo`. The graph retains its 1.6.0 operator origin, which preserves its existing probe and environment defaults. The [model recipe](../submodules/daedalus-dynamo/values/thinkingmachines/inkling-2-mini/l40s/tp2-pp1-dp1.yaml) selects the serving images independently.

The default Kubernetes scheduler places Inkling's vLLM worker. The cluster also runs KAI Scheduler v0.19.1, Grove v0.2.1-beta1 and LeaderWorkerSet. Grove manages gang recovery for workloads that use PodCliqueSets. The cluster has amd64 and arm64 nodes with L40S, A30 and GB10 GPUs. [Controller versions and upgrade path](../submodules/daedalus-dynamo/README.md#upgrade-the-dynamo-operator)

Inkling-2-Mini runs on two L40S GPUs with tensor parallelism of two. Requests
reuse prompt prefixes in a shared BF16 KV cache. Each request can
use up to 524,288 tokens across input and output. Up to four sessions share
the available memory and a batch limit of 8,192 tokens. The worker captures
CUDA graphs for selected prefill sizes through 1,280 tokens so a short
addition to a cached history can reuse a graph.

The three-layer DSpark draft proposes seven tokens at a time. The target
verifies them with the preceding token. The [L40S TP2 profile](../submodules/daedalus-dynamo/values/thinkingmachines/inkling-2-mini/l40s/tp2-pp1-dp1.yaml)
selects the attention kernels and [GGUF loader and expert projections](../submodules/daedalus-dynamo/runtime/inkling-2-mini/README.md#gguf-text-weights-on-l40s).
The expert kernels decode IQ4_NL weights and the first six layers’ Q5_1
down projections as they run. The worker verifies the vLLM file hashes
before applying its patches at startup.

## How documents and memories reach the Agent

The Agent uses Milvus for curated documents and Hindsight for user-scoped memory.

For an [interactive daily summary](service-integration.md#connect-the-model-path), the Agent can
search public RSS feeds independently of web search. Its Python feed tool
fetches entries directly from publishers and sends them to the Context
reranker. This path does not wait for a Milvus refresh. In a standard
edition the Agent passes recent ranked publisher links to its briefing
renderer alongside the draft. The sandbox and local recovery paths use
the same script to include eligible links in the validated page.

Milvus prefers a separate host for each of its three query replicas. Each
requests 64 GiB.
Two query replicas run on `daedalus-03` and one on `daedalus-04`. The
[query placement rules](https://github.com/tuttlebr/daedalus-context/blob/main/nim-milvus-ms/chart/README.md#query-capacity)
allow a two-to-one split. Losing the host with two replicas leaves one.
During an upgrade, Milvus transfers segments to the remaining replicas
before the replacement takes the retiring pod's memory reservation.

```mermaid
flowchart TD
    sources["Published PDFs and source URLs"] --> refresh["Refresh Job · per-collection CronJob template"]
    refresh -->|checkpoint progress| manifests[("Refresh manifest volume")]
    monitor["URL ingestion monitor"] -->|read status and metrics inputs| manifests
    refresh -->|extract documents| ingest["NV-Ingest and Nemotron parser"]
    refresh -->|embed chunks| embed["Nemotron 3.5 Embed 1B · NVFP4"]
    refresh -->|write collection| vectors[("Milvus")]
    vectors --> meta[("etcd")]
    vectors --> object[("MinIO object storage")]
    agent["Rust agent runtime"] -->|embed query| embed
    agent -->|vector search| vectors
    agent -.->|optional reranking| rank["Nemotron 3.5 Rerank 8B · NVFP4"]
    agent -->|identity-scoped recall and retention| memory["Hindsight API"]
    memory -->|workload names for retain, consolidation and refresh| router["Switchyard"]
    memory -->|interactive reflect and vision · automatic| router
    memory --> memdb[("PostgreSQL with vector storage")]
    memory -->|Nemotron adapter| embed
    memory -->|LiteLLM adapter| rank
    agent -->|registered tools| mcp["MCP services · Kubernetes, UniFi, Hue and ESPN"]
    agent -->|repository reads and approved writes| github["GitHub remote MCP server"]
    agent -->|place names or coordinates| geo["Geocoding MCP"]
    geo -->|search or reverse lookup| photon["Photon · OpenStreetMap index"]
```

Each refresh Job sends documents to NV-Ingest for extraction, embeds the chunks and writes them to Milvus. The monitor mounts the refresh manifests read-only to report progress. Queries can use the index between refreshes. NV-Ingest has its own Redis, OpenTelemetry collector and Zipkin service. [Refresh jobs and monitor](https://github.com/tuttlebr/daedalus-context/blob/main/url-ingest/README.md) · [Context topology](https://github.com/tuttlebr/daedalus-context/blob/main/stack/topology.yaml)

The Kubernetes MCP server marks inspection operations as read-only during
tool discovery. The Agent filters each scheduled task's tools and checks
arguments again before dispatch. MCP annotations alone cannot authorize a
repair. [Kubernetes tools](../submodules/daedalus-context/k8s-multicluster-mcp/README.md)

The Agent connects directly to [GitHub's MCP server](service-integration.md#github-repositories).
In chat, each fork, branch creation or file commit needs approval. Once the
result is saved, the approving tab submits the next turn to the chat queue.
The workflow allows pull request searches and excludes pull request creation.

For [place lookups](service-integration.md#place-lookups), the Agent calls
the geocoding MCP server over the cluster network. The server queries Photon
in the same namespace and returns OpenStreetMap features to the Agent.

Context runs the embedder and reranker in separate vLLM servers, each on one L40S. Both load NVFP4 weights with vLLM usage reports and Hugging Face Hub telemetry disabled. The reranker uses Marlin with BF16 activations and serves requests under `Nemotron-3.5-Rerank-8B`. Its adapter keeps up to eight classification requests in flight across callers while vLLM schedules up to four sequences. [Deployed retriever settings](../submodules/daedalus-context/nemotron-retriever/chart/values-daedalus.yaml)

Hindsight stores memories in PostgreSQL and calls the Nemotron services for embedding and reranking. The Agent retrieves memories for the authenticated user and includes them in model requests through Switchyard. Infrastructure tools use separate MCP connections. [Hindsight integration](../.agents/skills/daedalus-co-design/references/hindsight-contract.md) · [Context services](https://github.com/tuttlebr/daedalus-context/blob/main/README.md)

For a single supported preference, the Agent can use one authenticated
Hindsight request. The API reads scoped versions from PostgreSQL and resolves
the page against that user's current titles and refresh watermark. A missing
or stale page returns the request to normal retrieval. Application approvals
remain separate. [Preference contract](../submodules/daedalus-hindsight/docs/daedalus-agent-integration.md#current-preferences-and-summary-reads)

The Agent reads up to two knowledge pages per chat request. Automatic fact recall asks Hindsight to rerank at most 64 candidates. Explicit searches keep their configured budget. The Hindsight API splits local Nemotron jobs larger than 64 pairs into batches of 32 so chat requests can run during a long refresh. The same Context reranker serves both paths. [Reranking settings](../submodules/daedalus-hindsight/docs/local-text-routing.md#interactive-recall-and-shared-reranking)

For a short preference question, the Hindsight REST adapter can add one
topic cue to the original text before hybrid retrieval. It limits this
behavior to unfiltered reads across all three fact types that prefer
observations. The Agent keeps up to six facts and sizes their text against
the shared 6,000-character context limit. This preserves space for
corrections at the end of longer observations.
[Preference recall](../submodules/daedalus-hindsight/docs/local-text-routing.md#facts-only-preference-recall)

Hindsight reuses exact Nemotron query vectors and pair scores for up to a day
within one API process. The keys distinguish tenant, bank, endpoint, model
and input. Recall still reads the current bank. When a selected observation
covers an older fact, it can inherit that fact's rank before the token limit
applies. The Agent can read facts alongside pages for questions about history
or corrections. Explicit changes retire older session summaries for that user.
[Recall behavior](../submodules/daedalus-hindsight/docs/local-text-routing.md#reusing-nemotron-computations)

The API and its integrated worker run in a minimal Python image against
the existing PostgreSQL service. The [runtime stage](../submodules/daedalus-hindsight/docs/local-text-routing.md#postgresql-runtime)
supplies Ubuntu 26.04 libraries and package records on amd64 and arm64.
Use Python for in-container diagnostics.
The deployed Hindsight image uses Pydantic Core for graph responses and the
text embedding interface. Python's JSON encoder applies the existing redaction
rule to audit rows. The [image build](../submodules/daedalus-hindsight/docs/local-text-routing.md#json-handling-in-the-api-image)
owns these adaptations and the installed package dependencies.

Hindsight identifies text retention as `daedalus/hindsight_retain`,
consolidation as `daedalus/hindsight_consolidation` and mental-model refresh
as `daedalus/hindsight_refresh`. Switchyard selects the target for each.
Interactive reflect inherits the main `daedalus` setting.
The separate vision setting also uses `daedalus`. Both automatic paths can
reach OpenRouter. Check the [role settings](../submodules/daedalus-hindsight/docs/local-text-routing.md)
and the destination behind each alias when changing profiles.

## Where files and chat state persist

```mermaid
flowchart LR
    explore["Exploration API"] -->|S3 snapshots| objects[("MinIO · shared object service")]
    milvus["Milvus"] -->|vector storage objects| objects
    frontend["Next.js frontend"] -->|uploads and published artifacts| objects
    agent["Rust agent runtime"] -->|read uploaded objects| objects
    agent -->|publish collected artifact| frontend
    redis["Redis · sessions, history and queue"] -->|data mount| disk[("Node-local persistent volume")]
```

Exploration snapshots, Milvus data and Agent-owned files share one MinIO Service. The frontend writes the file to object storage and its download metadata to Redis. Redis chat state lives on a node-local volume. [Agent storage](https://github.com/tuttlebr/daedalus-agent/blob/main/helm/daedalus/README.md)

For both Sandbox APIs, the Agent validates the frontend's publication receipt before passing a file reference to the stream worker. If the response is lost after storage, the Agent reports the upload as unconfirmed and leaves the stored file intact. [Artifact publication](https://github.com/tuttlebr/daedalus-agent/blob/main/frontend/server/sandboxArtifactStore.ts) · [Delivery checks](service-integration.md#connect-execution-and-artifacts)

## Network visibility, traces and metrics

```mermaid
flowchart TD
    net["Cilium agents, Envoy and network policies"] -->|flow visibility enabled| hubble["Hubble relay and UI"]
    agent["Rust agent runtime"] -->|OTLP spans| phoenix["Arize Phoenix"]
    phoenix --> traces[("PostgreSQL · node-local volume")]
    prom["Prometheus"] -->|scrape metrics| targets["Application, inference gateway, Phoenix and Cilium/Hubble"]
    prom -->|internal metrics on port 9090| gateway["OpenShell gateway"]
    prom -->|scrape GPU metrics| dcgm["NVIDIA DCGM Exporter"]
    operator["Prometheus Operator"] -->|reconciles| prom
    prom -->|send alerts| alerts["Alertmanager"]
    prom -->|read probe results| probe["Blackbox Exporter · HTTP and TCP checks"]
```

Cilium 1.19.12 programs Service backends from Kubernetes EndpointSlices on each node. The cluster enables kube-proxy replacement, VXLAN tunnels and L7 proxying. XDP load-balancer acceleration is disabled. The kube-proxy DaemonSet also runs and can own the health check ports for Services with local external traffic. The dual-homed ARM worker advertises its wired address to Kubernetes.

URL refresh workers reach CoreDNS, NV-Ingest and the embedding service through ClusterIPs. CoreDNS forwards external queries to the node resolver. For selected public publishers, the cluster maintenance Corefile enables [prefetch and verified fallback](https://github.com/coredns/coredns/blob/v1.14.6/plugin/cache/README.md) for up to 90 seconds after cache expiry. Cluster, LAN and reverse lookups keep their default behavior.

For intermittent timeouts, compare the caller node's Cilium load-balancer map with the ready EndpointSlice addresses. Use Hubble to trace the selected destination and check which [DNS visibility policy](https://github.com/tuttlebr/daedalus-agent/blob/main/helm/daedalus/templates/cilium-dns-visibility.yaml) selects the workload.

The OpenShell gateway exposes internal metrics through the `exploration-runtime`
ServiceMonitor. Match the v1 command request ID to the broker's launch
and completion events to verify sandbox identity and teardown. For WebKit,
use the preview Pod UID. The production worker trace relay is disabled.

The Rust Agent exports spans to Phoenix over OTLP. Phoenix stores traces in PostgreSQL on a node-local volume. Phoenix's own UI analytics are disabled. The Agent still exports traces and Prometheus still scrapes the service. [Agent trace exporter](https://github.com/tuttlebr/daedalus-agent/blob/main/builder/runtime/src/telemetry.rs)

Prometheus collects application and network metrics, host metrics from node exporter and GPU metrics from DCGM Exporter. NVIDIA GPU Operator manages DCGM Exporter, device discovery, the device plugin and Container Toolkit. Grafana provides dashboards and Alertmanager handles alerts. For endpoint availability, use Blackbox Exporter's `probe_success`. The Agent, frontend and sandbox have HTTP probes, and the inference gateway has a TCP probe.
