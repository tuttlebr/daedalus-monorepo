---
name: daedalus-co-design
description: Trace and improve Agent tasks across Switchyard, Sandbox, Context, Hindsight and Dynamo, including routing, tools, memory and KV cache.
---

# Daedalus co-design

Implement and verify supported fixes by default. Honor narrower scope, offline
and review-only requests. For reviews give evidence and a reproducer without
editing. Set limits on calls, elapsed time, iterations and stalled progress.

## Review every submodule, starting with the Agent

Compare [.gitmodules](../../../.gitmodules) to `git submodule status`.
Read applicable instructions. Record each revision and local changes.
Preserve unrelated work. Resume the [ledger](references/optimization-loop.md#carry-state-between-experiments)
and search [lessons](references/learning.md) for the affected path.

Choose representative tasks with observable outcomes. Trace [Agent intake
through delivery](references/contract-map.md#follow-a-task-through-the-agent)
including authorization, tool selection, retries, recovery and the next
model turn. Compare requested work, actual effects, evidence and final answer.
Review each owner against its consumers, including new or unsampled services.
Check schemas and defaults, lost state and silent errors, waits and retries,
duplicated work and policy. Preserve independent validation and authorization.

- [Switchyard](references/contract-map.md#model-request-and-continuation) owns
  provider requests, routing, fallback, tool IDs and stream completion.
- [Sandbox](references/sandbox-contract.md) handles execution and linting.
  Verify workspace scope, timeouts, collection and authenticated delivery.
- [Context](references/context-contract.md) owns ingestion, retrieval and MCP.
  Check embedding compatibility, freshness, ranking, permissions and evidence.
- [Hindsight](references/hindsight-contract.md) handles identity-bound memory.
  Check operation completion, isolation, storage and recall before deadlines.
- [Dynamo](references/dynamo-contract.md) serves local models. Match endpoint,
  recipe, worker, parsers, context and cache limits. Separate hosted traffic.

## Gather evidence

On each run [capture bounded logs](references/runtime-evidence.md) in
`daedalus` and [summarize locally](scripts/summarize_runs.py). Export
Context's `.env`, set an independently approved literal `EXPECTED_CONTEXT`,
verify it and pin context and namespace on reads. Keep raw logs private.
Check privacy and serving location before expanding scope. Compare success,
failure, cancellation and [stalls](references/runtime-evidence.md#trace-a-chat-that-ends-on-a-progress-update)
by exact ID. Reproduce patterns with synthetic cases. Record offline or
access gaps. Completion alone cannot establish quality.

Discover and compose `routes_*.toml`. Require explicit selection for probes
and deployment. Compare source, render, mount, running image and provider
behavior. Classifications are low, high and max. Uncertain signals fallback.
Public `none` is retired. Keep aliases and native reasoning settings distinct.
For automatic `daedalus`, inspect the router type. Blended Stage picks low
or high per request. Check the client behind each target in the composed
profile, including availability fallbacks, before assuming tool results
stay local. Decision profiles classify once per run.

## Improve and verify

Run the [bounded loop](references/optimization-loop.md) in this invocation.
Prioritize impact on task completion, confidence and verification cost.

1. Freeze baseline cases, controls, holdouts and acceptance criteria.
   Locate the first divergence. State a falsifiable hypothesis. Instrument
   missing evidence narrowly.
2. Check producers, consumers and mixed versions. Fix the owning layer and
   update tests, fixtures, generated bindings and affected guides including
   [service integration](../../../docs/service-integration.md). Refresh the
   [map](../../../docs/cluster-architecture.md) for deployed topology changes.
3. Run [owner checks](references/contract-map.md#validation-entry-points)
   and exercise built services through the Agent. Verify final content,
   effects, state and files, including failure and recovery. For transport
   test Chat and Responses, streaming and non-streaming, continuation and
   total retries. For retrieval or execution check scope and freshness.
4. Choose the [evaluator](references/optimization-loop.md#choose-an-executable-experiment).
   Isolate builds and dependencies. Use real models for behavior claims.
   Match route, catalog, corpus, cache and load. Compare paired quality,
   first useful output, completion, rounds, retries and usage. Reverse order
   for noise. Report unknown costs and uncontrolled conditions. See
   [KV cache](references/kv-cache.md) or [classifier trials](references/recursive-loop.md)
   as applicable. Verify through the Agent before promotion.
5. Retain verified gains as the next baseline. Undo only rejected edits.
   Resolve uncertainty with the smallest discriminating test. Require agreement
   for quality tradeoffs. Recheck combined changes and continue while supported
   fixes and budget remain. Save evidence, decision and next test each time.

## Rollout and reporting

Use existing authorization for probes, publication, Git and [rollout](references/optimization-loop.md#promote-and-verify-the-same-outcome).
Keep commits in their owners and update parent pointers only when requested.
Do not schedule work. Inventory clients, back up config and preserve rollback,
LAN endpoints, fixed NodePorts, ingress, credentials and service connections.
Get explicit approval before compatibility breaks. Update durable and live
settings and verify affected APIs from a non-node LAN source.

Verify serving image and config across [all Agent workloads](references/optimization-loop.md#verify-a-scoped-agent-image-rollout).
Repeat the task and compare logs. Roll back failed releases. If blocked, finish
independent work and give exact rollout and recovery commands.

After each iteration correct demonstrated workflow gaps in this parent skill.
Update only reusable sanitized guidance and [validate](references/optimization-loop.md#verify-a-change-to-this-skill)
with the original case and a counterexample. Report skill edits separately
from application gains. Record coverage, findings, changes, tests, before/after
behavior, gaps, rollout state and stopping reason by owner in the private report.
