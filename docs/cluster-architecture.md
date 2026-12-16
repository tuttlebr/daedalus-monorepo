# Daedalus on Kubernetes

On the reference cluster, the Rust Agent runs tools and sends their results back through Switchyard's Responses API. The local decision model selects a generation tier. The blended profile sends `max` and `high` requests to Baseten and keeps `low` and `instant` on the local Dynamo frontend.

## System overview

```mermaid
flowchart TD
    client["Browser"] --> edge["NGINX · NodePort"]
    subgraph app["Application · daedalus"]
        edge --> web["Next.js frontend and WebSocket server"]
        web <-->|chat jobs and task status| redis[("Redis · jobs, leases and chat state")]
        redis -->|claim job| stream["Stream worker"]
        stream -->|open SSE request| agent["Rust agent runtime"]
        web <-->|website sign-in, private view and tab sharing| agent
        stream -->|persist output| redis
        auto["Python autonomous worker"] -->|scheduled request| agent
        auto -->|leases and results| redis
        agent -->|request or continuation with tool results| router["Switchyard"]
        agent -->|archive and reopen completed evidence| redis
        agent -->|loopback| python["Python leaf tools"]
    end
    router -->|automatic classification| judge["Decision API · Nemotron 3.5 Decision"]
    router -->|max and high| baseten["Baseten"]
    router -->|low and instant| model["Dynamo frontend and vLLM · daedalus-dynamo"]
    agent --> info["Context retrieval, Hindsight memory and MCP services"]
    agent -->|workspace files and commands| sandbox["Bubblewrap sandbox · llm-sandbox"]
    python -->|render or collect staged HTML, stage downloads| sandbox
    python -->|signed browser actions| browser["Firefox browser worker · llm-sandbox"]
    browser -->|HTTP and HTTPS via local proxy| public["Public websites and identity providers"]
    browser -->|controls, text and requested frames| python
    python -->|viewport screenshot and question| vision["Configured vision model"]
    agent -->|signed grants| explore["Exploration API · daedalus-exploration"]
    explore -->|runtime| shell["OpenShell gateway"]
    agent -->|export OTLP spans| traces["Phoenix · phoenix"]
```

The frontend queues chat requests in Redis. A stream worker opens an SSE connection to the Agent and saves its output. The browser receives updates over WebSocket. [Agent request path](https://github.com/tuttlebr/daedalus-agent/blob/main/docs/architecture.md)

The autonomous worker runs the primary account's schedule while the browser
is closed. It holds a per-account Redis lease and saves the outcome before
publishing a status update. Chat uses that signal to fetch counts of custom
tasks that need verification and changes to results the signed-in user follows.
The reference deployment assigns only the primary account. The chart also
supports [personal scheduling](https://github.com/tuttlebr/daedalus-agent/blob/main/docs/autonomy.md#personal-scheduling)
for additional logins with operator-selected tools and individual consent.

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

When a serving target declares its context window, Switchyard returns that
capacity with the response. The Agent uses it and the model's reported input
usage to budget later calls. The full workflow archives completed reads in the
user's Redis tool-output cache under pressure. A model can reopen an exact
document or sandbox result by reference. The live workflow selects the
deterministic policy. [Agent context policy](https://github.com/tuttlebr/daedalus-agent/blob/main/docs/long-running-workflows.md#context-during-a-run) · [Gateway target metadata](https://github.com/tuttlebr/daedalus-switchyard/blob/main/docs/standalone-decision-routing.md)

The workflow registers Bubblewrap for synchronous commands in a pod-local workspace. Set the destination with `LLM_SANDBOX_BASE_URL` or override `base_url` on the workflow tool. For visual review, the Agent stages the site in that workspace. Its Python visual media tool asks Playwright to render a viewport in offline WebKit, sends the screenshot to the configured vision model, and returns the observations and layout measurements to the Agent. When the user requests the page itself, the HTML response tool collects the final standalone file from that workspace. The Agent streams it directly to the chat preview. [HTML review and delivery](https://github.com/tuttlebr/daedalus-agent/blob/main/builder/visual_media/README.md#review-a-sandbox-site)

For live websites, the [Agent browser tool](https://github.com/tuttlebr/daedalus-agent/blob/main/builder/llm_sandbox/src/llm_sandbox/browser.py) signs each action for the current user and conversation. The [browser worker](https://github.com/tuttlebr/daedalus-sandbox/tree/main/charts/browser) runs in its own pod. Its init container derives a signing key from the sandbox Secret. The worker keeps one Firefox tab per chat by default. After each action it waits briefly for page updates and returns fresh control references from the main page and visible frames. When a link requests a new tab, the Agent can use the returned URL to open it in the current tab. The Agent sends requested screenshots to the vision model and stages explicit downloads in the offline workspace. The worker's local proxy checks destination addresses and its Cilium policy permits DNS and public web traffic. Browser state expires on idle or pod replacement.

[Website sign-in](service-integration.md#sign-in-from-chat) goes directly from the frontend through the Agent API to the browser worker. The frontend checks who owns the chat. For a supported form the worker returns its HTTPS origin and a fresh public key. Chat encrypts the credentials with that key.

The same route carries encrypted private controls and page images. The worker masks password fields and reports whether a field kept the supplied value inside the encrypted response. When the owner takes control or a scripted sign-in needs another step, the worker blocks agent access to the tab. The owner can reconnect, discard the tab or return control on the original site. On handoff, the worker opens a clean tab with matching cookies for the original site. It drops the private document and its local and session storage. Only the follow-up message enters the chat queue.

The worker submits standard forms directly to the confirmed origin. For supported JavaScript forms, Chat asks for consent on every attempt. The worker fills the site's form, so its scripts and identity provider can receive the credentials. After a completed scripted sign-in the worker uses the same clean-tab handoff. The agent can read the resulting page.

With [local tab sharing](service-integration.md#share-a-signed-in-tab), the user grants access from the toolbar of their desktop browser. Chat polls the Agent API for actions. The Python browser tool keeps one pending action in memory for the authenticated user and conversation. The extension reads page text or acts on a current control in the chosen tab. Chat asks for approval before each click or search. The model receives page text and control labels. Cookies and form values stay in the local browser. The sandbox worker handles ordinary browsing when the share ends.

For durable work, the Agent sends a signed grant to the exploration API. The exploration stack uses an admission service, an Agent Sandbox controller, the OpenShell runtime and PostgreSQL for job metadata. [Exploration architecture](https://github.com/tuttlebr/daedalus-sandbox/blob/main/docs/exploration-architecture.md)

## Model routing, weights and GPU execution

```mermaid
flowchart TD
    router["Switchyard"] -->|automatic classification| judge["Decision API · SGLang · Nemotron 3.5 Decision 8B NVFP4 · GB10"]
    judge -->|load checkpoint| decisionCache[("Retained local model cache")]
    router -->|max and high| baseten["Baseten · Muse Spark Open"]
    router -->|low and instant| front
    lb["MetalLB · L2 announcement"] --> gw
    subgraph serving["Local serving · daedalus-dynamo"]
        gw["agentgateway · inference Gateway"] -->|base or inkling-codex| front
        gw -->|catalog route| catalog["Model catalog"]
        front["NVIDIA Dynamo CPU frontend"] -->|TCP requests| worker["vLLM · Inkling-2-Mini"]
        adapter["DynamoModel · inkling-codex"] -->|Dynamo operator loads LoRA| worker
        worker -->|tensor parallelism of 2| gpu["2 × NVIDIA L40S"]
        mx["ModelExpress"] --> mxredis[("Redis")]
        mx -->|stage weights| cache[("Shared NFS model cache")]
        front -->|mount| cache
        worker -->|base weights and LoRA files| cache
    end
```

Switchyard sends text from each new automatic task to the [Decision API](../submodules/daedalus-switchyard/config/decision/nemotron.toml).
SGLang serves `nvidia/NVIDIA-Nemotron-3.5-Decision-8B-NVFP4` on the GB10 in
`daedalus-06`. The pod requests 24 GiB of memory and loads the checkpoint from
a separate 40 GiB local volume. Switchyard checks the served ID and fits the
classifier input to the 16,384-token context. The answering model receives
the full request.

The Agent carries the selected tier across tool calls. Explicit aliases such
as `daedalus/low` bypass classification. Images, uncertain decisions and
classifier failures select `high` on the automatic route. That route can send
images, tool definitions and results to a hosted provider.
[Routing policy](../submodules/daedalus-switchyard/config/routing/four-category.toml)

All four [blended targets](../submodules/daedalus-switchyard/config/llms/blended.toml) use streaming Responses. Baseten serves `meta-models/muse-spark-open` for both hosted tiers. Switchyard requests high reasoning effort for `high` and leaves the effort at the model default for `max`.

Both local tiers call the Dynamo frontend Service directly with `thinkingmachines/Inkling-2-Mini`. The profile requests `xhigh` effort for `low` and `minimal` for `instant` through `chat_template_kwargs.reasoning_effort`. The separate inference Gateway sends model listings to the catalog and routes both the base model and the adapter to that frontend. [Dynamo integration](../.agents/skills/daedalus-co-design/references/dynamo-contract.md)

Gateway clients select `inkling-codex` in the request's `model` field to use the [Codex adapter](https://huggingface.co/harness-hub/Inkling-2-Mini-codex-adapted). The same worker serves both IDs. It verifies the rank-32 adapter files on the model cache volume at startup. The operator uses the worker's `modelRef` to find the base model and loads the adapter through the worker's internal API.

The frontend discovers workers through Kubernetes, sends requests over TCP and uses ZeroMQ for events. The Dynamo operator manages this deployment. The vLLM worker uses the default Kubernetes scheduler. KAI Scheduler, Grove and LeaderWorkerSet are also installed. The cluster has amd64 and arm64 nodes with L40S, A30 and GB10 GPUs.

Inkling-2-Mini uses tensor parallelism across two L40S GPUs and reuses cached prompt prefixes. Its L40S build uses SM89 shared-loop attention and a BF16 KV cache. The worker mounts rank-32 LoRA settings from a ConfigMap and applies a checksum-verified patch to add adapter results directly to contiguous BF16 outputs. The worker also loads the checkpoint’s three-layer DSpark draft. It proposes seven tokens at a time for the selected target to verify. The scheduler runs one batch of up to 8,192 tokens at a time. Four sessions can share it. The shared weight files stay unchanged. [L40S TP2 recipe](https://github.com/tuttlebr/daedalus-dynamo/blob/main/values/thinkingmachines/inkling-2-mini/l40s/tp2-pp1-dp1.yaml) · [Runtime and attention kernels](https://github.com/tuttlebr/daedalus-dynamo/blob/main/runtime/inkling-2-mini/README.md)

## How documents and memories reach the Agent

The Agent uses Milvus for curated documents and Hindsight for user-scoped memory.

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
    memory --> memdb[("PostgreSQL with vector storage")]
    memory -->|Nemotron adapter| embed
    memory -->|LiteLLM adapter| rank
    agent -->|registered tools| mcp["MCP services · Kubernetes, UniFi, Hue and ESPN"]
```

Each refresh Job sends documents to NV-Ingest for extraction, embeds the chunks and writes them to Milvus. The monitor mounts the refresh manifests read-only to report progress. Queries can use the index between refreshes. NV-Ingest has its own Redis, OpenTelemetry collector and Zipkin service. [Refresh jobs and monitor](https://github.com/tuttlebr/daedalus-context/blob/main/url-ingest/README.md) · [Context topology](https://github.com/tuttlebr/daedalus-context/blob/main/stack/topology.yaml)

Context runs the embedder and reranker in separate vLLM servers, each on one L40S. Both load NVFP4 weights. The reranker uses Marlin with BF16 activations and serves requests under `Nemotron-3.5-Rerank-8B`. [Retriever chart](https://github.com/tuttlebr/daedalus-context/blob/main/nemotron-retriever/chart/values.yaml)

Hindsight stores memories in PostgreSQL and calls the Nemotron services for embedding and reranking. The Agent retrieves memories for the authenticated user and includes them in model requests through Switchyard. Infrastructure tools use separate MCP connections. [Hindsight integration](../.agents/skills/daedalus-co-design/references/hindsight-contract.md) · [Context services](https://github.com/tuttlebr/daedalus-context/blob/main/README.md)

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

Exploration snapshots, Milvus data and Agent-owned files share one MinIO Service. The frontend writes uploads and published artifacts to object storage. Redis holds published artifact metadata. The stream worker passes file references. Redis chat state lives on a node-local volume. [Agent storage](https://github.com/tuttlebr/daedalus-agent/blob/main/helm/daedalus/README.md) · [Artifact publication](https://github.com/tuttlebr/daedalus-agent/blob/main/frontend/server/sandboxArtifactStore.ts)

## Network visibility, traces and metrics

```mermaid
flowchart TD
    net["Cilium agents, Envoy and network policies"] -->|flow visibility enabled| hubble["Hubble relay and UI"]
    agent["Rust agent runtime"] -->|OTLP spans| phoenix["Arize Phoenix"]
    phoenix --> traces[("PostgreSQL · node-local volume")]
    prom["Prometheus"] -->|scrape metrics| targets["Application, inference gateway, Phoenix and Cilium/Hubble"]
    prom -->|scrape GPU metrics| dcgm["NVIDIA DCGM Exporter"]
    operator["Prometheus Operator"] -->|reconciles| prom
    prom -->|send alerts| alerts["Alertmanager"]
    prom -->|read probe results| probe["Blackbox Exporter · HTTP and TCP checks"]
```

Cilium replaces kube-proxy and routes traffic through VXLAN tunnels with L7 proxying enabled. XDP load-balancer acceleration is disabled. To inspect DNS traffic for a Daedalus workload, use Hubble and check which DNS visibility policy selects its pods. [DNS visibility policy](https://github.com/tuttlebr/daedalus-agent/blob/main/helm/daedalus/templates/cilium-dns-visibility.yaml)

The Rust Agent exports spans to Phoenix over OTLP. Phoenix stores traces in PostgreSQL on a node-local volume. [Agent trace exporter](https://github.com/tuttlebr/daedalus-agent/blob/main/builder/runtime/src/telemetry.rs)

Prometheus collects application and network metrics, host metrics from node exporter and GPU metrics from DCGM Exporter. NVIDIA GPU Operator manages DCGM Exporter, device discovery, the device plugin and Container Toolkit. Grafana provides dashboards and Alertmanager handles alerts. For endpoint availability, use Blackbox Exporter's `probe_success`. The Agent, frontend and sandbox have HTTP probes, and the inference gateway has a TCP probe.
