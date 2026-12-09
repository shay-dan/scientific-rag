# Research architecture

The maintained application is [`cost-aware-pipeline/`](../../cost-aware-pipeline/). FastAPI submits research jobs; PostgreSQL stores durable state and pgvector passages; Redis/ARQ transports jobs. The production pipeline plans, mines PubMed/arXiv, retrieves with full-text and vector search, synthesizes structured answers, checks source IDs and verbatim quotes, and optionally checks semantic claim support (`off` by default). [Application manual](../../cost-aware-pipeline/README.md).

The Stage 1B planning package is opt-in research code. Its generation scheduler separates underlying provider generations from S0/S1/S2 projections; validation and selection produce an S0 plan for the existing consumer. The historical replay runs from saved responses, without model calls. The Stage 2A notebook calls the checksum-verified frozen runner for query compilation and checkpointed source retrieval. The mining evaluation package maps manifest tasks and checkpoints to configuration, question, plan, search and paper units. It does not generate relevance labels. [Stage 1B architecture](../../cost-aware-pipeline/docs/stage1b-planning.md) · [evaluation contracts](../../cost-aware-pipeline/docs/mining-evaluation.md).

```
frozen handoff -> planning replay -> selector rows -> six-arm manifest
                                                 -> reference checkpoints
                                                 -> evaluation adapter
                                                 -> blind review / metrics / export
```

The source content and archived questions are untrusted/private input. A valid quotation is a structural check; semantic claim support, scientific evidence strength and question sufficiency require separate evaluation. No notebook result changes production routing, prompts, selectors, API or verification mode.
