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

Use the collector's returned `output` path. It prefers a fresh private directory
under the root's ignored `.artifacts/daedalus-co-design/`. When the checkout
remaps ownership or grants group or public writes there, it tries
`~/.local/state/daedalus-co-design/`. Collection requires an owner-only run
directory. Logs are **raw and may contain sensitive data**. Check permissions
again after capture on shared storage and inspect only the fields you need.
Never put raw bodies or headers in tracked files or external services.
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

Set `capture` to the collector's returned `output` directory. Summarize that
capture locally, even if some workloads had no logs.

```bash
python3 .agents/skills/daedalus-co-design/scripts/summarize_runs.py "$capture"
```

The [summary](../scripts/summarize_runs.py) reads current and previous logs for
`backend` in `daedalus-backend-*` pods, `switchyard` in `switchyard-*` pods and
`autonomous-agent` in `daedalus-autonomous-*` pods.
Compare the manifest with the selected workloads. A pod without matching logs
may have a renamed container or no traffic. Check its role before interpreting
the counts. Inspect custom deployments separately.

The helper prints aggregate counts and timings without IDs, requests or error
text. It pairs one `run_started` with one
`run_finished` per run ID. Partial and ambiguous runs stay outside the outcome
counts. Exit 2 means there were no paired runs or the input was unreadable.
Check the manifest for missing replicas, restarts and truncation. An incomplete
pair can mean the run crossed the capture window. Check event formats and
coverage before extending a window within budget.

For automation previews, inspect `automation_previews` even if there are no
paired runs. The helper joins `model_forward_started` with `origin=autonomy_plan`
to the backend response and Switchyard by exact correlation ID. These events
also appear in the unscoped count. A 200 establishes receipt of headers only.
Check the frontend request ID and validation result for the complete stream.
Compare explicit saves separately. The frontend and gateway use different IDs.

For scheduled work, compare `worker_commits` and `worker_backend_pairs` with
backend outcomes. A unique `run_committed` line after a worker transaction
can explain a `completed_to_partial` pair. Duplicate commits stay out of the
totals. Older workers may only log final report rejection. In newer builds
`autonomy_verification_needed` means a run tried to finish with a write
still awaiting a read. Check the remaining budget and authorized tools.
Compare the subsequent read with the intended effect, then check the worker
commit. Count `autonomy_report_revised` and `autonomy_summary_recovered`
separately. A repaired report alone cannot establish the effect or a saved
result. See [L079](learning.md#l079-distinguish-a-preview-a-saved-rule-and-a-committed-outcome).

Check the briefing events in `events_in_paired_runs` even when every run
completed. A renderer retry can end in sourced text. Inspect the original
receipt, recovery call and final format before crediting a rendered edition.
The helper counts each retry, text or forecast fallback, envelope normalization
and decoded edition. For a rejected renderer response, newer builds can also
report `missing`, `wrong_tool` or `multiple`. These counts break down the text
fallbacks. Older captures may lack that detail. Keep tool names, arguments and
free-form reasons out of the summary.

Use the summary to select a failure or expensive run and a comparable success.
Inspect only the fields needed to test an explanation.

- Follow the worker job to the Agent's `span.run_id` or `fields.run_id`. Compare
  preparation, time to first model event, time to useful output, total latency,
  rounds, reported usage and the final delivery. Separate cancellations and
  disconnects. An approval wait or recovered tool error can end in success.
- Follow the `correlation_id` on each `model_call_started` (local loop) or
  `worker_model_call` (OpenShell host) to Switchyard. The summary
  counts only unique matches to a gateway status. A retry gets a new Agent
  attempt ID. Several attempts can belong to one failed run, including HTTP
  200 responses. Inspect `run_failed` phase and error kind, model decode and
  finish events and fallback. `gateway_2xx_targets` counts known
  `selected_model` values on uniquely matched HTTP 2xx attempts, including
  attempts in failed runs. For Stage, check the target again after each tool
  result. For Decision, check the opening classification and target reuse.
  Classifier tokens measure a different request from the answering model's input.
  For a scheduled job or Hindsight operation, match its workload name to
  the route in the mounted Switchyard configuration. Verify the selected
  target and actual upstream client. An effort value in a provider body
  cannot establish which route ran.
- Check the decision service, autonomous worker, stream workers and dependencies
  separately. Compare their outcomes to the Agent's receipts. Join only on
  propagated IDs. If none are available, keep service counts separate.
  Account for unknown traffic origin, deduplicate overlapping captures and
  split evidence at build changes before drawing conclusions.

Turn a recurring or high-impact pattern into a synthetic case with a predicted
failure and a control. [Run the improvement loop](optimization-loop.md) through
the actual consumer. After an authorized rollout, check the same signals in
fresh logs alongside the task result. Record unmatched attempts and partial
coverage. A quiet window cannot establish that a defect is fixed.

### Trace a chat with no first model event

Inspect partial runs as well as paired failures. Join the worker job to
`run_started` and the first `model_call_started` or `worker_model_call` to Switchyard by
`correlation_id`. Check the selected target, any classifier event, HTTP status,
`model_first_event`, retries and tool starts. A cancellation recorded as
HTTP 499 at the run deadline can follow a long upstream wait. Compare a
working route in the same window. A worker reporting a busy lease and SSE
keepalive comments can both occur during one silent attempt.

Compare the logged `timeout_seconds` with the whole-run deadline and
the effective retry count, including pod overrides of imported settings.
The [boundary check](../scripts/check_effort_boundary.py) uses a short
inactivity timeout for its `silent_start` fixture. Replay actual deployment
values separately. Check that a retry can finish the tool round once and
that persistent silence ends with a terminal error.

### Trace a timeout after the stream opens

When `model_first_event` arrives and `output_bytes` stays zero, check the
event types at the provider and through Switchyard with a synthetic request.
Some Responses providers send `response.created` and `response.in_progress`
before a long period of private generation. Compare worker queue depth,
prefill and generation rates with `post_tool_stream_activity`. Worker rates
cover the whole pool. Check concurrent traffic before attributing progress
to one request. A stream opening alone cannot prove generation continued.

For a local Responses stream, repeat a synthetic reasoning request directly
and through the selected Switchyard alias with `x-daedalus-progress: 1`.
Record only elapsed times, event types, increasing `output_tokens` from
`daedalus.generation` and terminal usage. Repeat without the header and
check that the private event disappears. Run `check_effort_boundary.py`
with the blended profile and both built binaries to exercise a slow tool
turn followed by a new count. Check a stalled stream concurrently. Neither
another request's activity nor replaying a count should keep it alive.

When `inactive=false`, inspect the terminal event even if the stream had
a long gap. A valid progress message can precede an unreadable tool batch.
Compare `model_tool_arguments_rejected`, its output limit flag, and the
retry or final failure with the provider's usage. Reproduce with one
malformed proposal and one valid sibling. Verify neither runs, earlier
results survive, and a fresh call succeeds once. Repeat with persistent
corruption. Test explicit context rejection separately with a large MCP
read, an exact archive lookup and a second identity denied access.

Compare the last completed tool results with the next model input by size
and structure. Check for the same object in MCP text and structured fields.
[Replay the wait](learning.md#l092-distinguish-an-open-stream-from-a-silent-start)
with an exact answer, an unopened request, a stalled stream and a partial
answer. Verify completed calls execute once and the final event arrives.

### Trace a chat that ends on a progress update

Find the backend run ID for the reported chat. The compatibility API returns
it in `X-Daedalus-Run-Id`. For timestamped Kubernetes logs, remove the leading
timestamp and strip any ANSI color escapes from the JSON severity field before
decoding. Check that known events decode before interpreting an empty result.

Check `is_error` on the last tool receipt (`tool_call_finished`), if any.
The OpenShell host records the outbound attempt in `worker_model_call`.
Use the host's tool receipts and run outcome for that path. The offline
worker's internal decoder events do not appear in the host log.
For a local loop, pair the last `model_call_finished` with its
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

Write a private local report beside the capture. Include the window, revisions,
builds and hypotheses. Account for every path in [the submodule inventory](../../../../.gitmodules),
even when a service was idle or hosted elsewhere. For each, identify the
implementation and consumer checked, evidence of its effect on the Agent,
what changed or why no change was warranted, and any gaps. A source hash alone
establishes provenance. Record the before/after task result, tests run, docs
updated and rollout status. Link the report from the experiment ledger.

Read existing lessons first. Keep only reusable, sanitized knowledge in
`learning.md` and include the following details.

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

Use [the classifier runner](recursive-loop.md) for authorized synthetic LAN probes
and classifier policy experiments. It reads API credentials from a private local file,
records source/runtime provenance, compares candidate classifier policies in
isolated gateway processes, and captures both backend and gateway logs. It never
submits raw logs or credentials to the proposal model.
