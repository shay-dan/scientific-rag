# Scientific RAG architecture roadmap

12 December 2026 · owner-confirmed release scope following acceptance of research
closeout `4af5d761`.

[Architecture specification](architecture-specification.md) ·
[Scientific decision log](scientific-decision-log.md) ·
[Evidence matrix](evidence-matrix-2026-12-12.md) · [V1 integration plan](v1-integration-plan.md) ·
[Engineering roadmap](../roadmap.md).

[A2.1 Option D and A2.2 Revised Option D](architecture-specification.md#stage-a2--formally-approved-scientific-discovery)
define identity-aware discovery and capability-based routing. External discovery remains
the default for new investigations. Use the shared plan for deterministic execution,
with a pluggable source registry, bounded concurrency and explicit latency constraints.
A2.3 and later architecture decisions remain paused.

| Release | Approved scope | Dependencies and measurement |
|---|---|---|
| V1 | Retain PubMed and arXiv. Prioritize one complete integrated pipeline through planning, discovery, screening, retrieval, context construction, synthesis, verification and persistence. | Check objective lineage and API, lease and cache behavior. The proposed first slice uses one opt-in Standard route and preserves the production control. Measure quality, cost and latency. |
| V1.1 | Add one multidisciplinary discovery source, metadata enrichment and bounded citation-graph traversal. Use PostgreSQL as the sole store for citation relationships. Apply beam-style pruning, cycle prevention, objective relevance and resource limits. Maximum traversal depth depends on mode and reaches 3–4 hops in broader investigations. | Establish stable edition identity and preserve edge direction and provenance. Bound depth, fan-out, time and acquisition cost. Compare incremental relevant evidence with V1 under matched budgets. |
| V2 | Add further sources, advanced retrieval, richer graph ranking, objective experts, adaptive reasoning and other experimentally justified optimizations. | Use reviewed tasks and measure quality, cost and latency for each proposed optimization. Promote candidates when the supporting experiments justify them. |

## Latency and resource budgets

| Mode | Provisional end-to-end engineering target | Existing outer request limit | Existing plan steps / retrieval docs / context docs |
|---|---:|---:|---:|
| Fast | 15–30 seconds | 600 seconds | 1 / 4 / 5 |
| Standard | 45–90 seconds | 600 seconds | 2 / 6 / 8 |
| Deep | 2–5 minutes | 900 seconds | 4 / 10 / 14 |

The ranges are provisional engineering objectives. Validated acceptance thresholds
remain open. Existing outer request limits are runtime safeguards. Existing defaults
also include 90 seconds for provider requests, a 120-second semantic verification
stage cap on the research service path, a 150-second mining source timeout, and a
90-second targeted PubMed fetch timeout, subject to the active budget and cancellation.

Measure cold and warm median and P95 end-to-end latency by mode, from request
admission to persisted completion. Record queue delay, stage timing and the critical path
through concurrent work. Track provider pacing, retries, timeouts and fallback separately.
Stratify cache hits and source-degraded runs. Protect synthesis and verification reserves
before admitting optional discovery, refinement or traversal. Stop optional work when the
remaining budget is needed for those stages.

For V1.1, budget traversal against remaining mode-specific time, requests and spend.
Compare the same budgets with and without traversal. For V2, any parallel specialist
execution must bound aggregate cost and concurrency and report wall-clock critical-path
time separately from summed provider time.

The [experiment registry](experiment-registry.md) records reproduction and evidence
limits. The release scope and latency objectives are recorded for planning. Runtime stages
and paid work require their own authorization.

## Research handoffs after the Standard review

Grounding and paragraph-context proposals remain independently reviewable
research candidates. The [evidence matrix](evidence-matrix-2026-12-12.md)
records their offline results and limits. The [integration plan](v1-integration-plan.md#completed-research-handoffs--13-december-2026)
records separate controls, dependencies and rollback considerations.
