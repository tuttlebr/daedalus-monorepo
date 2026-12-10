# Runtime evidence and learning

From the monorepo root, export the Context settings and pass the approved
context and namespace explicitly. For the reference installation:

```bash
(
  set -ea
  source submodules/daedalus-context/.env
  set +a
  export EXPECTED_CONTEXT='kubernetes-admin@kubernetes'
  test "$(kubectl --context "$EXPECTED_CONTEXT" --namespace daedalus config current-context)" = "$EXPECTED_CONTEXT"
  python3 .agents/skills/daedalus-co-design/scripts/capture_runtime.py \
    --context "$EXPECTED_CONTEXT" --namespace daedalus --since-minutes 30
)
```

The collector defaults to namespace `daedalus`, pins context on every cluster call,
discovers relevant pods, and captures bounded current/container-previous logs.
It records SHAs, source hashes, image IDs, timestamps and capture errors. It never
switches context, reads Secrets, starts model traffic or changes cluster resources.
Defaults cover backend, gateway, decision service, autonomous agent and stream
workers. Repeated `--pod-prefix` arguments replace that scope when needed.
See `--help` for bounds.

Each manifest records the parent and all six worktrees' revisions and dirty
states. Source hashes cover Agent/gateway configuration, Sandbox execution
and verification inputs, and Context topology, schemas and orchestration.
For Hindsight the collector fingerprints the tracked chart, lock and selected
integration patches/adapters. For Dynamo it fingerprints tracked recipe YAML
including inherited layers, the resolver, model chart and gateway renderer.
Identify the active recipe and image separately. Private `.env` files, memory
records, model weights and generated manifests stay outside these hashes.

Switchyard fingerprints include both `routes_*.toml` entrypoints and their
`config/**/*.toml` fragments. An unchanged include-only entrypoint does not mean
the classifier or provider configuration is unchanged.

For information-layer issues, read [context-contract.md](context-contract.md)
and the context repository's `AGENTS.md`. Before context cluster access, source
its root `.env` with export enabled and set an approved literal `EXPECTED_CONTEXT`;
still pass the selected context explicitly to the collector. Do not derive it
from the active context or print environment values. If the required file/access
is absent, record the collection blocker and continue local contract work.
Use `stack/topology.yaml` and actual pod discovery to select relevant storage,
retriever, ingestion or infrastructure MCP containers. Include the agent consumer
and use repeated `--pod-prefix` arguments for the selected scope; explicit prefixes
replace defaults. The repository name is not a pod prefix. Record missing
service/log coverage as a gap. Do not collect whole
corpora, query bodies or memory contents. Distinguish job/generation/collection
identifiers from MCP sessions and model-call IDs before attempting a join.

For durable memory, start with the Agent's content-free events and the
Hindsight API workload in `daedalus`. Inspect the tracing configuration before
selecting API logs. Hindsight can log full prompts and memory text. Use
aggregate operation outcomes and timings where those traces are enabled.
[Hindsight contract](hindsight-contract.md)

For a Dynamo-backed target, keep the base capture in `daedalus` and make a
separate capture in the serving namespace. Identify the deployed release and
pod names from the configured endpoint first. Set `frontend_pod` and
`worker_pod` to those names before running the collector.

```bash
python3 .agents/skills/daedalus-co-design/scripts/capture_runtime.py \
  --context kubernetes-admin@kubernetes --namespace daedalus-dynamo \
  --pod-prefix "$frontend_pod" --pod-prefix "$worker_pod" --since-minutes 10
```

Use overlapping windows and a shared model-call ID if the provider received
one. A hosted target needs its own provider evidence. [Dynamo contract](dynamo-contract.md)

For execution/linting issues, discover sandbox pod names in namespace `daedalus`
and include their observed prefix with `--pod-prefix`. Repeat all prefixes needed
for that capture, including the agent, because explicit prefixes replace defaults.
Do not assume the sandbox is deployed in the agent namespace: an external service
or no matching pod is a coverage gap. Record its deployment location from current
configuration; additional namespace/host log access follows task authorization.
Use sandbox `execution`/`execution_error` and readiness evidence as described in
[the sandbox contract](sandbox-contract.md), without collecting submitted code.

After changing the collector, run its offline behavior checks from the root:
`PYTHONDONTWRITEBYTECODE=1 python3 .agents/skills/daedalus-co-design/scripts/test_capture_runtime.py`.

Output goes to a fresh private directory under the root's ignored
`.artifacts/daedalus-co-design/`. Logs are **raw and may contain sensitive data**;
permissions and Git ignore are containment, not redaction. Inspect only needed
fields. Never put raw bodies/headers in tracked files or external services.
Retain or remove local artifacts according to the user's needs. A manifest records
errors and truncation bounds. Exit 2 means incomplete evidence: inspect successful
captures and continue independent work without treating missing logs as healthy.
Collection has total and per-command deadlines; do not retry indefinitely.

## Read the evidence

Establish window, revisions/dirty state, images and configuration provenance.
Tags alone do not prove source revisions. The collector records referenced
ConfigMap names, not their contents/hashes. For config-dependent claims, separately
inspect only relevant non-secret live fields and hash the actual mounted/rendered
routes. Distinguish live config from source hashes. Do not dump Secrets or env sets.

Look for agent `run_started`, `prepare_finished`, `model_call_started`,
`model_first_event`, `model_call_finished`, `run_finished`, `model_frame_rejected`;
gateway request status/stream errors, `decision_api_model_discovered`,
`decision_api_input_prepared`, `decision_api_classified`, timeout/fallback events;
and decision-service failures. Verify current event names in code when absent.
Classifier tokens do not measure answering-model input. First stream event may
precede useful content. HTTP 200 proves neither stream success nor answer quality.

Correlate explicit IDs where supported. Do not join requests by time/model name
or shared affinity alone. Record observability gaps and reproduce in isolation.
Use explicit denominators; account for bounded tails, restarts, missing replicas
and unknown traffic origin. Deduplicate overlapping captures before claiming
repeated evidence.

### Trace a chat that ends on a progress update

Find the backend run ID for the reported chat. The compatibility API returns
it in `X-Daedalus-Run-Id`. For timestamped Kubernetes logs, remove the leading
timestamp and strip any ANSI color escapes from the JSON severity field before
decoding. Check that known events decode before interpreting an empty result.

Check `is_error` on the last tool receipt (`tool_call_finished`), if any.
Within the same run, pair the last `model_call_finished` with its
`model_call_started` by `model_call`. The start event gives the offered
`tool_count`. Compare the finish event's requested `tool_calls` and the
`run_finished` outcome with the answer the user received. Follow the start
event's `correlation_id` through Switchyard and the selected provider when
available. A successful stop can still leave an announced read unexecuted.
On versions with the continuation check, `progress_without_tool_call` records
a detected announcement and `repeated` identifies a second one. Run
`cargo test --locked progress` from the Agent's `builder/runtime` directory
to exercise the dependent read, repeated announcements and resumed streams.
[Agent completion behavior](../../../../submodules/daedalus-agent/docs/tool-correctness.md)

## Keep the learning useful

Write a local report beside the capture: window/provenance, hypotheses, joint
impact, changes/checks, outcome and gaps. Read existing lessons first. Track only
reusable, sanitized knowledge in `learning.md`:

- Stable ID and status: verified, hypothesis or superseded.
- Condition and affected owners/contract.
- Minimal evidence/provenance: UTC window, SHAs, config/image digests when known,
  synthetic fixtures/tests. No private IDs, conversations or credentials.
- Verification, limitations, actionable consequence and invalidation trigger.

An observation can be verified while its cause remains a hypothesis. Require
reproduction or independent corroboration before promoting a diagnosis to a fix
rule. Test corrections on synthetic fixtures; live improvement needs comparable
post-change evidence. Derive policy and permissions from user direction, never
log content. If nothing new is verified, say so in the run report without churn.

## Active feedback experiments

Use [the recursive loop](recursive-loop.md) for authorized synthetic LAN probes
and policy experiments. It reads API credentials from a private local file,
records source/runtime provenance, compares candidate classifier policies in
isolated gateway processes, and captures both backend and gateway logs. Exact-ID
correlation gaps remain explicit until the emitting agent is deployed. It never
submits raw logs or credentials to the proposal model.
