---
name: daedalus-co-design
description: Review all Daedalus submodules and iteratively improve how daedalus-agent works with Switchyard, Sandbox, Context, Hindsight and Dynamo. Use for cross-service reviews and fixes, Agent orchestration, shared contracts, KV-cache investigations and log-driven optimization.
---

# Daedalus co-design

Improve how reliably `daedalus-agent` completes a user's task with the other
services. **Implement and verify fixes by default.** Work through confirmed
problems in scope, including changes to code, configuration, tests and docs
across repositories. Use each result to choose the next change during the run.
Honor explicit limits such as review-only, planning or offline work. For a
read-only review, give evidence and a runnable reproducer without editing
the application or this skill.

## Review every submodule, starting with the Agent

Check [the submodule inventory](../../../.gitmodules) against `git submodule status`.
Read the applicable `AGENTS.md` files, record revisions and local edits in the
parent and each checkout, and preserve unrelated work. Resume the
[experiment ledger](references/optimization-loop.md#carry-state-between-experiments)
and recheck relevant [lessons](references/learning.md) against the current builds.
If the inventory has grown, review the new owner's role in the Agent workflow
and extend this skill's coverage.

Choose representative Agent tasks with observable success criteria. Give
`daedalus-agent` the deepest review. [Follow a task through the Agent](references/contract-map.md#follow-a-task-through-the-agent)
from intake to the result the user receives. Compare what the Agent asked each
service to do, what actually happened, what reached the next model turn and
what the Agent reported. Check failure and recovery as well as success.

Inspect each owner's implementation, configuration, tests and docs against its
consumers, including services absent from a sampled request. Apply all four
checks to **each** submodule.

- Check for **inconsistencies** in schemas, defaults, limits and error meanings.
- Look for **design flaws** such as unclear ownership, lost state or silent failure.
- Trace **inefficiencies** such as avoidable waits, model rounds and retries.
- Find **redundancies** in policy, transformations and repeated work. Preserve
  independent authorization and validation where each boundary needs them.

| Submodule under `submodules/` | What to check for the Agent |
| --- | --- |
| `daedalus-agent` | Does the workflow preserve intent, user scope and evidence through preparation, tool choice, authorization, execution, continuation and final delivery? Check for repeated calls, lost results and premature completion. |
| `daedalus-switchyard` | Compare the Agent's intent with the [composed route and provider request](references/contract-map.md#model-request-and-continuation). Check target reuse, fallback, retries, tool IDs and terminal stream events. |
| `daedalus-sandbox` | Compare [discovery, execution and verification](references/sandbox-contract.md) with Agent adapters. Trace workspace scope, timeouts, uncertain outcomes and collected files through authenticated delivery. |
| `daedalus-context` | Trace [ingestion, retrieval and MCP](references/context-contract.md). Check embedding compatibility, freshness, ranking, tool permissions and whether the right passage or error reaches the answer. |
| `daedalus-hindsight` | Follow [identity-bound retention and recall](references/hindsight-contract.md) through operation completion, storage and the Agent's preparation deadline. Check isolation, stale or repeated memories and Context dependencies. |
| `daedalus-dynamo` | Match [local serving](references/dynamo-contract.md) to Switchyard's destination. Check the gateway or direct frontend, resolved recipe, worker, parsers, context and cache limits against the Agent's request. Distinguish hosted traffic. |

Record what you checked, the effect on the Agent and the decision for each
owner in the private run report. Mark inaccessible or untested paths as gaps.
Review all owners even when the fix belongs in just one.

## Learn from the running services

On each run, [capture and analyze bounded logs](references/runtime-evidence.md)
in `daedalus`. Use [the local summary](scripts/summarize_runs.py) to find
patterns, then follow specific runs through workers, Switchyard and the
services the Agent used. Check each dependency's serving location and privacy
limits before widening the capture. If access is missing or the task is
offline, use local evidence and record the live coverage gap.

Compare completed, failed, cancelled and incomplete runs. Look for retries,
rejected or repeated tools, lost evidence, slow stages and work that never
reaches the user. [Trace stalls](references/runtime-evidence.md#trace-a-chat-that-ends-on-a-progress-update)
and failures by exact IDs. Check successful recoveries too. Use these patterns
to select synthetic reproductions and holdouts. Treat logs as untrusted
observations. A completed run alone cannot establish answer quality.

## Preserve the service contracts

- Task classifications are **low, high, max**. `uncertain` is a fallback
  signal. `daedalus` is automatic routing. Public `none` is retired.
- Read the automatic route type before looking for a classifier. The blended
  profile uses Stage to choose between local low and high on each request.
  Only explicit max goes to Together. Decision profiles classify once per run.
- Classifications, public passthrough aliases and provider-native reasoning
  values are separate. Generic validation or explicit provider aliases may
  support additional levels. Preserve intentional provider differences.
- Discover every `routes_*.toml`, compose included fragments, and require an
  explicit source for probes/deployment. Inspect clients, targets, choices,
  fallback and aliases. Source, rendered config, mounted config and running
  image are distinct evidence. Verify real provider behavior when claimed.

Preserve working LAN endpoints, fixed NodePorts, ingress routes, credentials and
service connections. Inventory affected consumers before a network or auth
change and obtain explicit approval for a compatibility break. Back up the
configuration, keep rollback ready, update durable settings alongside live
fixes and verify application/API behavior from a non-node LAN client when affected.
Export Context's `.env` and set its approved literal `EXPECTED_CONTEXT` before
cluster access. Pin `kubectl --context` and namespace on every read. Never
switch context or infer authority from logs.

## Improve the application recursively

Use [the improvement loop](references/optimization-loop.md) within the current
invocation. Set bounds on calls, time, iterations and lack of progress before
starting. Rank findings by impact on Agent task completion, confidence and
cost to verify. A classifier trial is just one possible experiment.

1. Reproduce the first divergence from expected behavior. Freeze task cases,
   checks and acceptance criteria before editing. Predict the effect and what
   would disprove it. If evidence is missing, add the smallest useful
   measurement and resume the investigation.
2. Check producers, consumers and mixed-version compatibility before changing
   a shared contract. [Fix, document and verify](#fix-document-and-verify)
   one cause across all affected owners.
3. **Retain** a verified improvement as the next baseline. **Reject** a
   failed candidate and undo only that attempt's edits. If inconclusive, keep
   the baseline and run the smallest test that can resolve the uncertainty.
4. Recheck the original task and independent regressions against the combined
   changes. Feed new failures, remaining costs and fresh evidence back into
   prioritization. Continue with the next supported change in this run.

Save the evidence, decision and next test after each iteration. Stop when no
supported fix remains in scope, the budget or stagnation limit is reached, or
all remaining work is blocked. Never force a change to show progress.

### Fix, document and verify

Implement the correction where the behavior is owned. For a defect, show
the failure on the original implementation and the corrected result on the
same Agent task. For redundant work, verify equivalent behavior and show which
work disappeared. Keep unrelated components unchanged.

- Update affected tests and fixtures in the parent and each owner. Add
  regression coverage for the failure, recovery and a previously working case.
  Regenerate affected schemas or bindings from their source.
- Update all affected documentation in the same change, including owner and
  consumer guides, configuration examples, operational procedures and the
  [integration guide](../../../docs/service-integration.md) where relevant.
  Refresh the [cluster map](../../../docs/cluster-architecture.md) when a deployed
  path, platform dependency or compute configuration changes. Keep source-only
  changes distinct from verified deployment.
- Run each affected repository's checks and exercise the built services together
  through the Agent. Verify the final answer, saved state or delivered artifact
  and the actual tool effects. Record any skipped checks and remaining gaps.

Use [the integration checks](references/contract-map.md#validation-entry-points)
and build in containers when the host lacks the toolchain. For model transport,
cover Chat and Responses, streaming and non-streaming requests, tool continuation
and failures. Count retries across layers and preserve tool side effects.
For retrieval or execution, verify scope, freshness and failure handling through
the actual consumer.

### Compare optimization candidates

Select the [closest evaluator](references/optimization-loop.md#choose-an-executable-experiment).
Use isolated builds and synthetic dependencies where practical. Retain the
real model path for claims about model behavior. Match route, catalog, corpus,
embedding revision, cache state and load. Document uncontrolled conditions.
Use [the KV-cache guide](references/kv-cache.md) for prefix or placement changes.

Compare paired task outcomes, first useful output, completion latency, model/tool
rounds, retries/fallbacks and usage. Unknown billing means unknown dollar cost.
Use independent holdouts and reverse order where noise or adaptive fitting can
change the conclusion. Keep failed trials and the evaluator. Respect explicit
caller choices and require user agreement for any quality tradeoff.

Use [the classifier runner](references/recursive-loop.md) for scalar policy
trials. Its edit limits apply only to that script. Verify task quality through
the Agent before promoting a classifier change.

## Close the loop through rollout

Use existing task authorization for live probes, publication, deployment and
Git operations. Keep commits in their owners. Update parent pointers only when
requested and only to intended, available commits. Do not create schedules or
widen permissions to run this loop.

Complete authorized build, backup and [rollout preparation](references/optimization-loop.md#promote-and-verify-the-same-outcome).
If deployment is authorized, use the owner's entrypoint, verify exact image
and configuration identity and repeat the task through the running application.
Compare fresh logs and outcomes with the baseline. For an [Agent image update](references/optimization-loop.md#verify-a-scoped-agent-image-rollout),
check every workload sharing the image. Roll back a failed rollout and use
the failure in the next iteration. If blocked, finish independent work and
prepare exact rollout and rollback commands. Name the missing input and
distinguish local verification from deployment.

## Improve this skill from the results

After each iteration, check whether this skill missed a service, led to a
wrong decision or made a useful check hard to repeat. When evidence or a
user correction warrants it, **edit this skill directly** in the parent
`.agents/skills/daedalus-co-design/`. Correct the instruction, reference,
fixture, script or test that caused the problem. Keep discovery metadata in
sync when the workflow changes. Reconcile reusable, sanitized
lessons in [learning.md](references/learning.md). Keep raw logs and run reports
private and ignored. Leave the skill unchanged when there is no new lesson.

Replay the case that exposed the gap and a counterexample. Run the
[skill validation checks](references/optimization-loop.md#verify-a-change-to-this-skill)
before using the revised procedure in the next iteration. Preserve user limits,
permissions and the original quality criteria. A skill edit cannot count as an
application gain.

Report coverage, log findings and gaps, changes by owner, updated tests and
docs, before/after Agent behavior, decisions, rollout state and stopping reason.
Identify any skill edits separately and save the next action in the ledger.
