# V1 Standard shared scientific plan

12 December 2026. Local implementation review on
`agent/v1-standard-shared-plan`, base
`790e9f076dfc420f4dcfa16b2289eb1c3e9a4af8`.
The runtime checkpoint is `0521cd4f5661844a9947ab5711f2789d3300cb18`. This publication edition has the same application and test contents as the locally verified implementation.
This stage is ready for local engineering review.

## Runtime behavior

- `SHARED_PLAN_STANDARD_ENABLED=false` is the default. The candidate applies
  to new queued Standard jobs. The queued UI and `POST /v1/evidence/jobs` use
  the existing service. Fast, Deep and synchronous `POST /v1/research` keep
  their current behavior.
- The existing planner and relevance gate produce vetted inputs for one
  immutable scientific plan per attempt. Its actions carry stable proposal
  IDs, objective bindings and effective parameters. The current flat planner
  projects to one original-intent objective. A typed comparative fixture
  verifies distinct attribution for multiple objectives with identical query
  text. Live comparative planning remains outside this slice.
- Existing source policy routes PubMed and arXiv. Bounded source relaxation,
  topic-anchored reuse, screening, indexing, context selection, citation
  validation and synthesis run through existing components. Eligible new
  investigations retain external discovery when reusable material is available.
  Reuse and discovery run serially in this slice to respect existing session
  ownership. Per-step source concurrency is preserved. Final retrieval takes its queries
  from the shared plan and omits the independent decomposition call.
- ResearchRun metadata stores the variant, plan reference, constraint offsets,
  action bindings and sanitized action outcomes. Existing source records and
  selected ResearchEvidence link observed actions to exact evidence and
  content digests. Duplicate evidence preserves its legitimate current-run
  observations, and cross-run reuse starts new lineage. The public response and
  five-argument ARQ contract are unchanged.
- Candidate cache answers and in-flight jobs share the candidate-only version
  suffix and actor-scoped lock. The worker honors the stored variant after flag
  changes. Invalid marker or execution-intent mismatches fail closed. The
  existing attempt fence discards late answers and evidence after cancellation.

## Changed files

| Path within cost-aware-pipeline | Responsibility |
|---|---|
| `app/config.py`, `app/main.py`, `app/services.py` | Default-off admission, effective version, cache isolation, pinned worker routing and fenced provenance persistence |
| `src/scientific_rag/shared_plan.py` | Internal plan, objective, constraint, action, evidence link and existing source registry |
| `src/scientific_rag/legacy_pipeline.py` | Existing orchestration adapters and action recording |
| `app/pgvector_retrieval.py` | Clear prior-plan lineage at the reuse boundary |
| `tests/test_shared_plan.py`, `tests/integration/test_shared_plan_integration.py` | Typed contract and end-to-end HTTP/worker fixtures |

The stage and review status are recorded in [the roadmap](../roadmap.md).
The variant reuses existing JSON columns, reservations and admission limits.
It adds no dependency, migration, new provider or application endpoint.
A2.3 onward remains paused. The Agent A/B implementations and separately
reviewable lifecycle change are outside this branch's ancestry.

## Executed verification

Reference jobs ran in Docker with Python 3.11.17. Deterministic tests used
`--network none`. Integration used a disposable internal network with
PostgreSQL 16/pgvector and Redis 7. SQLAlchemy used its asyncpg-qualified DSN,
and the integration suite received a raw PostgreSQL DSN. Test data, source
responses, the gateway and embedding vectors were authored fixtures.

| Command from cost-aware-pipeline | Collected | Passed | Failed | Skipped |
|---|---:|---:|---:|---:|
| `python -m unittest -v tests.test_shared_plan tests.test_api_contracts` | 20 | 20 | 0 | 0 |
| `python -m unittest discover -s tests -v` | 1,285 | 1,221 | 0 | 64 |
| `RUN_INTEGRATION_TESTS=1 python -m unittest discover -s tests/integration -t . -v` | 63 | 63 | 0 | 0 |

`alembic upgrade head` and `alembic current --check-heads` reached
`20261111_0002` on the fixture database. The candidate and legacy control
ran the real queued API, ARQ worker, relevance screening, pgvector retrieval
and structured synthesis with identical synthetic inputs. Coverage included
scoped cache hits, preserved HTTP fields and ARQ arity, per-action lineage,
rollback with pinned jobs, actor isolation, source unavailability, variant
validation and fence loss. The positive fixture checks a verbatim citation;
this measures structural validity and fixture behavior.

An early synthetic PubMed response omitted required relevance fields and the
existing screen rejected it. The fixture now satisfies the production schema.
An earlier integration invocation used a SQLAlchemy DSN in the raw asyncpg
test variable and produced four errors. The corrected invocation used
separate DSNs. Two exploratory verification runs on the unchanged lifecycle
code stalled during lease cancellation and were stopped. The fix is tracked in [independent draft PR #37](https://github.com/shay-dan/scientific-rag/pull/37) at `312c66e19ec7016f549bd6603c1c436ac37b3306`
and passed 19 focused tests again in its separate worktree.
Unit and integration totals above refer to the reported final invocations.

## Activation, rollback and measurements

Keep the flag off until a compatible worker is available and the local review
is accepted. To roll back, turn the flag off for admissions, then drain or
cancel already-pinned candidate jobs using the existing worker and fence.
Replace candidate-aware workers only after those jobs are settled.
Historical candidate answers remain readable in their own namespace.

No provider requests, sealed holdout execution or deployment took place.
Fixture timings and pass counts establish engineering behavior on authored
inputs. Scientific quality, actual provider cost and production latency
remain unmeasured. For an authorized representative run, collect cold/warm
median and P95 by route, including queue time, reuse/discovery, retrieval,
synthesis and verification. Record physical provider and embedding requests,
actual reported usage and reserved amounts separately, with unknown usage
explicit. Compare evidence coverage, structural claim validity, sufficiency
outcomes and independently reviewed semantic support. The Fast 15–30 s,
Standard 45–90 s and Deep 2–5 min objectives are provisional. Preserve
synthesis and verification time reserves before any optional work.
