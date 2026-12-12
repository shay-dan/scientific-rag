# Adversarial review of the Standard shared-plan slice

12 December 2026. Reviewed `312d508b05d35374cc7262c76aba12fd62386df5`
on `agent/v1-standard-shared-plan`. The corrected runtime is
`1273045bcd6b21949ec6da6976e21db511df5cbd`. The candidate is disabled by
default. The production path remains the control. A2.3 onward stays paused.

## Findings matrix

| Severity | Reproduction and root cause | Affected modules | Implemented correction and regression coverage | Remaining limitation |
|---|---|---|---|---|
| High | Removing or changing the candidate marker to legacy allowed a candidate job with a candidate version to run through legacy. Removing both variant and version also ran through legacy. The worker inferred legacy from absence without checking the surviving namespace or a generation stamp. | `app/services.py`, queue and worker intent | Server-owned queue contract, candidate/legacy namespace checks, required mode/question/cache consistency, and validation within fenced execution before any provider stage. Real ARQ regressions cover missing, unknown, contradictory and invalid policy metadata, historical legacy jobs and workers with a switched-off feature. | Older records wholly lacking a surviving candidate stamp, namespace and queue contract are indistinguishable from historical legacy jobs. No new durable payload schema was introduced. |
| High | A completed candidate row carrying a contradictory legacy marker was returned as an answer-cache hit. Result and in-flight queries originally matched version alone. | `app/services.py`, `app/main.py` | One predicate checks variant and contract in completed, in-flight and HTTP-prefetch lookups. The candidate uses `-shared-plan-v1-r2` to separate corrected results from the earlier engineering fixture. Regressions cover a contradictory completed row and concurrent same-actor control/candidate submissions. | Earlier local candidate results remain readable in their previous namespace. Drain or cancel earlier pinned experimental jobs before changing worker versions. |
| Medium | Two indexed PubMed papers with the same passage collapsed into one. The synthesis deduplication key used source label plus text. It also discarded legitimate action observations for the lost paper. | `scientific_rag/legacy_pipeline.py` ResearchAgent context assembly | Candidate deduplication combines source, canonical fingerprint and exact passage. Within-paper repeats union observed actions. The real integration case checks two distinct source and citation IDs with the same digest and binds both discovery and retrieval action IDs for each. Legacy packing and deduplication remain the experimental control. | Context caps still apply. Existing fallback identity remains weaker when a provider supplies no usable native identity. |
| Medium | A proposed retrieval action for only Alder was executed for a comparative Alder/Juniper question with population and design limits. Projection accepted the vetted discovery query without rechecking recognized original anchors before final retrieval. | `scientific_rag/shared_plan.py`, `scientific_rag/legacy_pipeline.py` | Reuse the production anchor validator. When a proposed local retrieval query misses a required anchor, that existing action is pinned to the original question. The action records its query origin and consumes the same retrieval slot. The regression asserts the complete original question in that slot, exact bound entity spans and unchanged discovery expression. | The recognized anchors are lexical controls. They do not prove that time windows, exclusions, outcome endpoints and study-design preferences were interpreted correctly. |
| Medium, inherited | A paired complex fixture with a population exclusion gave both routes a required “adults” lexical anchor, despite “Exclude adults” in the question. Both accepted external candidates, then returned insufficient evidence at the same preflight. | `scientific_rag/query_quality.py` and existing sufficiency logic | Added a paired regression that preserves the exact discovery input, exposes the inherited anchor in both routes and asserts no speculative synthesis. The original intent and planned retrieval fallback retain the complete language. | General negation and scientific qualifier interpretation remain unresolved. This slice keeps the existing screening and sufficiency policies, including that conservative outcome. |
| Medium, design limit | The persisted plan summary cannot reconstruct or independently verify the in-memory digest. It lacks the exact effective operation queries and complete objective payload. The original question survives separately in the run row. | `scientific_rag/shared_plan.py` and run/evidence JSON metadata | The summary explicitly identifies the digest scope and states that replay is unavailable. Tests preserve the private-text boundary and exercise the typed reference. | For controlled fixture replay, retain an access-controlled effective input record linked by plan reference and original-question hash, using the existing canonical serialization. Decide any general durable replay and retention contract separately. |
| Medium, architecture limit | The runtime projects a single original-intent objective from a flat planner result. Synthesis takes question and context, and independent verification takes claims and evidence. They do not receive explicit objective IDs as instructions. | Orchestrator, ResearchAgent, answer and claim adapters | Reviewed the downstream route. Candidate retrieval uses bounded typed plan actions and never calls its legacy decomposition. Discovery's existing deterministic source refinements run under their admitted action. Synthesis and repair receive the original question, and selected evidence carries the observed lineage. | This is a single-objective engineering slice. The full A1.7 multi-objective, objective-aware synthesis, verification and revision contract is unfinished. No A2.3+ decision was made. |
| Verified operational control | A timed-out fixture budget stopped physical source acquisition after planning. Cancellation while synthesis was paused discarded the late answer and selected evidence after the attempt fence changed. | Existing budget, gateway and lifecycle boundaries | Offline budget exhaustion, worker cancellation, source-unavailable and normal lease/fence tests exercise the existing controls. Warm reuse, cache separation and rollback work through normal entry points. | The independent heartbeat race is fixed in draft PR [#37](https://github.com/shay-dan/scientific-rag/pull/37). It is outside the V1 ancestry. Accepted and indexed source artifacts use the existing persistent reuse policy. |

## Authority and constraint audit

- Planning proposes and gates once. The candidate pins surviving action IDs,
  the original question, typed entity offsets and one objective. Proposed
  objective replacements are outside this implementation.
- Source discovery takes its admitted action limit and query and sees the
  original question for existing anchor construction and screening. Per-source
  deterministic search variants stay within that logical action. Anchored
  PostgreSQL reuse keeps the existing question-specific checks. The trace
  detects stale prior-action identifiers and binds actual current retrieval
  observations. Structural citation validity is separate from scientific support.
- Population and intervention entity spans and both recognized comparison
  arms have explicit bindings. Temporal restrictions, exclusions, requested
  outcomes and study-design preferences are passed as original question
  language where those existing components consume it. The slice has no
  general typed operator for ranges, negation, endpoint semantics or design.
  A valid citation does not demonstrate preservation of any of those.
- Synthesis retains the existing prompt and original question. Provider and
  repair/verification routing remains governed by the existing budget and
  policies. Answer and in-flight caching are isolated by variant. Existing persistent
  evidence reuse can reuse eligible records across runs with fresh lineage.
  The feature uses the existing cost ledger, worker lease and
  persistence fence. It adds no schema, new source or provider.

A persisted action outcome and evidence digest support inspection. They prove
which observations entered the result transaction, subject to source identity
and the stored metadata. A reproducible execution requires the exact effective
queries, objective payload, pinned version, prerequisites, input snapshot and
physical attempts. The sanitized diagnostic summary intentionally carries a
smaller projection. It cannot recreate the raw action inputs or prove their
hash from the persisted summary alone.

## Verification

| Offline command | Collected | Passed | Failed | Skipped |
|---|---:|---:|---:|---:|
| `python -m unittest -v tests.test_shared_plan tests.test_api_contracts` | 21 | 21 | 0 | 0 |
| `python -m unittest discover -s tests -v` | 1,292 | 1,222 | 0 | 70 |
| `RUN_INTEGRATION_TESTS=1 python -m unittest discover -s tests/integration -t . -v` | 69 | 69 | 0 | 0 |

Executed in the Python 3.11 Docker reference with no network for unit tests
and an internal-only PostgreSQL 16/pgvector and Redis 7 network for integration.
The unit run used the immutable runtime checkpoint. The final integration
run included the paired complex preflight fixture. Migrations reached and verified `20261111_0002`. On the accepted runtime,
the focused anchor regression failed and nine integration cases exposed the
paper-loss, cache-hit and legacy-fallthrough defects. Two metadata subcases
that already rejected invalid input had also inherited earlier fixture call
counts during that baseline invocation. The final subcases reset their call
tracking independently. The first complex fixture expected a completed
answer and instead exposed the inherited preflight limitation. The final
fixture verifies that behavior in both arms.

Production promotion and representative scientific performance remain open.
To roll back, disable new candidate admissions, then drain or cancel pinned
candidate jobs with a compatible worker before replacing the worker. The
queued payload shape, public response fields and control cache namespace
stay compatible. [Frozen development comparison](2026-12-12-standard-shared-plan-evaluation.md)
