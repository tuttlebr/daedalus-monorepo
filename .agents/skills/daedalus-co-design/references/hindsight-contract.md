# Durable memory

The Agent derives an opaque bank from the authenticated user and calls
Hindsight's REST API directly. The Hindsight submodule maintains the Daedalus
Helm wrapper, pinned upstream dependencies, image patches, PostgreSQL/vector
storage and recovery procedures. Context's `HINDSIGHT_ROOT` delegates to this
sibling checkout. Hindsight also consumes the configured embedding and reranking
services. [Agent adapter](../../../../submodules/daedalus-agent/builder/runtime/src/hindsight.rs) · [Agent integration contract](../../../../submodules/daedalus-hindsight/docs/daedalus-agent-integration.md) · [Service configuration](../../../../submodules/daedalus-hindsight/charts/daedalus-hindsight/values.yaml)

## Trace a missing or slow memory

1. Check the Agent's effective memory mode and path. Follow the retain
   submission, its asynchronous operation, and then recall, reflection or page
   lookup for the same synthetic user. Compare the evidence that actually
   reached the next Agent turn. Interactive preparation keeps the session
   brief, pages and facts that finish within its shared deadline. Autonomous
   requests skip automatic injection. Check that retention finishes after the
   queue accepts it. [Memory retrieval](../../../../submodules/daedalus-agent/builder/runtime/src/memory.rs) · [Turn preparation](../../../../submodules/daedalus-agent/builder/runtime/src/preparation.rs)
2. For model failures inside Hindsight, identify the operation's own model,
   base URL and transport. Retain, consolidation, reflect, page refresh and
   vision can use different settings from the Agent and from one another.
   For a protected text path, verify its configured alias in the selected
   Switchyard profile, the actual local destination, and the patched
   text/attachment boundary. If the alias is absent, record the mismatch
   before sending protected data. Check the effective environment as well as
   chart defaults. A valid alias can still allow a hosted destination. Resolve
   every automatic target and fallback in the mounted profile. Match retain,
   consolidation and refresh to their [workload routes](../../../../submodules/daedalus-switchyard/config/routing/workloads.toml).
   Main and vision use `daedalus`. On blended, Stage can escalate to a hosted
   provider. Verify that protected background operations stay local even
   through a missing-model response. On a Decision profile, force a `max`
   decision on loopback and repeat with the workload name. Check the
   upstream client even when the body requests low reasoning. The Chat
   stream adapter activates on the in-cluster Switchyard hostname. [Text and attachment routing](../../../../submodules/daedalus-hindsight/docs/local-text-routing.md) · [Stream adapter](../../../../submodules/daedalus-hindsight/docker/switchyard_completion.py) · [Historical Switchyard aliases](../../../../submodules/daedalus-switchyard/docs/local-model-pin.md)
3. For embedding or reranking changes, match Hindsight's adapter, query and
   passage roles, model revision and stored vector space to Context's serving
   contract. Preserve existing banks, database and model-cache claims during
   comparison. [Context contract](context-contract.md) · [Memory operations](../../../../submodules/daedalus-hindsight/docs/memory-operations.md)

## Verify the change

Run the [single-identity audit](../../../../submodules/daedalus-hindsight/docs/constellation-automation.md)
before and after a change. Check unavailable cases first. Compare full model
content, selected excerpts and a fresh Agent answer separately. For a
historical lookup, inspect returned facts even if a page passed the checks.
Test short automatic recall while a larger job uses the same reranker.
Keep the request-specific limit out of explicit searches. Check
[the page rules](../../../../submodules/daedalus-agent/builder/nat_helpers/src/nat_helpers/hindsight_page_rules.json)
against both the Rust and Python consumers.

Time first and repeated calls separately. On a repeat, edit a synthetic
fact, invalidate it and delete its source. Check that each read follows the
current bank even when model computations are reused. For a correction,
compare raw recall with observation preference enabled and disabled. Verify
that a linked replacement survives both the token budget and the Agent's
six-fact limit. Keep an unrelated exception as a control. When a live score
changes, check whether the underlying page also changed between reads.

Run the [facts-only check](../../../../submodules/daedalus-hindsight/docs/constellation-automation.md#facts-only-paraphrase-check)
on paraphrases before and after each rollout stage. Score raw API results and
bounded Agent facts separately. A passing page lookup can hide a failure at
either boundary. Include a late exception in a long synthetic observation.
For query changes, inspect [the intent rules](../../../../submodules/daedalus-hindsight/docker/recall_intent.py)
and test an ambiguous query as well as a scoped and historical read. Check the
explicit memory tool for a briefing question separately from the automatic helper.

Test a single current preference separately from a task and a historical
question. Measure the complete authenticated read including the freshness
check. An eligible read needs a unique page or an explicit setting. Exercise
ambiguous titles, a missing projection endpoint and a stale page. For a
structured write, use a [disposable bank](../../../../submodules/daedalus-hindsight/tools/recall-lab/README.md).
Check global and scoped values, two users, same-request replay, concurrent
updates, expiry, revocation and deletion at the next model input. A remembered
permission cannot substitute for the application's approval check.

On an API base upgrade, [verify both platform scans](../../../../submodules/daedalus-hindsight/docs/local-text-routing.md#postgresql-runtime)
against their distribution, architecture and installed libraries. A clean
scan of a misidentified OS gives no assurance about its runtime. Exercise
the worker, credentials, database and model adapters. Match the running
image's configuration digest against the platform selected by the pod's
node. A new API pod can land on a different architecture during a rollout.
The minimal API image provides Python for diagnostics. Run package-manager
checks during assembly. Verify new installations and rollback against
the [database migration](../../../../submodules/daedalus-hindsight/scripts/preferences.sql).

When a summary drops evidence still present in the source, check the
definition and the delivered excerpt separately. After a definition change,
repeat a full rebuild of the affected page and rerun the unchanged suite.
Reading the same generated text twice can hide omissions on the next refresh.
To scope overdue maintenance, preview `scripts/refresh.py --overdue-only --dry-run`
in the Hindsight checkout. The list computes staleness across a bank. A
single-page metadata read can return a null flag even for an overdue page.

Use the Agent's [memory API fixture](../../../../submodules/daedalus-agent/builder/migration/memory_api_check.py)
and Hindsight's [routing tests](../../../../submodules/daedalus-hindsight/tests/local_text_routing_contracts.py)
for isolated checks. In a disposable store, retain a distinctive fact, wait
for completion, and recall it through the Agent. Check a second test user
for isolation. Keep bank identifiers, memory text and credentials out of
reports. Treat a live retain or reprocessing operation as a data write.

Hindsight's `make validate` checks its deployment contracts. Its `make health`
checks the API, database and authenticated backend connection. For a live
memory incident, `make memory-health` reports aggregate failed retention,
missing vectors and stalled work without recording memory content. For authorized
deployment, preserve release `hindsight` in namespace `daedalus`, its stable
Services, existing runtime Secret and retained claims. Use the owner's literal
`EXPECTED_CONTEXT` guard. Storage recovery can select a new empty database
when the old claim is inaccessible. Preserve the original claim and verify
restoration separately.
[Hindsight operating instructions](../../../../submodules/daedalus-hindsight/AGENTS.md)
