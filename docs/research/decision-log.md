# Scientific and architectural decisions

| Date / authority | Decision | Evidence and remaining question |
| --- | --- | --- |
| 2026-12-05, Stage 1B handoff | Preserve Original as production control; keep V3, Custom and Hybrid exact; use S2 internally and S0 for the consumer; retain reserves. | [Stage 1B design](../../cost-aware-pipeline/docs/stage1b-planning.md). No production planner switch was approved. |
| 2026-12-05, Stage 1B handoff | Research defaults: component salvage, grounded global entities, 12 candidates, four selections, first_four; five selectors remain available. | These are provisional settings. Historical campaign used diversity; do not relabel its rows. |
| 2026-12-01 study | Keep V3 and scoped compilation selectable for research; Original compilation remains production default. | [Measured query study](../../cost-aware-pipeline/evaluation/planning-mining-2026-12-01/report.md). The three-question study did not establish a general winner. |
| 2026-12-08, mining evaluation audits | Evaluate search outcomes, identity, denominators and provenance explicitly; blind paper judgments and keep private mapping separate. | [Framework](../../cost-aware-pipeline/docs/mining-evaluation.md). Automated labels remain provisional until independent review and owner acceptance. |
| Frozen Stage 2A design | Preserve all six arms, 18 mappings, one compiler failure and shared-plan accounting. | [Independent collection acceptance](../../cost-aware-pipeline/evaluation/stage2a-independent-acceptance-2026-12-09.md) verified descriptive accounting. Human gold-label acceptance and scientific comparison remain separate decisions. |
| 2026-12-09, independent Stage 2A review | Accept frozen data collection and sanitized evidence consistency; retain the original campaign and defer scientific arm ranking. | The review reproduced 86 question–paper identities from sanitized checkpoints. Original bodies and private mapping were unavailable to the reviewer; no human relevance labels exist. |

No new scientific or production decision is made by this documentation stage. The [engineering decision log](../roadmap.md#decision-log) retains implementation-stage history.
