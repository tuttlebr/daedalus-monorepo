# Verified lessons and open questions

Keep current reusable knowledge, not a run transcript. Follow
[the evidence workflow](runtime-evidence.md) when revising entries.

## L011: the context stack exposes several consumer contracts, not one context API

- **Status:** source and consumer configuration. L012 covers missing ingestion
  settings and the regression test across consumers.
- **Evidence:** context `ef90bcd2ec28ef12673bb887f200f0ed9724b823` and agent
  `1764e085c116e8cd618c1e6989416cad65d2a80c`. Context topology separates storage,
  embedding/reranking, ingestion and infrastructure MCP services. At this
  revision the parent tracked Hindsight as an external dependency. The
  current [Hindsight contract](hindsight-contract.md) covers the sibling
  deployment repository. `contextctl.agent_env` generates retrieval and MCP settings
  consumed by the agent workflow. Both checked-in environment contracts validate.
- **Action:** assess the affected service and agent consumer, distinguish
  embedding-space compatibility from dimension equality, and validate evidence
  metadata/freshness through retrieval. Keep provider, dependency/data and
  consumer health separate. Consult [context-contract.md](context-contract.md)
  for source ownership and checks; do not route context calls through Switchyard
  merely because model continuations use it.
- **Verification:** local contract validation and generated-key/consumer checks;
  collector regression covers fourth-repository provenance, contract hashes,
  selected context logs and exclusion of private environment content.
- **Limit:** source/schema checks do not establish deployed model or corpus
  state, retrieval quality, full-path performance or Hindsight health.
  Runtime coverage requires the context owner's environment/context prerequisites.
- **Recheck:** topology/ownership, consumer environment generation, embedding
  space, collection aliases, endpoint shapes or health/permission semantics change.

## L001: source aliases are not effective runtime aliases

- **Status:** historical source-contract discrepancy; removed from current agent
  source by canonical-effort migration. Existing deployments remain unverified.
- **Condition:** an agent profile resolves to an alias absent from gateway routes.
- **Evidence:** at agent `22de3aa09cda884bb00e24da49d2154d4fd84848` and gateway
  `bbd186ebc1b8e27bb8c5799818c4bfdb5028bb7e`, a legacy profile default in
  `backend/tool-calling-config.yaml` has no public alias in either selectable TOML.
  Deployment environment overrides can replace that default.
- **Action:** resolve effective mappings and selected routes before declaring a
  live defect; reconcile profile choices, skill promotion, UI/protocol values and
  gateway aliases when migrating to the current user-approved contract.
- **Limit:** the mismatch applied to source defaults. Environment overrides
  could mask it in production. L005 covers removal of the legacy default.
- **Recheck:** mapping, environment defaults or route inventory changes.

On November 28, 2026, Hindsight chart `c9184a92` configured `daedalus/local`
and `daedalus/hindsight-local` for text operations. Its environment example
also selected the legacy `daedalus/none` for consolidation and page refresh.
The composed local and Baseten profiles at Switchyard `264e5ed` each exposed
`daedalus` and its four effort aliases. Hindsight's three routing tests
passed against its own configuration. Compare each effective role with the
mounted route inventory when diagnosing retention or recall. This comparison
covered source defaults. [Historical Switchyard aliases](../../../../submodules/daedalus-switchyard/docs/local-model-pin.md)

## L002: sampled gateway telemetry does not establish agent provenance

- **Status:** verified bounded observation; traffic origin/cause unknown.
- **Evidence:** namespace `daedalus` sample on 2026-11-07 around 13:10:48–13:10:52
  UTC showed gateway Chat requests with empty correlation/session fields. A separate
  agent sample around 13:07–13:09 UTC logged run IDs and Responses calls. These
  are not established to be the same requests.
- **Action:** correlate propagated IDs or reproduce in isolation; do not attribute
  those gateway timings/selections to agent behavior by proximity.
- **Limit:** deployed source/config correspondence unverified; this does not show
  that the agent universally drops IDs.
- **Recheck evidence:** until L020 the agent's direct model forwards and
  automation planning sent Chat requests with no correlation header. That is one
  candidate source of such traffic; it is not established for this sample.
- **Recheck:** correlation coverage, transport, workload or instrumentation changes.

## L003: deployed route configuration can change the meaning of effort aliases

- **Status:** historical source/ConfigMap discrepancy reconciled at the newer
  checkout; active provider payloads remain unverified.
- **Condition:** diagnosing effort behavior from a checked-out route file.
- **Evidence:** on 2026-11-07 around 13:27 UTC, namespace `daedalus` ConfigMap
  `switchyard`, referenced by the discovered gateway pod, had route-content SHA-256
  `442abeec8d12026373a60c95e044a2e728c6a771f5d57a51741035f36d915aef`.
  Parsed model/body definitions for all six targets differed from both selectable
  TOMLs at gateway `bbd186ebc1b8e27bb8c5799818c4bfdb5028bb7e` (agent
  `22de3aa09cda884bb00e24da49d2154d4fd84848`). The ConfigMap mapped `high` to
  provider effort `low`, `xhigh` to `high`, and `instant` to `none`; neither source
  file nor that ConfigMap exposed a separate `daedalus/none` route.
- **Verification:** parsed the ConfigMap and both source TOMLs independently and
  compared target model/body fields; this is configuration evidence, not a live
  model regression or a claim about supported provider effort values.
- **Recheck:** on 2026-11-07 around 13:39 UTC, the same ConfigMap content hash
  matched all parsed targets and routes in the then-selected provider TOML at gateway
  `7250faaba434f18153ed2dd6c832156823087a1b`; agent remained at `22de3aa`.
  Independent parsed assertions confirmed identical provider configurations for
  `high`/`low` and `xhigh`/`medium` (excluding target IDs). Do not carry the old
  source-drift diagnosis forward or infer distinct provider effort from these
  public labels. Header rendering and process-loaded configuration remain separate.
- **Action:** pin route-content hashes as well as image digests before comparing
  behavior. Verify loaded configuration and actual synthetic upstream payloads
  before assigning provider semantics or migrating the agent's public choices.
- **Limit:** mounted-file/process reload state, effective agent environment and
  built-image/source correspondence were not established. No causal attribution
  of latency, quality or cost is supported.
- **Recheck:** configuration rollout/reload, route rendering, caller override or
  provider translation changes. The recorded mapping is evidence, not a default
  or recommendation.

On December 19, 2026, the blended profile sent three Muse strengths to the
same model. The synthetic provider check read all three as unset because it
only inspected Chat and Responses effort fields. Compare template controls at
their original paths on both the first request and tool continuations. A
change from `reasoning_strength` to `reasoning_effort` can leave a model using
its default even when the values match. Recheck the pinned chat template and
the serving runtime when changing checkpoints.
[Regression cases](../scripts/test_effort_boundary.py)

## L004: selectable route variants need independent classifier consistency checks

- **Status:** historical source inconsistency, reconciled by the variant checks
  in L010; historical live impact unverified.
- **Evidence:** at gateway `7250faaba434f18153ed2dd6c832156823087a1b`, parsed
  `routes_openai.toml` contains only the OpenAI client, while its classifier
  instructions say all answering profiles use Fireworks/DeepSeek. Its `instant`
  criteria describe high effort although its target configures low effort.
- **Verification:** independent TOML assertions and source inspection; the
  stale-model assertion in `tests/test_fireworks_routes.py` checks only the custom
  variant. The offline probe-schema test also expects `xhigh` for both variants,
  contradicting the OpenAI variant's configured `medium` default.
- **Action:** check classifier prose, choice criteria and fallback expectations
  against each selectable variant's executable fields. Shared alias names do not
  imply shared provider semantics or fallback targets.
- **Limit:** the sampled deployed ConfigMap matches the custom variant. No
  misclassification or provider capability failure was demonstrated for OpenAI.
- **Recheck:** variant configuration, classifier prose or regression coverage changes.

## L005: automatic routing is omission, not an effort profile

- **Status:** verified source and built synthetic boundary contract.
- **Condition:** migrating clients, queued jobs or workflow configuration away
  from retired `default`, `deep`, `deep_max`, and `none` profiles.
- **Evidence:** 2026-11-07 removal work based on agent `22de3aa` and gateway
  `7250faa`. Generated schema, Rust/Python preparation and frontend validation
  accept canonical effort names and reject retired values. Shipped automatic
  request/skill promotion maps are removed; main route selection stays with the
  configured model and gateway.
- **Verification:** agent Rust/Python and frontend regressions; parent
  `scripts/check_effort_boundary.py` passed against the changed built agent and
  gateway image digest
  `0509fb5988d55490ae6db48928b67d018534fecd52c4c09e2d4d6fb94d73f073`.
  Fourteen synthetic cases cover automatic and six explicit routes, a tool
  continuation, classifier timeout, upstream retry, malformed tool rejection,
  retired values including `none`. Explicit routes bypass classification;
  automatic continuations reclassified at that revision. Rejected profiles never reach a provider.
- **Action:** omit `model_profile` for automatic routing; migrate configured
  mappings and API/stream workers together. Resubmit queued retired values with
  omission or a configured canonical effort. Preserve explicit selections.
- **User correction:** the follow-up instruction retired `none` as well. The
  schema and configuration now reject it rather than reserving an unconfigured
  seventh option. Provider-native `reasoning_effort = "none"` remains a separate
  wire value and does not expose a public profile.
- **Limit:** no deployment or real-provider capability claim. Synthetic upstream
  acceptance cannot establish provider support.
- **Recheck:** schema, preparation, alias inventory, worker validation or gateway
  routing/transport changes. Retain frozen baseline fixtures as historical evidence;
  do not rewrite them to imply the baseline supported the new contract.

## Q001: verify effective provider semantics

- **Status:** on 2026-12-17 the user selected low, high and max, superseding
  the four categories requested on 2026-11-09. Greetings and repetition use
  low. The generic Agent schema still accepts custom profile mappings.
- **Source check:** compose every `routes_*.toml` and check choices, targets,
  aliases and the shipped Agent workflow. The shared policy keeps the filename
  `four-category.toml` for existing includes. A stale `instant` expectation in
  a probe fixture prevents the runner from starting even with correct routes.
  Recheck fixtures and the edit allowlist whenever the categories change.
- **Next check:** verify selected-source versus loaded-route correspondence,
  caller overrides and actual provider payloads. Measure independent task quality,
  latency and cost before claiming a benefit from a routing change.

## L006: correlate logical model calls separately from transport attempts

- **Status:** verified built joint boundary; partial live joins observed.
- **Evidence:** 2026-11-07, agent based on `22de3aa`, gateway image
  `0509fb5988d55490ae6db48928b67d018534fecd52c4c09e2d4d6fb94d73f073`.
  Updated `check_effort_boundary.py` verifies opaque `dc-` IDs in agent
  `model_call_started`, gateway routing spans, and outgoing `x-request-id`.
  Fourteen automatic/explicit, continuation, failure and rejection cases pass.
- **Action:** join exact correlation IDs; scope them to backend run/model-call
  pairs. Every agent attempt, retry or continuation gets a new ID. A repeated
  ID at the provider is the gateway retrying upstream under the forwarded ID
  (L019), not an agent SDK retry as first recorded here. Count repeated upstream
  attempts separately; never infer a new agent call from another upstream request.
- **Limit:** a deployed application probe completes, but its older backend does
  not emit the new IDs. Full live joins require the changed agent image. Existing
  Switchyard support suffices; no gateway code rollout is needed for this header.
- **Recheck evidence:** 2026-11-09 11:59–12:29 UTC capture joined 12 of 16
  backend logical call IDs to gateway spans exactly. Gateway output reached the
  250-line bound; missing joins do not establish missing propagation. Traffic
  origin and deployed-image/source correspondence remain unverified. The earlier
  rollout gap is historical, not a claim that the current backend lacks IDs.
- **Recheck:** provider transport retry ownership, wire headers, run-ID generation,
  gateway metadata allowlist or logging changes.

## L007: recursive policy trials must separate routing criteria from answer quality

- **Status:** verified narrow live pilot; not a general quality/performance claim.
- **Evidence:** 2026-11-07 recursive learner, source agent `22de3aa`, gateway
  `7250faa` and the L006 gateway image, real decision service and LAN NodePort.
  Three bounded iterations issued 81 runner requests. One instruction candidate
  was retained locally; subsequent proposals were rejected. Exact-ID classifier
  events were found for all evaluated requests, including tool continuations.
- **Verification:** fixed synthetic development/holdout checks (four tasks each,
  two repeats). Routing acceptance improved 4/8 to 8/8 and 5/8 to 8/8 respectively;
  all answers were correct before and after. The candidate clarified mechanical
  tool-result relay and bounded dependency reasoning. Total development latency
  was 5.03s versus 5.11s; reported tokens 1465 versus 1599. Holdout latency was
  5.01s versus 5.08s; tokens 1716 versus 1913. No speed or cost win is established.
- **Action:** feed rejected results into the next proposal, retain the incumbent
  on failure, protect evaluators/holdout content, and stop at explicit limits.
  Require reverse-order confirmation before retaining a latency-only winner.
  Record outgoing profile/effort and actual classifier events, not just HTTP 200.
- **Limit:** allowed routing sets are design expectations, not independent proof
  of minimum sufficient effort. Tiny related holdouts are not broad quality
  evidence; adaptive holdout pass/fail feedback can overfit. Real provider
  internals and billed cost remain unknown. The candidate remains an ignored
  local artifact; no production policy or deployment was changed.
- **Recheck:** fresh independent tasks, changed provider/decision models, source
  policy, runtime provenance, load/cache conditions or evaluation gates.

## L008: version evaluation corrections independently of policy candidates

- **Status:** verified source-rubric inconsistency and bounded live reproduction.
- **Evidence:** 2026-11-07 follow-up, same agent/gateway source bases as L007.
  A fresh fixture required at least `medium` for executing a fixed arithmetic
  recurrence, although the existing low criteria allow basic arithmetic and
  mechanical transformations. Both attempts returned correct answers at `low`.
  Failed development runs were preserved, then a new fixture version permitted
  `low` before a fresh baseline. The answering task and expected integer stayed
  unchanged; no model proposal changed the evaluator.
- **Verification:** `fixtures/probes-regression.json`; retained L007 policy passed
  8/8 development and 8/8 independent holdout checks (two repeats). Two further
  proposals were rejected: no clear paired improvement, then invalid/unchanged
  proposal. The candidate development total was 5.96s versus 6.36s baseline,
  but the next unchanged baseline took 5.23s. These small aggregate differences
  do not establish a durable latency gain. Runtime images and mounted route
  ConfigMap hash stayed stable during the recursive comparison.
- **Action:** review routing expectations against task semantics, preserve failed
  evidence, and restart after an evaluator correction. Keep deterministic answer
  checks separate from policy-label agreement. Retain rejected proposals as
  feedback; do not force a new winner on each skill invocation.
- **Limit:** small related synthetic tasks and public-profile rubric agreement
  do not prove broad quality, provider effort necessity or cost savings. The
  prior policy remains local and undeployed. Live backend-to-gateway ID joins
  still require the agent correlation rollout.
- **Recheck:** classifier rubric, task deliverable, evaluation expectations,
  provider models, cache/load conditions or deployed images change.

## L009: expose provider settings separately from task-classification categories

- **Status:** verified historical source/boundary; current payload defaults have
  changed (L010). The separation of profiles and task categories still applies.
- **Evidence:** user selected four DeepSeek-only passthrough profiles on
  2026-11-07. Fireworks' Chat Completions reference maps DeepSeek V4.1 low to low,
  medium/high/xhigh to high, max to max, and none to reasoning disabled:
  https://docs.fireworks.ai/api-reference/post-chatcompletions . Historical L003
  six-target source mappings are superseded by this source change, not evidence
  that a deployed configuration has already changed.
- **Historical mapping:** custom public profiles were instant/low/high/max,
  requesting none/low/high/max in that Fireworks configuration. Q001 records
  the current classifier categories. The historical migration removed
  duplicate medium/xhigh custom aliases; it migrated those callers to high or automatic.
  Generic agent validation can retain other levels for other provider variants;
  the shipped workflow exposes only configured custom profiles.
- **Verification:** actual built agent/gateway boundary (14 cases), seven gateway
  configuration/wire checks, 72 agent Python checks, 22 capability-gate checks,
  and 12 recursive-runner checks. Capability reports now list every covered
  target and explicit alias while probing each unique provider configuration once.
  A second live recursive run retained a local candidate with 8/8 development
  and holdout answer/routing checks after fixture target names were migrated.
- **Limit:** fixture expectations must name concrete targets, not removed task
  labels. The pre-migration live run is preserved and is not a routing-quality
  comparison. Corrected candidate development/holdout totals were 4.46s/5.31s
  versus 4.12s/4.87s baseline; no speed or cost win is claimed. Candidate tuning
  remains an ignored local artifact. Source changes require deployment; old
  high aliases requested low, so mixed rollout semantics must be documented.
- **Recheck:** provider family or effort normalization, public inventory,
  task-to-target mappings, deployment configuration or suite changes. The
  November 6 multi-model benchmark cannot justify a same-model effort inversion.

## L010: discover provider variants and align to the current user contract

- **Status:** verified route-consumer drift; prior six-category recommendation
  superseded by explicit user correction on 2026-11-09.
- **Evidence:** gateway `d434e0c`, agent `1764e08`, sandbox `cc072ea`.
  Splitting the provider configuration left a deleted filename in Make/deploy
  defaults, tests and docs; the five-test route suite failed on that missing file.
  The sampled live ConfigMap matched Baseten targets/routes and four categories.
  The previous review wrongly treated four categories as a defect by following
  stale instructions. The user clarified the intended four-category contract.
- **Action:** discover every `routes_*.toml`, validate the current Q001
  classifier choices and prose, and require explicit source selection for live
  operations. Align source, tests, helpers and docs within the requested work.
  Keep explicit aliases, fallback targets and native effort settings separate;
  do not equate a profile name with measured provider capability.
- **Regression:** provider contract tests and parent learner tests now discover
  the complete glob. Learner edits are limited to the configured categories. Existing
  provider targets, native payloads, explicit aliases and retained gates are
  preserved. The deleted filename is no longer an active input or default.
- **Built verification:** synthetic agent -> gateway -> judge/provider checks
  passed all four automatic choices, explicit profiles, tool continuation,
  timeout, retry and rejection cases for both Chat variants. All discovered
  provider files passed the built gateway's configuration validation. Native
  Responses end-to-end coverage and live quality comparison remain separate.
- **Limit:** frozen investigation records retain historical filenames and values
  as provenance. Offline contract checks do not establish provider capability,
  task quality, latency or cost; rollout and matched trials remain separate.
- **Recheck:** provider onboarding, user contract changes, route inventory,
  classifier choices, consumers, loaded configuration or wire defaults change.

## L012: generated service settings must match consumer keys and precedence

- **Status:** verified source integration defect with synthetic regression.
- **Evidence:** context `ef90bcd`, agent `1764e08`, reviewed 2026-11-09.
  Context generated only `NV_INGEST_ENDPOINT`; Rust/Python ingestion and workflow
  YAML consume `NV_INGEST_HOST` and `NV_INGEST_PORT`. Local context schema
  validation passed despite this omission. The generator now emits both forms.
- **Verification:** context's changed-topology test fails on the old generator;
  parent `scripts/test_context_boundary.py` resolves the actual agent workflow
  from both generated environments, including ingestion, embedding, retrieval
  and reranking settings. Synthetic HTTP probe tests also verify both native
  role-aware messages and NIM input/input_type without a duplicated query prefix,
  and reject invalid vectors even when dimensions match.
- **Action:** validate generated keys against real consumers. Reconcile agent
  Helm `retrieval.*` values separately: enabled retrieval filters duplicate
  Milvus/readiness keys from generic backend environment overrides. Separate
  provider reachability/protocol probes from actual agent retrieval and citations.
- **Limit:** no live corpus, embedding revision, full ingestion/retrieval
  continuation or deployed configuration acceptance was established. Context
  cluster collection lacked its required local environment file.
- **Recheck:** generator, agent settings, Helm precedence, role templates,
  embedding space or collection contracts change.

## L013: exploration discovery must not wait behind durable mutations

- **Status:** verified implementation and authenticated HTTP regression.
- **Evidence:** sandbox `cc072ea`, agent `1764e08`, reviewed 2026-11-09.
  Static v2 capabilities previously entered the same PostgreSQL mutation lock
  as snapshot operations. Discovery now validates auth/arguments then returns
  the static contract without acquiring storage or the mutation lock.
- **Verification:** real FastAPI GET/POST handlers with signed synthetic grants
  pass with storage unavailable; invalid grants/arguments still fail and
  readiness remains unavailable. All 16 exploration contracts pass against
  disposable PostgreSQL, including concurrent keyed submission and scope checks.
- **Action:** distinguish static discovery, dependency readiness, job completion
  and runtime cleanup. Preserve v1's no-blind-replay execution contract while
  retaining v2 same-key/same-arguments retries for ledger-backed mutations.
- **Limit:** removing the lock decouples capability discovery from storage.
  Its effect on end-to-end latency still requires a test through the built
  Agent and an OpenShell or Bubblewrap runtime.
- **Recheck:** advertised capabilities become storage-dependent, grants/schema,
  mutation locking, idempotency ledger or controller recovery changes.

## L014: transport-specific defaults need separate wire regressions

- **Status:** verified for same-format callers only. Its conclusion that a native
  Responses target may keep `stream = true` is superseded by L018.
- **Evidence:** Switchyard `a13884c` routes and the retained built gateway were
  exercised on 2026-11-09. Unlike the documented Chat streaming-default issue,
  native Responses targets with `stream = true` preserved caller `stream = false`.
- **Verification:** `tests/test_responses_transport.py` covers six native aliases,
  both stream modes and default/caller effort overrides (24 subcases), preserving
  tool call/result IDs. All three route variants also pass built configuration
  validation. Agent/gateway Chat boundary fixtures pass for both Chat variants.
- **Action:** keep transport-specific regressions, and cover each inbound format
  against each upstream format: a same-format pass says nothing about a
  translated request (L018).
- **Limit:** synthetic provider acceptance does not prove real-provider support,
  full agent-to-native-Responses continuation, quality, latency or cost. The
  retained binary has no independent source-to-build verification.
- **Recheck:** provider adapter, merge/stream encoding, pinned gateway build,
  public aliases or route payload defaults change.

## L015: deploying current source requires build-to-workload image identity

- **Status:** verified source orchestration and synthetic public-entrypoint tests.
- **Evidence:** deployment alignment on 2026-11-09 based on agent `90fdaad4`,
  Switchyard `6088c2f`, context `4b9e7bf` and sandbox `ba97474`. Agent already
  built/published and deployed immutable references. Switchyard, context and
  sandbox v2 reused published images; sandbox v1 already built/pushed through its
  deployment script, but sandbox had no root Make target. Those four then exposed
  `make deploy` for current-checkout deployment while retaining durable assets.
- **Verification:** synthetic clients exercise public Make entrypoints, explicit
  settings/component selection, preflight/build/push failures and exact image
  references reaching Helm. Switchyard and sandbox deploy fresh digests; context
  passes unique versioned tags to selected owned components. Builds target the
  configured deployment architecture rather than assuming the host architecture.
  Chart checks retain existing PVC/resource wiring; no teardown path was added.
- **Action:** keep prebuilt/restart operations explicit, preserve saved provider
  selection, and verify newly published image identity at the workload boundary.
  Hindsight manages its pinned upstream images in its deployment repository. Ordinary source
  review does not authorize running the deployment or publishing images.
- **Related regression:** sandbox's controller now launches the image recorded
  by the persisted run/session, not its newly deployed global default. Retain
  referenced registry digests while sessions can still run; deployment must not
  silently change their execution provenance. Pod-local v1 files remain ephemeral.
- **Limit:** no live registry publication, rollout, GPU/runtime execution or
  storage-recovery claim. Context's broader local build gate remains blocked
  by missing Docker CLI in the validation container; focused deployment and
  chart gates passed. Keep release names/namespaces/storage settings stable;
  storage migration is separate from redeployment.
- **Recheck:** image build mappings/platforms, Make/env precedence, rollout or
  recovery commands, PVC templates, session image identity or owner boundaries.

## L016: validation entrypoints must run on the maintainer's shell

- **Status:** verified source defect with offline regression on two shells.
- **Evidence:** Switchyard `bfb40e7`, reviewed 2026-11-09 on macOS where only
  bash 3.2 exists. `scripts/deploy.sh` and `scripts/render_routes.sh` used
  `declare -A`, `[[ -v ]]` and `mapfile`, so `make validate`, `make deploy` and
  the offline suite failed there: 19 failures and 4 errors, all shell-related.
  Context's root Makefile and operator scripts also require bash 4+ and
  `/usr/bin/bash`; its `scripts/tests` suite reports 5 failures and 5 errors on
  the same host before and after unrelated changes.
- **Verification:** ported both Switchyard scripts to prefixed scalars,
  `${!name+x}` and `while read` loops. The suite passes under bash 3.2 (70 run)
  and under Linux bash 5.2 in a container (142 run); remaining skips need the
  built gateway binary. Precedence tests for caller/.env/empty values still pass.
- **Action:** treat a failing shell-driven suite as a host-compatibility
  question before a routing defect. Keep deployment scripts within bash 3.2 or
  state the requirement; context remains Linux-operated by design.
- **Limit:** no live deployment was run; semantics were established by the
  synthetic command-peer tests, not a cluster rollout.
- **Recheck:** new shell scripts, Make `SHELL` settings or test harness changes.

## L017: templates and fallbacks must track the served information layer

- **Status:** verified source drift and fail-closed consumer; fixed with regressions.
- **Evidence:** agent `44b9370e`, context `3662469`, reviewed 2026-11-09.
  The agent `.env.template` named `llama-nemotron-embed-vl-1b-v2` and
  `llama-nemotron-rerank-1b-v2`; the retriever serves only the Nemotron 3.5
  models and the embedder has no legacy alias, so a template-built deployment
  loses every query embedding while readiness stays ready. The agent's upload
  metadata label `EMBEDDING_NIM_MODEL_NAME` defaulted to the old model and was
  generated nowhere. RSS discovery returned no sources on reranker failure
  although topology declares reranking fail-open. `refresh_promote.py` archived
  every `default` collection without a refresh fingerprint, including the
  agent's `meta` and `user_uploads*`.
- **Verification:** parent `test_context_boundary.py` checks template and
  generated values against the retriever chart's `servedModelName`. On
  December 11, 2026, the chart and deployed reranker agreed on a stable API
  name while `rag-schema.yaml` named the NVFP4 weights in `model`. Context
  checks the weight and serving names separately. `contextctl` emits
  `EMBEDDING_NIM_MODEL_NAME` and both generated files pass `--check`; agent RSS
  tests cover fail-open discovery and fail-closed single-article mode
  individually. On 21 December 2026, Agent `b906e760` reproduced the RSS
  suite's test-order failure with pytest 9.2. Registering the parser mock's
  `parse` attribute before patching kept later tests independent. Run
  [feed discovery tests](../../../../submodules/daedalus-agent/builder/tests/test_rss_feed_discovery.py)
  together. Check each feed's dated entries even when the batch succeeds.
  A valid RSS channel can contain no items while the publisher's article
  archive has its own populated feed. URL-ingest tests cover `refresh_owned`.
- **Action:** compare operator templates with the generator, not only the
  generated files; apply the fail-open contract to every reranker consumer;
  scope destructive data migrations to owned collections.
- **Limit:** no live embedding, retrieval or promotion run; the Rust
  default for the metadata label still named the old model at this revision.
- **Recheck:** served model IDs, generator keys, reranker consumers or shared
  Milvus database ownership change.

## L018: a target stream default breaks translated and stream-omitting callers

- **Status:** historical behavior verified; the no-default remedy is superseded
  by the user's 2026-11-18 requirement that all generation calls stream. The new
  gateway policy forces SSE, including same-format explicit false, and both the
  runtime planning forward and its frontend consumer support it. Preserve the
  caller/consumer assessment lesson below; do not restore the old no-stream rule.
  Supersedes L014's conclusion for native Responses targets.
- **Evidence:** 2026-11-10, agent `4da2bb16`, Switchyard `293eb62` built from its
  Dockerfile. A 72-case matrix (three provider files, shipped and toggled
  default, automatic and explicit route, Chat and Responses caller, stream false,
  omitted and true) showed one rule: a target `stream = true` survives only a
  same-format caller's explicit `false`. Every translated request and every
  caller that omits `stream` received SSE. `routes_openai.toml` shipped that
  default on all six targets, so the agent's non-streaming Chat forward for
  automation planning failed with 502 "invalid content type".
- **Verification:** the default is removed. `tests/test_provider_routes.py`
  forbids `stream` on every target offline (six targets failed before);
  `tests/test_stream_contract.py` calls every route of every provider file
  through both APIs in all three modes on the built gateway (21 cases failed
  before, none after). The boundary check's `autonomy_plan` case fails on the
  previous file and passes on the fix.
- **Action:** test payload defaults across the caller-format by provider-format
  matrix, and with the field omitted. Find the agent's non-streaming callers
  before judging a default harmless.
- **Limit:** synthetic providers only; the OpenAI variant was not deployed or
  sampled, and real provider streaming behavior is unverified.
- **Recheck:** gateway merge or translation patches, the pinned upstream build,
  provider payload defaults or new direct callers.

On November 28, 2026, two automation previews completed at the local Inkling
service and failed in the frontend. Dynamo emitted a separate
`reasoning_dispatch` event. Switchyard forwarded its `index` and
`reasoning_content` fields with a `model` field and no SSE event name. The
preview parser expected `choices` on every JSON event. Removing only that frame
from three live replies recovered a capability block, a clarification and a
valid recurring rule. An isolated change against Agent `2c016b2d` recovered
the same results with the original streams. When revisiting this path, test
both forms of the dispatch alongside in-band errors and missing terminal
frames. [Preview stream parser](../../../../submodules/daedalus-agent/frontend/server/autonomy/planResponse.ts)

## L019: the gateway and the agent both retry, and the counts multiply

- **Status:** verified on the built joint boundary and in the patched gateway
  source. The retry owner is an open decision (Q002); no policy was changed.
- **Evidence:** same builds as L018. No provider file sets `max_retries` or
  `timeout_ms` on a client, so the gateway uses its defaults: two retries before
  a response (transport errors, timeouts, HTTP 408, 429 and 5xx; `Retry-After`
  honored up to 60 s) and no upstream deadline. Measured with synthetic 503s:
  one transient failure is absorbed by the gateway under the caller's ID and
  the agent sees success. A persistent failure costs 3 provider requests per
  agent attempt on an explicit alias and 6 on the automatic route, which then
  tries `default_target` as well, even when both targets name the same provider
  model. Measured at agent `max_retries` 1 and 2 (6 or 12, and 9 or 18,
  requests); by the same rule the shipped value of 3 gives 12 or 24 provider
  requests and 4 classifier calls for one logical model call.
- **Mid-stream:** the gateway never retries after a response starts. It ends the
  stream with a `SwitchyardError` frame whose message starts with
  `upstream transport error: ` (no `[DONE]`, no `response.completed`), for both
  caller formats. The agent retries only that envelope, as a new logical call.
  From source, not exercised: a mid-stream upstream deadline uses a different
  message that the agent does not retry, and needs a client `timeout_ms`.
- **Verification:** boundary cases `persistent_failure` (explicit and automatic,
  exact request counts from configured retries), `upstream_failure` and
  `midstream_abort`; Switchyard `tests/test_stream_contract.py` pins the frame.
- **Action:** count attempts per layer and per fallback target before tuning any
  one retry setting. Attribute a repeated wire ID to the gateway (corrects L006).
- **Limit:** synthetic failures; real provider 429 and `Retry-After` behavior,
  gateway cancellation on agent disconnect, and cost impact are unmeasured.
- **Recheck:** client `max_retries`/`timeout_ms`, the fallback patch, agent
  retry rules or the pinned upstream default.

## L020: direct model forwards carry the same correlation as model calls

- **Status:** verified source change, unit test and built joint boundary.
- **Evidence:** agent `model_endpoint.rs` forwards (the optional direct model
  endpoint and automation planning) sent no request ID, so their gateway spans
  could not be joined to the agent. They now send one opaque `dc-` ID per
  request in `x-request-id` and `x-switchyard-request-id` and log
  `model_forward_started`/`model_forward_responded` with an `origin`.
- **Verification:** a Rust test asserts one distinct ID per forward and that a
  caller-supplied `x-request-id` is not passed upstream; the boundary check
  finds the planning ID in exactly one agent event and in a gateway span.
- **Limit:** needs an agent rollout. The decision service still receives no
  correlation header (join through gateway events). Model calls that context's
  optional `devopsAgent` makes through Switchyard were not examined.
- **Recheck:** new direct callers of the model endpoint, the gateway metadata
  allowlist or forward logging.

## L021: build both binaries in containers when the host has no toolchain

- **Status:** verified on macOS arm64 with only Docker; closes the "no Rust, no
  gateway binary" gap recorded by earlier runs on this kind of host.
- **Evidence:** the Switchyard Dockerfile's `builder` stage and a Rust 1.95
  container produced Linux binaries that ran the boundary check and the full
  Switchyard suite in a container: 144 tests with 2 skipped, against 70 with 74
  skipped offline, and 21 boundary cases for each of the three provider files.
  This found L018 and L019, which the offline suites pass.
- **Action:** follow the container recipe in the contract map before reporting
  the built boundary as unavailable. Run the checks in an image whose libc is at
  least as new as both builds.
- **Limit:** a debug agent binary and a locally built gateway are not the
  published images; image-level checks such as the agent's `make runtime` and
  deployed digests remain separate evidence.
- **Recheck:** toolchain pins, the Dockerfile's stages or base images.

## L022: fixtures must use the owner's real response shape

- **Status:** verified source defect on both agent adapters; fixed with frozen
  parity cases. Not exercised against the built sandbox image.
- **Evidence:** sandbox `3f1cb92`, agent `4da2bb16`. A collected file cut by the
  collection budget is returned with its on-disk `size`, fewer bytes and
  `truncated: true`. The Rust and Python adapters required `size` to equal the
  decoded length, so they rejected the reply as invalid and never reached their
  own "truncated artifact" handling. The agent's truncation tests used a
  synthetic `size` equal to the content, a shape the service never returns.
- **Verification:** both adapters accept `size >= length` only when the file is
  marked truncated. The exporter freezes four such cases from the Python adapter
  into the shared fixture, which the Rust suite replays; every earlier frozen
  case is unchanged, and a Python test covers the publish path.
- **Action:** derive consumer fixtures from the owning service's code path, and
  check that failure handling is reachable with that shape.
- **Limit:** no run against Bubblewrap or a file larger than the real budget.
- **Recheck:** collection limits, per-file fields or adapter validation.

## L023: cite an ingested source by its identifier

- **Status:** verified source defect; fixed in the Rust runtime and the retained
  Python retriever with frozen parity cases. No live collection was read.
- **Evidence:** context `2f9bb87` writes each row's `source` as a JSON object
  carrying `source_id` and `source_name`, with `content_metadata.source_url`.
  The agent printed the first truthy of source, url or title, which for an
  object is its Python-style representation, so curated passages reached the
  model as `{'source_id': 'https://...', ...}` rather than a URL.
- **Verification:** object sources now resolve to `source_id`, then
  `source_name`, then `content_metadata.source_url`; strings, arrays and objects
  without an identifier keep their retained output. Six cases frozen from the
  Python retriever are replayed by the Rust suite.
- **Limit:** the refresh adds no title or ingest time to a row, and a `pdf://`
  identifier is not a URL the agent's http-only citation audit accepts. The
  other keys NV-Ingest places in `source` were not inspected.
- **Recheck:** refresh row schema, output fields or result formatting.

## L024: a dependency's timeout must fit inside the caller's deadline to fail open

- **Status:** verified source defect; fixed in the Rust runtime with a test.
  Extends L017's fail-open rule from errors to slowness.
- **Evidence:** the reranker client's 30 s timeouts equalled the 30 s search
  deadline that started earlier and wrapped embedding, search and reranking. A
  slow reranker therefore ended the whole retrieval with `TimeoutError` and
  discarded hits already found, although topology declares reranking fail-open.
- **Verification:** reranking is bounded by the caller's deadline less a margin
  and falls back to vector order; a delayed synthetic reranker returns unranked
  hits before the deadline, and a roomy or absent deadline still ranks.
- **Limit:** the fallback still waits almost the whole search budget; a shorter
  reranker budget is an owner decision. The retained Python retriever is
  unchanged, and no slow real reranker was exercised.
- **Recheck:** search or reranker timeouts, deadline nesting or new callers.

## L025: operator templates and documented examples are consumer inputs

- **Status:** verified source drift; fixed with offline parent regressions.
- **Evidence:** agent `4da2bb16`. `.env.template` left `UNIFI_MCP_SERVER` blank
  while the shipped workflow registers that group and the runtime rejects an
  empty MCP URL at startup; context generates the address. The same template
  suggested `daedalus/cheap`, an alias no provider file defines.
- **Verification:** `test_context_boundary.py` requires the generated address
  for every context-owned MCP server the workflow registers.
  `test_model_alias_boundary.py` requires every workflow default and every
  alias named in the templates, comments included, on every discovered provider
  file. Both fail on the previous template.
- **Action:** when a generator or provider inventory changes, check templates
  and commented examples, not only generated files and executable defaults.
- **Limit:** provider-specific extra aliases can exist; the test requires only
  that what the agent names is served everywhere. Deployed settings unverified.
- **Recheck:** new MCP groups, generator keys, provider files or template edits.

## L026: distinguish failed MCP execution from unknown effects

- **Status:** verified source defects and built-service regressions; production
  rollout and real-model wording are unverified.
- **Evidence:** 2026-11-15 UTC, agent baseline `484e308f` and context baseline
  `2f9bb871`. New Go regressions fail on the old source: `pods` resolves to the
  metrics API, command failures lack `isError`, and handler errors become RPC
  errors. The agent discards those RPC diagnostics as unconfirmed outcomes.
- **Fixes:** agent `c081e84d` and context `2113b673`.
- **Verification:** `resource_resolution_test.go`, handler/result tests,
  Rust/Python MCP tests, and the agent HTTP check in both preparation modes.
  `scripts/check_kubernetes_mcp_boundary.py` exercises the built agent and MCP
  binary against a local API/command fixture, including delayed deletion and
  partial command failure. The corrected path retains error evidence, never
  automatically replays calls, and verifies absence after deletion acceptance.
- **Action:** resolve unqualified Kubernetes resources deterministically across
  groups; preserve explicit group choice and reject unresolved ambiguity. Keep
  tool execution errors, RPC errors, and transport uncertainty distinct. An
  error may follow partial changes; successful submission is not completion.
- **Limit:** source corrections do not prove which API URL a historical live
  request used. Audit `status=ok` alone also cannot establish a subprocess exit
  code or the final resource state. New capture requires the context `.env`.
- **Recheck:** discovery/cache rules, SDK error representations, MCP envelopes,
  command execution, or mutation verification contracts change.

At Context `fc8e9eb`, a synthetic Kubernetes API returned 403 for each of
the four control-plane pod lists. The cluster summary still reported
`healthy: true`. Empty lists and pods without container statuses produced the
same result. An observed unready container produced false. Exercise missing
coverage as well as positive and negative readiness when changing a summary
the Agent uses to answer health questions. [Summary implementation](../../../../submodules/daedalus-context/k8s-multicluster-mcp/src/pkg/k8s/client.go)

## L027: Responses snapshots must survive every accumulation boundary

- **Status:** verified synthetic regressions through built gateway/runtime,
  worker, Redis, WebSocket, browser rendering/reload and the official SDK.
  Deployment and live OpenAI behavior remain unverified.
- **Evidence:** 2026-11-15 UTC, agent baseline `c081e84d`, Switchyard initial
  baseline `5992752` and integrated upstream main `b88ea20`. Rig 0.43 streaming
  lost snapshot-only content after deltas. The pinned gateway upstream
  `336196f6` treated a snapshot correction as an upstream failure; its observers
  cut off the terminal event even after exact-replay handling was repaired.
- **Fixes:** agent `0c401cdf` and Switchyard `c4955d2`.
- **Action:** accumulate items/parts by their wire indexes. Treat done/terminal
  output as snapshots, including shortening and empty corrections. Preserve
  function call IDs and opaque reasoning for continuation, and validate final
  arguments before execution. Separate native snapshot projection conflicts
  from actual provider errors; append-only translated consumers must fail
  explicitly when they cannot represent a correction.
- **Consumer contract:** commit replacement text and a revision atomically in
  Redis; publish the revision with deltas and read it with status snapshots.
  Browser recovery must reject stale revisions and repair a missed replacement
  before applying offsets. UTF-8 Redis offsets and UTF-16 browser offsets differ.
  Roll out worker/frontend support before runtime replacement events.
- **Regressions:** agent `builder/runtime/tests/fixtures/responses-accumulation.json`,
  `frontend/e2e/tests/responses-accumulation.spec.ts`, worker/Redis/hook tests;
  gateway `patches/responses-native-snapshots.patch` and
  `tests/test_responses_transport.py`. Built tests must include the complete
  request path: codec tests alone did not reveal the observer truncation.
- **Scope/recheck:** text/refusal and function-tool accumulation, not UI support
  for every Responses media/hosted-tool type. Recheck on Rig/upstream changes,
  snapshot/terminal contracts, Redis persistence, worker revisions or browser
  reconciliation changes. Synthetic correctness does not establish quality,
  latency or cost on a live provider.

## L028: distinguish tool argument encoding from answer format

- **Status:** observed pre-execution schema rejection; verified compatibility
  recovery with synthetic requests against a built backend. Live recovery is
  unverified because historical argument contents were not logged.
- **Evidence:** 2026-11-15 UTC, agent baseline `0c401cdf`, Switchyard `c4955d2`.
  A daily-summary run rejected two renderer calls because `edition` was a string
  where an object was required, then selected sourced text fallback. Joined
  gateway correlation IDs and mounted configuration identify Baseten DeepSeek
  over Responses. HTTP success did not establish valid tool arguments. The
  evidence establishes the field type, not whether its contents were JSON.
- **Fix:** agent `8500085c`.
- **Action:** separate outer function-argument JSON, nested field types, and
  final answer format. In native preparation, decode a complete serialized
  object once only for a locally configured `briefing_renderer`, within its
  edition byte limit, then apply the unchanged schema and renderer gates.
  Keep call IDs and original model history; never repair prose, recursively
  decode, coerce unrelated tools, or skip source/HTML validation.
- **Regressions:** Rust catalog and agent tests cover single execution, aliases,
  size/type bounds, invalid nested fields and private-data exclusion.
  `builder/runtime_http_check.py` checks the advertised object schema, native
  and serialized editions through the real Python renderer, and bounded
  invalid-edition fallback. Its reasoning-progress fixture must include content
  indexes and distinct reasoning/message output indexes.
- **Limit/recheck:** direct Python inputs and Python preparation stay strict.
  The image check uses canonical local rendering recovery, not the production
  sandbox. Recheck tool schema ownership, preparation mode, edition byte limits,
  provider argument encoding, or renderer validation changes. Do not enable
  private body logging to diagnose a recurrence.

On November 29, two daily briefings failed before the renderer received a call.
The final Agent model-call IDs matched Dynamo warnings about incomplete function
arguments. The previous and current backend images both failed on the same
malformed Responses turn. When a briefing fails after research, join those IDs
and check whether the renderer actually ran. Replay the rejected turn against
both images with synthetic evidence. Verify that a late correction can deliver
validated HTML and that exhausting the argument allowance produces a sourced
text briefing without repeating a completed read.

On December 14, a fresh proposal after unreadable arguments omitted
`edition.format` and included an extra field. The rejection allowed a correction,
but the Agent disabled every tool before the next turn. Check the next request's
tool choice alongside the rejection and the renderer execution count. Replay
both a schema rejection and a duplicate-story rejection after an unreadable
turn. A correctable edition needs the renderer alone, the validation feedback
and the original evidence. Verify that recovery stops at the configured limit.
[Agent briefing recovery](../../../../submodules/daedalus-agent/docs/tool-correctness.md)

## L029: route composition and provider transport reach the optimization tools

- **Status:** verified parent-tool defect and repair; production policy unchanged.
- **Evidence:** 2026-11-16, parent `4d22b2e`, Switchyard `c4955d2`, agent
  `e144752`, context `2113b67`, sandbox `3f1cb92`. All five provider entrypoints
  use includes. The learner and alias regression parsed them as complete TOML;
  the learner suite failed before traffic. Its relay also accepted only Chat,
  and isolated gateway credentials were hard-coded to two providers.
- **Action:** compose selected files through the owner's renderer, snapshot and
  hash the composed source, fingerprint included fragments, discover credential
  variable names, and preserve each provider's Chat/Responses transport. Supply
  only dummy provider credentials to isolated gateways; never relay authorization.
- **Verification:** nested-include/snapshot, credential-stripping Responses relay,
  all-provider classifier-edit and built startup regressions; 21 built Baseten
  agent/gateway boundary cases; 156 Switchyard checks. A bounded live Baseten
  trial completed 16 requests through the real classifier and gateway, including
  tool continuation. Source/live parsed configuration matched; runtime hashes
  were stable. All five direct probes and all eight development answers passed.
- **Limit:** candidate routing passed 3/4 cases and was rejected before holdout.
  No quality, latency or cost improvement is established. Authenticated app
  traffic was not probed because its dedicated key file was unavailable; this
  is not evidence that the running agent needs a correlation rollout.
- **Recheck:** include composition, credential discovery, provider format,
  reasoning encoding, relay authentication or classifier/fixture contracts change.

## L030: the coding agent owns a broader optimization loop than a policy helper

- **Status:** explicit user correction and verified workflow limitation; no new
  application improvement is claimed.
- **Evidence:** on 2026-11-16 the user reviewed the co-design outcome as an audit
  rather than useful agentic optimization. Parent `2b6feaf` had a working scalar
  classifier tuner and authenticated literal-response probe, while Agent
  `e144752` already provided paired real-model/backend evaluations for tool
  behavior and research evidence recovery. The skill's outer loop named only
  classifier proposals and did not connect these broader candidate mechanisms.
- **Action:** let the coding agent select a task-level bottleneck, implement a
  causal code/configuration candidate in its owner, use the appropriate existing
  evaluator, retain/reject from outcomes and feed that result into the next
  experiment. Carry authorized candidates through rollout and the same acceptance
  checks. The classifier script keeps its existing narrow allowlist.
- **Limit:** passing smoke traffic, a route rubric or a token inventory is not
  an optimization result. The observed large input on a tiny task nominates a
  context-cost hypothesis; cached usage and payload composition must be measured
  before claiming waste or deleting capabilities. Review-only and deployment
  authorization boundaries are unchanged.
- **Recheck:** evaluator capabilities, ownership, candidate controls, runtime
  observability or explicit user optimization objectives change.

## L031: three layers serialized same-server MCP reads; overlap follows policy

- **Status:** verified on built agent images and the built context UniFi MCP
  server. Deployment and live behavior are unverified.
- **Evidence:** 2026-11-16, agent baseline `b9c9b48f`, context `2113b67`. Every
  MCP group had one scheduler slot (`Config::tool_concurrency`), dispatch held
  one session lock per user and group across the remote call, and the session's
  transport and raw-result capture took one request. Four reads to one server
  in one model response cost four call latencies; two runs of one user also
  queued behind each other.
- **Change (agent `840a0454`):** `function_groups.<group>.max_concurrency` (then
  1 to 8, default 1) lets tools whose policy is exactly `read_only` overlap,
  each on its own session. Every other operation and `__connect` stay exclusive
  and in proposed order within the group. A refused further session falls back
  to the first.
- **User direction:** on 2026-11-16 the user set the bound to 8 on every MCP
  group in the shipped workflow, replacing the first candidate's UniFi-only
  opt-in, then raised every limit to 16 (agent `7845a280`): the per-run cap,
  the accepted range and the unset fallback for MCP groups, webscrape and the
  source verifier, and every shipped value. A group or tool is now serial only
  when it states 1. An agent contract test requires the shipped values.
- **Verification:** `scripts/check_mcp_read_overlap.py`, frozen before the
  candidate, five alternating pairs at 400 ms synthetic latency: four reads
  1.79 s to 0.47 s (ratio 0.25 to 0.28 in every pair), six reads at bound four
  2.63 s to 0.85 s, two concurrent runs 3.52 s to 0.85 s. Groups without the
  opt-in, and an opted-in group whose tools are only auto-approved, stayed at
  one call in flight (ratio 1.00). A read, write, read, read batch kept the
  write alone and in order. Result digests, model rounds and call counts were
  identical across arms; a tool error, RPC error and timeout left siblings
  intact. `scripts/check_unifi_mcp_boundary.py` with the shipped group and the
  real server: four site reads 1.63 s to 0.43 s, controller peak four. At the
  shipped bound of 8 (three alternating pairs each): ten synthetic reads 4.42 s
  to 0.85 s with eight in flight, and eight UniFi site reads 3.28 s to 0.45 s
  with a controller peak of eight; every hard check still passed. At 16 on
  the `7845a280` build: sixteen synthetic reads 0.92 s at bound 8 to 0.54 s at
  bound 16, eighteen reads capped at sixteen in flight, a group that omits the
  key overlapping where the previous runtime ran it in turn, and sixteen UniFi
  site reads in 0.49 s with a controller peak of sixteen (five runs). The
  agent's built-image leaf check passes with unset scrape and verifier limits.
- **Action:** for a tool-phase latency hypothesis, find every serialization
  layer (scheduler limit, session lock, single-request transport, single-slot
  result capture) before proposing concurrency. Tie overlap to an explicit
  policy, not to the heuristic mutation detector, and keep order for the rest.
  Changing a fallback changes every configuration that omits the key: three
  tests and fixtures that checked queued calls relied on the old fallback of
  one and now state it. Size fixture peers for the concurrency under test: a
  Python `socketserver` backlog of five delayed one of sixteen simultaneous
  connections by a one-second retransmit, which looked like a slow call.
- **Limit:** scripted model and synthetic latency. No live server, rate limit,
  quota or session cap was exercised, and how often production responses batch
  same-server reads is unmeasured. Only the UniFi server was exercised with
  overlapping reads; the other enabled servers (Hue, ESPN, X, GitHub, Gmail,
  Calendar, Docs) were not, so lower a group's bound if its server throttles.
  The Kubernetes group has no `read_only` overrides, so it stays serial; adding
  them also changes charter verification (`verification_group_for`) and needs
  its own experiment. The Python MCP client ignores the bound. Sixteen
  concurrent source checks are sixteen concurrent model calls; their
  provider-side effect is unmeasured. Further MCP sessions use a separate pool
  of 512 connections; beyond it a read waits for the user's first session.
- **Recheck:** MCP SDK transport, session or lock design, approval-policy
  semantics, group opt-ins, or a server's session and burst limits change.

## L032: per-run ordering does not exclude other runs sharing MCP sessions

- **Status:** verified baseline defect; candidate retained locally; deployment unverified.
- **Evidence:** 2026-11-17, agent `7845a280`, parent `1d791d58`, Context
  `2113b673`, Switchyard `c4955d22`, sandbox `3f1cb927`. The per-run scheduler
  ordered siblings, but an exclusive MCP call locked only session zero. A read
  in another run could use another session during that call, or an exclusive
  call could start when session zero freed while another read remained active.
  Baseline fixtures reproduced inconsistent snapshots in both directions.
  Production incidence is unknown.
- **Change:** the agent's MCP dispatcher uses one fair semaphore per user and
  group within a process. A policy-marked read takes one permit; other calls
  take all permits. Admission precedes session acquisition, stays outside initial
  OAuth consent, and refreshes credentials after waiting. Weak entries expire
  when callers leave; cancellation releases queued admission without replay.
- **Verification:** built agent with scripted model/MCP peers checks both race
  directions, independent users/groups, retained read overlap, cancellation and
  exact call/result binding. Rust regressions additionally hold a queued writer
  and prove later reads wait, check weak-entry reclamation, and retain refused
  session fallback. Full Rust and both preparation-mode built HTTP checks pass.
  Three alternating pairs reduced conflicts from 6 to 0 and consistent reads
  improved from 24/30 to 30/30, with unchanged calls/rounds and existing result
  digests. Sixteen-read median tool phase was 574.5 versus 579.0 ms; read overlap
  stayed at sixteen. This establishes a correctness gain, not a speedup. See the
  private experiment ledger for evaluator, image identities and limitations.
- **Action:** review exclusion at every scope that shares a resource: a batch,
  concurrent runs, a process and replicas. Test mixed calls from independent runs;
  separate read-only and write-only batches cannot establish mixed exclusion.
- **Limit:** process-local admission does not coordinate replicas or separate
  groups targeting the same service. A canceled or timed-out remote request may
  continue executing; this change retains existing uncertain-outcome semantics.
  No wire/configuration, approval policy or endpoint changes are required. Older
  images remain compatible but lack the new exclusion. Real-model behavior,
  live server effects and production performance are unmeasured.
- **Recheck:** shared MCP manager lifetime, approval policy, session selection,
  semaphore bounds/fairness, token refresh or cancellation/reset semantics change.

## L033: dispatch can validate metadata without projecting every tool schema

- **Status:** verified built experiment; no-cache candidate retained locally;
  deployment unverified.
- **Evidence:** 2026-11-17, agent `7845a280` plus retained L032 admission fix,
  parent `1d791d58`, Context `2113b673`, Switchyard `c4955d22`, sandbox
  `3f1cb927`. Every MCP dispatch constructed the full exposed JSON schema
  catalog before selecting one tool. Warm synthetic tasks scaled with catalog
  size despite no further tools/list requests. Compiled validators were already
  cached, so validator compilation was not the proposed cause.
- **Change:** separate filtering and full-catalog description validation from
  JSON projection. Dispatch borrows the selected original Tool; discovery and
  `__connect` still project identical schemas. Add no cache or freshness rule.
  A missing description on any exposed sibling must still reject a call;
  checking only the requested tool would silently change existing behavior.
- **Verification:** three alternating image pairs at 16/64/256 tools and a
  512-tool size holdout, twelve warm tasks plus one cold task per arm/size.
  All 312 tasks retained identical schema/result hashes, sixteen calls and two
  model rounds. At 64 tools, median warm CPU per task fell 30.0 to 17.5 ms;
  tool-phase CPU 23.3 to 10.0 ms; completion 30.0 to 19.15 ms. At 16 tools,
  total CPU fell 14.2 to 10.8 ms. The 256/512 stress sizes also passed. Cold
  64-tool CPU stayed 210 ms. Full Rust, both preparation-mode built HTTP,
  schema-error/filter/reconnect, overlap and prior exclusion checks passed.
- **Action:** avoid constructing public schema JSON for internal membership
  checks. Preserve whole-catalog validation, filter precedence, exact override
  lookup, input/output validation and ordering. First remove unnecessary work;
  a schema cache would add retention/invalidation costs this result does not need.
- **Limit:** synthetic approximately 1 KB nested schemas, scripted model, local
  peers and 10 ms CPU ticks aggregated across tasks. Phase CPU includes other
  runtime work; total CPU corroborates the causal paired change. Source include
  counts are 2–49 except unbounded Hue; 256/512 are stress cases, not a live
  inventory. Real catalog shapes, model behavior, production latency and billing
  remain unmeasured. The benchmark measured runtime work only.
- **Recheck:** exposure/description policy, schema shape, tool selection,
  connect/discovery, input/output validation or reconnect behavior changes.

## L034: a failed chat can preserve activity and still have no final answer

- **Status:** observed live and verified with a built frontend. Production
  rollout of the fix remains unverified.
- **Evidence:** on 2026-11-20, an exact-ID join in `daedalus` linked two
  model HTTP 429s and a third request that opened an HTTP 200 Responses stream
  before failing with a non-retryable `model_stream/response` error. The final
  attempt emitted zero assistant bytes. The failed job and the saved assistant
  message contained 98 bytes from an earlier model round and 52 activity
  entries. The final failure code is unknown.
- **Action:** compare the last model call's output counters, the worker's
  terminal job status and the owned conversation before diagnosing data loss.
  Check the browser both immediately and after reload. The interruption banner
  uses the presence of saved assistant text to describe what the user can see.
  Tool activity remains available through the existing disclosure.
- **Verification:** the incumbent browser showed the preserved text and the
  misleading banner. The candidate passed the same terminal-error fixture with
  and without saved text and the success/EOF formatting holdouts. No wire or
  persisted-error changes are required. The deployed incident's browser state
  and candidate rollout remain unverified.
- **Recheck:** stream error wording, error finalization, activity display, and
  the chat status or conversation recovery path.

## L035: source verification must request SSE and verify its terminal state

- **Status:** observed live and reproduced through the built gateway and
  pinned client. Production rollout of the fix remains unverified.
- **Evidence:** on 2026-11-20, the Python source verifier reported
  `AttributeError` during a failed chat. Both the deployed backend and built
  Switchyard artifacts reproduced the same error with a synthetic Responses
  provider. Switchyard returned configured SSE to a verifier that requested a
  unary result. Streaming alone let the pinned LangChain client return text
  from failed and truncated Responses streams in the direct fixture.
- **Action:** request streaming explicitly in the verifier and require
  Responses `status=completed` or Chat `finish_reason=stop` before accepting
  critic text. Preserve claim-verdict schema validation. Check leaf model
  clients separately when changing the transport used by the main agent.
- **Verification:** through the built gateway, the two complete Chat/Responses
  cases went from zero correct verdict texts to two. The four failed or
  truncated cases stayed rejected. The capture does not establish the source
  verifier failures as the cause of the final main-model stream error.
- **Recheck:** LangChain/OpenAI dependency upgrades, the verifier's model
  client, and Switchyard required-streaming or terminal-event handling.

On December 15, 2026 UTC, the built Agent `996f4062` and Switchyard
`4f6b4b0b` exposed three more checks for a synthetic provider.

- **Final verdict.** A completed stream replaced supported with unsupported.
  The wrapper kept the draft. Check the [receipt and next turn](../../../../submodules/daedalus-agent/builder/migration/leaf_check.py)
  after a correction, withdrawal and terminal-only message, directly and
  through the gateway. Retain valid earlier parts if the repeated output
  is empty. In a single completed answer, two conflicting verdicts produced
  different results when reversed. Check [the parser](../../../../submodules/daedalus-agent/builder/source_verifier/src/source_verifier/critic.py)
  with duplicate fields and a single verdict quoting JSON evidence.
- **Create.** A generated image hid a failed unary brief request when the
  gateway required streaming. Compare [the submitted prompt](../../../../submodules/daedalus-agent/builder/runtime_http_check.py)
  with the saved image context. Exercise a corrected brief, an exact prompt
  that skips planning and a failed stream that preserves the original wording.
- **First use.** The verifier initialized both sync and async clients on its
  first call. Measure setup and event-loop delay separately from source
  retrieval and inference. A shared asynchronous SDK client preserved both
  Chat and Responses request bodies in paired local checks. Recheck warm
  calls, shutdown and cancellation after a client change.

## L036 — KV reuse across effort changes on Baseten

On 2026-11-20, eight bounded Responses requests exercised the mounted
Baseten profile for DeepSeek V4.1 Flash 1017 Fast. Two independent synthetic
prefixes tested high/high/low/low and the reverse order. All eight returned
the exact requested answer. Every same-effort repeat reported 5,120 cached
input tokens out of 5,260. Both effort switches reported zero. Run-level usage
from two ordinary tasks in the same window included substantial reuse. Their
per-round attribution was unavailable.

A 16-request direct Baseten control repeated both orders with the configured
session affinity header present and omitted. All four switches reported zero
cached tokens, and all eight same-effort repeats reported 5,120. The model's
reference encoder and tokenizer agreed for only the first eight tokens between
low and high; the ninth encoded 50 or 75 before the system instructions.
Replica identity and the hosted renderer were unobserved. Preserve affinity
for placement of related requests. Recheck the rendering after model changes.
[Baseten cache measurements](https://docs.baseten.co/inference/model-apis/pricing-and-limits#check-cache-reuse)
and [pinned model encoder](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1017/blob/08c8657f02291e11b6f6b63e0e16014f8e748518/encoding/encoding.py).

In a subsequent 12-request hosted comparison, retaining a previously served
high target for two low-classified tool continuations recovered 5,376 cached
tokens on each continuation. Both policies returned the exact answers and ran
each tool once. Across the affected tasks, uncached input fell from 22,072 to
11,334 tokens. Output grew from 202 to 244 tokens and both continuations took
longer. A harder low-to-high holdout kept its escalation. The classifier was
scripted and the sample has one pair per task. Keep the mechanism opt-in and
preserve explicit effort. Recheck after provider, model or template changes.
Test longer chains with the real classifier before changing the default.
Preserve the accepted low target as a fallback when retained high fails before
streaming. After visible output, surface a failure with the partial result.

Eight direct Baseten Responses calls on GLM-5.3-Fast tested both switch directions
with one configured affinity value. The low/low/high/high sequence reported
0, 5,376, 0 and 5,376 cached tokens out of 5,391. The high/high/low/low
sequence reported four zeros, including both same-effort controls. Only the
low-to-high switch was bracketed by warm controls. The GLM-5.3 reference
template and tokenizer diverged at token nine before tools or messages. Verify
each direction with warm controls before transferring an effort-retention policy
between models. [Z.ai reference template](https://huggingface.co/zai-org/GLM-5.3/blob/ba32f8c19c8738e2c57c71798c601d477a7bf844/chat_template.jinja#L3)

The user selected one automatic choice per Daedalus run on 2026-11-20 for
every provider profile. Account for expected synthesis and verification when
classifying the initial task. Keep effort through tools, retries, active-run
steering and final synthesis. A new run in the same conversation gets a fresh
choice. The explicit profile and provider fallback contracts still apply.
In 98 paired local tasks across seven route sources and two API formats, the
run-scoped implementation made 70 classifier calls versus 154, with the same
210 answering requests and 112 tool calls. This supersedes the earlier
Baseten-specific opt-in recommendation. Recheck model accuracy and cache
savings using hosted task outcomes after rollout.

## L037 — Validate provisional work at each completion boundary

On 2026-11-20, local fixtures against agent 9b655e6a and Switchyard 32729d9
reproduced partial-result failures. A Responses provider's
bare SSE sentinel after valid-looking tool arguments allowed the incumbent
gateway and agent to execute a tool. Require the typed terminal event and
exercise the built consumer with a tool execution counter. On Chat streams,
check the finish reason for the choice that supplied the tool fragments. Retain
text-only sentinel handling and compatible explicit stop conventions.

A deferred catalog that ended in a conflict could acknowledge discovery and
abort sibling calls. Validate the full addition before acknowledging discovery,
then check the failing call, the surviving catalog and each sibling receipt
through the next model request.

A live stream reader retained an ordered copy of tool activity even after the
Redis steps key disappeared. Finalizing from that copy preserved the evidence
in terminal status and in the saved conversation after reload. On process
death the worker depends on the durable checkpoint. When job status expires, a
transient failure to read the saved conversation can hide a completed receipt.
Retry the owned history read and restore the saved outcome. In a Chromium
fixture, this recovered the turn after one HTTP 503 with zero new submissions
or conversation writes. Recheck these paths when changing stream failure
handling, lease handoff, history recovery or persisted state formats.

On November 28, an Agent run completed six tools. The next model-call ID linked
the failed continuation to a Dynamo warning about malformed tool arguments.
The serving request recorded success. With the production Agent and gateway
binaries, a complete proposal containing a malformed call and a valid sibling
ended the synthetic run. Neither proposal executed and the earlier receipt
survived. When testing a correction, count actual executions and preserve
partial text once. Include an incomplete stream and an explicit provider
rejection as controls. The live terminal payload was unavailable.

## L038 — Required report submission needs its own correction budget

An autonomous run on November 26, 2026 ended after two different validation
errors disabled its only publication tool. All 43 model calls finished. The
worker saved an uncertain interruption. A separate chat completed and its saved
reply matched the job result. Check the automation record and chat job
independently when tracing a report of lost streams.

With agent `d99660ca` as the source baseline, the incident image failed a
synthetic summary-then-evidence repair after a bounded series of reads. The
local candidate recovered the report using only the submission tool. A repeat
failure after a write retained the attempted-mutation flag and the fixture
service received the write once. An interactive chat held open across report
failure received its full reply. Recheck the built charter fixture when changing
tool disabling, completion budgets, Pydantic validation or worker error handling.

On November 28, five more charter runs at `160e3220` exhausted repair after
receiving the same summary diagnostic twice. Their 28 preceding tool calls
finished successfully. The log omitted which summary limits the drafts violated.
In a production fixture, fixing a line break while leaving four sentences
exhausted the incumbent after two submissions. Agent `48aff5f9` reported each
violated limit in a stable order and published the exact game and evidence on
the third submission. The only tool available was the publisher. Both packaged
preparation modes still stopped early on a repeated sentence violation with
different wording. When a correction budget compares diagnostic strings, check
both partial progress on one field and changed input with the same defect.

## L039 — Recover tool evidence when the model rejects a continuation for length

On November 26, 2026, an agent run at `fbc69106` completed 23 tool calls before
the model rejected a 281,343-token continuation against its 262,144-token window.
Switchyard returned HTTP 200 and carried the validation error in SSE. Join the
backend model-call ID to the serving frontend's request and inspect the terminal
error. Cached tokens still occupy the model's context window.

Agent `160e3220` archived eligible completed tool results in the existing
user-scoped output store before retrying. A live application probe through a
non-node LAN client exceeded a later 524,288-token window with 966,271 input
tokens. The retry used 56,790 tokens, recovered the exact checkpoint and
finished with one sandbox execution and one lookup. Exercise archive failure,
retriever availability, receipt identity and remaining retry budget when
changing this path. The built [research check](../../../../submodules/daedalus-agent/builder/migration/research_check.py)
covers both preparation modes.

## L040 — Preserve Redis watches on idle charter polls

On November 28, a watch on a 4.5 MB charter state was invalidated during an
idle interval even though the state hash stayed the same. The worker at
`160e3220` sent SET after every selection. In disposable Redis, ten polls wrote
45,076,180 state bytes. At `48aff5f9` they wrote zero. The worker still issued
EXEC on the watched state, config and lease. A racing pause forced selection to
run again and lease transfer stopped the old owner. Two production intervals
each showed a changing worker lease and an undisturbed state watch. When
changing the poller or Redis client, exercise an empty watched transaction,
first initialization and recovery that changes state without finding due work.
The comparison covers state writes. Reading and encoding the state still costs
work on every poll.

## L041 — Verify hosted System One classification through the gateway

On November 28 the published Bison profile inherited single-model discovery
and tokenization from self-hosted Elephant. Four LAN probes returned the
default high target, each with a `model_discovery` warning. Baseten listed
23 models, returned 404 on tokenization and accepted the public Bison slug
on System One. Its response named the 31B backend and counted one output token.
The generic catalog advertised 32,768 tokens. A direct System One request
scored 34,099 input tokens successfully.

The repaired profile sends one bounded scoring request per new task, with an
explicit response identity and provider-enforced token limit. Eight production
probes exercised all four targets across both API formats. One continuation
reused its assigned target. For a similar incident, correlate each request with
its score and fallback warning. An HTTP 200 and a selected target also occur
when classification fails. [Classifier input limits](../../../../submodules/daedalus-switchyard/docs/decision-input-limits.md)

The local `baselabs/bison-1` verification service advertised a 16,384-token
context and reported zero output tokens. On November 28, Switchyard `48c5515`
used the high fallback for a simple arithmetic request with Elephant's prompt
fitter (`token_count_mismatch`). Sending the same question directly to the
local scorer selected low. A 14,947-token decision took 39.3 seconds. When
changing runtimes, check the prompt format and time a near-limit request.

With the local profile at Switchyard `264e5ed`, ten successful first-round
decisions joined by Agent call ID had a median scoring time of 8.30 seconds.
The median first Agent stream event was 8.70 seconds. Measure the paired
decision and first useful output on long tasks before changing classification
input. Count fallback warnings and reused decisions separately.

## L042 — Check which memory reaches the first model request at the deadline

On November 28, three Agent preparations emitted `memory_context_unavailable`
at about 2.5 seconds. The warning combines timeout and error. In the deployed
Agent binary, synthetic past-lookups lost an already completed recall when a
page was slow, and lost an already completed page when recall was slow. Both
markers reached the model when both reads finished. A second identity
received only its own markers. When changing the preparation deadline or its
join, delay each branch independently and inspect the actual model input.
The live warning leaves the cause of each individual miss open.
[Memory preparation](../../../../submodules/daedalus-agent/builder/runtime/src/preparation.rs) · [Evidence assembly](../../../../submodules/daedalus-agent/builder/runtime/src/memory.rs)

The deployed fix keeps completed reads in request-local storage and cancels
unfinished work at the original deadline. A release-binary replay passed both
one-slow cases, both-ready, both-slow and second-user controls. Delay an
individual page detail as well as page search when changing this path. A
higher-ranked page can stall while a lower-ranked page is available.

## L043 — Verify a decision checkpoint on matched inputs and real answers

On one GB10, Groundhog and Bison selected the same routes on six scored inputs.
The long and near-limit decisions fell by 71% and 72%. A longer streamed task
from a LAN client returned the correct answer in 6.7 seconds, down from 13.5.
These observations used the same serving limit, routing criteria and answering
model. Compare accepted scores, over-budget fallback and time to the first
useful answer independently. Include typed visual decisions when a scorer serves
the same API to other consumers.
[Groundhog decision profile](../../../../submodules/daedalus-switchyard/config/decision/groundhog.toml) · [Input-budget behavior](../../../../submodules/daedalus-switchyard/docs/decision-input-limits.md)

A System One endpoint can change its tokenization contract when the
checkpoint changes. The [Nemotron profile](../../../../submodules/daedalus-switchyard/config/decision/nemotron.toml)
uses a trained decision template. Chat settings that worked with Elephant
cause a rejected request. Compare the raw tokenizer IDs with the native
decision prompt IDs for ordinary text and a literal readout marker. Check
the scored usage and classification event too. The default target can
return a successful answer when scoring fails. Test direct image decisions
and image answers through the gateway separately.
[Prompt fitting and fallback](../../../../submodules/daedalus-switchyard/docs/decision-input-limits.md#nemotron-35-decision-8b-nvfp4)

## L044 — Preserve unknown readiness through both Kubernetes health tools

A denied or empty component list and missing container readiness each leave
the control plane partially observed. The summary and detailed health tools
now return `status = "unknown"` with `healthy = null` in those cases. An
observed unready component still establishes `unhealthy` when another list
is denied. Exercise the serialized results from both tools with a fixture,
then call the live tool through the Agent to check the consumer path.
[Control-plane aggregation](../../../../submodules/daedalus-context/k8s-multicluster-mcp/src/pkg/k8s/control_plane.go) · [Coverage cases](../../../../submodules/daedalus-context/k8s-multicluster-mcp/src/pkg/k8s/control_plane_test.go)

## L045 — Check memory role names against the selected gateway profile

On 2026-11-28, composing all eight Switchyard profiles at `16a7456` found no
route for `daedalus/local`, `daedalus/hindsight-local` or `daedalus/none`.
Hindsight `c9184a9` still names them for main/reflect, background text and
vision. Its chart validation passes with those values. Before sending memory
content, compare each effective role with the gateway's mounted configuration
and check its destination and fallback. Repeat after a role override or route
change. [Hindsight role settings](../../../../submodules/daedalus-hindsight/docs/local-text-routing.md) · [Route composition](../../../../submodules/daedalus-switchyard/README.md#composing-configurations)

On December 17, 2026, a role override selected the valid automatic route.
With the blended profile and loopback peers, a `max` decision reached the
hosted target even when the request set `reasoning_effort=low`. Check both
route existence and destination. Repeat with an explicit local alias and
simulate an upstream failure. Recheck after switching profiles because the
same alias can select another provider. A routing test identifies reachable
providers. Assess data handling against the deployment's approved providers
and controls before recommending a route change.

## L046 — Inspect the passage the Agent sends from a ranked memory page

A successful Hindsight page fetch can still leave the answer outside the
model request. In a disposable notebook, the Agent retrieved the page that
contained a benchmark and a printer acceptance rule. Both fell beyond its
1,800-character excerpt. Selecting the matching Markdown section put the
measurement, its power limit, and the printer rule into their respective first
model calls. The named-project control still received its own instructions.

Check the first provider request with synthetic markers for both the applicable
passage and an unrelated one. Include a short page that mixes a general
preference and a project-specific condition. Section selection leaves that page
intact, and the model can still attach the preference to the wrong project.
[Agent memory preparation](../../../../submodules/daedalus-agent/builder/runtime/src/memory.rs)

## L047 — Budget the lookup that follows a context edit

Four individually small web reads exceeded a 32K test window on the local
Inkling route. Grouping those reads let the next request fit. A later request
still overflowed when the model reopened several full pages together. Reserve
room for continuation, bound default page reads under pressure, and keep exact
references and character offsets when the model moves on to a new lookup.
Test a fact in the middle of a document as well as one at the boundary.

Measure cache opportunity on the rendered request. Changing the advertised
tool schema can move the first differing token ahead of the evidence edit.
A suffix containing newly appended tool results also includes tokens the worker
has never seen. Compare against the prior input in the same cache scope.
[Agent context policy](../../../../submodules/daedalus-agent/docs/long-running-workflows.md#context-during-a-run) ·
[Rendered-token measurement](../../../../submodules/daedalus-dynamo/scripts/measure_context_edits.py)

## L048 — Check which tool history reaches the next chat turn

On December 1, the saved briefing contained tool results that the frontend
dropped when preparing the next turn. In a replay through the released Agent
and local high route, the model denied doing news and fantasy research. It
also denied a calendar lookup in a separate fixture. Both answers identified
the recorded tools when the prior assistant message included their names.

Compare the saved assistant turn, the queued model input and the follow-up
answer before attributing a denial to Hindsight or within-run compaction.
A tool end event establishes a result was recorded. Its name alone cannot
establish which article was read, whether the call succeeded or which claim
it supported. Recheck when chat-history projection or truncation changes.
[Chat submission](../../../../submodules/daedalus-agent/frontend/server/chat/submission.ts) ·
[Model history](../../../../submodules/daedalus-agent/frontend/server/chat/natMessages.ts)

## L049 — Read the client's key shares before calling a TLS path hybrid

On December 3, the Agent runtime and Switchyard listed `X25519MLKEM768` last
and sent a key share for X25519 alone. A session was hybrid only when the
server asked for a second hello. Five configured provider hosts did that for
an offer in the old order. Fireworks negotiated X25519 and refused a
hybrid-only offer. With the rustls `prefer-post-quantum` feature both binaries
send the hybrid share first and keep the X25519 share.

A probe from a hybrid-capable client shows what a server accepts. The session
a service gets also depends on that service's library, group order and key
shares. Capture the ClientHello of the built binary, as the wire tests in both
repositories do. Python clients use the interpreter's OpenSSL, and the
backend's 3.0 series has no ML-KEM. Recheck when a TLS library, its feature
set or a provider endpoint changes.
[Runtime manifest](../../../../submodules/daedalus-agent/builder/runtime/Cargo.toml) ·
[Gateway patch](../../../../submodules/daedalus-switchyard/patches/hybrid-key-exchange.patch)

## L050 — Verify rendered pixels through the vision model

With the sandbox’s 16 GiB virtual address limit, Playwright 1.61.1’s Chromium headless shell exited at launch on x86-64. WebKit rendered a page under the same limit and in the built Bubblewrap toolbox with a 1 GiB container memory limit. Recheck both limits when updating the browser.

For a joint test, stage a responsive canvas whose shape and color depend on the viewport. Ask the visual tool to identify the mark from the screenshot. The mobile and desktop cases passed through the built and deployed services on December 1, 2026. A second conversation could not read the first conversation’s page. [Sandbox contract](sandbox-contract.md) · [Toolbox smoke tests](../../../../submodules/daedalus-sandbox/tests/smoke_verification.py)

A successful visual review can leave a requested page in the workspace. For HTML delivery, compare the final chat content with the staged bytes, interact with the preview, and reload the conversation. A review-only request should still return the visual findings.

## L051 — Compare workers against a single agent with the same source paths

On a two-file question, one Agent could request both reads in the same model
round. Two workers on the same model also answered correctly, but paid for
separate contexts and a synthesis turn. Give both arms the same file hints,
check that the workers actually overlap, and count tokens through the final
answer. A serial worker arm isolates how much time overlap saves. Recheck this
trade-off for longer independent questions or separately provisioned models.
[Paired research evaluator](../../../../submodules/daedalus-agent/evaluation/tool-correctness/research_trial.py)

## L052 — Check the negative answer against the inspected files

A code index can return the same implementation file for several queries and
omit the README. A pinned directory read can reveal the missing source. On a
second synthetic repository, the Agent read both files and still substituted a
similarly named constant for an undocumented one. Score the exact claim as
well as its file citation and the tool receipts. Recheck after a change to the
search loop or the model route.
[Search progress](../../../../submodules/daedalus-agent/builder/runtime/src/search_progress.rs)

## L053 — Check whether the model requested the step it announced

On December 10, 2026, an interactive run ended with a short progress update
after two successful searches. Its last model call returned 41 text bytes and
zero tool calls. The Agent recorded completion. The same model-call ID showed
success at Switchyard and the local Dynamo frontend. Once a run has closed, a
new message in that conversation can resume the user's task. [Trace a stalled chat](runtime-evidence.md#trace-a-chat-that-ends-on-a-progress-update)

To reproduce it, supply a synthetic search result and a tool-free progress
sentence, then let the selected live model take the next turn. The previous
image stopped at the sentence. The release image used the returned ID to read
the record once and delivered its exact value. In tool-enabled chat, a short
English promise of immediate action can trigger one corrective model turn.
It uses the existing history, iteration budget, tool permissions and approval
rules. A second consecutive match ends the run as incomplete. Check that
streaming and buffered clients deliver the final answer once. Include a
requested first-person draft or quotation, a clarification and a blocked read.
The live LAN checks completed their dependent calls directly. The isolated
replay exercised the correction. [Agent completion tests](../../../../submodules/daedalus-agent/builder/runtime/src/agent.rs)

## L054 — Compare an image rollout with the installed Helm revision

In the December 10 Agent rollout, a client-side render at the installed
digest showed changes to Secrets and nginx configuration. A server-side
control with the saved values matched the installed manifest. Changing the
digest then affected three image fields across the backend and autonomous
worker. A release scan required updated Ubuntu packages, so the replay and
HTTP checks ran again on the image that reached those pods. Recheck the
workloads sharing the image whenever the chart changes. [Scoped Agent rollout](optimization-loop.md#verify-a-scoped-agent-image-rollout)

## L055 — Verify the creator on the signed media

Agent commit `ff310c3e` set the default Content Credentials creator to
`Icarus`. For attribution changes, compare the configured creator with
`dc:creator` in the final image's active C2PA manifest. With local signing,
the provisioning tests verified that changing the creator rotates the
credential bundle and preserves the previously signed example. The tests used
disposable credentials. To verify deployed attribution, inspect a newly signed
Chat or Create output. The container signature covers the application image.
[Content Credentials](../../../../submodules/daedalus-agent/docs/content-credentials.md) · [Creator rotation test](../../../../submodules/daedalus-agent/builder/tests/test_create_content_credentials.py)

## L056 — Check which missing fields the tool result identifies

On December 11, 2026, an Agent rejection repeated a nine-field list twice.
Two missing fields in the synthetic briefing reproduced the repetition on
Agent `c65119e5`. The local fix groups omissions by object and schema path.
Only names from the schema belong in diagnostics. Instance paths can contain
private keys. [Argument validation](../../../../submodules/daedalus-agent/builder/runtime/src/tool_contracts.rs)

Inspect the next request for the exact missing set, an independent array
bound, the original call ID and an unexecuted receipt. The paired HTTP check
kept one validated render and reduced the two-field diagnostic from 416 to
150 bytes. A scripted correction tests delivery. Measure real model repairs
separately when changing the schema or retry policy.
[Renderer regression](../../../../submodules/daedalus-agent/builder/runtime_http_check.py)

The follow-up used the same six incomplete proposals and two valid proposals
on the old and deployed images. The local model repaired all six on both.
The shorter result saved input bytes. This comparison found no change in
repair success.

## L057 — Count query slots and replacement capacity per host

On December 11, 2026, Context `ed1be46c` counted enough Ready nodes while a
Milvus query replica remained Pending. One eligible host had reserved most of
its memory for classification. It still counted toward the minimum number of
replicas per host used to calculate skew. Compare each host's allocatable
memory with all scheduled requests, then check both placement and the extra
capacity a rolling upgrade needs.

The rendered candidate fit the observed slots with two replicas on one host
and one on another. That layout can lose two replicas together. Check segment
loading, memory pressure and an Agent search after any rollout. Recalculate
when the classifier, query pool or host reservations change.
[Query capacity](../../../../submodules/daedalus-context/nim-milvus-ms/chart/README.md#query-capacity)

## L058 — Test the history setting separately from replayed content

Switchyard `cd595c79` sends `interleaved` for Fireworks `low` and `disabled`
for `instant`. The replay test had expected `disabled` for `low`. Compare the
outgoing option with the selected target, then check the actual messages
independently. Both Chat and Responses preserved tool IDs, arguments and
results while excluding the private traces on the loopback Fireworks route.
That check covers Switchyard's request, without establishing how the remote
provider interprets the option.
[History replay](../../../../submodules/daedalus-switchyard/tests/test_stream_contract.py)

## L059 — Check Milvus segment handoff during query rollouts

On December 11, 2026, two query pods were Ready and the test collection
reported Loaded while a search still referenced a retired QueryNode. The
outgoing pod had only 30 seconds to shut down. With the rollout paused,
moving the next replica's 46 sealed segments took over four minutes.
The same search succeeded during that transfer and after replacement.

Check live search and ranking alongside pod status. Before replacing a pod
that still has the shorter grace period, match its UID and address to the
coordinator's node list. Drain only the intended replica. Verify that it has
no channels or sealed segments left, then check which pod actually departed.
The new grace period applies only to pods created from the updated template.
[Milvus shutdown](https://github.com/milvus-io/milvus/blob/v2.6.11/internal/querynodev2/server.go#L374-L429) · [Query rollout settings](../../../../submodules/daedalus-context/nim-milvus-ms/chart/README.md#query-capacity)

## L060 — Check proposed access against the question

A correct answer about a described situation can hide an unnecessary lookup.
Test with working disposable services. Inspect the run's executed operations
and distinguish discovery from record access. Pair each example with a
similar question that explicitly requests a lookup, including requests that
also ask for advice.

Changing the shared instruction left six of eight cases with unnecessary
access. Hiding tools prompted repeated procedure lookups and claims of
missing access. A local Agent candidate kept the menu and returned one
round of unexecuted results before dispatch. In the paired trial, one
genuine lookup needed a new call after review and returned the right record.
Check the call ID, actual result and added round. A model can still reissue
an unnecessary call. [Tool review](../../../../submodules/daedalus-agent/docs/tool-correctness.md#enforcement)

## L061 — Follow an autonomous result through scheduler acceptance

Verified on December 13, 2026 UTC with scripted peers, Agent `6ed20868`
and local candidate image `af563ad998bc`. Repeat after changes to charter
validation or scheduler admission. Live provider recovery remains unmeasured.

A built backend returned a valid game record for calendar discovery. The
HTTP check passed and the scheduler refused the result. Exercise the worker's
commit path with the original task and assert the resulting actions. Check
ownership early enough for the model to correct the report, then recheck
identity and capacity against current state at commit.

In paired runs with scripted peers, formatting errors also hid duplicate
observations because field validation stopped the final identity check. After
any summary replacement, validate the whole report again. Pair completed
discoveries with missing evidence, duplicate identities, partial results and
an attempted write. Count actual dispatches across corrections.
[Autonomy checks](../../../../submodules/daedalus-agent/docs/autonomy.md#validation)

## L062 — Compare the operation and its receipt across runtime versions

Verified on December 13, 2026 UTC with local Agent builds based on `6ed20868`,
disposable Redis and scripted services. Repeat after changes to tool error
handling, the background task envelope or idempotency.

A scope header alone stopped background fixtures at admission. Supply the
current task with only the tool under test. Check the number of upstream
writes, the durable receipt and the result sent to both the model and the
browser. Replay the same execution. A malformed result can leave a committed
write and a recoverable tool error in a chat that ends normally.

For intentional differences, keep the retained trace and assert each
runtime's expected outcome. For example, a slow reranker produces a timeout
on the retained retriever. The native retriever returns both hits in vector
order. Both still have to make the same search and reranking requests.
[Receipt comparison](../../../../submodules/daedalus-agent/builder/migration/document_tool_receipts_check.py)
and [retrieval comparison](../../../../submodules/daedalus-agent/builder/migration/domain_retriever_http_check.py)

## L063 — Check adapter discovery at the frontend and gateway separately

Verified on December 13, 2026 UTC with the Inkling L40S TP2 recipe based on
Dynamo checkout `15f29dc` and runtime `1.8.0.dev20261125`. During the worker
replacement, the operator reported the graph ready and the LoRA loaded while
the frontend still listed zero models. The frontend later listed both IDs.
Switchyard uses that frontend directly. The shared gateway has its own
exact-name routes and catalog.

Wait for both IDs at the frontend, then test each through its actual client.
For the adapter, check the worker's active LoRA metric and complete a streamed
tool call with its result. Retest after changes to discovery, worker lifecycle
or gateway routing. [Inkling adapter operations](../../../../submodules/daedalus-dynamo/runtime/inkling-2-mini/README.md#codex-adapter-on-l40s)

## L064 — Separate prompt reuse from generation speed

For Inkling on L40S TP2 with Dynamo `1.8.0.dev20261125`, a prefix hit saves
prefill work. Each generated token still attends to the full history in the
global layers. Pair engine inter-token time by model ID, input length,
cached tokens and concurrent work. Check the worker's generated-token and
inter-token counters around the stream. A single AgentX session can run
parallel subagent requests.

When the wait is before the first event, compare consecutive Agent catalog
digests with the reported cached tokens. Inkling declares tools at the start
of the prompt. A changed catalog can invalidate a long prefix even when the
conversation only adds a short result. Recheck after changes to templates,
routing, tool exposure or cache policy.

With DSpark, vLLM counts one inter-token observation per verification
step. Divide the completed request's decode time by its output tokens
after the first. Check that the worker and client counts agree. Repeat
short scored tasks with zero cached tokens and with a warm prefix. A
warm retry can hide a cold failure.

On the L40S pair, doubling the prefill batch with two batches in flight
increased the sliding-window reservation. Check the peak KV occupancy,
preemptions and prefix hits on four independent long tool histories. One
successful 524,288-token request does not establish concurrent capacity.

[Inkling runtime](../../../../submodules/daedalus-dynamo/runtime/inkling-2-mini/README.md#l40s-lora-kernels)

## L065. Check the stories submitted to the daily renderer

On December 14, 2026, the Agent submitted the same headline and article in
the lead and a department. A replay on the deployed image from `acd7af5d`
reproduced the saved HTML byte for byte. The first rejection identified a
missing desk report. The correction changed only coverage and left the
duplicate in place.

Compare both renderer inputs before investigating the browser. The lead
counts as reporting for its desk. Return overlapping stories and coverage
errors together so the editor can fix both in one correction. Recheck
with a reworded article, a short recap from a different outlet and unrelated
reports sharing a source. The live sandbox rejected the repeated story and
accepted a corrected edition. Word overlap alone cannot identify every
paraphrase. Revisit these checks when story fields or retry limits change.
[Renderer tests](../../../../submodules/daedalus-agent/builder/tests/test_daily_summary_renderer.py)

On December 15, two submissions kept the same pending date in a sports
schedule. The HTML check returned an unfinished-token error without naming
the field. Replay the submitted objects offline before increasing retries.
Check the original field paths before the renderer rearranges departments
or removes a photo. Test schedule shorthand alongside an unfinished draft,
a source URL containing the same letters and a previously valid edition.
After unreadable tool arguments, follow the remaining count through each
correction and check both last-attempt success and text after exhaustion.
[Briefing recovery checks](../../../../submodules/daedalus-agent/builder/runtime_http_check.py)

Test research and delivery together. A supplied edition can render while a
real research turn times out. Replay a long schedule, duplicate MCP text,
an uneven first search and a stalled writer. Check the queries actually sent,
the dates retained in retrievable excerpts and the final answer. After an
established stream goes quiet, join the call ID through the router and model
server. Compare cancellations with the Agent's timer and the longest gap
between decoded events. The server can generate many tokens between argument
updates. An open connection or keepalive alone cannot show that the Agent
received those updates. Exercise both a late valid answer and a silent retry
with a tool-free fallback. Verify each successful read ran once.

Compare the next model request after a daily skill load in each preparation
mode. The model can receive the full skill text while the Agent misses the
load event that activates the dated workflow. Use two synthetic leagues,
return a bye for the first, and check for a reminder about the other.
Repeat with a one-league request and check that no reminder appears.
On a live run, count distinct scoreboard rows as well as matchup reads.
[Tool execution](../../../../submodules/daedalus-agent/builder/daedalus_runtime/service.py)

Distinguish a rejected renderer envelope at `/additionalProperties` from
an invalid edition at `/properties/edition/additionalProperties`. Test an
outer metadata field separately from a nested masthead, null lead image
and misplaced scoreboard rows. Check the original rejected call before
diagnosing an unreadable retry. The logs identify schema paths but may
omit the field name or the row values. Use synthetic rows for reproduction
and identify any assumptions. Inspect the completed document, both league
names, projections and renderer call count. Keep conflicting scores and
missing evidence as rejection controls.

For an end-to-end newspaper check through the compatibility API, omit
the optional client output cap. A limit of 6,000 tokens can truncate an
otherwise valid 28 KB edition. Check the terminal event and closing HTML
as well as the backend renderer result. Keep a separate deliberately
limited client case when testing truncation.
[Answer limits](../../../../submodules/daedalus-agent/docs/compatibility-api.md)

When a briefing gains optional sections, put them in the bundled example
and validate that example against the advertised tool schema and both HTML
gates. Replay a fictional edition through the application with private reads
excluded. Check the returned HTML for the new sections. A successful stream
can carry the text fallback. A scripted provider that supplies a correct
object cannot show whether the model put each field under the right parent.
If the backend rejects the call before dispatch, compare the schema paths
with the example the skill actually loaded.
[Edition contract tests](../../../../submodules/daedalus-agent/builder/tests/test_daily_summary_contract.py)

When a repair requires exactly one renderer call, inspect the provider's
`parallel_tool_calls` as well as its named choice. A scripted provider that
returned two valid calls when allowed exposed an avoidable text fallback.
Keep a peer that ignores the limit and another that returns a different
tool. Neither should dispatch. At the last research round, check whether
the user still gets an answer from the receipts already collected.

Count rejected proposals and executed HTML checks separately. A run can
reach the renderer once and fall back after two unreadable repairs while
validation attempts remain. Replay that order, then alternate unreadable
arguments with schema failures. Verify the last correction still sees the
draft diagnostics and that exhaustion never restarts research. For standalone
previews, check the number of workspace collections independently of the
model turns and confirm that a failed preview never republishes the file.

## L066. Verify a live browser action from the changed pixels

An offline render proves that WebKit can display a staged page. To check live
control, use a public test page whose button draws an unlabeled shape. Ask the
Agent to identify its color from the screenshot. In the December 14, 2026
check, the chat API went from reporting the browser unavailable to returning
the correct color and shape with four successful browser calls. The button
reference became invalid after the next observation. A separate conversation
could neither observe the tab nor collect its downloaded file.

Check the same path again after changes to the browser image, network policy,
tool registration or vision transport. Include HTTPS in the test. A local
fixture passed even when the worker lacked the system certificate bundle.
[Browser boundary](sandbox-contract.md#live-browser-boundary) ·
[Browser checks](../../../../submodules/daedalus-sandbox/tests/browser.test.cjs)

For a live search, compare the first observation after typing with a later
observation of the same query. A page can show the old list or a temporary
empty result before the search request starts. Wait for delayed data requests
within a time limit. A live event stream can stay open after the results
appear. Check embedded documents separately. The outer document can stay
empty while an iframe displays a working form.
Verify that a control reference opens the form and that the returned row
matches the query. A visible tab behind a dialog can still reject clicks.

For a [website sign-in](sandbox-contract.md#live-browser-boundary), check the
cookie on a protected GET after the form POST and verify an action from the
same Chat tab. An intercepted WebKit route can omit cookies in its request
headers. A local HTTPS server can check what arrived. Use disposable fields
and check that neither the model nor the saved conversation received them.
If repeated attempts show the same error, compare the preparation responses
and the latest browser result. A missing tab, an unopened popup and an
unsupported form can look identical in Chat. Check two keys on the same
form, switch origins and return to the original site.

A login popup can close before a site finishes authenticating. Hide the
test form immediately and delay the session response for several seconds.
Compare the protected result with a late rejection and a verification
prompt. A submission receipt followed by a loading page with a login
button leaves access unconfirmed. Check the worker's `site_sign_in_wait`
timing and the next browser observation before attributing the failure.

A quiet network and a visible password field leave the cause unknown.
Closing the tab at that point loses the site's explanation and makes a
second check report a missing tab. Keep that document isolated for the
owner. Test a verification step through both relays with a disposable
HTTPS site. Check access after the user returns control, including a
hide and reconnect between submission and verification.

A password mask can hide whether input reached the page. Separate the
worker's field comparison from the site's sign-in result. A visual mask,
an enabled submit button and a generic error after submission cannot
establish what value was in the field. Report only the comparison outcome
inside the encrypted view.

Read the site's autocomplete attribute when identifying login fields.
In Firefox the DOM property can be empty even when the markup specifies
`username`, `current-password` or `new-password`. Include a registration
form when testing a browser change so a new password cannot be mistaken
for a sign-in field.

A form can disappear before the identity service responds. Test a delayed
cookie change, a rejection and a code prompt after a direct POST. Leave
uncertain pages private. Verify that a code entered after a reconnect
never appears in a model request or saved turn. Check a protected action
in the new context before claiming account access.

## L067. Check that correcting a note preserves the work

Verified on December 14, 2026 UTC with isolated services, disposable Redis
and Agent images for `72bf4bea` and `e2d6fcf7`. On the earlier build a valid
revision of an overlong note omitted the game from the first draft. The worker
recorded completion and scheduled nothing. The newer build offered only the
summary field once the rest of the report passed validation. Both preparation
modes preserved the game, saved the evidence and scheduled one action.

On December 15, 2026 UTC, Agent `996f4062` still lost that action when the
first note was absent, blank or the wrong type. The revised validator kept
the findings in both preparation modes and required a valid replacement.
Test permission to correct the note separately from permission to supply
a fallback. A draft that exceeded a format limit can qualify for a fallback
on a verified read. A missing note cannot.

After changes to validation, tool menus or recovery, check an omitted observation
and a repeated format error through the [charter HTTP test](../../../../submodules/daedalus-agent/builder/migration/autonomy_http_check.py).
Inspect the scheduled actions and the number of service calls. Pair completed
reads with a duplicate observation, missing evidence and an attempted write.
A completed HTTP response alone cannot establish that a correction preserved
the user's work.

## L068. Check the tool schema and the first reasoning part separately

On December 15, 2026, Elephant selected `high` and the Fireworks Responses
endpoint rejected the Agent's single-query or batch-query tool schema. A
simple tool round trip passed. Switchyard `a9f4b67` made non-null checks and
required-only branches explicit only for Chat. Exercise the outgoing
`tools[].parameters` on Responses with the two branches and keep both
exclusions. The [gateway regression](../../../../submodules/daedalus-switchyard/tests/test_stream_contract.py)
checks both caller formats and an unaffected provider.

After the HTTP 400 was fixed, a full-catalog request still failed twice after
HTTP 200. The Agent treated a `reasoning_text` content part as a message in a
slot already occupied by a reasoning item. Replay the added and done parts
around an interleaved visible answer. The [Agent accumulator](../../../../submodules/daedalus-agent/builder/runtime/src/provider/responses.rs)
must keep reasoning private and accept the completed message. With both
fixes the same task completed on the first model call. Recheck both boundaries
when a provider changes transport or event shape.

## L069. Check the failure flag at the next model turn

On December 15, 2026 UTC, Agent `996f4062` reported a nested critic error
and unavailable memory as successful calls. The verifier ran a ninth
identical check with a limit of eight. Both memory adapters agreed on the
wrong status, so the old migration comparison passed.

Check the original tool event, the logged failure flag, the model's error
envelope and the next tool menu. Use an alias and repeat the same arguments
with fresh call IDs until the configured limit. Include a changed claim,
valid unsupported verdict and recovered recall. A cached fetch can still
lead to another critic call. For a [lost write response](../../../../submodules/daedalus-agent/builder/migration/memory_tools_check.py),
count service requests and verify that the reservation prevents replay.
Keep synthetic private diagnostics out of logs and receipts.

The [NVIDIA Docs HTTP comparison](../../../../submodules/daedalus-agent/builder/migration/nvidia_docs_http_check.py)
also passed across all four profiles when every adapter missed a nested
`result.isError`. Check a valid MCP error result separately from an HTTP or
RPC failure. An `isError` field inside the document's structured content
must leave the outer result successful.

For Sandbox, repeat a failed command with changing request IDs and elapsed
times. A native adapter counted those calls as successful and ran a third
copy with a limit of two. Keep a changed diagnostic and a successful
truncated preview as controls. The service can collect complete file bytes
after a timeout or nonzero exit. Count uploader requests in both adapters.
The [HTTP comparison](../../../../submodules/daedalus-agent/builder/migration/llm_sandbox_http_check.py)
checks the next model turn and the publication decision independently of
agreement between adapters.

## L070. Compare model inactivity with the remaining run time

On December 15, 2026 UTC, Agent `d30a9289` waited 3,600 seconds for model
activity inside a 1,800-second run. Switchyard `86f5912` classified the
request in under a second. No model event or tool call followed. Both a
direct and a routed synthetic request timed out before headers. These
observations locate the wait but cannot establish the provider's cause.

With the same binaries and a silent fixture, a 60-second inactivity timer
and one retry recovered a tool result once. Two silent attempts returned a
terminal error after about 121 seconds. [Trace the first event](runtime-evidence.md#trace-a-chat-with-no-first-model-event)
and repeat the check when a workflow, pod override, gateway deadline or
retry budget changes. A successful retry on a fixture does not establish
that a hosted service has recovered.

## L071. Check routine work with the Agent's actual task wording

An open request to explain a short Python expression selected `high` on
Switchyard `d601aa2`. Asking for one sentence and the resulting list selected
`low` through Agent `78faa08`. Exact-answer instructions can remove the route
difference an experiment was meant to measure. Keep the original request and
check the required facts in the evaluator. Include an exact-format control.

In a separate draft, the cheaper model included all the requested facts in
an email but called the clock unnecessarily. Count unexpected tools and
check for added commitments. Compare the winning score with the serving
target too. A winning `max` can fall back to `high` at the probability gate.
The [judge probe](../../../../submodules/daedalus-switchyard/scripts/test_decision_judge.py)
supports `--check-policy` for the shared rubric. Its single-message inputs
omit Agent instructions and tools. Repeat affected cases through the built
Agent and verify which model actually answered.

## L072. Test which account the worker actually serves

Agent `78faa08` kept separate Redis state for each login, but the worker
polled one account. A second login could save a valid rule that never ran.
Hold the primary request open, activate a second account and look for its
own tool receipt. Include a saved rule with no permission and an imported
rule outside the allowed list. Check the private planner's catalog before
the model call as well as the worker's decision at dispatch.

A restart can turn an interrupted action into a verification hold with no
new work to dispatch. An open Chat tab needs a notification after that
transaction commits. Test a second idle poll for duplicate notifications
and reconnect a client that missed the first one. Finally, run more checks
than the history limit and check that a weekly task still has its short
result. A retained note alone cannot support a new full-run discussion.

## L073. Check the audit before changing a memory

A retrieval probe missed a new required deadline argument and reported every
chat case unavailable while the model audit kept reading valid pages. Check
the failing stage first. Test the installed helper signature, then run a
historical question with both the page and fact paths active. Compare the
full body, the selected excerpt and a fresh Agent response before changing
source material.

Benchmark automatic recall while a large refresh uses the same reranker.
An isolated fast request can still miss the shared deadline behind one long
job. Compare evidence as well as time. A narrower candidate set can omit a
fact even when a matching page still answers the question. Keep explicit
search available for follow-up.

Use Hindsight's scoped staleness flag for each model. A project page can
stay current as unrelated observations arrive. When a full-mode page edit
queues its own refresh, follow that operation and check the resulting body
before retrying. [Memory checks](hindsight-contract.md)

## L074. Test the transition from reasoning to an answer with tools available

On December 19, 2026, short Muse answers passed direct checks without tools
and sometimes repeated their opening words through the Agent. The same
failure appeared on the Dynamo frontend with one unused tool. A replay of
the installed parsers reproduced it when a chunk contained both the last
reasoning tokens and the start of the answer. The next chunk let a second
parser emit the prefix again. An experimental Muse frontend correction
left answer text with the reasoning parser and preserved the separate path
for tool calls. Test exact text, including intended repetitions, across
these splits whenever a parser or speculative decoding setting changes.

The user rejected Muse on answer quality after these transport checks passed
and requested the previous Inkling configuration. Keep transport checks
separate from the user's quality review. Before proposing another change to
the active model, compare representative tasks against the restored baseline.

The same rollout exposed queueing that single-request tests missed.
Compare running and waiting request counts while a long Agent turn and
short requests share the worker. The first-event timeout includes time in
that queue. [Check concurrency before changing deadlines](dynamo-contract.md#verify-the-consumer-path).

## L075. Keep the graph origin separate from the controller version

On December 19, 2026, an operator upgrade from Dynamo 1.6.0 through 1.7.1
to 1.8.0 left the graph's origin at 1.6.0. A server-side dry run of an
update kept the original spec. A create with a fresh name assigned the new
origin. The [chart upgrade notes](https://github.com/ai-dynamo/dynamo/blob/v1.8.0/deploy/helm/charts/platform/README.md)
explain how origin controls probe and environment defaults. Before recreating
a graph, test both admission paths and determine whether the new defaults
justify interrupting the worker. Keep the existing graph for a controller
upgrade unless the workload requires a change.

## L076. Test the same tool receipt through routing and rendering

Stage treated the words in `Timed out: False` as a failure. Two successful
sandbox commands could raise effort. Omitting the line kept effort low but
deprived the briefing renderer of proof that execution finished in time.
Both Agent adapters now write `Within time limit: True` for timely commands
and keep `Timed out: True` for timeouts. The renderer accepts the old and
new success fields. Preserve the command's output verbatim.

Check two successful commands, two actual timeouts and a fresh task in the
same conversation. Inspect effort at the provider and run the canonical
briefing test through collection. A rendered page alone can hide a switch
to local recovery. [Sandbox checks](sandbox-contract.md)

## L077. Count form submissions at the receiving site

An Agent turn can fail after the website already received a request. In
a disposable Firefox fixture the old tool loop hit its iteration limit
after one POST. The reviewed path stopped before the POST, issued one
after approval and reported that email confirmation was still pending.
Count requests before and after the decision and check what the page
actually confirms. Verify that cancellation and a second approval add
no requests. Use the [browser checks](sandbox-contract.md#live-browser-boundary).

## L078. Test the next step after a website check

An automatic check can show a fully loaded page before its timer fires.
A short same-tab wait let Firefox reach the result without resubmitting a
form. A human check exposed a separate failure. The model offered to ask
for help in text and finished the turn without providing a control. Verify
that Chat can offer the private view from the latest browser result and
that a later navigation clears the offer. A clean tab loses results held
only in the document, so verify a click-only return separately from the
clean return after private typing. Test an ordinary search, a direct
submission and a requested preview separately. See the
[browser checks](sandbox-contract.md#live-browser-boundary).

## L079. Distinguish a preview, a saved rule and a committed outcome

Verified on 20 December 2026 with Agent `c9613e6a` and the release 74
changes. In a replay of ten synthetic streams from 16:27–16:34 UTC, the
installed frontend accepted two and the local candidate accepted ten.
Recheck when the planner, stream format or worker commit path changes.
Measure real saves and completed tasks separately.

An automation preview has no Agent run ID. Match the stateless forward to
Switchyard by correlation ID, then check the frontend's decision. A local
model returned a short introduction immediately before its JSON. Replay the
complete stream through the handler with one valid object, two decisions,
a truncated reply and a revoked capability. Verify that preview alone
leaves the store unchanged. Check the saved schedule and account activation
separately. See [L072](#l072-test-which-account-the-worker-actually-serves).

For scheduled work, compare the model's tool list after discovery with the
saved operations. Count dispatches separately from report submissions. One
backend completion corresponded to a partial result in the worker. A repeated
validation diagnostic can also describe two different drafts. Exercise both
changed and identical corrections through the [built service](../../../../submodules/daedalus-agent/builder/migration/autonomy_http_check.py).
Check the resulting queue and count writes at the receiving service.

On December 27, 2026 UTC, a run on Agent `2257ba5a` had persisted its
writes before its report failed. A malformed report closed access to the
read needed to verify those writes. Reproduce both conditions together.
In a local replay with both preparation modes, the revised runtime allowed
an authorized read after the last write, rejected another write and accepted
a fresh multiline report. Check that an empty recall or a missing grant
still prevents a success claim. Verify the saved result separately from
the excerpt in the next task's prompt.

For a display complaint, match the run's completion time to the saved public
summary. The dashboard refresh time can belong to a newer build. Replay
that summary through the public projection and the browser without running
the task again. Pair it with a report that already contains Markdown.
On December 28, 2026 UTC, Agent `fe0f23b2` rendered the Markdown control
correctly while both tabs displayed a saved single line as one paragraph.
In a local browser replay, `05d7bee2` separated the numbered findings in
the same report without changing the record. Repeat the [plain and formatted
cases](../../../../submodules/daedalus-agent/frontend/__tests__/components/autonomy/RunSummary.test.tsx)
after changes to report storage, projection or rendering. This check cannot
establish the quality of a newly generated report.

For a tool-rendered automation, check whether the worker received the
document as well as the report. On December 28, 2026, a local replay
against Agent `05d7bee2` sent the rendered HTML back to the report model.
The saved summary could not hold a full edition. Replay a validated page
larger than the report limit through the [built service](../../../../submodules/daedalus-agent/builder/migration/autonomy_http_check.py).
Check the document stored for the exact run, the inline and fullscreen
views and a rejected report. A successful renderer log or a formatted
Markdown report alone cannot prove delivery.

## L080. Check the recovery model even when effort stays constant

On 20 December 2026 the installed blended profile used high reasoning
effort for both local targets. The sandbox receipt test expected the effort
value to follow the target name. That check failed even on a successful
command that correctly stayed on `low`.

When a profile changes, replay the sequence in [L076](#l076-test-the-same-tool-receipt-through-routing-and-rendering).
Assert the served target on each call. The co-design relay substitutes public
aliases for model names, so check the upstream model and reasoning fields
with [Switchyard's mock provider](../../../../submodules/daedalus-switchyard/tests/test_stream_contract.py).
For a profile with a shared model, confirm that the native effort changes
after repeated timeouts and returns to the configured low-tier setting on a
fresh request. Compare the exact field location with the selected target's
`extra_body`. A relay alias alone establishes neither model nor effort.

## L081. Trace private browser requests through the chat proxy

Verified on 21 December 2026 UTC with Agent `cdc43913` and Sandbox
`9509daa0`. Each frame refresh and encrypted command uses the same
Website sign-in POST. The old gateway charged each one to chat starts.
In a local replay it rejected 22 of 55 requests and blocked the follow-up
chat. A separate bounded per-IP counter admitted the full sequence.

Check the rejecting nginx zone before interpreting a quiet browser log.
Replay only the timing and path with synthetic bodies. Exercise an encrypted
login through the proxy and verify a protected action, then exhaust the
chat limit independently. Recheck when the [gateway routes](../../../../submodules/daedalus-agent/helm/daedalus/templates/config-nginx.yaml)
or [private view](../../../../submodules/daedalus-agent/frontend/components/chat/PrivateBrowserView.tsx)
change. A proxy receipt cannot establish account access.

## L082. Check what survives a daily edition correction

On 21 December 2026, Agent `14f00265` returned a two-story edition after
successful RSS discovery and renderer retries. A matched replay with
public RSS results and a sparse synthetic draft reproduced the gap. Agent
`30644f34` retained ranked links through the rejected draft. The focused
request and empty batch both omitted the supplement.

After changes to [discovery](../../../../submodules/daedalus-agent/builder/runtime/src/briefing.rs)
or [rendering](../../../../submodules/daedalus-agent/skills/daily-summary/scripts/render_daybook.py),
check the final HTML. Compare publisher links and dates with the returned
entries, count verified stories separately and repeat with an already
cited URL. A successful search alone establishes neither publication nor
article verification.

## L083. Check which attention kernels compile after readiness

Verified on 22 December 2026 UTC with Inkling-2-Mini on two L40S GPUs,
Dynamo source `4a045af31e94`, worker image `sha256:4c4c9f00ead8…` and
[attention patch](../../../../submodules/daedalus-dynamo/charts/dynamo-model/files/inkling-l40s-tp2.patch)
`5493f30f89aa`. Before the alignment change, Triton specialized on the
alignment of sequence lengths, token counts and output strides. The
worker compiled 17 more attention variants after readiness. All 17
matched binaries compiled at startup. Removing those specializations
preserved instruction bytes and outputs in 380 synthetic comparisons
on both GPUs.

After a fresh rollout, send an unaligned prompt through the Dynamo
frontend and time its first token. Repeat with the same cache hit count.
Check which kernels compiled during each request. A warm timing can hide
a delay on the Agent’s first request. Repeat the instruction and output
checks after a compiler, worker image, layout or GPU change. The result
applies to the tested arguments and shapes only.

## L084. Verify the release binary on a warm Cargo cache

On 26 December 2026 UTC, an Agent candidate based on `30644f34` passed
the Rust suite but its image lost the report correction between two
scheduled runs. The release binary lacked the new event. Cleaning the
default Cargo profile left a previously compiled release package in the
shared build cache. Cleaning the runtime package in both profiles before
rebuilding restored the event while retaining the cached dependencies.

After a [build](../../../../submodules/daedalus-agent/builder/Dockerfile)
or Cargo cache change, exercise the
[scheduled workflow](../../../../submodules/daedalus-agent/builder/migration/autonomy_http_check.py)
on the actual image. Check the saved correction and the next model request
for both preparation paths. A clean report should remove the reminder
from the following request. Verify that control before interpreting a
successful run as evidence of a working correction loop.

## L085. Check for a missing model behind a reachable frontend

At 15:31 UTC on December 26, 2026, a blended automatic request selected
`low` while the Dynamo worker was registering. The frontend returned 404
on generation. Switchyard `71e11a7` stopped there. Agent `f21620e3` received
no stream event and showed the same interruption as a generic run failure.
Check the gateway status and first event before diagnosing a broken stream.

Verified locally with the [boundary check](../scripts/check_effort_boundary.py).
With the local client opted into 404 fallback, both the initial request and
the next turn after a tool result reached `high`. The tool ran once. Check
the pinned alias, missing response state and an unconfigured client separately.
Use distinct synthetic response IDs across calls. Reusing a fixture ID can
trigger a state ownership error even when the second provider accepted the
request. The release binary from Switchyard `ce9a553` also completed a
synthetic request on the hosted model after an isolated 404. The production
worker stayed online. Repeat after changes to discovery, routing or stored
responses.

## L086. Follow an approved MCP call through execution

An Agent run can finish successfully when it hands a pending approval to
chat. Check the frontend decision and result for the same operation and
argument digest. The execution endpoint can return HTTP 422 for a tool
error even when GitHub returned 403. Tool discovery and successful reads
do not establish write access to the destination.

Check the remote state before considering another attempt. Keep one-use
approvals spent. Exercise the failure with an isolated peer returning an
MCP error and a separate lost-response case. Confirm that both execution
paths show safe guidance for a recognized denial, keep an unknown outcome
uncertain and send no second write on a status read. Keep private arguments
and raw error bodies out of logs and test fixtures.

For a multi-step GitHub task, check that delivery led to a new chat job
in the same conversation. The approving tab may receive the saved message
over WebSocket before the HTTP decision returns. Test both delivery orders,
a delayed save and a reload. Each saved result should lead to at most one
new job. Confirm that the next write waits for its own approval.

## L087. Verify Create from submission through download

Count requests at the image provider as well as the browser. A simulated
503 in the Agent image client produced three SDK attempts per generate or
edit call with the library defaults. Check both JSON and streaming modes.
Drop the browser acknowledgment separately and recover the original job
by submission ID. Verify another account cannot read it.

The optional brief and the image stream have different completion events.
The Python image API can name `completed` in the SSE envelope alone. Replay
that event and a stream cut off after a preview. Race Stop against the
final write in both orders and compare the terminal job with History.
Verify transparency on a cached preview and compare downloaded bytes with
the stored original. Use the Agent's
[job tests](../../../../submodules/daedalus-agent/frontend/__tests__/pages/api/images/jobs.test.ts)
and [browser checks](../../../../submodules/daedalus-agent/frontend/e2e/tests/create-rendering.spec.ts).

## L088. Check the build host as well as the worker

**Verified** during Sandbox qualification on 2026-12-29, 16:45–16:53 UTC
(parent `0aa96f69365c`, Sandbox base `245d86cf409e`). Kubernetes reported
ephemeral-storage evictions on a serving node hosting a test image build.
The disposable workloads ran on a different node. The build overlapped the
evictions, but its share of concurrent writes is unknown. Replacement pods
changed endpoint addresses while Service ports and release revisions held.
Verify recovery through authenticated and anonymous LAN requests.

Use the [storage check](optimization-loop.md#check-storage-before-building-images)
before building or importing images. Reassess whenever the builder, mount
layout, cache policy, eviction thresholds or image stages change. A dedicated
builder still leaves image pulls and unpacking on the destination workers.

## L089. Measure model attempts and Sandbox launches separately

**Verified** in the OpenShell host logs and local paired replays on
2026-12-30 (Agent base `d48c2acde0e8`, Sandbox base `9ed3998583bb`).
The host logs `worker_model_call` where the local loop logs
`model_call_started`. Join either event to Switchyard by its own correlation
ID. The [summary tests](../scripts/test_summarize_runs.py) cover ambiguous
IDs across both paths. A gateway status alone gives no completion time.

One briefing tool receipt can cover several v1 commands, each with its
own isolated runtime. Count the actual execute requests and check both
validation results and the delivered bytes. For startup changes, compare
admission to the first model request and to completed delivery. Moving
worker launch earlier changes which work overlaps that interval.

## L090. Separate per-turn isolation from discovery and inference

**Verified** during the 2026-12-30 02:45–03:15 UTC trials with Agent
`98e543889616`, site values `04903a33901d`, Switchyard `bfd85c982` and
Sandbox `bf0b92579`. In a synthetic text-only run with the isolated loop,
the first model call waited for the broker. The final event waited for
deletion. The local loop removed both waits. Generated code still had its
own confirmed command teardown. Changing where model replies are processed
changes the isolation boundary. Confirm the intended mode before tuning it.

For a new user, compare preparation with and without a ready tool catalogue.
In Agent `f60a25fa965a`, the `mcp_tests::readiness_` cases cover borrowing
only the initial definitions of a deferred, shared-key service. Test the
first actual tool call as well. A caller still opens a separate session and
validates the current schema. Recheck the result if authentication, discovery,
readiness or worker lifetime changes. Provider queueing and prefix reuse can
change completion time independently of either optimization.

## L091. Change only the gateway target to verify ownership

**Verified on loopback** on 2026-12-31 with the built Agent, Switchyard
and synthetic providers. An old scheduled-model override could send a run to
a different endpoint. A tool result or completed response could also supply
selection metadata. Keep the authenticated workload identity stable. Change
its destination in Switchyard alone and verify both the first upstream call
and a tool continuation. Repeat with a stale endpoint, a user profile and
a conflicting response model. Only a successful gateway selection header
can supply the previous target on an automatic continuation.

For protected memory operations, check the resolved provider and simulate
a missing local model. An automatic route may send the same data to a
hosted fallback. A low reasoning setting provides no locality guarantee.
Upgrade gateway replicas before callers and retain the names until the
last dependent worker exits.

## L092. Distinguish an open stream from a silent start

**Verified on 2026-12-31, 16:58–17:18 UTC** with the Inkling L40S TP2
recipe, Switchyard `8c89d1a` and Agent `b6cb583` followed by `565da07`.
A synthetic Inkling Responses call sent two opening events
and then no data for over 68 seconds. The terminal usage reported private
reasoning tokens. The direct frontend and the blended Switchyard profile
also produced matching event sequences in a shorter capped test.

With an isolated model peer delaying a known answer by the same long gap
after successful reads, the old Agent discarded two attempts at 60 seconds.
A bounded allowance after opening let the answer finish once. A separate
test with no opening event still hit the ordinary limit. Preserve that
[silent-start control](#l070-compare-model-inactivity-with-the-remaining-run-time).
Check token budgets separately. More time cannot turn a provider's explicit
`response.incomplete` into a completed answer. Repeat the comparison after
a provider, parser, wire format or inactivity policy change.

## L093. Check the next GPU container before replacing a single worker

**Verified on 2027-01-01** during an Inkling L40S rollout. The previous
worker still served requests while the loaded NVIDIA kernel module and
the host libraries belonged to different driver revisions. The replacement
could not mount the persistence socket listed in the device specification.

Before releasing the only GPU worker, compare host and container
`nvidia-smi`, the loaded module, installed driver and generated CDI mount
sources. Check the persistence socket when the specification includes it.
Inventory other GPU users before any driver recovery. Verify device
discovery, allocation, monitoring and a real model request after recovery.
When the serving name stays fixed, also verify the artifact digest and load
event on each rank. The model list alone cannot identify the new weights.

## L094. Trace generated files to a reader before removing them

**Verified offline on 2027-01-01** at Agent `fac0452c` and Sandbox
`bf0b9257`. The Agent's embedding exporter wrote two files named
`embeddings.json`. Cargo's dependency files showed that Rust read the
fixture under `tests/fixtures`. The schema under `resources` had only a
writer. Removing that output left the full fixture byte-identical when
both exports used the same clock for the gzip header.

Compare full paths in the build and test inputs, then check scripts that
load files at runtime. Knip missed the image recovery test's esbuild entry
point, and the Sandbox Dockerfile calls `install_commands` from inline
Python. Check tracked symlinks separately. Four Agent package links to
retired configuration directories still shipped in the backend image
because Docker copied the whole package. Verify both the checkout and
the built image when packaging changes.

For a generated orphan, remove the write step and rerun the exporter in
an empty output directory so stale files cannot mask a missing input.

## L095. Check deferred writes against the original consent window

Exercise the time between finalizing a turn and first picking it up. A
worker can encounter a valid grant issued after the turn was completed.
Use the finalization time from the trusted journal and reject older turns.
Then revoke and reissue an equivalent grant between proposal and dispatch,
and again before receipt recovery. A matching rule name alone must never
restore a previous grant. Check the actual outbound count and saved ticket
under concurrent claims and after restart.

## Q002: open findings and decisions

These questions began with the November 10 source review. Treat the counts and
timeout examples below as observations from that review and its follow-ups.
Recheck them against the selected configuration before starting a trial. On
November 9 the user confirmed that Switchyard's `extra_headers` owns provider
affinity and that a deployment-wide `GLOBAL_SESSION_ID` is intentional. The
Agent's `x-switchyard-session-id` remains a cleanup candidate.

- **Model path.** Measure gateway and Agent retry counts together before choosing
  per-client `max_retries` and `timeout_ms` (L019). The Agent has a model idle
  timer and a whole-run deadline. Switchyard checks its own process at
  `/health`. Check the separately deployed decision service with a new automatic
  task. The December 15 source profiles at Switchyard `4f6b4b0b` include
  `config/decision/elephant.toml` with model discovery and a 15-second
  deadline. A failed decision selects `default_target`. Compare the mounted
  routes with the explicitly selected source before attributing latency.
- **Sandbox.** One execution per pod plus ClientIP affinity gives the single
  backend one slot; a busy 429 is returned to the model unretried although
  nothing ran. Up to 1 MiB of stdout/stderr enters model history uncapped. The
  tool description lists curl URL tests although the network is isolated,
  understates the `command` grammar and never mentions the 13 check/lint
  wrappers; the agent's tool-config rules require paired model behavior before
  changing it. Reserved environment names differ (agent 20 names and 2 prefixes,
  server 41 and 10) and are not advertised. An abandoned execution holds its
  slot until timeout. Exploration results are base64 and polled per model turn.
- **Sandbox timeout follow-up, December 15, 2026 UTC.** On Agent `996f4062`
  the model followed the advertised 120-second maximum and hit the Agent's
  60-second cap before execution. The local fix reports the lower of the two
  in both adapters. [Replay discovery followed by execution](sandbox-contract.md)
  with both limit orderings. The service still reports its own maximum.
- **Context.** No working relevance floor: `distance_cutoff` assumes L2 and is a
  no-op on the COSINE curated collections, and the schema forbids negative
  thresholds although reranker scores are raw logits; needs calibration. The
  k8s MCP auto-approval list names 18 operations the default server never
  registers (latent), and `devopsAgent` advertises 300 to 900 s against the
  agent's 120 s group timeout. Calls to one MCP server run serially after a
  connect turn unless their tool is policy-marked `read_only` (L031; the bound
  is 16 unless the group states less). Kubernetes reads are not marked
  `read_only`, so they stay serial. Curated searches inherit Strong consistency (measure first). An
  empty reranker key falls back to `NVIDIA_API_KEY` as the bearer token.
- **Deployment.** The default agent chart has no egress to Switchyard, the v1
  sandbox or Hindsight (the site overlay adds them), and agent readiness does
  not check the model endpoint. Three owners hard-code the agent's namespace
  and release. Context topology changes do not reach the agent chart's policy
  values. Image prompt assistance is disabled when the gateway key is empty.
- **Next checks:** run the agent's image-level `make runtime` check on these
  changes; replay a curl request, a shell-syntax request and a lint request
  through the sandbox tool before editing its description; measure overlapping
  sandbox calls for 429s; read one live curated result for the `source` keys.
