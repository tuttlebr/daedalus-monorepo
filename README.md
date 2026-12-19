# Daedalus stack

Daedalus is a self-hosted AI assistant. Start with the Agent for local
text chat. Add Switchyard for model routing, Dynamo to serve a local model,
Sandbox to execute code, Context to search documents, or Hindsight to retain
user memory. Each submodule has its own release and tests.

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
| Agent | User identity, chat queue, Rust agent loop, tool authorization and artifact publication | [Architecture](https://github.com/tuttlebr/daedalus-agent/blob/main/docs/architecture.md), [operations](https://github.com/tuttlebr/daedalus-agent/blob/main/docs/operations.md) |
| Switchyard | Model routing, classification, provider translation and streaming | [README](https://github.com/tuttlebr/daedalus-switchyard/blob/main/README.md) |
| Sandbox | Bubblewrap execution and offline verification; separate exploration v2 service | [README](https://github.com/tuttlebr/daedalus-sandbox/blob/main/README.md) |
| Context | Curated ingestion, retrieval, embedding/reranking and infrastructure MCP services | [README](https://github.com/tuttlebr/daedalus-context/blob/main/README.md) |
| Hindsight | Durable memory API deployment, adapted upstream images and persistent storage | [Agent integration](https://github.com/tuttlebr/daedalus-hindsight/blob/main/docs/daedalus-agent-integration.md) |
| Dynamo | Local inference gateway, model recipes and serving runtimes | [Recipe guide](https://github.com/tuttlebr/daedalus-dynamo/blob/main/docs/model-recipes.md) |

```mermaid
flowchart LR
    User --> Agent
    Agent -->|model request and tool continuation| Switchyard
    Switchyard -->|hosted target| Provider[Hosted provider]
    Switchyard -->|local serving target| Dynamo
    Switchyard -.->|classifier profiles only| Classifier[Decision service]
    Agent -->|direct tool calls| Sandbox
    Agent -->|direct retrieval, ingestion, MCP| Context
    Agent -->|bank-scoped memory| Hindsight
    Context --> Storage[Milvus and document sources]
```

Switchyard can send a request to a hosted provider or a local model through
Dynamo. The Agent contacts Sandbox, Context and Hindsight directly.
When a model requests a tool, the Agent checks the call, executes it and sends
the result in the next model request. Switchyard streams the selected provider's
reply.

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
at local `low` effort and can switch to local `high` during recovery. Only an
explicit `max` request goes to Together. Profiles with a Decision classifier
choose a tier at the start of a task and reuse it on continuations. Each
profile maps the public aliases to its own provider settings. The public
`none` effort option is retired.

In Context, `make render-agent-env` prints consumer settings from the stack
contracts. Apply them to the Agent workflow and Helm values, and supply credentials
separately. Use the same embedding model revision and role templates for queries
and ingested documents. Check collection state and run a known query through
the Agent to verify that it cites the expected passage.

Sandbox v1 supports authenticated discovery and structured execution requests.
If the connection drops after an execution POST, the command may have run.
Files stay on the serving pod until they expire or the pod is replaced. To give a
user a download link, the Agent collects the file and publishes it through the
frontend. Exploration v2 uses signed grants, durable jobs and file snapshots.

For the settings at each end of a connection, see the [service integration guide](docs/service-integration.md).

## Deploy the current checkout

To deploy the versions pinned by the latest monorepo `main`, run these commands
from the root of the build host's `main` checkout.

```bash
git pull --ff-only
git submodule update --init --recursive
```

For a partial checkout, repeat the selective update in [Start developing](#start-developing)
in place of the recursive update.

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
