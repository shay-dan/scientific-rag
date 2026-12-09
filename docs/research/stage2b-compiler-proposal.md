# Stage 2B proposal: controlled query-compiler comparison

**Status: proposal only.** No compiler, planner, selector, model route, budget or production behavior changes are authorized by this document. The Stage 2A [query audit](../../cost-aware-pipeline/evaluation/stage2a-query-inspection-2026-12-09.md) identifies plausible failure modes. The completed three-question [collection](../../cost-aware-pipeline/evaluation/stage2a-independent-acceptance-2026-12-09.md) has no human relevance labels and cannot choose a compiler winner.

## Question and controls

Test whether source-aware query construction retrieves more relevant, diverse, question-sufficient evidence per allocated record slot and per request than the Original deterministic and scoped deterministic compilers. Hold the **saved planning generations, selected S0 plans, source routing, selector, question, record allowance, rank start and evaluation protocol fixed** within every paired comparison. Use the same query compiler input bytes and the same index-time window as far as the sources permit. Do not combine new planner or selector changes with compiler arms. The Stage 2A six-arm experiment stays frozen and is reported separately.

An initial development panel may reuse the three Stage 2A questions to debug syntax and accounting, but should not support a general effectiveness claim. Freeze a larger, independently selected question set across medical and technical topics before testing hypotheses. Keep an untouched holdout sealed until the candidate rules, thresholds, annotation rubric and analysis plan are fixed. Owner approval is required for holdout release and gold-label acceptance.

## Candidate matrix

Each row is a compiler arm applied to the **same fixed plans**. Separate source-specific substudies when an arm only applies to PubMed or arXiv. Do not rank a PubMed-only feature on an arXiv question.

| Arm | Mechanism to test | Isolation / hypothesis |
| --- | --- | --- |
| O | Original deterministic precise compiler | Historical production-style baseline; measure its native translation and recall rather than assume superiority. |
| S | Scoped deterministic compiler | Frozen Stage 2A baseline; local intent preservation may improve relevance but exact constraints may lower yield. |
| P-field | PubMed source-specific `[tiab]` and publication-type structure | Explicit field scope could improve precision; tagged terms disable automatic term mapping and may lower recall. |
| P-MeSH | PubMed MeSH OR title/abstract wording | Controlled vocabulary may recover synonyms; newly indexed records may lack MeSH, so retain a text-word path. |
| A-cat | arXiv category-aware title/abstract/all fields | A category constraint may improve precision but exclude cross-category work. |
| Syn | Curated, bounded synonym OR groups around key concepts | More recall at fixed slots, with a possible precision and duplicate penalty. Track the versioned synonym list. |
| Bool | Explicit Boolean groups for interventions, population and outcomes | Tests whether separating required and optional concepts avoids accidental long conjunctions; reject unsupported alternatives before execution. |
| LLM | Model-generated source query under a fixed schema and fixed prompt | May capture paraphrases; requires separately approved model, token ceiling, request budget, maximum cost and deterministic saved outputs. No live paid call is part of this proposal. |
| Hybrid | Deterministic required anchors plus bounded model-suggested optional terms | Tests incremental value of model suggestions with anchors held fixed; shares the LLM authorization and audit requirements. |

PubMed supports MeSH, `[tiab]`, publication-type fields and automatic term mapping, but fielded terms change that mapping; compare the actual ESearch translation, not only submitted text. The arXiv API supports `all`, title, abstract and category fields. Its API asks clients to space requests by at least three seconds. [PubMed help](https://pubmed.ncbi.nlm.nih.gov/help/) · [arXiv query fields](https://github.com/arXiv/arxiv-docs/blob/develop/source/help/api/user-manual.md) · [arXiv API terms](https://info.arxiv.org/help/api/tou.html).

## Execution and budgets

1. **Offline compile gate:** preserve every source plan and compile all arms; report failures and forbidden broadening before contacting a source. Freeze expression hashes and all configuration fields.
2. **Development pilot:** use at most 20 native record slots per arm/question, allocated across the same selected steps; fixed top-rank retrieval, no automatic relaxation, same source-specific request spacing, no model screening. Keep failures and zero results in the denominator. A small representative pilot establishes feasibility, not a winner.
3. **Paired main run:** run all eligible compiler arms for the same saved plan/question blocks, interleaving arm order to reduce index-time bias. Deduplicate identical physical keys while retaining logical arm attribution. Persist every raw response and checkpoint outside Git. Record HTTP count, cache hits, retries, response translation, total matches and parsed losses. Require separate owner authorization for academic API volume.
4. **Blind review:** pool unique `(question, paper)` units across arms, conceal compiler identity and rank, then obtain independent human grades with at least a disagreement/adjudication protocol. Preserve unjudged units; never promote model or synthetic grades to gold. Review design and labels require owner acceptance.
5. **Holdout:** apply the frozen selected compiler rules once, with the same budget and no post-hoc tuning. Do not release holdout results into development decisions before the acceptance gate.

The fixed **20 slots per arm/question** follows the Stage 2A allowance for comparability; it is a design budget, not a guaranteed number of returned papers or HTTP requests. Paid LLM arms require a separately specified provider, exact model, request and token ceiling, maximum price, latency bound, fallback behavior and question objective before approval.

## Metrics and decisions

Primary metrics: independently reviewed relevant unique `(question, paper)` yield per **nominal** and **attempted** slot; precision among judged units; and known-positive reference-set recall where the reference set is independently assembled. Report coverage of judgments, incomplete searches and zero denominators explicitly. Secondary metrics: direct-grade yield, duplicate fraction, concept/comparator coverage from explicit annotations, source translation warnings, compile/transport/parse failure rates, marginal contribution by query, cross-arm overlap, requests and latency per relevant unit. Scientific evidence strength and sufficiency for the original question need separate human review; a high relevance grade alone does not establish them.

Analyze paired within-question differences and uncertainty intervals; do not treat S0/S1/S2 projections or duplicate physical searches as independent samples. Break down medical versus technical questions and source-specific effects. A candidate fails the release gate if it weakens required anchor preservation, increases unreviewed/missing outcomes, has unstable compilation or unbounded request/cost behavior, or improves one metric by merely duplicating already found papers. No threshold or winner is set until the owner approves the dataset and analysis plan.
