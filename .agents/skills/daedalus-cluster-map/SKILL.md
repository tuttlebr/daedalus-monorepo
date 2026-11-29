---
name: daedalus-cluster-map
description: Maintain the evidence-backed Mermaid map of Daedalus on Kubernetes. Use for deployed architecture questions, topology refreshes, or changes to a service boundary, backing platform or compute path.
---

# Daedalus cluster map

Maintain [the deployed architecture](../../../docs/cluster-architecture.md) in place. It is the shared record for the reference cluster. The README describes the portable system. Use stable role names and separate views when a single graph obscures the request path.

## Discover from both ends

Start from the map's evidence and open questions. Search the current checkouts for the consumer binding, chart, recipe or operator that explains the connection. Follow the corresponding live workload to its backends and dependencies. On a full refresh, also discover namespaces, workload kinds and shared controllers afresh so newly installed platforms can enter the map. Narrow subsequent reads to workloads that serve, manage, store, schedule or observe Daedalus. A targeted change only needs its affected paths and consumers.

- Follow the owner's cluster-access instructions, including Context's environment guard for Context operations. Compare the active context to an independently approved literal and pin that context on every read. Describe cluster purpose and namespace boundaries using public role names. Keep kubeconfig identities private.
- For an initial workload and Service inventory, run `EXPECTED_CONTEXT=<approved-context> bash .agents/skills/daedalus-cluster-map/scripts/namespace_inventory.sh <namespace>` from the root after owner setup. Follow selectors to EndpointSlices, Gateway routes to resolved backend Services, controller ownership to pods, and mounted claims to their storage classes. For periodic writes, trace the CronJob’s Job template to its worker command and writable volume. A continuously running monitor may only read the resulting state. API discovery can reveal custom workload kinds the inventory omits.
- Match a caller's effective configuration to its destination. Presence, a policy allowance, a chart default and successful traffic establish different facts. Distinguish configured routes from sampled traffic and shared infrastructure from active dependencies. Discover named platforms from evidence. For unfamiliar technology, consult upstream documentation using only public project names and versions. Use upstream documentation to explain a capability and local evidence to establish its use here.
- For compute, distinguish available hardware, a workload's allocation, its selected runtime/build and observed kernel dispatch. Tie build-specific claims to the deployed image and recipe. Inspect controller and device-resource fields before attributing scheduling or acceleration to an installed operator.
- Include the root repository's bounded application log check for runtime corroboration. Pin namespace, workload/container, time, tail, byte limit and request timeout. Reduce the stream locally to known event types or counts before display. Keep payloads, environment dumps, Secret objects, raw manifests, logs, internal endpoints and identities out of tool output, external searches and tracked files. Use local field projection or in-memory comparisons when a binding contains private values.

## Reconcile and learn

For each changed relationship record what connects, why it matters to the system, and how to recheck it using a stable source path or Kubernetes kind/field. Keep design rationale only when supported. Update nodes, labels and edges together. Distinguish live configuration, source-declared behavior and gaps in the diagram or its adjacent legend. A verified replacement or removal retires the old claim. Failed reads, missing checkouts and quiet logs leave the last verified scope intact with its prior date and a focused gap. Keep other scopes moving.

Use the map's evidence notes as working memory. When a search resolves an ambiguity, replace the question with the discriminating check. When an old inference fails, correct it and retain the evidence that would catch it next time. Change this workflow only for a demonstrated reusable discovery improvement. Keep the map stable on equivalent observations, including pod churn. Record verification dates per changed scope when coverage differs.

Render the changed Mermaid blocks locally and check their labels and arrows against the evidence. Review the complete diff for private values, including links and Mermaid comments. Report material changes and the remaining uncertainty. Refresh as part of architecture-changing work or on invocation. The maintenance operation writes the shared documentation locally and uses read-only cluster access.
