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

- `make check-recipe "$recipe"` lints and renders the selected recipe locally.
  For a shared chart or layer, include another affected recipe. Use the
  [maintainer workflow](../../../../submodules/daedalus-dynamo/skills/daedalus-dynamo-maintainer/SKILL.md)
  for recipe changes, deployment maintenance or upstream updates.
- For an authorized probe, compare a synthetic completion at the serving
  frontend, through the selected Switchyard alias, and through the affected
  Agent consumer. Include the tool result and next model turn for a tool task.
  Track first useful output, finish/error events and final content. Compare
  like-sized requests on the same worker pool for latency and cache claims.
  A gateway-routed model can also use the [Responses smoke check](../../../../submodules/daedalus-dynamo/scripts/smoke-test-responses.py)
  with its exact advertised ID. A direct-only model may have no shared
  catalog entry.
- Collect only the serving release's frontend and relevant worker logs in
  its actual namespace, usually `daedalus-dynamo`. Join a propagated request
  ID through Switchyard and the serving frontend where available. Preserve
  public HTTP/TLS NodePorts 32360/32359, the internal gateway Service on 8000,
  and existing direct consumers on any authorized rollout. Verify affected
  LAN paths from a non-node client. [Runtime capture](runtime-evidence.md) · [Owner instructions](../../../../submodules/daedalus-dynamo/AGENTS.md)
