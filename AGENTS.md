# Daedalus monorepo

Use [daedalus-cluster-map](.agents/skills/daedalus-cluster-map/SKILL.md) for
deployed architecture questions. When work changes a deployed service path,
platform dependency or compute configuration, refresh the affected part of
[the cluster map](docs/cluster-architecture.md) in the same task. Keep proposed
and source-only changes distinct from the verified deployment.

Use [Humanizer](submodules/daedalus-agent/skills/humanizer/SKILL.md) for
developer prose. Explain behavior, ownership and operating decisions. Keep
one-off health checks and validation transcripts in the run report or PR.

Use [daedalus-improve-from-evals](.agents/skills/daedalus-improve-from-evals/SKILL.md)
when a user supplies questions and expected outputs to improve the agent or
asks to rerun a saved evaluation against a new deployment.
Reproduce the failures through the application and follow the evidence into
the submodules that own the behavior.

`submodules/daedalus-agent` and `submodules/daedalus-switchyard` form one model
request path. For a local model, the selected provider endpoint may belong to
`submodules/daedalus-dynamo`, which owns the serving recipes, inference gateway
and runtime integration. The agent calls `submodules/daedalus-sandbox` directly for code
execution and offline linting/verification. For routing, reasoning controls,
KV-cache behavior, provider transport, shared tool or stream contracts, sandbox
integration, context ingestion/retrieval, durable memory, local inference, and
end-to-end optimization, use
[daedalus-co-design](.agents/skills/daedalus-co-design/SKILL.md). Assess affected
owners and consumers before changing a shared contract, even if only one needs an edit.

`submodules/daedalus-context` provides the agent's information layer: document
ingestion, vector retrieval, embeddings/reranking, and infrastructure MCP services.
The agent calls these services directly. It also calls Hindsight through its
identity-bound memory adapter. `submodules/daedalus-hindsight` owns the memory
deployment, image adaptations and persistent store. Context can orchestrate
that sibling checkout. Switchyard owns the model continuation using service
results. Follow the relevant path across the six submodules.

The target task-classification levels are `max`, `high`, `low`, and `instant`.
Discover Switchyard provider configurations through `routes_*.toml`; require an
explicit selection for probes and deployment. Classification categories, public
passthrough aliases and provider-native reasoning settings are separate contracts.
Generic agent validation and provider-specific aliases may support extra levels.
`none` is retired as a public effort option. Verify actual provider behavior. Balance
quality, latency, and cost. Learn from bounded Kubernetes log reads in namespace
`daedalus` on each relevant skill run; no scheduled automation is configured.

Keep this shared skill and its sanitized lessons in the parent repository, not
personal skill directories or the agent's runtime skill catalog.
`.claude/skills/daedalus-co-design` is a relative symlink to that `.agents/skills`
directory so Claude Code discovers the skill; edit the source, not the link. Follow each
submodule's instructions for its code. Preserve unrelated work and independently
track changes, validation, and commits in the parent and each submodule.
