---
name: daedalus-co-design
description: Trace and improve Agent tasks across Switchyard, Sandbox, Context, Hindsight and Dynamo, including routing, tools, memory and KV cache.
---

# Daedalus co-design

Implement and verify supported fixes by default. Honor narrower scope, offline
and review-only requests. For reviews give evidence and a reproducer without
editing. Set limits on calls, elapsed time, iterations and stalled progress.

## Our Engineering Manifesto

**Solve the problem. Leave the system better than you found it.**

Before starting, answer three questions from the request and available evidence.

- **What problem are we solving, and for whom?** Name the affected user or
  service and the task they need to complete.
- **How will we know we’ve made it better?** Choose an observable result and
  define what improvement over the baseline would count.
- **What can’t we afford to break?** Turn working client paths, data integrity
  and access boundaries into regression checks for the affected task.

## Review every submodule, starting with the Agent

Compare [.gitmodules](../../../.gitmodules) to `git submodule status`.
Read applicable instructions. Record each revision and local changes.
Preserve unrelated work. Resume the [ledger](references/optimization-loop.md#carry-state-between-experiments)
and search [lessons](references/learning.md) for the affected path.

Trace the affected task from [Agent intake
through delivery](references/contract-map.md#follow-a-task-through-the-agent)
including authorization, tool selection, retries, recovery and the next
model turn. Compare requested work, actual effects, evidence and final answer.
Review each owner against its consumers, including new or unsampled services.
Check schemas and defaults, lost state and silent errors, waits and retries,
duplicated work and policy. Preserve independent validation and authorization.
Give each service only the access it needs by default.

After a write times out, check the owning service’s operation status or
durable receipt. Reuse a confirmed result. Retry only when previous attempts
have ended without side effects or the service guarantees idempotent replay
of the same operation. Otherwise report the uncertainty without resubmitting.

- [Switchyard](references/contract-map.md#model-request-and-continuation) owns
  provider requests, routing, fallback, tool IDs and stream completion.
  Keep routing directives in Switchyard. Callers may identify the workload,
  pass an explicit user choice and echo a gateway selection for the same run.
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

Use metrics, logs and traces to locate the failing step, identify affected
callers and see which build or configuration changed. Add instrumentation
only for missing evidence. Keep secrets and sensitive data out of telemetry.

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
   Locate the first divergence and state a falsifiable hypothesis.
2. Check producers, consumers and mixed versions. Make the smallest reviewable
   fix in the owning layer. Weigh any new service, dependency or abstraction
   against its maintenance cost. Automate the acceptance checks. For a bug,
   show that the regression test fails before the fix and passes afterward.
   Update affected tests, fixtures, generated bindings and guides including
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
   for noise. For performance claims, [test under realistic load](references/optimization-loop.md#start-with-a-matched-baseline)
   and weigh throughput against tail latency, error rate and cost per request.
   Report unknown costs and uncontrolled conditions. See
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

Before an authorized rollout, define what would trigger rollback. After
release, verify the serving image and config across
[all Agent workloads](references/optimization-loop.md#verify-a-scoped-agent-image-rollout).
Repeat the task in production with safe synthetic inputs. Compare the
client result, metrics and logs with the baseline and acceptance criteria.
Roll back failed releases and verify recovery through the same client. If
blocked, finish independent work and give exact rollout and recovery commands.

Automate recurring manual steps in the owning workflow. Document difficult
tradeoffs in the affected guide so the next engineer knows why the choice
was made and when to revisit it.

After each iteration correct demonstrated workflow gaps in this parent skill.
Update only reusable sanitized guidance and [validate](references/optimization-loop.md#verify-a-change-to-this-skill)
with the original case and a counterexample. Report skill edits separately
from application gains. Record coverage, findings, changes, tests, before/after
behavior, gaps, rollout state and stopping reason by owner in the private report.
