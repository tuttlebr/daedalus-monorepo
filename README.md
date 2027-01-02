# Daedalus stack

Daedalus is a self-hosted AI assistant. Start with the Agent for local
text chat. Add Switchyard for model routing, Dynamo to serve a local model,
Sandbox to execute code and optionally isolate the Agent loop, Context to search
documents, or Hindsight to retain user memory. Each submodule has its own
release and tests.

Daedalus is a personal project by [Brandon Tuttle](https://github.com/tuttlebr).
It has no company affiliation.

[Get help](SUPPORT.md) · [Accessibility](SUPPORT.md#accessibility) ·
[Contribute](CONTRIBUTING.md) · [Code of conduct](CODE_OF_CONDUCT.md) ·
[Report a vulnerability](SECURITY.md#report-a-vulnerability) · [License](#license) ·
[Governance](GOVERNANCE.md)

For the services, GPU runtimes and shared infrastructure on the reference
Kubernetes cluster, see the [deployed architecture map](docs/cluster-architecture.md).

Component links open the latest documentation on each repository's `main`.
For the exact version in a checkout, read the same path under
`submodules/daedalus-<component>/`.

| Application | Ownership | Documentation |
| --- | --- | --- |
| Agent | Chat queue, trusted backend, Rust model loop, tool authorization and artifact publication | [Architecture](https://github.com/tuttlebr/daedalus-agent/blob/main/docs/architecture.md), [operations](https://github.com/tuttlebr/daedalus-agent/blob/main/docs/operations.md) |
| Switchyard | Model routing, classification, provider translation and streaming | [README](https://github.com/tuttlebr/daedalus-switchyard/blob/main/README.md) |
| Sandbox | OpenShell worker broker, v1 commands and checks, durable v2 experiments, offline WebKit previews and live Firefox | [Architecture](https://github.com/tuttlebr/daedalus-sandbox/blob/main/ARCHITECTURE.md), [operations](https://github.com/tuttlebr/daedalus-sandbox/blob/main/docs/exploration-operations.md) |
| Context | Curated ingestion, retrieval, embedding/reranking and infrastructure MCP services | [README](https://github.com/tuttlebr/daedalus-context/blob/main/README.md) |
| Hindsight | Durable memory API deployment, adapted upstream images and persistent storage | [Agent integration](https://github.com/tuttlebr/daedalus-hindsight/blob/main/docs/daedalus-agent-integration.md) |
| Dynamo | Local inference gateway, model recipes and serving runtimes | [Recipe guide](https://github.com/tuttlebr/daedalus-dynamo/blob/main/docs/model-recipes.md) |

## How a request runs on Kubernetes

The site configuration runs each model loop in a fresh offline OpenShell
worker. The trusted Rust backend holds credentials, streams model requests
through Switchyard and checks permissions and approvals. It calls authorized
tools and returns their results to the worker for the next turn. Generated
code runs separately.

```mermaid
flowchart TD
    User --> Chat[Chat and stream worker]
    Chat --> Agent[Trusted Agent backend]
    Agent -->|model requests and continuations| Switchyard
    Switchyard -->|hosted target| Provider[Hosted provider]
    Switchyard -->|local serving target| Dynamo
    Switchyard -.->|classifier profiles only| Classifier[Decision service]
    Agent --> V1[v1 command API]
    V1 --> Broker[Private worker broker]
    Agent <-->|run channel| Broker
    Broker <-->|one run| Loop[Offline OpenShell Agent worker]
    Broker -->|generated code| Command[OpenShell command sandbox]
    Broker -->|standalone render-html| Preview[Single-use offline WebKit pod]
    Agent -->|signed grant| V2[v2 exploration API]
    V2 --> Job[OpenShell experiment sandbox]
    Agent -->|signed browser actions| Browser[Independent live Firefox service]
    Agent -->|direct retrieval, ingestion, MCP| Context
    Agent -->|bank-scoped memory| Hindsight
    Context --> Storage[Milvus and document sources]
```

Generated code runs in separate OpenShell 0.1.14 sandboxes. Only the fixed
`render-html` command uses a one-use WebKit pod with no network egress. Live
websites open in Firefox through a separate service with its own session
and network policy. The [cluster map](docs/cluster-architecture.md) shows
the qualified nodes, gateway, storage and monitoring paths.

To trace a run, start with the backend span in Phoenix. For a generated
command, match the v1 request ID to the broker's sandbox ID, launch and
deletion records. Prometheus scrapes the gateway's internal metrics.
See [execution and artifact delivery](docs/service-integration.md#connect-execution-and-artifacts)
for the identifiers and retry rules.

## Start developing

With Git installed, clone the parent and initialize the public repositories
at the commits it pins.

```bash
git clone https://github.com/tuttlebr/daedalus-monorepo.git
cd daedalus-monorepo
git submodule update --init -- submodules/daedalus-agent \
  submodules/daedalus-context submodules/daedalus-dynamo \
  submodules/daedalus-switchyard
git submodule status
```

A leading `-` on Sandbox and Hindsight is expected. Those repositories
and their documentation require separate access. If you have access to all six, run
`git submodule update --init --recursive` to initialize everything.

For local text chat, follow the [Agent setup](https://github.com/tuttlebr/daedalus-agent/blob/main/README.md#local-setup).
It uses Compose and can call a model provider directly. You do not need to bring
up GPU retrieval services or a sandbox to develop the chat loop.

| You want to change | Start here |
| --- | --- |
| Chat, streaming, tools or user identity | [Agent architecture](https://github.com/tuttlebr/daedalus-agent/blob/main/docs/architecture.md) |
| Model selection, provider settings or protocol translation | [Switchyard configuration](https://github.com/tuttlebr/daedalus-switchyard/blob/main/README.md#provider-configurations) |
| Command execution, code checks or durable experiments | [Sandbox architecture](https://github.com/tuttlebr/daedalus-sandbox/blob/main/ARCHITECTURE.md) |
| Document ingestion, retrieval or infrastructure MCP tools | [Context development](https://github.com/tuttlebr/daedalus-context/blob/main/CONTRIBUTING.md) |
| Durable memory and bank-scoped access | [Hindsight integration](https://github.com/tuttlebr/daedalus-hindsight/blob/main/docs/daedalus-agent-integration.md) |
| Local serving, GPU recipes or worker configuration | [Dynamo development](https://github.com/tuttlebr/daedalus-dynamo/blob/main/README.md) |
| Connections between services or a complete task flow | [Service integration](docs/service-integration.md) |
| OpenShell isolation and the gated connector policy | [Service connection design and draft approval matrix](docs/service-connections.md) |

Check the owner's `AGENTS.md` before editing a submodule. Keep shared integration
guidance in the parent repository.

### Following main

All six components track `main` in [.gitmodules](.gitmodules). The parent
records exact commits for a reproducible checkout. For development, see
[keeping local branches current](CONTRIBUTING.md#keeping-local-branches-current)
to fetch every initialized component and fast-forward clean `main` branches
without detaching them.

## Shared contracts

With `model_profile` omitted, the Agent uses its configured main model. Set it
to `daedalus` at the Switchyard endpoint for automatic routing. Select a
`routes_*.toml` profile explicitly for probes or deployment. The
[blended profile](submodules/daedalus-switchyard/routes_blended.toml) starts
on local `low` and can switch to hosted `high` during recovery. Both `high`
and explicit `max` use OpenRouter. Profiles with a Decision classifier
choose a tier at the start of a task and reuse it on continuations. Each
profile maps the public aliases to its own provider settings. The public
`none` effort option is retired.

In Context, `make render-agent-env` prints consumer settings from the stack
contracts. Apply them to the Agent workflow and Helm values, and supply credentials
separately. Use the same embedding model revision and role templates for queries
and ingested documents. Check collection state and run a known query through
the Agent to verify that it cites the expected passage.

Sandbox v1 supports authenticated discovery, synchronous commands and offline
checks. A dropped connection after an execution POST leaves the outcome
uncertain. A workspace ID retains files on one API pod until expiry or
replacement. Exploration v2 uses scoped grants, asynchronous jobs and durable
file snapshots. The Agent publishes selected files through the frontend.

For the settings at each end of a connection, see the [service integration guide](docs/service-integration.md).

## Deploy the current checkout

Run `make deploy` from the monorepo root to install or renew the
[signed connector releases](docs/service-integration.md#deploy-the-connectors).
Use `make deploy-check` for a preflight and `make connector-status` for a
verified operator read. The root target leaves the application, scheduled
jobs, memory service and model providers in place.

To deploy the versions pinned by the latest monorepo `main`, run these commands
from the root of the build host's `main` checkout.

```bash
git pull --ff-only
git submodule update --init --recursive
```

For a partial checkout, repeat the selective update in [Start developing](#start-developing)
in place of the recursive update.

For the isolated Agent, build the backend and the
[`openshell-worker` image](https://github.com/tuttlebr/daedalus-agent/blob/main/docs/sandbox-exploration.md#isolate-the-agent-loop)
from the same Agent revision. Follow the [worker rollout order](https://github.com/tuttlebr/daedalus-sandbox/blob/main/docs/exploration-operations.md#worker-rollout-and-rollback).
Qualify each node, pass the worker digest to the Sandbox deployment as
`OPENSHELL_AGENT_IMAGE`, and verify the broker and both APIs before enabling
`agentWorker.enabled`. The reference site enables it. The base chart and
local chat run the loop in the backend by default.

From Agent, Switchyard, Sandbox or Context, `make deploy` builds and publishes
the selected repository-owned images, then upgrades the existing Kubernetes
release using that checkout's configuration. Configure the local deployment
settings first. Switchyard requires an explicit provider selection; save
`ROUTES_FILE` in its private `.env` for repeated plain `make deploy` runs.
Hindsight's `make deploy` checks storage before reconciling its pinned chart.
If the database claim is inaccessible, recovery can select a new empty volume.
Dynamo's `make deploy "$recipe"` takes a selected model values file.

Keep release names, namespaces and storage settings stable during an update.
Normal deployment preserves releases, namespaces, claims and collections.
Pods can restart during a rollout, interrupting Agent runs and losing pod-local
v1 workspaces. Use the owner's migration or recovery procedure for storage changes.

See each submodule's deployment guide for preflight checks, component selection,
image configuration and rollout verification. These commands write registries
and the cluster; run local tests instead when only reviewing source changes.

## Validation and changes

Run local checks in each changed repository, then exercise the connection your
change affects. For example, a sandbox adapter change needs a staged-file request
and a returned result through the Agent. A retrieval change needs a known query
and the expected source passage. See the integration guide's
[development checks](docs/service-integration.md#develop-and-check-a-change).

The [co-design workflow](.agents/skills/daedalus-co-design/SKILL.md) reviews
each submodule, starting with how the Agent handles a task from request to
delivery. The coding agent uses service logs to reproduce failures, fixes
confirmed problems and updates the affected tests and docs. It repeats the
task through the Agent and uses the result to choose the next fix. It can
also correct its own guidance and checks. Request a read-only review to
leave the code unchanged.

Use local fixtures for code review. To tune routing on the cluster, select a
route explicitly and compare quality and latency on the same tasks. Follow
Context's environment guard before accessing cluster resources. Keep raw logs
and run reports in the private directory the [collector](.agents/skills/daedalus-co-design/references/runtime-evidence.md)
returns. It uses the ignored `.artifacts/daedalus-co-design/` directory when
the checkout preserves owner-only access. On shared storage it can fall back
to `~/.local/state/daedalus-co-design/`.

Keep changes and commits in their owning repositories. Preserve unrelated work;
advance parent gitlinks only to intended, available commits when requested.

## License

The original work in this repository is licensed under the
[Apache License, Version 2.0](LICENSE).
Each submodule has its own license and third-party notices. Check them at the
revision you use. Model weights, datasets and third-party services have their
own terms. See [release checks](docs/maintaining.md#before-a-release).
