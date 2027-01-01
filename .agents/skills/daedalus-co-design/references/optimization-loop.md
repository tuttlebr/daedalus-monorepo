# Improving the application across runs

Use the [review of every submodule](../SKILL.md#review-every-submodule-starting-with-the-agent)
to choose what to improve first. The coding agent owns experiment selection,
implementation and iteration. A single experiment isolates one cause, which
can require edits across repositories. After each decision, revisit the
remaining findings and continue with the next supported fix in scope.

For a reproducible correctness defect, a failing regression and a passing
replay through the Agent can establish the fix. For a performance claim,
compare matched tasks at the same quality. Use the existing application
evaluators, builds and deployment entrypoints. The classifier runner covers
only one kind of experiment.

If the user asks only to prepare an experiment, leave it runnable. Identify the
builds, endpoints, credential paths, candidate mechanism, evaluator and
rollout and rollback commands. A connectivity check alone leaves those choices open.

## Carry state between experiments

Keep the ledger in the ignored parent `.artifacts/daedalus-co-design/ledger.md`.
Record the objective, incumbent commits/configs/images, candidate diff, task-suite
identity, evidence paths, verdict and next action. Include rejected hypotheses
and why they failed. Resume this ledger on later invocations; verify the running
incumbent before reusing a baseline. Never silently inherit an old candidate or
compare measurements across changed services. Keep the last verified local
candidate and the deployed baseline separate. If a build changed during a
capture, split the evidence by build or repeat the baseline.

After a retained change, measure the remaining failure or cost on that version.
For example, once the Agent stops requesting a document twice, check whether
it still sends duplicate passages to the model. A rejected change should narrow
the next test. If removing a retry loses valid results, restore it and test
whether the dependency deadline caused the retry. Repeat the original task
against the accumulated fixes before closing the run.

Choose the next experiment from evidence, including unsuccessful trials. A useful
entry has enough information for another coding agent to act:

| Field | Required content |
| --- | --- |
| Hypothesis | Suspected cause, predicted task-level effect and contrary result |
| Scope | Who needs the task to work, affected producers and consumers, and a link to the full submodule review |
| Baseline | Build/config identity and representative task measurements |
| Candidate | Exact patch or overlay, affected docs and regression tests, and how to exercise it |
| Evaluator | Fixed improvement criteria and behavior to preserve, tested with repeated pairs and independent regressions |
| Budget | Calls, wall time and stop conditions proportional to the experiment |
| Verdict | Retain, reject or unresolved, with measured benefits, costs and reasons for the decision |
| Continuation | Next discriminating experiment or authorized rollout action |

Prioritize observed avoidable work and failed tasks over speculative tuning.
Large token counts, latency and errors nominate a hypothesis; attribute their
cause before changing behavior. Total input can include instructions, schemas,
history, retrieved evidence, memory and repeated tool results. Cached input is
different from uncached input. Measure contributions using synthetic requests
or content-free counters; don't enable private prompt/body logging.

## Choose an executable experiment

Paths marked with an owner are relative to that submodule. Parent script
names refer to this skill's `scripts/`. Inspect current CLI options and owning
instructions before invocation. Run from the owning repository when its tool
imports depend on that working directory.

| Hypothesis | Candidate mechanism | Existing experiment and quality gate |
| --- | --- | --- |
| Instructions or runtime behavior cause wrong tools, extra model turns or repeated failures | Same backend image with allowed workflow overlays, or baseline/candidate images for code changes | Agent `evaluation/tool-correctness/run.py`: actual Rust loop, real model, native clock/skills and isolated read-only MCP; checks choices, arguments, result IDs, dependency order, error handling and exact answers |
| Large tool evidence repeatedly consumes context | Compaction/recovery or research-output candidate in an isolated backend | Agent `builder/migration/research_check.py` and `research_workflow_check.py`: recover omitted evidence, exact Unicode facts, citations and continued tasks without duplicate fetches; compare recurring input and task latency |
| Model routing or provider translation causes wasted work or failed continuations | Selected route policy or gateway/agent code candidate | Parent `check_effort_boundary.py` and Switchyard built transport suites, then representative agent tasks with real models; use `co_design_loop.py` only when classifier tuning is the hypothesis |
| Sandbox setup, discovery, execution or result handling dominates | Agent adapter or sandbox implementation candidate | Passing/failing synthetic execution through the built agent and sandbox, including timeout, workspace isolation and required artifact publication; see `sandbox-contract.md` |
| Retrieval latency, ranking or evidence quality limits completion | Owning retriever/agent code or selected retrieval configuration | Frozen synthetic corpus/query through the built consumer, with relevant/correct passages, citations, authorization, missing-data and failure behavior; see `context-contract.md` |
| A retained turn is missing, stale or visible to the wrong user | Agent memory adapter or Hindsight operation handling | Use disposable banks, check operation completion and recall through the authenticated Agent. [Hindsight checks](hindsight-contract.md) |
| An answer or tool continuation regresses on a local serving recipe | Dynamo recipe, runtime or parser, with the same Switchyard profile and workload | Compare direct and routed completions, including terminal stream events, usage and the Agent's final result. [Dynamo checks](dynamo-contract.md) |
| Tool scheduling makes the tool phase cost the sum of independent calls | Agent scheduler or MCP session candidate image, or a group's `max_concurrency` opt-in | Parent `check_mcp_read_overlap.py` in each arm's image, alternating order, plus the affected real server (`check_unifi_mcp_boundary.py`); identical results, rounds and call counts, exclusive ordered writes |

The tool-correctness harness already offers 25 workflow cases, synthetic catalog
distractors, alternating arm order, multiple repetitions and route/config hashes.
Use its documented workflow overlays for supported fields; do not expand an
evaluator's allowlist just to admit a candidate. A different implementation
belongs in a candidate image with the same evaluator. Tool-description changes
need an appropriate catalog fixture because workflow overlays cannot replace
the actual function schemas/descriptions.

The application compatibility API is a running-system acceptance surface. It
executes server-side tools, but the external response does not expose all internal
tool traces. Use observed run/correlation IDs for trace validation. A caller's
output-token limit does not bound internal model work. Keep app probes focused
and bounded; use isolated backend fixtures for mutating or lengthy workflows.

## Check storage before building images

Prefer a builder outside the serving cluster. Locate the actual build daemon,
its cache and temporary directories, and the filesystems used by kubelet
and the container runtime. Check space and inodes there, including on any
workers that will unpack the images. Namespace isolation leaves these
[storage resources shared](learning.md#l088-check-the-build-host-as-well-as-the-worker).

For shared storage, read the effective eviction thresholds and reserve room
for normal writes and the peak simultaneous footprint of build layers,
unpacked images, cache and exports. If that margin is unknown or insufficient,
move the build to isolated storage. Run large builds serially and watch free
space, node conditions and eviction events through cleanup. Stop before
consuming the reserve. Remove only artifacts owned by the experiment.
After pressure, check affected controllers, endpoints and ordinary LAN
application paths even if the test namespace stayed healthy.

When building from a Git archive, keep the enclosing workspace private and
preserve the tracked file modes inside the build context. A restrictive
extraction mask can make copied modules readable only by root. Before replacing
a pod, run the image's startup imports or an equivalent offline check with
networking disabled and the effective container UID and GID. Check for
container security settings that override the pod or image defaults.

Repeat the check **before the rollout** for every node eligible to run a
replacement pod. A worker can move to the build host even after its image
was pulled on the current worker. Compare kubelet's `configz` eviction
settings with `stats/summary` for `node.fs` and `node.runtime.imageFs`.
When both use one mount, apply the larger free-space requirement to that
mount. Include the runtime's separate image pull and unpack in the peak.
Release temporary build copies once the registry digest and signature
are verified. Check `DiskPressure` and new eviction events through pod
readiness and the kubelet pressure transition period.

## Start with a matched baseline

For Agent overhead, time admission to the first Switchyard request, first
useful text and stream completion on both sides of that same call. Include
the time from the last provider event to the Agent's terminal frame. For a
synthetic text-only case, compare with a direct Switchyard call from the
same location using the full model input and fresh correlation IDs. Record
tools, input tokens, cache hits and generated length. A bare prompt measures
a different workload. Separate cold preparation from warm turns and client
network time. Keep credentials and payloads private. Never replay real user
traffic or side effects to obtain timings.

For load tests, reproduce the affected clients’ request mix, concurrency and
cache state with synthetic tasks. Measure correct completions per second at
the Agent boundary. Compare tail latency and error rate over the same workload.
Report sample size and timeouts so a faster result cannot hide dropped work.
For cost per request, divide total cost including retries and fallbacks by
the number of original requests. If pricing is unknown, report usage separately.

For model behavior, use real models and controlled synthetic data. For dependency
or fault behavior, use deterministic peers until the candidate passes. Include
the motivating task, a distinct task that could regress and a failure/recovery
case. When optimizing a broad surface, use the full relevant suite and fresh
heldout tasks rather than selecting only easy cases.

For writes, simulate a lost reply after commit and a delayed commit that
initially reads as absent. Verify the final state and count actual effects
across all attempts. Compare with a failure before dispatch to check that
safe recovery still works. Run these cases against an isolated peer.

In the agent repository, the existing paired harness can compare one immutable
image with two allowed workflow overlays, or two immutable images for code:

```bash
builder/.venv/bin/python evaluation/tool-correctness/run.py \
  --baseline-image "$BASELINE_IMAGE" \
  --candidate-image "$CANDIDATE_IMAGE" \
  --baseline-source-revision "$BASELINE_REVISION" \
  --candidate-source-revision "$CANDIDATE_REVISION" \
  --baseline-overlay "$BASELINE_OVERLAY" \
  --candidate-overlay "$CANDIDATE_OVERLAY" \
  --base-url "$SELECTED_GATEWAY_URL" --model daedalus \
  --route-configmap "$EXPECTED_CONTEXT" daedalus switchyard \
  --suite workflow --catalog-size 64 --repetitions 3 \
  --output "$FRESH_EVIDENCE_DIRECTORY"
```

These variables are explicit experiment inputs, not defaults. Supply the gateway
credential by the harness's documented `TOOL_EVAL_API_KEY` environment interface;
the Daedalus application key is only for the application endpoint. A gateway
that needs no authentication can use a synthetic placeholder. Do not send an
application credential to the gateway. Export Context's environment/context guard
before a ConfigMap read. See the owning
[harness guide](../../../../submodules/daedalus-agent/evaluation/tool-correctness/README.md)
for request limits, container networking, source identities and output semantics.

The paired harness's request count is backend task attempts, not internal model
calls. Its workflow iteration limit and timeout bound each attempt, but do not
provide an aggregate model-call ceiling. When a user sets a model-call budget,
enforce it at the model transport or use an evaluator with that bound before
starting. Do not present a backend request limit as an equivalent token/cost or
model-call limit. The classifier runner separately counts its own issued calls;
provider and internal agent retries still need accounting.

For a small discovery budget, freeze a narrow case set and reserve calls for
independent holdouts before starting. This harness currently has no case-selection
flag; use a focused fixture or add a bounded selection mode to the existing
evaluator when authorized. Count outbound attempts, including retries and
classification calls when the budget covers them, at the boundary that issues
them. Reserve capacity before concurrent sends so in-flight requests cannot
overshoot the ceiling. Stop on exhaustion and report an incomplete comparison;
budget exhaustion cannot turn partial evidence into acceptance.

For an instructions-only candidate, use the actual incumbent instructions in the
baseline overlay; the harness's short synthetic default is not a production
baseline. This fixture uses a synthetic catalog and disabled memory. Its results
do not establish production full-catalog or personal-memory performance.
Before a broad efficiency claim, test the actual affected catalog and running
application, and record any coverage gap.

An A/A comparison can estimate noise or verify the harness, but it is not an
optimization result. Don't repeatedly measure A/A while a supported candidate
is available. A reduced discovery pass can guide experiment selection; label it
as such and keep it separate from promotion evidence.

## Make the candidate earn retention

Choose a practical effect threshold before collecting candidate results. Preserve
all previously successful task behavior and hard compatibility/safety contracts.
Measure success per case as well as aggregates; failures remain in denominators.
Require the claimed benefit to survive paired ordering/repetition and the
relevant independent holdouts. A gain can be improved correct completion,
less repeated work, lower latency at retained quality, or lower measured resource
use at retained quality. Route-label agreement alone is diagnostic evidence.

If a cheaper/faster candidate degrades quality, keep the incumbent unless the
user explicitly accepts that measured tradeoff. If a result is inconclusive,
run the smallest discriminating experiment instead of rewriting policy to chase
noise. Reject a failed candidate, retain its evidence and use the failure to
revise the causal hypothesis. Change the evaluator only for an independently
demonstrated evaluator defect, version it, and restart the affected baseline.

Treat measurement work as a phase with a specific exit condition. For example,
attribute serialized input by instructions/catalog/history/results, then test
one candidate that removes redundant transmission while preserving access to
every capability. A token inventory alone does not complete that optimization.
Don't lower history/output limits or remove tools merely to make input smaller.

## Promote and verify the same outcome

Use [deployment ownership](contract-map.md#deployment-entrypoint-contract) and
the current owner's instructions. Prepare an exact candidate build/config,
release/component selection, baseline backup and rollback path. Preserve existing
site overrides and immutable image references; resolve source/runtime drift
before rollout. For shared contracts, document rollout order and mixed versions.

Check every Service in the release before an upgrade or rollback. A
`LoadBalancer` with class `daedalus.ai/nodeport-only` never receives an
ingress address. Helm 3's `--wait` and the wait implied by `--atomic` can
time out even when the pods are ready. Use the checks in the owning
[Context retriever target](../../../../submodules/daedalus-context/Makefile),
[Hindsight deployment](../../../../submodules/daedalus-hindsight/scripts/deploy.sh)
or [Switchyard deployment](../../../../submodules/daedalus-switchyard/scripts/deploy.sh).
Verify rollout status, ready EndpointSlices and HTTP from a real consumer.
Keep the normal Helm wait for ordinary NodePort and ClusterIP releases.

When deployment is authorized, use the owning entrypoint and rerun the same
quality gates against running services. Verify application/API behavior and
non-node LAN consumers where affected, then compare the claimed metric under
matched conditions. Helm reconciliation establishes only control plane success.
On regression, roll back and repeat the failing client check on the restored
version before declaring recovery. Use that failure to guide the next experiment.

Without deployment authorization, leave the tested patch/images and concrete
commands ready and name the scoped action the user can authorize in an ordinary
chat reply. Use that authorization through verification. Without a needed key,
environment, build or evaluator, finish independent work and identify the
precise missing prerequisite. Never manufacture access or widen permissions
as an optimization.

End each cycle with an experiment decision and the next action. Keep reusable
lessons concise and evidence-backed in `learning.md`; keep raw trials, site data
and full patches/reports in private ignored artifacts. No scheduled or unattended
optimizer is installed by this skill.

### Verify a scoped Agent image rollout

For an authorized backend image update, save the installed Helm revision and
effective configuration for rollback. [Check storage](#check-storage-before-building-images)
before building and again before replacing the backend and worker.
The chart uses `lookup` for existing
Secrets. Render the installed digest with `helm upgrade --dry-run=server --reuse-values`
and compare it with `helm get manifest`. Account for any existing differences,
then repeat with only the candidate digest changed. Preserve the existing
`forceRedeploy` annotation text with `--set-string` if Helm reformats its stored
value. Summarize the diff by resource and field path to keep Secret contents
private. The default backend and the autonomous worker's init and main containers share
`images.backend` when both workloads are enabled. [Worker chart](../../../../submodules/daedalus-agent/helm/daedalus/templates/autonomous-agent-worker.yaml)

Apply the release path's scan and signing policy. If a package fix changes the
digest, repeat the scan, HTTP contracts and reproducing task on the replacement
image. Before a `Recreate` rollout, check for unfinished backend runs, queued or
pending stream jobs, and running autonomous actions. After rollout, match
the ready pods' image IDs to the published image. If the runtime reports a
different OCI index, check the pod spec against the release digest first.
Retrieve both indices by digest and verify their bytes. Compare the full
manifest descriptor for the node's OS and architecture. Record a difference
limited to attestations separately. A changed platform manifest or a missing
index leaves the running image unverified. [Agent release procedure](../../../../submodules/daedalus-agent/docs/operations.md)

Exercise the hostname and the existing fixed NodePort from a non-node LAN
client. Give the Agent a synthetic lookup whose second call needs a fresh ID
from the first. Verify the answer independently and use the run ID to check
successful tool receipts and one terminal outcome. For a streaming client,
also check the final frame. Record whether the live model needed a correction
and which failure turn the controlled replay supplied.

## Verify a change to this skill

Keep the shared source in the parent repository. The Claude discovery link
already points there. Keep the Agent's runtime catalog and personal skill
directories separate. For a change to the workflow, exercise a representative
task in an isolated checkout and check that a review-only request stays
read-only. For a helper, reproduce the failure with sanitized fixtures, add
regression coverage and run the changed helper. Check referenced paths and
commands against their owners. From the monorepo root, use Python 3.12 with
the [development dependencies](../../../../requirements-dev.txt).

```bash
skill=.agents/skills/daedalus-co-design
python3 -m unittest discover -s "$skill/scripts"
python3 - "$skill" <<'PYTHON'
import sys
from pathlib import Path
import yaml

path = Path(sys.argv[1])
meta = yaml.safe_load((path / "SKILL.md").read_text().split("---", 2)[1])
assert meta["name"] == path.name and meta["description"].strip()
PYTHON
git diff --check -- "$skill"
```

If a helper misgraded a candidate, correct the helper separately and rerun
both versions. Keep the original evidence. Record the skill change, how it
was checked and which future decision it affects in the private report.
