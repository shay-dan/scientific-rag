# External mining evaluation framework

`scripts/mining_evaluation/` evaluates external paper mining (PubMed, arXiv) offline.
It is research tooling. It is not imported by the API, worker or production pipeline. It makes
no network, model or provider calls and never generates relevance labels. It uses only the
standard library. Pandas is optional and needed only for `frame=True`.

| Module | Purpose |
| --- | --- |
| `identity.py` | PMID / DOI / arXiv normalization, conservative identity resolution, advisory title duplicates |
| `contracts.py` | Typed dataclass contracts and `Relevance` labels 0-3 |
| `dataset.py` | Validated `MiningDataset`, identity resolution, paper/query/plan/experiment mappings, reports |
| `metrics.py` | Yield, precision, recall, failure rates, efficiency, marginal contribution, overlap, concept coverage |
| `blinding.py` | Reproducible blinded pooled annotation export, private key, validated import |
| `adapters.py` | Generic rows, `raw.py` results, the published 2026-12-01 study, Stage 1B planner rows |
| `exports.py` | CSV (formula-safe) and JSON writers, optional `to_frame` |
| `synthetic.py` | **Synthetic** engineering fixture (not evidence) |
| `examples.py` | Regenerates the example outputs |

## Reuse of existing code (WP0)

| Existing | Relationship |
| --- | --- |
| `scripts/planning_mining/raw.py` (`pubmed_records`, `arxiv_records`, `results.jsonl`) | Consumed by `adapters.from_raw_results`. `raw.py` is not imported because it pulls in `requests` and the legacy pipeline. |
| `scripts/planning_mining/evaluate.py` (`pool`, `metrics`) | Its metrics are a per-(arm, question) special case. The new module generalizes them to arbitrary groupings with explicit denominators. `evaluate.py` is left unchanged so the historical study stays reproducible. Its published counts are re-derived in tests. |
| `evaluation/planning-mining-2026-12-01/` | Loaded read-only by `adapters.load_planning_mining_study`. Historical files are not modified. |
| `src/scientific_rag/planning/*`, `selection_v1.py`, `replay.py`, `campaign.py` | Not imported or changed. `configuration_from_planner_row` reads only the field names of planner rows (`call_id`, `prompt_variant`, `schema`, `generation_schema`, `selection_policy`, `campaign_id`, `repetition`). |

## Units

* **Search**: one logical search planned or issued by one configuration for one question
  (`SearchExecution`). Status values:
  * `ok`: at least one record returned.
  * `zero_results`: the source answered with no records.
  * `compile_failed`: no executable expression; nothing was submitted.
  * `request_failed`: submitted, but no usable response.
  * `not_executed`: planned but deliberately not run, such as an unactivated reserve.
* **Occurrence**: one ranked returned record (`SearchOccurrence`). Records that a source
  identified but that could not be parsed are counted as `lost_records`, not occurrences.
* **Paper unit**: one unique `(question_id, paper_key)`. Relevance is per question, so the
  same paper found for two questions is two units.

## Identity rules (WP1)

* PMID: digits only, without leading zeros. Accepts `PMID:` prefixes and PubMed URLs.
* DOI: lower-cased, with `doi:` and resolver URL prefixes, URL-encoding and trailing punctuation removed. It must match `10.NNNN/…`.
* arXiv: the version-less ID (`2407.09417`, `hep-th/9901001`). Accepts `arXiv:` prefixes and abs/pdf URLs.
  Versions of one arXiv paper are merged. The DataCite DOI `10.48550/arXiv.<id>` is an alias of the arXiv ID.
* Records are merged only through equal normalized identifiers (union-find across PMID, DOI and arXiv).
  This allows PubMed ↔ arXiv reconciliation through a shared DOI.
* If a merge would join two different PMIDs, arXiv IDs or DOIs, nothing in that component is merged:
  * each record keeps its native-ID key and gets status `conflict`;
  * the conflict is reported;
  * a bare lookup by the shared ambiguous identifier returns nothing.
* Records with no valid identifier get a unique `unidentified:` key and are never merged.
* Titles are never used to merge. `identity_report()["possible_duplicates"]` lists matching normalized title + year pairs for manual review only.
* Canonical key priority: `pmid` > `arxiv` > `doi`.
* `paper_table()` lists, for each unit, its configurations, plans, queries, searches, occurrence count, best rank, label and known-positive flag.

## Labels and judgments (WP2)

`Relevance`: 0 irrelevant, 1 background, 2 relevant, 3 directly answers the question.
Relevant means label ≥ 2.

* `label=None` marks a pair as explicitly unjudged. A pair with no judgment is also unjudged. Unjudged is never treated as irrelevant.
* Every judgment records `assessor_kind` (`human`/`model`/`synthetic`/`unknown`) and `reviewed`.
  `is_gold` is true only for reviewed human labels. `judgment_report()` counts gold and non-gold judgments separately.
* Conflicting labels for one pair raise an error by default. With `judgment_conflicts="unjudged"` the pair becomes unjudged and the conflict is reported.
* Judgments for papers that were never retrieved are reported as `unmatched`.
* `KnownPositive` references are matched through identity resolution. A reference that was never retrieved still counts in the recall denominator.

## Metrics (WP3)

Every ratio is a `MetricValue` with `numerator`, `denominator`, `excluded` and `note`.
A zero denominator gives `value=None` with the note "undefined: zero denominator", never 0.
`flat()` rows expose `<metric>__num`, `<metric>__den` and `<metric>__excluded` columns.

| Metric | Numerator / denominator |
| --- | --- |
| `unique_papers` | unique (question, paper) units in scope |
| `unique_relevant_papers`, `unique_direct_papers` | judged label ≥ 2 / == 3. **Lower bound** when unjudged > 0 (see note) |
| `precision_among_judged` | label ≥ 2 / judged units; `excluded` = unjudged |
| `known_positive_recall` | found references / references for questions in scope; `excluded` = questions without references. Reference-set recall, **not exhaustive** |
| `duplicate_rate` | (occurrences − unique units) / occurrences |
| `zero_result_rate` | `zero_results` / answered (`ok` + `zero_results`) |
| `compilation_failure_rate` | `compile_failed` / searches excluding `not_executed` |
| `request_failure_rate` | `request_failed` / submitted (`ok` + `zero_results` + `request_failed`) |
| `judgment_coverage` | judged units / unique units |
| `relevant_per_allocated_slot` | unique relevant / Σ `allocated_slots` of searches other than `not_executed`. Undefined if any allocation is missing (`excluded` = count) |
| `relevant_per_executed_search` | unique relevant / submitted searches |
| `marginal_contributions` | per search/query/plan in a group: `exclusive_*` (found by no other element in the group) and `incremental_*` (new in execution order) |
| `configuration_overlap` | per question and pooled (`*`): intersection, only-A/only-B, Jaccard, overlap coefficient; optional `relevant_only` |
| `concept_coverage` | per concept/comparator: `covered` / `not_observed` / `unassessed`, from explicit `ConceptAnnotation`s only. `coverage_summary` reports coverage of assessed and a lower bound over declared concepts |

Scope is defined by the caller: `summarize(ds, by=(...), **filters)`.
`by` and filters accept any `SearchExecution` field or `ExperimentConfiguration` field/attribute, such as `schema`, `selector`, `planner_prompt` or `query_strategy`.
`by=()` pools everything. When a scope spans several configurations, a paper found by more than one arm counts once for yield and once per occurrence for duplication.

## Blinded comparative evaluation (WP4)

```python
pool = ev.blind(seed="owner-private-seed")        # all arms pooled; one row per (question, paper)
pool.write("annotation-round-1")                  # *-blinded.csv/json for annotators, *-PRIVATE-key.json
ev2 = ev.with_annotations("completed.csv", pool.key, assessor_kind="human", reviewed=True)
```

* Ordering is an HMAC-keyed permutation, so the same inputs and seed always give the same file.
  A different seed gives different IDs and order over the same pool.
* Annotator rows contain only these fields: `blind_id`, `question_id`, `question`, `title`, `abstract`, `label`, `rationale`, `annotator`.
  Configuration, query, plan, rank, identifiers and occurrence counts are excluded.
  Cells that start with spreadsheet formula characters are prefixed with `'`.
* The private key maps each blind ID to its paper key, identifiers, configurations, plans, queries and searches.
* Import accepts CSV or JSON. A blank label stays unjudged; `missing_blind_ids` lists rows not returned.
* Import validates every row and raises `AnnotationValidationError` (nothing imported) for any of these:
  * an unknown ID;
  * a mismatched question;
  * a label outside 0-3;
  * conflicting duplicate rows.
* `assessor_kind` and `reviewed` are required arguments, so the provenance of imported labels is always stated.
* Unidentified records are excluded from pools by default (`include_unidentified=True` adds them).
  `include_judged=False` exports only papers not yet judged.

## Experimental compatibility (WP5)

The arms below are described as data. Nothing in this package implements or tunes them.

| Comparison | How to encode |
| --- | --- |
| Planner prompts | `ExperimentConfiguration.planner_prompt` |
| S0/S1/S2 schemas | `schema`, and `generation_group` for arms that project one generation |
| Candidate selectors | `selector`; `plan_id` = `adapters.planner_plan_id(row)` |
| PubMed/arXiv query formulation | `query_strategy`, `SearchExecution.source/expression/execution_key` |
| Paper screening | `screening`. Screen decisions can be recorded as extra configurations or in `attributes` |
| Adaptive mining / reserves | `adaptive_policy`. `SearchExecution.reserve` plus status `not_executed` or executed gives `reserve_searches_executed` |

**Shared generations.** In Stage 1B shared-projection mode, one planner generation per
(question, prompt, repetition) is projected to S0/S1/S2 and viewed through several selectors.
A six-arm comparison therefore does **not** contain six independent generations.
Arms that share an upstream generation get the same `generation_group`
(`configuration_from_planner_row` derives it from campaign, prompt, generation schema and repetition).
`generation_report()` flags such arms as paired, not independent.
Compare them with paired, per-question analyses, not as independent samples.

## Notebook use

```python
from scripts.mining_evaluation import MiningEvaluation
ev = MiningEvaluation.from_tables(configurations=cfg_rows, searches=search_rows, occurrences=occ_rows,
                                  judgments=label_rows, known_positives=kp_rows, questions=q_rows)
ev.summary(by=("schema", "question_id"), frame=True)
ev.marginal(unit="query_id", frame=True)
ev.overlap(relevant_only=True, frame=True)
ev.export("out/")             # CSV + JSON
```

Rows can come from `DataFrame.to_dict("records")`. Numeric strings and NaN cells are accepted.
Run from `cost-aware-pipeline/` so that `scripts` is importable.

## Historical artifacts

`MiningEvaluation.historical("evaluation/planning-mining-2026-12-01")` loads the published study.
Its five arms reuse one fixed plan per question, so they form one shared generation group.
Its 106 labels are **unreviewed model judgments**. They are imported as `assessor_kind="model", reviewed=False` from the question-level `overall` grade. Step-level grades are not used.
Tests re-derive the published `searches`, `parsed`, `unique`, `duplicate_fraction`, `budget`, `zero_results` and `question_grades` for all 15 rows.

## Example outputs

```powershell
python -m scripts.mining_evaluation.examples evaluation/mining-evaluation-framework-2026-12-08
```

* `synthetic/`: the synthetic fixture inputs, all metric tables, the blinded pool and its private key.
  The key is an example: real keys stay private.
* `historical-planning-mining-2026-12-01/`: a re-tabulation of the published study using its unreviewed labels.

## Limitations

* Only exact identifiers are reconciled. PubMed records without a DOI are not linked to their arXiv preprints.
* The `possible_duplicates` title report is advisory and needs manual review.
* One label per (question, paper). Multi-annotator agreement and adjudication are not modeled.
  Use separate datasets per annotator, or resolve labels before import.
* Concept coverage depends entirely on supplied annotations. There is no automatic concept detection.
* Known-positive recall is bounded by the reference set and is not absolute recall.
* No statistical tests or confidence intervals. With shared generations, use paired analyses.
