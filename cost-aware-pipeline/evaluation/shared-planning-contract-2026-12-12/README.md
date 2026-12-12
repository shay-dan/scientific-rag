# Shared scientific planning contract — prototype and compatibility review

12 December 2026. Research branch `agent/shared-scientific-planning` starts
at locally available `origin/main` `790e9f0`. The two workstreams are
[the approved architecture specification](architecture.md) and the
[research Pydantic contract](contract.py). The first local checkpoint
`d73f186` records WP1 and WP2 independently of the validator and fixture
work. Historical packages were inspected read-only.

## What the prototype verifies

| Boundary | Deterministic check |
| --- | --- |
| Scientific plan | A valid single objective; provisional mode ceilings; unique stable IDs; resolvable concept, parent, prerequisite, constraint and assumption references; independent cycle checks for hierarchy, prerequisites and concept specificity. |
| User intent | Verbatim constraint text anchored in the original question. Global constraints apply implicitly. Targeted constraints need a live objective and removed bindings require explicit transfer to a newly bound target. A revision preserves the complete original intent and mode. |
| Execution | An action binds a run's current plan through ID, revision and digest; names a live objective or the whole plan for synthesis/verification; preserves applicable constraint IDs; resolves dependencies from the caller's authorized inventories. |
| Identity and budget | An action fingerprint binds effect, scope, exact parameter values and dependencies. Reordering independent input fields does not change that fingerprint. Altered effects, duplicate actions and cycles fail validation. Batch resource limits check ordinary, adaptive, synthesis and verification pools independently. |
| Refinement | Adjustments reference a prior action for the same objective. Evidence expansion adds scoped runtime work. Vocabulary enrichment only adds scoped concepts, links and optional references. Objective modification is scoped and preserves existing vocabulary and assumptions. Exceptional reconstruction names a trigger and the old and new objective sets. |
| Version boundary | Scientific changes use an exact predecessor and consecutive revision, keep a cumulative activation ledger, and emit a conditional review signal. Execution-level proposals preserve the current plan. |

The prototype reuses production `ResearchMode`. Input models are frozen
and strict at the wire boundary. Parse and validate inputs before using the
Python models. The budget snapshot is a proposed admission interface.
It sums milliseconds conservatively for an admitted batch, while the
existing monotonic deadline continues to track elapsed time. Actual
elapsed time, spend, cancellation, concurrency, reservations, and future
release of reserves belong to state and gateway accounting. Issued action
fingerprints are plan-bound. A future transport adapter still needs the
physical request fingerprint and cross-revision deduplication policy.

The result of these checks is structural eligibility. A syntactically
preserved user constraint ID does not settle whether the source expression
keeps the requested meaning. Acyclic objectives do not establish sufficient
coverage. The prototype does not call a semantic reviewer, authorize an
action, maintain the state machine or implement a retry loop.

## Cross-domain fixture coverage

The same schema validates all seven researcher-authored fixtures. Only the
comparative fixture takes three nodes. The other six use a single objective.

| Discipline | Intent | Fork in the contract exercised |
| --- | --- | --- |
| Computer science | Theoretical | Simple derivation objective under a user assumption stated as a constraint |
| Medicine | Comparative | One comparison above two local arms with a shared targeted constraint |
| Physics | Quantitative | Optional units facet and a global idealization |
| Chemistry | Descriptive | A measurement trend under a user-specified temperature |
| Materials science | Exploratory | Candidate measurements and a user constraint on the measurement method |
| Biology | Causal | Controlled comparison against a background condition |
| Environmental science | Exploratory | Observational scope and competing explanations |

All seven round-trip through a single JSON schema with stable plan digests.
These fixtures demonstrate expressivity and structural checks. They do not
measure model planning quality, completeness, or cross-domain generalization.

## Compatibility assessment

| Existing interface or study | Reuse or adaptation | Conflict or decision still open |
| --- | --- | --- |
| Production request, modes, and pipeline budgets | Reuse the three-mode enum. Map resource requirements to the existing `ResearchBudget`, `ExecutionBudget` deadline and cost admission instead of adding a competing ledger. Retain run leases and existing response versions. | The production 1/2/4 plan-step and synthesis caps count execution work. The provisional 2/4/6 initial scientific objective ceilings count a different unit. Never set one directly from the other. The service run-attempt fence and plan revision are also separate. |
| Production `QueryPlan`, `SubQuery`, `QuestionEntity` and repair proposal | Keep the current query object at the compilation boundary. Map source routes, query strings and legacy domains from execution actions. Link existing entity roles as optional adapter metadata where meaningful. | `SubQuery` mixes query, routing and rationale. Flat S0 has no durable objective ID, dependency or verbatim constraint record. A lossless inverse mapping cannot be inferred from S0 alone. The legacy entity roles and domain list are too narrow for a mandatory core schema. |
| Stage 1B research at `137cbbb` and its retained replay interface on the compiler branch | Reuse modular prompt files, strict provenance, existing provider gateway, checkpointing and the deterministic validation/recovery patterns. Rich S1/S2 local concepts and objectives inform a research adapter. | The existing research candidate/selector caps and S2-to-S0 projections count and sometimes discard candidate data. Preserve stable objective and plan lineage before projection. Scientific objective intent must survive any salvage. The prototype does not choose paraphrase/permissive recovery or a model route. |
| Stage 2B concept-aware and adaptive compiler at `ed7f3d0` | Carry the typed concept relationships into a separately versioned, source-local vocabulary adapter. Use existing allowlists, native translation gates and physical request deduplication. Clean result-driven repairs can propose execution adjustments or evidence expansion. | The research compiler's PubMed/arXiv terms, MeSH, categories and relaxation policy belong to the source adapter. A narrower concept or optional filter cannot silently become a required concept. An action's plan-bound fingerprint cannot replace the physical request key. |
| Evidence sufficiency and screening research at `a3c21ad` | Reuse typed gap, sufficiency and review outcomes as objective-scoped runtime enrichment. Add the plan revision alongside the knowledge snapshot to prevent cross-plan assessment reuse. | The research sufficiency `Objective` is a narrow projection. The saved screeners, question grades and lexical adequacy signals do not establish completeness. Keep external discovery policy separate from this interface. |
| Representation/retrieval research at `07c315f` and `3d6df7b` | Use artifact references, provenance and objective tags to pass eligible passages and context budgets. Keep paragraph, section, vector, ranking and packing choices inside existing retrieval adapters. | The report's lexical and dense experiments use different representations and budgets. This contract selects none and supplies no retrieval-quality or cost evidence. Evidence and objective attribution must survive de-duplication and context expansion. |
| Reasoning study at `5498611` and retained synthesis/verifier | Reuse the current structured answer, citation verification, and claim-verdict contracts. Bind candidate contexts to authoritative objective IDs, and give reasoners a proposal lane for missing evidence. | Production `ResearchAgent.decompose_query_async` builds a second independent retrieval decomposition. This conflicts with A1.7. A future adapter must consume the authoritative plan and treat additional decomposition as an explicit refinement. Context packing and answer coverage still need evaluation. |
| Persistent knowledge prototype/readiness at `4072040` / `ccf0d26` | Link immutable artifact ID/digest and preserve question/objective provenance. The orchestrator can translate actions to targeted refresh or forced recomputation. | An artifact digest is not evidence admissibility. Tenant access, current revision, source freshness, and historical citation routing remain with the store and its rollout gates. |

Production references in this worktree include [domain models](../../src/scientific_rag/domain.py),
[the orchestrator and reasoning path](../../src/scientific_rag/legacy_pipeline.py),
[resource limits](../../app/cost_policy.py), and [deadline admission](../../src/scientific_rag/execution_budget.py).
The completed research references above were read from their named local
checkouts. No subsystem ran an integration experiment for this audit.

**Minimal next design candidate:** a single read-only objective projection
for one frozen planning/mining/synthesis trace. Check that all consumers
observe the same revision, objective IDs and user constraints, including
a comparison with different local arms. Decide admission and ownership
of stable snapshots before integrating the state machine. Remaining
decisions include semantic review criteria and fallback, activation limits,
event persistence and replay, context packing, and protecting synthesis and
verification budgets under cancellation and provider uncertainty.

## Verification and rollback

Focused offline command from the repository root:

```powershell
$study = (Get-Location).Path
$f = 'cost-aware-pipeline/evaluation/shared-planning-contract-2026-12-12'
docker run --rm --pull never --network none --cpus 1 --memory 256m -e PYTHONDONTWRITEBYTECODE=1 -e "PYTHONPATH=/study/${f}:/study/cost-aware-pipeline" -v "${study}:/study:ro" -w /study scientific-rag-stage2b:local python -m unittest -v test_contract
```

19 focused tests collected and passed, with zero failures and zero skips.
A separate schema-construction smoke check passed before the contract
checkpoint. No integration or full-suite test ran. All changes are in the
dated evaluation directory. The prototype adds no dependency, provider
call, storage, migration or public API surface. Rollback is reverting the
local research commits.
