---
name: daedalus-cluster-map
description: Maintain the evidence-backed Mermaid map of Daedalus on Kubernetes. Use for deployed architecture questions, topology refreshes, or changes to a service boundary, backing platform or compute path.
---

# Daedalus cluster map

Maintain [the deployed architecture](../../../docs/cluster-architecture.md) in place. It is the shared record for the reference cluster. The README describes the portable system. Use stable role names and separate views when a single graph obscures the request path.

## Discover from both ends

Start with the paths and source links in the existing map. Search the current checkouts for the consumer binding, chart, recipe or operator that explains the connection. Follow the corresponding live workload to its backends and dependencies. On a full refresh, also discover namespaces, workload kinds and shared controllers afresh so newly installed platforms can enter the map. Narrow subsequent reads to workloads that serve, manage, store, schedule or observe Daedalus. A targeted change only needs its affected paths and consumers.

- Follow the owner's cluster-access instructions, including Context's environment guard for Context operations. Compare the active context to an independently approved literal and pin that context on every read. Describe cluster purpose and namespace boundaries using public role names. Keep kubeconfig identities private.
- For an initial workload and Service inventory, run `EXPECTED_CONTEXT=<approved-context> bash .agents/skills/daedalus-cluster-map/scripts/namespace_inventory.sh <namespace>` from the root after owner setup. Follow selectors to EndpointSlices, Gateway routes to resolved backend Services, controller ownership to pods, and mounted claims to their storage classes. For periodic writes, trace the CronJob's Job template to its worker command and writable volume. A continuously running monitor may only read the resulting state. API discovery can reveal custom workload kinds the inventory omits.
- Match a caller's effective configuration to its destination. Presence, a policy allowance, a chart default and successful traffic establish different facts. Distinguish configured routes from sampled traffic and shared infrastructure from active dependencies. Discover named platforms from evidence. For unfamiliar technology, consult upstream documentation using only public project names and versions. Use upstream documentation to explain a capability and local evidence to establish its use here.
- For compute, distinguish available hardware, a workload's allocation, its selected runtime/build and observed kernel dispatch. Tie build-specific claims to the deployed image and recipe. Inspect controller and device-resource fields before attributing scheduling or acceleration to an installed operator.
- Include the root repository's bounded application log check for runtime corroboration. Pin namespace, workload/container, time, tail, byte limit and request timeout. Reduce the stream locally to known event types or counts before display. Keep payloads, environment dumps, Secret objects, raw manifests, logs, internal endpoints and identities out of tool output, external searches and tracked files. Use local field projection or in-memory comparisons when a binding contains private values.

## Maintain the published map

Write for the developer tracing a request, changing a service or debugging a failure. Name the caller, the destination and what crosses the connection. Explain design choices that affect operation, such as which service owns a file or why two routes reach the same model. Link to the owning chart, recipe or implementation where it helps readers make a change.

Use log samples, readiness and scrape results to check the architecture privately. Omit sample counts, successful checks, evidence summaries and accounts of the discovery process from the map. Describe optional or source-only wiring in those terms. If access fails, preserve the last supported topology and mention any material uncertainty in the run response. A failed read cannot establish removal.

Update the affected nodes, labels and prose together. Keep the map unchanged when only pod identities, counters or readiness change. If a recurring discovery mistake led to a wrong edge, fix the check in this skill. Render changed Mermaid blocks locally and review the diff for private values. The refresh uses read-only cluster access and writes documentation in the parent repository.
