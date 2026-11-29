# Daedalus on Kubernetes

Verified November 29, 2026 on the reference cluster. The chat runtime owns tool calls and conversation state transitions. Switchyard owns model routing. All four configured generation tiers currently point directly to the local Dynamo frontend.

The diagrams show deployment wiring and service roles. Edge labels describe the operation or configuration. Dashed arrows highlight optional connections or bindings that still need verification. Each view identifies the deployment evidence and source contracts behind its arrows.

## System overview

```mermaid
flowchart TD
    client["Browser"] --> edge["NGINX · NodePort"]
    subgraph app["Application · daedalus"]
        edge --> web["Next.js frontend and WebSocket server"]
        web -->|enqueue| redis[("Redis · jobs, leases and chat state")]
        redis -->|claim job| stream["Stream worker"]
        stream -->|open SSE request| agent["Rust agent runtime"]
        stream -->|persist output| redis
        auto["Python autonomous worker"] --> agent
        agent -->|request or continuation with tool results| router["Switchyard"]
        agent -->|loopback| python["Python leaf tools"]
    end
    router -->|configured generation target| model["Dynamo frontend and vLLM · daedalus-dynamo"]
    agent --> info["Context retrieval, Hindsight memory and MCP services"]
    agent -.->|registered execution tool| sandbox["Bubblewrap sandbox · llm-sandbox"]
    agent -->|signed grants| explore["Exploration API · daedalus-exploration"]
    explore -->|runtime| shell["OpenShell gateway"]
    agent -->|observed OTLP span export| traces["Phoenix · phoenix"]
```

The stream worker persists output and the frontend delivers it over WebSocket. Tool results re-enter the model conversation through Switchyard. Synchronous execution uses a pod-local workspace. The mounted workflow registers the Bubblewrap tool, but its effective endpoint remains unverified. Durable exploration binds to the OpenShell gateway and stores job metadata in PostgreSQL.

**Evidence.** The application and sandbox Deployments had ready replicas. The exploration admission service and Agent Sandbox controller were also present. A bounded Agent log sample contained completed tool calls, model calls and runs. The request and tool semantics come from the [Agent architecture](../submodules/daedalus-agent/docs/architecture.md) and [exploration architecture](../submodules/daedalus-sandbox/docs/exploration-architecture.md).

## Model routing, weights and GPU execution

```mermaid
flowchart TD
    router["Switchyard"] -->|automatic classification| judge["Decision API · NVIDIA GB10"]
    router -->|all four generation tiers| front
    lb["MetalLB · L2 announcement"] --> gw
    subgraph serving["Local serving · daedalus-dynamo"]
        gw["agentgateway · inference Gateway"] -->|model route| front
        gw -->|catalog route| catalog["Model catalog"]
        front["NVIDIA Dynamo CPU frontend"] -->|TCP requests| worker["vLLM · Inkling-2-Mini"]
        worker -->|tensor parallelism of 2| gpu["2 × NVIDIA L40S"]
        mx["ModelExpress"] --> mxredis[("Redis")]
        mx -->|stage weights| cache[("Shared NFS model cache")]
        front -->|mount| cache
        worker -->|mount| cache
    end
```

The model Gateway is a second entry point. Its catalog and model HTTPRoutes both resolve. The deployed Switchyard configuration selects the frontend Service directly for max, high, low and instant. Its classifier points to the separately deployed Decision API.

The Dynamo operator manages the serving graph. This graph uses Kubernetes discovery, a TCP request plane and ZeroMQ events. Its worker uses the default Kubernetes scheduler. KAI Scheduler, Grove and LeaderWorkerSet controllers are also deployed. The heterogeneous cluster advertises L40S, A30 and GB10 devices and both amd64 and arm64 nodes.

**Acceleration evidence.** The running vLLM pod has two L40S GPUs allocated, and the classifier pod has one GB10. Worker telemetry recorded GPU KV-cache use and prefix-cache hits. The worker image matches the L40S TP2 recipe, whose build documents SM89 shared-loop attention and a BF16 KV cache. The sampled telemetry does not identify which attention kernel executed. Recheck the pod allocation, image, recipe and worker telemetry together when the runtime changes.

**Recheck.** Compare the client selected by each target in the Switchyard-mounted route configuration to Service identity locally. Follow Gateway and HTTPRoute status, DynamoGraphDeployment ownership and the worker pod template. In the Dynamo checkout, inspect `values/thinkingmachines/inkling-2-mini/l40s/tp2-pp1-dp1.yaml` and `runtime/inkling-2-mini/README.md`. Keep resolved endpoint values private. [Dynamo integration contract](../.agents/skills/daedalus-co-design/references/dynamo-contract.md)

## How documents and memories reach the Agent

Per-collection refresh workers build the curated index. The Rust Agent queries it directly and uses Hindsight for identity-scoped memory.

```mermaid
flowchart TD
    sources["Published PDFs and source URLs"] --> refresh["Refresh Job · per-collection CronJob template"]
    refresh -->|checkpoint progress| manifests[("Refresh manifest volume")]
    monitor["URL ingestion monitor"] -->|read status and metrics inputs| manifests
    refresh -->|extract documents| ingest["NV-Ingest and Nemotron parser"]
    refresh -->|embed chunks| embed["Nemotron embedder"]
    refresh -->|write collection| vectors[("Milvus")]
    vectors --> meta[("etcd")]
    vectors --> object[("MinIO object storage")]
    agent["Rust agent runtime"] -->|embed query| embed
    agent -->|vector search| vectors
    agent -.->|optional reranking| rank["Nemotron reranker"]
    agent -->|identity-scoped recall and retention| memory["Hindsight API"]
    memory --> memdb[("PostgreSQL with vector storage")]
    memory -->|Nemotron adapter| embed
    memory -->|LiteLLM adapter| rank
    agent -->|registered tools| mcp["MCP services · Kubernetes, UniFi, Hue and ESPN"]
```

The monitor reads the refresh manifests through a read-only mount. Individual Jobs submit documents to NV-Ingest for extraction, call the embedder and update Milvus. Query execution can continue between refreshes. The Agent has Hindsight memory enabled and supplies recalled evidence to the answering model through Switchyard.

**Coverage.** The application namespace contained per-collection CronJobs, the monitor Deployment and the data-service workloads, including NV-Ingest Redis, an OpenTelemetry collector and Zipkin. The Job template selects the refresh worker. The monitor chart mounts its state read-only. [Refresh worker and monitor](../submodules/daedalus-context/url-ingest/README.md)

The mounted Agent workflow registers the listed MCP tool groups. The backend binds directly to the Milvus and Hindsight API Services. Hindsight's Nemotron embedding and LiteLLM reranking adapters each point to the corresponding Service and port. These checks establish the caller bindings. Context-internal mounts and adapter traffic remain unverified. This checkout lacks the environment file required for Context-specific cluster reads. [Context topology](../submodules/daedalus-context/stack/topology.yaml) · [Context architecture](../submodules/daedalus-context/README.md) · [Hindsight integration](../.agents/skills/daedalus-co-design/references/hindsight-contract.md)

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

Exploration snapshots, Milvus data and Agent-owned files use the same MinIO Service. They have separate application ownership. The stream worker passes file references. The frontend writes object bytes and records published artifact metadata in Redis.

**Recheck.** Compare the exploration snapshot endpoint and the frontend/backend document-object endpoints to Service identities in memory. Follow the Redis pod template's data mount through its bound PVC to the local PV. These checks establish configured destinations without opening an object, bucket listing or chat record. [Agent storage contract](../submodules/daedalus-agent/helm/daedalus/README.md) · [Artifact publication](../submodules/daedalus-agent/frontend/server/sandboxArtifactStore.ts)

## Network visibility, traces and metrics

```mermaid
flowchart TD
    net["Cilium agents, Envoy and network policies"] -->|flow visibility enabled| hubble["Hubble relay and UI"]
    agent["Rust agent runtime"] -->|OTLP spans received| phoenix["Arize Phoenix"]
    phoenix --> traces[("PostgreSQL · node-local volume")]
    prom["Prometheus"] -->|observed scrapes| targets["Application, inference gateway, Phoenix and Cilium/Hubble"]
    prom -->|observed GPU metrics scrape| dcgm["NVIDIA DCGM Exporter"]
    operator["Prometheus Operator"] -->|reconciles| prom
    prom -->|configured alert destination| alerts["Alertmanager"]
    prom -->|read probe results| probe["Blackbox Exporter · HTTP and TCP checks"]
```

Cilium replaces kube-proxy, uses VXLAN tunnel routing and has L7 proxying enabled. Its XDP load-balancer acceleration is disabled. Daedalus policies select workloads for DNS visibility. Hubble recorded new flows during the sample. The Blackbox Exporter checks the Agent, frontend and sandbox over HTTP and the inference gateway over TCP. Grafana and node exporter are also deployed. NVIDIA GPU Operator components provide device discovery, the device plugin, Container Toolkit and DCGM Exporter.

**Evidence.** A bounded Phoenix access-log sample contained successful trace submissions from peers matching the current Rust Agent pods. Recheck by joining peers to the Deployment's selected pods locally and retaining only aggregate counts. A Prometheus instant query found every sampled target up across 15 relevant job groups, including Phoenix, Hubble and DCGM. Compare the sum and count of `up` by job to repeat the check. Blackbox `probe_success` is a separate measure of endpoint availability. Phoenix PostgreSQL mounts a node-local volume even though an additional NFS claim is bound. [Agent OTLP exporter](../submodules/daedalus-agent/builder/runtime/src/telemetry.rs) · [Agent DNS visibility policy](../submodules/daedalus-agent/helm/daedalus/templates/cilium-dns-visibility.yaml)
