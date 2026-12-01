# Planning and mining study · 1 December 2026

**Keep Ponytail V3 and the scoped compiler selectable for research. Keep the original compiler as the production default.** All three questions reached finished mining with live academic sources. The scoped strategy retrieved useful papers in all three gout directions. It traded precision for diversity in the lymphoma question and returned zero results for the RLHF and instruction-tuning comparison. The evidence supports local intent preservation and further evaluation. It does not establish a general retrieval winner.

## What ran

The dedicated branch started clean at `349c5b3883137de4c1a7ec143f0683ee49bcd4f9`. The baseline inventory records the production call graph, cache boundaries, source filters and provider configuration inspected before implementation. The run stopped at the return from `Orchestrator.run_mining_operation`. The private delivery manifest records the final commit. [Baseline inventory](baseline.md)

The supplied V3 outputs were reconstructed as three validated plans with 3, 4 and 3 academic steps. The supplied text determined the subqueries, original entities and source choices. Domains were reconstructed from the question categories. The reasoning field explicitly identifies missing historical reasoning. All arms reused the same frozen bytes. The actual gateway role for planning is `orchestrator`. The study verified a singleton Groq route and model `openai/gpt-oss-120b` and permitted four steps. All planning responses were replayed through the production prompt and JSON parser. Historical model latency, token use, empty-plan frequency and prompt-comparison results could not be independently reproduced from these fixtures. The ten supplied subqueries reproduced the broad-query collapse. The original 42-query archive was unavailable.

## Native retrieval and fair comparison

The diagnostic harness issued ESearch sorted by relevance and one batch EFetch per nonempty PubMed search. It used arXiv’s Atom endpoint sorted by descending relevance. Each arm received 20 record slots per question, allocated 7/7/6 or 5/5/5/5. Every query started at native rank 1. No date restriction, gatekeeper, lexical filter, screening, PMC section expansion or vector operation affected this comparison. The source-aware production adapters were inspected first. The diagnostic requests expose native metadata that those adapters discard or transform. [PubMed search documentation](https://pubmed.ncbi.nlm.nih.gov/help/) · [arXiv API manual](https://info.arxiv.org/help/api/user-manual.html)

The primary arms were the original precise compiler, minimal formatting and the scoped compiler. The original broad and relaxed expressions were additional, independently budgeted arms. The original precise arm retained its clinical-filter rule. It did not trigger on these three original questions. Minimal PubMed formatting retained the planner’s words for native mapping. Minimal arXiv formatting joined contiguous spans with fielded phrase clauses. Scoped formulation kept local content spans and added missing, grounded disease or population context. Its precise expression retained design and outcome facets. A relaxed attempt can remove those facets while retaining local interventions and context.

Across five arms there were **50 logical searches, 65 live metadata requests and 246 ranked record occurrences**. The primary arms account for 126 occurrences and the fallback controls account for 120. Identical expression/limit pairs could reuse a successful response within a run. Reused slots counted against the allowance. All requests completed without transport retry or error. Raw bodies, native ranks, parameters, timings, totals, translation warnings and normalization outputs are retained locally. PubMed returned book chapters among journal citations. Reprocessing the original XML with chapter support reconciled all 246 occurrences, with zero parse losses and zero missing abstracts in this sample. The initial raw results still identify the records the first parser could not normalize. [Submitted expressions and native IDs](searches.jsonl)

## Document judgments and retrieval results

One Codex assessor assigned two grades per search occurrence using the retrieved title and abstract, one for the specific step and one for its contribution to the original question. The 106 pooled papers were ordered by a hash with strategy and rank omitted from the judgment queue. The assessor had seen some representative results during debugging, so masking was partial. Grade 0 means irrelevant, 1 means background, 2 means supporting evidence, and 3 means directly relevant to the particular objective. A pilot can directly address a trial-search objective while only supporting the broader effectiveness question. A single-arm study can contribute comparison evidence without measuring head-to-head effects. Mechanistic studies, trials, secondary syntheses and indirect comparisons retain their evidence types in the judgments. The labels are provisional and have no independent human adjudication. [Paper-level rationales and grades](labels.jsonl)

The numerator below counts returned occurrences judged at least grade 2 for their step. Every denominator is 20, including unused slots. Unique and duplicate counts, per-query native totals, original-question grades, coverage, warnings, latency and fallback-arm metrics are in the CSV. [Complete metrics](metrics.csv)

| Question | Arm | Returned | Unique | Relevant / 20 | Direct occurrences | Steps with supporting evidence |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Gout | Original precise | 20 | 17 | 0/20 | 0 | 0/3 |
| | Minimal | 7 | 7 | 4/20 | 1 | 2/3 |
| | Scoped | 8 | 8 | 7/20 | 4 | 3/3 |
| Lymphoma | Original precise | 20 | 10 | 14/20 | 0 | 4/4 |
| | Minimal | 11 | 11 | 6/20 | 3 | 2/4 |
| | Scoped | 19 | 18 | 12/20 | 3 | 4/4 |
| LLM hallucinations | Original precise | 20 | 14 | 11/20 | 9 | 2/3 |
| | Minimal | 7 | 7 | 6/20 | 3 | 1/3 |
| | Scoped | 14 | 13 | 11/20 | 6 | 2/3 |

**PubMed.** The original cherry-extract expression admitted generic management papers and returned 2,563 total matches. Scoped formulation returned two matches, both pilot-related publications. Those two identifiers do not imply two independent efficacy trials. Adding the grounded disease to the herbal-supplement search retained its intervention. The turmeric search retrieved a directly relevant mechanistic study and an indirect arthritis review. The original lymphoma searches imposed both arms throughout. Scoped searches retrieved 18 distinct papers, including single-arm outcomes and reviews. The original precise arm had more supporting occurrences. Its median-quality implications cannot be inferred from counts alone. Untagged searches produced native translations, and PubMed reported ignored phrases on all seven minimal medical queries.

**arXiv.** The original precise expression for the alignment step omitted both named methods and matched 2,856 records. The scoped expression retained RLHF, instruction tuning, hallucination suppression and large language models as conjunctive phrases. It matched zero. The scoped retrieval-augmentation step matched 809 records. Preserving the terms fixed demonstrable text loss, but exact phrases and conjunctive relationships can overconstrain retrieval. The three questions provide no basis for estimating literature-wide recall. No reference set was accepted.

The original broad and relaxed rungs each collapsed to one expression per question. Their five-arm tables expose repeated IDs and overlap. Lower warm-cache time on those rungs includes memoization. The aggregate observed times summed across questions were 15.45 seconds for original precise, 13.60 seconds for minimal and 14.59 seconds for scoped. These were single sequential observations during a changing external index.

## Finished mining and representative traces

The real orchestrator rendered the frozen V3 prompt and parsed reconstructed outputs. The real gatekeeper chain rendered the original question, one step and its siblings. Fixture reviews kept all ten steps at score 1.0. The real source policy retained the seven PubMed and three arXiv assignments. Production source clients, parsing, PMC identity checks, section selection, lexical filtering, retry logic, screen thresholds, deduplication behavior and final preparation executed. Screening responses were simulated as uncertain with confidence 0.5. The PubMed mock assigned background as evidence role. This exercises retention, grouping and budget logic. It cannot measure live model screening quality.

| Question | Returned occurrences | Parsed candidate rows | Screened papers | Retained occurrences | Unique final papers | Final chunks | Live mining journey |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Gout | 6 | 6 | 6 | 6 | 6 | 21 | 16.05 s |
| Lymphoma | 8 | 8 | 8 | 8 | 7 | 20 | 21.41 s |
| LLM hallucinations | 20 | 20 | 4 | 4 | 4 | 4 | 6.88 s |

- **Q1.** Three original directions survived the gate and source policy. The cherry-extract step retained PMIDs 32453288 and 30870252. Two abstracts and six eligible PMC sections became eight chunks. The other two directions yielded five and eight chunks. Their IDs and all three expressions are recorded in the inventory and trace.
- **Q2.** Four directions survived. The CAR-T-only step retained PMIDs 32616000 and 32401634. The bispecific and direct-comparison steps both contributed PMID 38696731. The return contract counts chunks and can contain repeated paper contributions across steps. An inventory counted by native ID therefore contains seven distinct papers. The screening prompt already permits evidence for one aspect of a comparison. These tests found no basis to weaken its population and intervention checks.
- **Q3.** The general and RAG steps each returned ten native arXiv records. Each step passed two to screening and explicitly marked the remaining eight as over the lexical candidate limit. The alignment step completed with zero records. All four screened papers were retained. The shortfall in alignment evidence is visible in the finished result.

The live mining operation used **50 academic HTTP requests**. A network-isolated replay consumed all 50, reproduced the complete document inventories and decisions, and matched each of 18 mock screening responses to exactly one paper. The private paper ledger has one row per native occurrence with rank, source metadata, expression, decision and prepared chunk count. The production return contract exposes the source inspectors alongside the documents. [Machine-readable mining inventory](mining-summary.json)

The private controlled directory is `logs/planning-mining-2026-12-01/` at the workspace root. In it, `frozen.json` contains the research inputs, `raw-control/` and `raw-candidate/` contain request logs and hash-named bodies, and `normalized.jsonl` contains reprocessed metadata. `mining-live/events.jsonl` is the complete collected live-source trace. `mining-audit/events.jsonl` is the linked replay trace. Filter by `question_id` and `search` for each journey. The final event for each question includes the full accepted content and metadata. Rendered prompt hashes, fixture responses, parsed plans and schema are recorded. Automatic approval review rejected persisting full questions and rendered prompts in diagnostics under the repository logging rule. Full rendered prompts and unavailable historical provider responses are therefore absent. The input fixture stays separate. [Execution and artifact guide](reproduce.md)

## Engineering, verification and decision

The experimental selector and all production changes, their tests, remaining uncertainties and rollback are documented separately. The delivery includes a complete base-to-final patch and complete before/after source in the private review bundle. [Implementation decisions](changes.md)

The canonical baseline collected 1,277 tests, with 1,217 passes and 60 skips. The delivered production changes collected 1,292 tests, with 1,232 passes and 60 skips. All 90 focused tests passed. All 59 PostgreSQL/pgvector and Redis integration tests passed. The baseline Windows checkout had four failures/errors from fixture byte hashes. Running against the exact committed LF fixture bytes corrected the environment without changing any historical file. Test invocations, durations and preliminary runs appear in the verification record. [Verification record](verification.md)

Actual paid provider invocations were **zero**. Model input tokens, output tokens, reasoning tokens, cached tokens and finish metadata are unavailable for the original planner runs. The reproduction transmitted zero model requests and incurred zero model charges by construction. No hidden reasoning was requested. Source HTTP durations and job elapsed times are recorded separately from model usage.

Keep production selection on the original planner/compiler pending owner review. The measured next research question is whether a less restrictive technical relaxation can recover evidence for the alignment step under the same allowance. A fresh, independently judged question set would test generalization. New entity models, literature-derived expansion, second-pass retrieval, a unified source adapter registry, embeddings and synthesis remain deferred. No deployment, PR or merge was performed.
