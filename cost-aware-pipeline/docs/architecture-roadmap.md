# Scientific RAG architecture roadmap

This roadmap records the release scope of architectural decisions and the
evidence needed to move from research to delivery. The
[architecture specification](../evaluation/shared-planning-contract-2026-12-12/architecture.md)
retains the detailed Stage 0 and Stage A1 decision contracts. The
[engineering roadmap](../../docs/roadmap.md) tracks implementation stages.

The owner’s written instruction is the source for the entries below. The
separately referenced roadmap file is pending reconciliation. The definitions
of the two approved A2 options and any additional release scope remain open
in this document until that source is available.

## Approved direction

- A2.1 — Option D approved.
- A2.2 — Revised Option D approved.
- Quality, cost, and latency are first-class architectural constraints.
- Bounded, pruned citation-graph traversal is a V1.1 priority. Store citation
  relationships in PostgreSQL without separate graph infrastructure.
- The primary implementation goal is a complete, measurable end-to-end V1
  pipeline. Optional research and optimization can proceed independently.

## Delivery roadmap

| Release | Scope recorded in the owner instruction | Dependencies and validation |
| --- | --- | --- |
| V1 | Complete one measurable end-to-end pipeline. | Demonstrate that planning, evidence acquisition, synthesis, and verification consistently consume the shared plan. Report scientific quality, realized costs, and end-to-end latency. |
| V1.1 | Prioritize bounded, pruned citation-graph traversal backed by PostgreSQL relationships. | Requires traceable paper identities and citation edges. Evaluate incremental useful evidence, additional cost and latency, and behavior under traversal limits. |
| V2 | Further release scope awaits reconciliation with the supplied roadmap. | Dependencies and evidence will be recorded when the scope is confirmed. |

## Provisional configurations

The A1.4 initial and total objective ceilings remain Fast 2/3, Standard 4/6,
and Deep 6/10. Exact mode budgets, latency targets, timeouts, concurrency,
traversal depth, fan-out, pruning thresholds, and tuning are open.
The [planning prototype and compatibility report](../evaluation/shared-planning-contract-2026-12-12/README.md)
provides structural evidence. It leaves end-to-end scientific quality and
production performance open.

## Required fields for future architectural decisions

| Field | Record |
| --- | --- |
| Release scope | Target V1, V1.1, V2, or deferred, and the capability delivered. |
| Dependencies | Required decisions, interfaces, data, or rollout gates. |
| Unresolved questions | Open choices and the evidence required to settle them. |
| Supporting experimental evidence | Study and artifact references, compared conditions, results, and limits. Mark any evidence gap explicitly. |

Distinguish approved requirements from provisional configurations and
proposed experiments. Architectural approval alone does not authorize
runtime implementation or rollout.
