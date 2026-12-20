---
name: daedalus-cluster-map
description: Trace deployed Daedalus service, platform and compute paths on Kubernetes and maintain the Mermaid map.
---

# Daedalus cluster map

Update [deployed architecture](../../../docs/cluster-architecture.md) in place.
Keep portable guidance in the README. Trace affected callers and destinations
from source bindings to live workloads and back. For full refreshes rediscover
namespaces, controllers, custom resources and shared platforms.

## Verify read-only

Export Context's `.env` and set an independently approved literal
`EXPECTED_CONTEXT`. Check the active context and pin context, namespace and
timeout. From the parent run
`bash .agents/skills/daedalus-cluster-map/scripts/namespace_inventory.sh <namespace>`
with that variable exported. Follow Service selectors to EndpointSlices,
Gateway routes to backends, controller owners to pods and claims to storage.
Trace scheduled writes to job commands and writable mounts. Distinguish
monitors reading that state.

Match effective caller settings to destinations. Separate installed, allowed,
configured and observed paths. Distinguish hardware availability, allocation,
selected build and observed kernel dispatch. Check controller ownership,
device requests, image and recipe before attributing scheduling or acceleration.
Use public upstream docs for capabilities and local evidence for actual use.

Corroborate with `daedalus` application logs bounded by workload, container,
time, lines, bytes and timeout. Project only known events or counts locally.
Keep private endpoints, identities, raw manifests, payloads, secrets and logs
out of output, searches and tracked files.

## Publish

Name the caller, destination, exchanged data and operational owner. Use stable
role names, separate crowded views and link to the chart, recipe or code.
Label optional and source-only wiring. Preserve last supported topology on
failed reads and report uncertainty separately. Skip transient health,
counters and sample results. Update related labels, nodes and prose together.
Render changed diagrams locally and check the diff for private values.
Correct recurring discovery mistakes at their source.
