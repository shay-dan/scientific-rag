# Scientific RAG experiment registry

12 December 2026 · authoritative cross-workstream index for research closure. The
[evidence matrix](evidence-matrix-2026-12-12.md) contains comparators, estimates, denominators,
strength and limitations. See the [architecture specification](architecture-specification.md),
[roadmap](architecture-roadmap.md), [decision log](scientific-decision-log.md) and
[V1 plan](v1-integration-plan.md) for decision boundaries.

The Git revision and relative path in each row identify source provenance.
Some historical revisions and exact-input records remain in the restricted
research archive. Public summaries describe the visible evidence and the
bounds on independent reproduction. The original records are preserved.

| Finding IDs | Experiment and pinned anchor | Artifact and reproduction disposition |
|---|---|---|
| PL1 | Shared planning `36e6d7f` (compatibility `f820b37`) | `cost-aware-pipeline/evaluation/shared-planning-contract-2026-12-12/README.md`; seven cross-domain fixtures and 19 historical focused tests. |
| PL2 | Stage 1B `137cbbb`, planning Phase 0 `97effc9` | `cost-aware-pipeline/evaluation/stage1b-final-closure-2026-12-08.md` and `cost-aware-pipeline/evaluation/planning-phase0-2026-12-09.md`; replay only. |
| ED1 | Stage 2A `30468e1` and V3 `680e84b` | `cost-aware-pipeline/evaluation/stage2a-independent-acceptance-2026-12-09.md` and `cost-aware-pipeline/evaluation/planning-mining-2026-12-01/report.md`; transport records and partial reconstructed history. |
| QC1–QC3 | Compiler progression `4f1d716`, `3e6c9a3`, `ed7f3d0` | `cost-aware-pipeline/evaluation/stage2b-{offline-2026-12-09,live-2026-12-09,concept-silver-2026-12-11,adaptive-live-2026-12-11}/README.md`; frozen native search outputs, silver and incomplete adaptive overlap. |
| SC1–SC2 | Stage 3A `872cf67`, `da6a7d0` | `cost-aware-pipeline/evaluation/stage3a-screening-2026-12-09.md` and `stage3a-silver-reference-evaluation-2026-12-09.md` in the same directory. Original attempts persisted. Cascade simulated. |
| ES1 | Sufficiency `a3c21ad` | `cost-aware-pipeline/evaluation/evidence-sufficiency-offline-2026-12-11.md`; offline simulated states and scripts. |
| PK1–PK2 | Knowledge `330b3cb`, `4072040`, `ccf0d26` | `cost-aware-pipeline/evaluation/persistent-knowledge-{2026-12-11,2026-12-12,validity-2026-12-12}/README.md`; frozen corpus replay and scoped PostgreSQL fixture. |
| DR1, CE1 | Ingestion `9c8084a`, E0b `3bda620`, E1 `fba3656` | `cost-aware-pipeline/docs/ingestion-study-2026-12-01.md`, `cost-aware-pipeline/docs/agent-b-e1-report-2026-12-09.md`; representation profiling and known-item caveats. |
| SR1–SR2, CT1–CT2, OP1 | B3-a `3898898`, WP1 `b6a4d0d`, WP3 `dc97822`, E2-1 runner `b7e1816` / recovery `c533635`, closure `9791c3c` | `cost-aware-pipeline/docs/agent-b-e2-1-results-2026-12-12.md`, `agent-b-wp2-dense-results-2026-12-12.md`, `agent-b-final-recommendation-2026-12-12.md` in the same directory. Three closed aggregate comparisons, final store integrity and independent fixture validation. |
| RE1/RE2, VE1, OP2 | Subsystem C `b006cfd`, `3a3fa02`, P1 `cac53d9` | `cost-aware-pipeline/evaluation/subsystem-c-p1-protocol-2026-12-12.md` and the [campaign report](reasoning-campaign-status-2026-12-12.md). P0 reproduced, P1 closed at bd841fb. P2 deferred by the owner with its gate and authorization preserved. Sanitized closeout and aggregate in cost-aware-pipeline/evaluation/subsystem-c-closure-2026-12-12/. |

The previous registers are retained at `ed7f3d0:docs/research/experiment-registry.md` for compiler
and mining, `a3c21ad:docs/research/experiment-registry.md` for screening and sufficiency, and
`cac53d9:docs/research/experiment-registry.md` for reasoning. Previous study artifacts and labels
retain their original scientific status.


| Finding IDs | Experiment and pinned anchor | Public artifact and reproduction disposition |
|---|---|---|
| ENG1, ENG2 | Offline Standard closure 38f10ac, published V1 runtime 51cdfe8, accepted main c5d4566 | [Case diagnosis, controls and exact result digests](standard-offline-diagnostic-2026-12-13.md). The original, successor and diagnostic ledgers are retained separately. No additional evaluation was run for publication preparation. |
