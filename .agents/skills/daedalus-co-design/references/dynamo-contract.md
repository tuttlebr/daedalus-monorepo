# Local model serving

Start with the selected Switchyard `routes_*.toml` and its included client
and target. Follow the effective base URL and wire format. A local client can
use Dynamo's shared inference gateway or the selected release's frontend
Service directly. A hosted answering provider has its own serving stack. Check
the decision service destination separately when investigating classification.
[Switchyard configuration](../../../../submodules/daedalus-switchyard/README.md#provider-configurations) · [Dynamo deployment layout](../../../../submodules/daedalus-dynamo/README.md)

## Match a destination to a recipe

Use `make models` inside `submodules/daedalus-dynamo`. Match the served model
ID, Service, release, namespace and hardware to a concrete values file. The
same model can have several recipes and an existing Service name can outlive a
change in GPU layout. Select that recipe explicitly. Read its release metadata
with `python3 scripts/model_values.py get "$recipe" recipe` and effective Helm
values with `python3 scripts/model_values.py resolve "$recipe"`. Mappings
merge and lists replace across `extends`. Compare with the deployed graph,
worker image, engine, tokenizer/template, tool and reasoning parsers, context
limit and KV allocation as applicable. [Recipe guide](../../../../submodules/daedalus-dynamo/docs/model-recipes.md)

## Verify the consumer path

- For [operator upgrades](../../../../submodules/daedalus-dynamo/README.md#upgrade-the-dynamo-operator),
  distinguish the running controller, the graph's operator origin and the
  images selected by the serving recipe. Compare graph and pod identities,
  adapter readiness and the caller's model discovery before and after.
  [Existing and new graphs can inherit different defaults](learning.md#l075-keep-the-graph-origin-separate-from-the-controller-version)
- `make check-recipe "$recipe"` lints and renders the selected recipe locally.
  For a shared chart or layer, include another affected recipe. Trace generated
  settings to their source and check pinned release compatibility before
  changing recipes or deployment defaults.
- Before restarting a single GPU worker, [check the host driver and CDI
  mounts](learning.md#l093-check-the-next-gpu-container-before-replacing-a-single-worker).
  For a checkpoint swap under the same serving name, match the loaded file
  and digest to the recipe on top of verifying public discovery.
- For an authorized probe, compare a synthetic completion at the serving
  frontend, through the selected Switchyard alias, and through the affected
  Agent consumer. Include the tool result and next model turn for a tool task.
  Track first useful output, finish/error events and final content. Compare
  like-sized requests on the same worker pool for latency and cache claims.
  A gateway-routed model can also use the [Responses smoke check](../../../../submodules/daedalus-dynamo/scripts/smoke-test-responses.py)
  with its exact advertised ID. A direct-only model may have no shared
  catalog entry.
- If several callers share a worker, compare the old and new admission limits.
  An Agent inactivity timeout can include time waiting for a slot. Correlate
  the first model event with the worker's running and waiting request counts
  before changing a timeout. Replay a long conversation alongside distinct
  short requests and check every answer. Serving the right context length
  and completing sequential tool checks leave concurrency untested.
- Test a short exact answer with an unused tool available. If the first
  words repeat, compare the frontend and Switchyard streams and replay the
  parser with a chunk spanning the end of reasoning and start of the answer.
  Keep intentional repetitions as a control. [Parser replay findings](learning.md#l074-test-the-transition-from-reasoning-to-an-answer-with-tools-available)
- Collect only the serving release's frontend and relevant worker logs in
  its actual namespace, usually `daedalus-dynamo`. Join a propagated request
  ID through Switchyard and the serving frontend where available. Preserve
  public HTTP/TLS NodePorts 32360/32359, the internal gateway Service on 8000,
  and existing direct consumers on any authorized rollout. Verify affected
  LAN paths from a non-node client. [Runtime capture](runtime-evidence.md) · [Owner instructions](../../../../submodules/daedalus-dynamo/AGENTS.md)
