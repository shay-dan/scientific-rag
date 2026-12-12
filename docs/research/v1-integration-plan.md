# V1 integration plan

12 December 2026 · review proposal · application base `790e9f076dfc420f4dcfa16b2289eb1c3e9a4af8`.
[Specification](architecture-specification.md) · [Release roadmap](architecture-roadmap.md) ·
[Evidence matrix](evidence-matrix-2026-12-12.md) · [Decision log](scientific-decision-log.md).

## Smallest complete slice

Start with one opt-in Standard-mode request through the real FastAPI and ARQ service. Carry one
validated immutable scientific plan through the current PubMed/arXiv acquisition path, relevance
screening, run-scoped PostgreSQL/pgvector, context assembly, single structured synthesis,
structural quote checks and evidence persistence. Use fixtures for one successful question that
needs both a local and external evidence path and a comparative question whose objectives must stay
distinct. Test single-objective, no-hit, partial-coverage and provider-failure paths using the same
entry point. Fast/Deep and the default path continue through the existing route until their
integration is separately accepted. Mode is part of state and budget scope on every path.

The slice follows [A2.1 and A2.2](architecture-specification.md#stage-a2--formally-approved-scientific-discovery).
External discovery remains the default for new investigations. Run internal retrieval alongside
external discovery where that improves the critical path. Resolve identities before expensive
processing, reuse valid artifacts and keep relevance assessment specific to the question.
Evidence gaps may trigger bounded refinement. Database-only suppression remains deferred pending
independent validation. Use the shared plan to inform deterministic capability routing through
a pluggable registry. V1 populates it with PubMed and arXiv and applies explicit latency bounds
and bounded concurrency.

Retain production retrieval, FTS fallback and parent expansion for the initial candidate and
the experimental control. Keep verification off by default. The same candidate can be exercised
with shadow verification under separate approved call budgets. Run the control with the same
corpus, mode, allowed provider routes and data freshness. Read and write separate effective
pipeline/cache identities. One synthesis consumes authoritative objectives. A fallback to the
original question is an explicit transition with stable lineage, reason and unchanged user constraints.

The high-value first change is planning ownership. This slice does not depend on additional
sources, citation traversal, a persistent-store cutover, dense ranking changes, or expert fusion.
The statuses below describe proposed implementation boundaries. A2.3+ remains paused.

## Runtime boundaries and exact touch points

All paths in this section are relative to `cost-aware-pipeline/`. Proposed new paths are called out.

| Step | Current entry point and behavior | Proposed V1 change and prototype source |
|---|---|---|
| 0. Establish control and replay | `app/main.py` `research`, `get_research_run`; `app/worker.py` `run_research_job`; `app/services.py` `queue`, `run_queued`, `run`, `_find_cached`, `_find_in_flight`, `effective_pipeline_version` | Keep endpoints, RBAC, enqueue/lease/recovery and response formats. Pin control output and evidence snapshots in fixtures. At `app/services.py:_metadata` and route admission, add an internal default-off orchestrator selection in `app/config.py`. Resolve it at queue time, fence it across retry, include in the effective pipeline version for the candidate only. |
| 1. Adopt the thin shared-plan contract | `src/scientific_rag/domain.py` `QueryPlan`, `SubQuery`, `QuestionEntity`; `src/scientific_rag/legacy_pipeline.py` `Orchestrator.generate_plan`, `filter_plan`, `execute_full_study` | Candidate files `src/scientific_rag/scientific_plan.py` and `plan_adapters.py`. Port the minimal `contract.py` and `validation.py` types/checks from `36e6d7f`. Keep the existing mode enum at the boundary. Record plan ID, revision, digest, user constraint provenance, objective IDs and producer metadata. Map from the existing one-call planner or typed fixture, with explicit scope limits for lossy legacy input. Preserve original intent and reject a stale revision. Fix mapping and validation before adjusting prompts. |
| 2. Keep orchestration and admission deterministic | `app/services.py:ResearchService._execute` constructs vector service, agent, orchestrator, and `ExecutionBudget`. `src/scientific_rag/execution_budget.py` `use_budget`, `require_budget`, `run_with_budget`, provider deadline checks. `app/cost_policy.py` `budget_for`, `estimated_generation_calls`; `app/cost_control.py` reservation/reconciliation; `app/job_lifecycle.py` fencing | Candidate internal state at `execute_full_study` owns plan transitions and typed stage outputs. Reuse outer time/cost authorities. Scientific objective counts and existing 1/2/4 execution caps have different units. Preserve downstream synthesis and, in shadow, verification allowance before optional work. Admit at most a bounded fallback/adjustment via existing controls. Avoid a second cost ledger or state engine. |
| 3. Compile and execute source work | `legacy_pipeline.py` `Orchestrator.enforce_source_policy`, `filter_plan`, `run_mining_operation`; `MinerService.mine`, `mine_pubmed`, `mine_arxiv`, `_format_pubmed_query`, `select_pmc_sections`, `parse_pmc_xml`, `fetch_pmc_full_text` | Project authorized actions to the existing `QueryPlan`/source interfaces without changing query algorithms. Preserve source-policy validation and costs. Map action ID→objective ID and physical key→executed attempt(s), with one-to-many attribution for aliases and duplicate expressions. Fingerprint source, normalized expression, pagination/caps and relevant scope separately from the plan-bound action fingerprint. Keep compiler errors, clean zero, underfill, disallowed expression, and unavailable source as separate outcomes. Stage 2B concept/adaptive logic remains a separately measurable candidate. |
| 4. Screen, reuse and index | `legacy_pipeline.py` `_screen_pubmed_documents`, `_screen_arxiv_documents`, `ask_db`, `_source_sufficiency`, `_trace_outcome`, `_evidence_outcome`, `populate_knowledge_base`; `app/pgvector_retrieval.py` `find_reusable_evidence`, `add_documents`; `evidence_adequacy.py:assess_adequacy` | Keep existing relevance labels and thresholds, separate from source state and evidence sufficiency. Bind evidence observations to plan, objective, source identity, immutable digest or known revision, representation/access level, and selected span. Avoid attributing an unjudged document as relevant. DB reuse contributes eligible papers and remains an input to applicable external discovery. Keep raw scientific content in existing untrusted-data envelopes. |
| 5. Context and structured answer | `app/pgvector_retrieval.py` `retrieve_context`, `_retrieve_context_from_database`; `legacy_pipeline.py` `ResearchAgent._get_docs_async`, `decompose_query_async`, `run_research`, `Orchestrator.synthesize_final_report` | Add optional already-authorized retrieval/action inputs to the candidate call path, threaded from the plan. Under candidate mode, consume them in place of a second independent decomposition. Keep legacy call signature/default, canonical citations, stable source IDs, existing context caps and single structured v15/current-configured synthesis. Use Subsystem C allocation functions as offline test references for objective attribution and starvation. Omit specialist/expert fan-out in V1. |
| 6. Verification, persistence and response | `legacy_pipeline.py:ResearchAgent.run_research` structural validation, repair and revalidation; `app/claim_verification.py:verify_claims`, `validate_assessment_batch`; `app/untrusted_content.py`; `app/services.py:_execute`, `to_response`; `app/models.py:ResearchRun`, `ResearchEvidence`, `AuditEvent`; `app/schemas.py:ResearchResponse` | Retain structured-answer and verifier verdict types. Associate verification inputs with the same evidence and objective lineage. Complete report only under the winning attempt fence. Persist internal versioned summaries and per-evidence refs, including screened/observed state and validation stage. Filter anything exported in `llm_diagnostics` and source metadata through the existing response contract. Keep original raw spans for quotation checks and unchanged public source/evidence resolution. |

## Data and compatibility

- **V1 migration proposal**. First use the existing internal JSON columns on the run and selected
  evidence rows for bounded plan lineage and stage outcomes. Store IDs, digests, counts and
  versions, with no raw research text in diagnostic observations. Keep run-scoped source and
  evidence rows and current 768-dimensional HNSW/FTS indexes. This minimal V1 requires no Alembic
  change if evidence lineage fits the JSON budget. Check worker transaction/lease tests and old
  rows with absent or null metadata. Schema agreement and privacy review precede persistence.
- **Optional later migration**. An additive Alembic revision following
  `migrations/versions/20261111_0002_research_run_leases.py` can introduce edition/alias and typed
  source-revision tables, immutable representation/chunk/embedding keys, membership, access-scope
  indexes and run-evidence references. Migrate in shadow with dual-read comparison and stable old
  citation resolution. Ensure unique scoped aliases and recipe IDs, preserve exact-text provenance,
  and quarantine conflicts. Any reference cutover needs parity, freshness, lock and retention gates.
  The prototype SQL is a scratch schema. Recent status, ownership, license and authority travel
  with the source. Existing run-owned deletions must never cascade to shared artifact lifetime.
- **API and cache**. Preserve current `/v1` payloads, response shapes, mode semantics, auth,
  cancel/recover flows and their exact cache key semantics for existing clients. Internal lineage
  keys must not silently leak into the response. Candidate jobs pin the selected path/revision and
  execution version across leases. Cache effective version changes when plan/recipe or observable
  behavior changes. Keep actor isolation. Preserve `refresh_sources` and regeneration semantics.
  A change to public contract needs its own explicit version decision.
- **Rollback**. Drain or fence candidate attempts and disable the opt-in route. Existing control
  jobs, public API, and the original cache namespace remain usable. Keep candidate traces and
  immutable lineage for review. Restore legacy reads before any later data rollback. Avoid dropping
  tables while references survive. Feature, schema, prompt and pipeline/cache version rollbacks
  must identify affected runs and indices individually.

## Cross-worktree conflict and dependency order

1. **Pin and replay**. Check engineering and security CI on the accepted baseline when
   implementation is authorized. Reproduce the control via current `ResearchService`.
2. **Plan → actions → provenance**. Import only used model/validation rules from `36e6d7f`.
   Stage 1B rich selector plans `137cbbb` lose information when flattened to S0. Keep source-route
   and action projection separate from objective identity. Differences in provisional scientific
   ceilings versus operational execution caps and differences between plan revision and attempt
   fences need explicit adapters.
3. **Reuse existing source and retrieval paths**. `9c8084a` and Agent B branch contain different
   `app/ingestion_research/{chunks,parsing}.py`. Do not merge either research tree wholesale.
   `49994f1`/ `c533635` differ in the recovery wrapper and tests, which are research-only. The
   Stage 2A and mining framework trees share copies of `scripts/mining_evaluation` and diverge in
   some tests. Keep one frozen comparator harness and port only resource/lineage contracts.
4. **Pass plan to generation and verification**. Subsystem C `cac53d9` introduces multiple
   allocation/synthesis prototypes. Its private campaign gateway, mock paths, prompt variants
   and evaluation-only inputs stay out of runtime. Existing production decomposition bypass is
   opt-in, and the control keeps its original call count and path. Screeners and sufficiency
   research need scoped objective/reference adapters. Global relevance labels are not reusable
   as an objective verdict.
5. **Add accepted observability, verify and review**. Once the minimal slice passes offline
   acceptance, seek approval for fixed development traffic and comparison gates. Optional
   retrieval, identity and traversal stages proceed in the release order below only after
   their dependencies are approved.

## Tests and release acceptance

| Boundary | Required evidence for implementation review |
|---|---|
| Deterministic unit tests | Extend existing `test_cost_policy`, `test_query_quality`, `test_pgvector_retrieval`, `test_llm_gateway`, claim/quote and shared plan tests. Verify stable digest, mode ceilings, stale revisions and objective/constraint mapping under repair, conflicting/unknown IDs, no unintended calls, attempt caps and no second decomposition on candidate. |
| PostgreSQL, Redis and API integration | Fixture through `POST /v1/research`, ARQ and GET status/results. Verify auth, duplicate admission, cancel/retry, lease theft, cost reconciliation, candidate isolation, preserved control snapshots, refreshed source execution and canonical citation text after recovery. Reuse `tests/test_api_contracts.py`, `tests/integration/test_job_lifecycle_integration.py`, `test_postgres_pgvector.py`, `test_r3_cache_version_integration.py` and `test_r6c_hybrid_retrieval_integration.py` in that integration directory. Run Alembic upgrade/head checks where applicable. |
| Scientific behavior | Distinct required objectives reach discovery, screening, context and synthesis with 100% valid lineage in the controlled fixtures. A succeeded structured answer has resolvable source IDs and verbatim grounded quotes or uses the existing bounded recovery/qualified failure behavior. Test absent, contradictory, unavailable and insufficient evidence separately. Prompt injection text stays inert and absent from privileged logs. Scientific truth requires independent review, stratified by source and outcome. |
| Fair paired pilot after approval | Keep control/candidate source snapshot, label protocol, task mix, provider prices, mode, wall budgets and hardware fixed. Counterbalance scheduling, average replicates per question, show failure-aware ITT and answered-only comparisons with intervals. Report judged data and sample size. Compare native tokens and equal context under a documented instrument. Evidence coverage, citation validity, supported/contradicted/insufficient semantic rates, answer completeness and grading are separate. Keep silver and independent human judgments as distinct datasets. |
| Cost, latency and reliability | Collect successes and all terminal failures; physical attempts by role, token usage and omissions, measured/charged/reserved cost, cache and fallback use, queue/scheduling, pacing, network/provider attempt and actual critical-path durations. Measure cold and warm median and P95 end-to-end latency for each mode. Report timeout rates and stratify by source availability and verifier mode. Demonstrate budgets under timeout, cancellation and lease recovery before a rollout proposal. |

Use the provisional engineering objectives in the [architecture roadmap](architecture-roadmap.md#latency-and-resource-budgets)
when designing measurements. Protect synthesis and verification reserves under concurrency,
refinement, timeouts, and retries. Validated acceptance thresholds are a separate release decision.
The isolated [worker lifecycle correction](../reports/2026-12-12-lifecycle-renewal-cancellation.md)
was merged separately as PR #37. The corrected main checkpoint is `c5d4566`.

## Standard slice engineering follow-up — 12 December 2026

The first accepted local engineering checkpoint is 312d508 on
agent/v1-standard-shared-plan. The adversarial runtime correction is
1273045bcd6b21949ec6da6976e21db511df5cbd. Review the findings in
docs/reports/2026-12-12-v1-standard-adversarial-review.md on that branch.
The frozen development protocol was committed at
66e83cc321b4f3a6bd497e9519a35f6908bc0e23 in
docs/reports/2026-12-12-standard-shared-plan-evaluation.md. The protocol
has no live execution or release authorization.

The queued Standard worker validates the stored execution contract, variant,
mode, cache version and job arguments before starting the plan. Candidate
results use a separate cache revision. Paper identity and action lineage
survive exact within-paper passage deduplication. A final retrieval action
that omits recognized required anchors uses the original question within
the same action slot. The feature remains off by default. Rollback disables
admission and settles pinned jobs before replacing the compatible workers.

The persisted summary is operational provenance. Exact execution replay
requires protected effective query inputs and a pinned fixture or corpus
snapshot. Synthesis and verification still consume the original intent and
evidence via existing adapters. The initial slice establishes neither
full A1.7 objective-aware execution nor general temporal, exclusion,
outcome and design constraint interpretation. The paired developmental
fixture records an inherited exclusion-anchor limitation in both routes.
All 19 approved decisions remain in force. A2.3 onward stays paused.

## Completed research handoffs — 13 December 2026

The [evidence matrix](evidence-matrix-2026-12-12.md) records the grounding
and retrieval-readiness studies. Their implementation proposals are separate
from the accepted, disabled-by-default Standard slice.

- **Grounding (ba9b14e).** Keep quote text bound to the original source and
  require an exact stored raw span. An optional typography-only repair at the
  current hook is the narrow candidate for separate review. Compare first-pass
  validity, repair use, retained fields and unsupported claims against the
  strict control. Historical failed-field reasons cannot be reconstructed.
  Independent checks found false accepts on letter super/subscripts and partial ligatures. Treat these as gates before enabling typography normalization. Span-ID generation and source-hinted repair require distinct experiments.
- **Retrieval (38a03aa).** Canonical layouts require capture during acquisition.
  Existing rows need an explicit control-compatible fallback. Test independent
  default-off layout and expansion flags, held-equal budgets, cache namespaces,
  lifecycle fencing and matched storage, latency and full-text availability.
  The study uses development coverage and development vectors. Keep production
  retrieval as the control. Independent checks require revision-bound offsets and a final clip check after merging adjacent paragraphs.

The ordering is a research recommendation. A2.3 onward remains paused.


## Accepted offline engineering checkpoint

The [Standard offline diagnosis](standard-offline-diagnostic-2026-12-13.md)
records the original 48 abstentions, positive smoke, successor and separate
negative controls. In the identity-specific control, the candidate retained
two different papers sharing a verbatim passage and the legacy control
retained one. This engineering result supports retaining the identity-aware
deduplication regression in review. The fixture comparison does not measure
an increase in scientific answer quality attributable to shared planning.
Keep Standard shared planning off by default and retain the current
production route as the comparator.
