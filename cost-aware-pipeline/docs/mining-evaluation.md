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
| `adapters.py` | Generic rows (strict coercion), `raw.py` results, the published 2026-12-01 study, Stage 1B planner rows |
| `selector_retrieval.py` | Stage 2A frozen six-arm selector-retrieval manifest and checkpoint results |
| `coerce.py` | Strict scalar coercion for imported table rows |
| `exports.py` | CSV (formula-safe) and JSON writers, optional `to_frame` |
| `synthetic.py` | **Synthetic** engineering fixture (not evidence) |
| `examples.py` | Regenerates the example outputs |

## Reuse of existing code (WP0)

| Existing | Relationship |
| --- | --- |
| `scripts/planning_mining/raw.py` (`pubmed_records`, `arxiv_records`, `results.jsonl`) | Consumed by `adapters.from_raw_results`. `raw.py` is not imported because it pulls in `requests` and the legacy pipeline. |
| `scripts/planning_mining/evaluate.py` (`pool`, `metrics`) | Its metrics are a per-(arm, question) special case. The new module generalizes them to arbitrary groupings with explicit denominators. `evaluate.py` is left unchanged so the historical study stays reproducible. Its published counts are re-derived in tests. |
| `evaluation/planning-mining-2026-12-01/` | Loaded read-only by `adapters.load_planning_mining_study`. Historical files are not modified. |
| `src/scientific_rag/planning/*`, `selection_v1.py`, `replay.py`, `campaign.py` | Not imported or changed. `configuration_from_planner_row` reads only the field names of planner rows (`call_id`, `prompt_variant`, `schema`, `generation_schema`, `selector` / `selection_policy` / `actual_selector`, `campaign_id`, `repetition`). |

## Units

* **Search**: one logical search planned or issued by one configuration for one question
  (`SearchExecution`). Status values:
  * `ok`: at least one record returned.
  * `zero_results`: the source answered with no records.
  * `compile_failed`: no executable expression; nothing was submitted.
  * `request_failed`: submitted, but no usable response. This includes a page that is empty
    although the source reported a positive total (`empty_page_despite_positive_total`).
  * `blocked`: never submitted because a guard stopped it (for example `source_circuit_open`,
    `cache="not_submitted"`). It is not a request and not a request failure.
  * `pending`: planned and executable, but no outcome is recorded yet.
  * `not_executed`: planned but deliberately not run, such as an unactivated reserve or a task
    with no budget.

  A scope containing `pending` or `blocked` searches is incomplete (`complete=False`,
  `incomplete_searches > 0`). Its numbers are provisional; do not rank arms on it.
* **Cache and physical requests**: `SearchExecution.cache` is `miss`, `hit`, `persistent_hit`
  or `not_submitted` (or unrecorded). `physical_id` names the physical task a logical search
  ran as (for a cache hit, the search whose result it reused). Several logical searches (arms
  sharing a plan, or a repeated key) can share one physical task. A search whose source
  returned IDs but whose records could not be parsed is `ok` with `lost_records`; it has zero
  usable evidence but is not a zero-result search. A failed fetch after a successful ID search
  (PubMed ESearch succeeded, EFetch failed) stays `request_failed` and its identified IDs are
  counted in `lost_records`; the placeholders are never papers.
* **Physical records**: an occurrence's physical record is `<physical_id>#<rank>`. Copies of
  one physical record attributed to several logical searches must be identical (otherwise the
  dataset is rejected), and they share one opaque key when they have no usable identifier, so
  copying one record to two arms does not create two papers. Distinct physical records without
  identifiers are never merged.
* `complete=True` means every scheduled outcome is resolved (none pending or blocked), not
  that every search succeeded; failures and losses are reported separately.
* **Occurrence**: one ranked returned record (`SearchOccurrence`). Records that a source
  identified but that could not be parsed are counted as `lost_records`, not occurrences.
* **Paper unit**: one unique `(question_id, paper_key)`. Relevance is per question, so the
  same paper found for two questions is two units.

## Identity rules (WP1)

* PMID: ASCII digits only, without leading zeros. Accepts `PMID:` prefixes and URLs on
  `pubmed.ncbi.nlm.nih.gov` or `www.ncbi.nlm.nih.gov/pubmed/` only. A malformed URL is an
  invalid identifier, never an exception.
* DOI: lower-cased, with `doi:` and resolver URL prefixes removed. Percent-decoding applies to
  resolver URLs only. Trailing punctuation is part of the DOI (`10.5555/x;` ≠ `10.5555/x`);
  it is stripped only when a reference is parsed from free text (`free_text=True`).
  It must match `10.NNNN/…`.
* arXiv: the version-less ID. Only the official formats are accepted:
  * new style `YYMM.NNNN` (0704–1412) or `YYMM.NNNNN` (from 1501), month 01–12, number ≥ 1,
    optional version `v1`, `v2`, … (no `v0`, no leading zero);
  * old style `archive[.SC]/YYMMNNN` dated 1991-08 to 2007-03, number ≥ 1
    (subject class kept, lower-cased: `math.gt/0309136`).

  Accepts `arXiv:` prefixes and abs/pdf URLs. An invalid arXiv-looking reference is unparseable.
  Versions of one arXiv paper are merged. The DataCite DOI `10.48550/arXiv.<id>` is an alias of
  the arXiv ID.
* A record whose explicit identifiers contradict its native ID (PubMed native ID ≠ `pmid` field,
  arXiv native ID ≠ DataCite arXiv DOI) is `quarantined`: it gets an opaque `quarantined:` key,
  is never merged, labelled or pooled, and is listed in `identity_report()["quarantined"]`.
* Records are merged only through equal normalized identifiers (union-find across PMID, DOI and arXiv).
  This allows PubMed ↔ arXiv reconciliation through a shared DOI.
* If a merge would join two different PMIDs, arXiv IDs or DOIs, nothing in that component is merged:
  * each record keeps its native-ID key (or an opaque `ambiguous:` key if it has none) and gets
    status `conflict`;
  * the conflict and its shared identifiers are reported (`ambiguous_identifiers`);
  * the shared identifiers are ambiguous: lookups by them return nothing, judgments by them are
    unmatched (`reason="ambiguous"`), and known positives by them are never found (they stay in
    the recall denominator and are counted in `known_positive_unresolved`).
* Opaque keys (`unidentified:`, `ambiguous:`, `quarantined:`) are internal handles, not
  identifiers. Unidentified and quarantined records are excluded from blinded pools by default;
  an `ambiguous:` record can be pooled and labelled only through its own opaque key.
* Records with no valid identifier get a unique `unidentified:` key and are never merged.
* Titles are never used to merge. `identity_report()["possible_duplicates"]` lists matching normalized title + year pairs for manual review only.
* Canonical key priority: `pmid` > `arxiv` > `doi`.
* `paper_table()` lists, for each unit, its configurations, plans, queries, searches, occurrence count, best rank, label and known-positive flag.

## Labels and judgments (WP2)

`Relevance`: 0 irrelevant, 1 background, 2 relevant, 3 directly answers the question.
Relevant means label ≥ 2.

* `label=None` marks a pair as explicitly unjudged. A pair with no judgment is also unjudged. Unjudged is never treated as irrelevant.
* Every judgment records `assessor_kind` (`human`/`model`/`synthetic`/`unknown`) and `reviewed`
  (a real boolean). `is_gold` is true only for reviewed human labels; every other label is
  **provisional**. `judgment_report()` counts gold and provisional pairs separately, and every
  summary row carries `label_status` (`gold`, `provisional`, `mixed (provisional)`, `no labels`)
  plus `judged_gold_papers` / `judged_provisional_papers`. `paper_table()` gives each unit's
  `label_provenance`.
* `label_policy="gold_only"` (on `MiningDataset`, `from_tables`, …) ignores provisional labels;
  they are counted in `ignored_by_label_policy`. The default `"all"` uses them but flags the
  results as provisional.
* `with_judgments(..., replace=True)` replaces earlier judgments for the newly judged pairs only.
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
| `relevant_per_allocated_slot` | unique relevant / Σ `allocated_slots` of searches other than `not_executed` (historical definition). Undefined if any allocation is missing (`excluded` = count) |
| `relevant_per_nominal_slot` | unique relevant / Σ `allocated_slots` of **all** planned searches (nominal budget) |
| `relevant_per_attempted_slot` | unique relevant / Σ `allocated_slots` of submitted searches |
| `outcome_coverage` | searches with a recorded outcome / searches other than `not_executed` |
| `searches_pending`, `searches_blocked`, `incomplete_searches` | counts; a scope with incomplete searches has `complete=False` |
| `logical_cache_hits` | submitted logical searches served from cache (`hit` / `persistent_hit`) |
| `physical_retrieve_invocations` | distinct `physical_id` with `cache="miss"`. Undefined if any submitted search has no recorded cache (`excluded` = count). Logical attribution (every arm counts a shared result) is separate from physical requests |
| `relevant_per_executed_search` | unique relevant / submitted searches |
| `marginal_contributions` | per search/query/plan in a group: `exclusive_*` (found by no other element in the group) and `incremental_*` (new in execution order) |
| `configuration_overlap` | one row per arm pair for every question either arm searched, plus pooled `*` (micro over (question, paper) units): intersection, only-A/only-B, Jaccard and overlap coefficient (None when the union is empty), `searches_a/b`, `incomplete_a/b`, `comparable` (both arms searched the question and both are complete). With `relevant_only`, `unjudged_a/b` count papers excluded as unjudged |
| `concept_coverage` | per concept/comparator: `covered` / `not_observed` / `unassessed`, from explicit `ConceptAnnotation`s only. `coverage_summary` reports coverage of assessed and a lower bound over declared concepts |

Scope is defined by the caller: `summarize(ds, by=(...), **filters)`.
`by` and filters accept any `SearchExecution` field or `ExperimentConfiguration` field/attribute, such as `schema`, `selector`, `planner_prompt` or `query_strategy`.
An unknown field name raises `ValueError` (it is never silently treated as missing).
`by=()` pools everything. When a scope spans several configurations, a paper found by more than one arm counts once for yield and once per occurrence for duplication.

## Blinded comparative evaluation (WP4)

```python
pool = ev.blind(seed="owner-private-seed")        # all arms pooled; one row per (question, paper)
pool.write("annotation-round-1")                  # *-blinded.csv/json for annotators, *-PRIVATE-key.json
ev2 = ev.with_annotations("completed.csv", pool.key, assessor_kind="human", reviewed=True)
```

* Ordering and blind IDs are HMAC-keyed over the seed, the dataset fingerprint, the question and
  the paper, so the same inputs and seed always give the same file. A different seed or dataset
  gives different IDs and order.
* Annotator rows contain only these fields: `blind_id`, `question_id`, `question`, `title`, `abstract`, `label`, `rationale`, `annotator`.
  Configuration, query, plan, rank, identifiers and occurrence counts are excluded.
  Cells that start with spreadsheet formula characters are prefixed with `'`.
* The private key (format `mining-evaluation-blinding-key/v2`) maps each blind ID to its paper key,
  identifiers, configurations, plans, queries and searches, and binds the pool to its origin:
  `dataset_sha256` (fingerprint of configurations, questions, searches and occurrences),
  SHA-256 digests of each item's exported question, title and abstract, and `mapping_sha256`
  over the whole mapping. A key whose mapping was edited is rejected.
* Import accepts CSV or JSON. Partial files are accepted: a blank label stays unjudged and
  `missing_blind_ids` lists rows not returned. Only `label`, `rationale` and `annotator` are editable.
* Import validates every row and raises `AnnotationValidationError` (nothing imported) for any of these:
  * an empty or unknown blind ID, or a mismatched question ID;
  * edited evidence: question, title or abstract differing from the exported digest
    (the `'` formula-escape prefix added on export is accepted);
  * a row without `blind_id`, `label`, `question_id`, `question`, `title` or `abstract`.
    Fields are required in **every row**, not across the file's columns. With
    `label_only=True` (explicit) a row needs only `blind_id` and `label`;
  * a label that is not an integer 0-3;
  * conflicting duplicate rows.
* `with_annotations` (and `import_annotations(..., dataset=ds)`) rejects a pool built from a
  different dataset. `allow_dataset_change=True` accepts a grown dataset only after re-verifying
  every imported item's paper and evidence against it.
* Labels that conflict with existing judgments raise an error; pass `replace=True` to replace them.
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

## Stage 2A selector retrieval

`selector_retrieval.from_selector_retrieval(manifest, results, selector_rows=...)` reads the frozen
six-arm manifest produced by the Stage 2A runner (`cell_30_selector_retrieval.py`): `plans`,
`mapping` (arm × question → plan) and compiled `tasks`, plus checkpoint results keyed by task
`search_id` and `task_sha256` (the runner's task hash). It does not compile, select or search.

* Each mapping yields one logical search per task of its plan:
  `search_id = "<arm>|<task search_id>"`, `physical_id` = task `search_id`,
  `question_id` = the original question, `plan_id` = the mapped plan.
  Arms that share a plan (D and E for Q2 in the frozen design) share physical tasks; each arm
  counts the result logically, and `physical_retrieve_invocations` counts it once.
* Task `formulation_error` → `compile_failed`; `no_budget` → `not_executed`; a ready task with no
  result → `pending`; otherwise the result is classified like raw results (`blocked`,
  `request_failed`, `zero_results`, `ok` with `lost_records`).
* Every checkpoint must carry `task_sha256` equal to the runner's hash of its manifest task, and
  every task field it repeats (source, expression, limit, subquery, …) must equal the manifest's;
  only the outcome fields the runner writes (`records`, `total`, `error`, `cache`, `warnings`,
  `translation`, `raw_ids`, `original_search_id`) may differ. A cache origin must be a task with
  the same request. `require_task_hash=False` is a compatibility mode for hashless legacy exports
  and still checks the task fields. Unknown tasks and conflicting duplicates are rejected.
  The hash binds a record to its task; it does not authenticate local JSON.
* Snapshot precedence (`load_selector_retrieval` / `read_snapshot`): `checkpoints/*.json` are
  authoritative (each file name must be the runner's hash of its task ID; `history/` is not
  read). The runner writes checkpoints before re-exporting `results.json`, so an interrupted run
  can leave a stale export. By default a `results.json` that disagrees with the checkpoints is
  rejected; `snapshot="checkpoints"` uses the checkpoints and ignores it. An export that is a
  consistent subset is accepted. Without checkpoints, `results.json` is used (export-only copy).
* `inventory(manifest)` reports the design counts. For the frozen manifest: 6 configurations,
  3 questions, 18 mappings, 17 distinct plans, 66 tasks (65 executable, 1 compilation failure),
  40 distinct executable search keys, 340 nominal slots over distinct plans, 70 logical searches
  and 360 logical slots over the 18 mappings, 9 routing changes.
* With `selector_rows`, configurations get the generation group of their planner rows, so
  B, C, D and E (one shared `ponytail_v3_hybrid` generation) are reported as paired. Each mapped
  row must match the manifest (campaign, question ID and text, prompt, schema, selector) and
  have a `call_id`; duplicate row IDs are rejected.
* `adapters.planner_plan_id(row)` includes the campaign ID and both the requested and the actual
  selector, so plans from independent campaigns never collide.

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

Rows can come from `DataFrame.to_dict("records")`. Coercion is strict and reports every bad row:
* integers (labels, ranks, counts, slots, order): int, integral float (`2.0`) or ASCII digit
  string. `2.9`, `"3.0"`, booleans and negatives are rejected;
* booleans (`reviewed`, `reserve`): `True`/`False` or the strings `true`/`false` (any case).
  `"yes"`, `1` and blanks are rejected; a human judgment must state `reviewed`;
* lists (`concepts`, `comparators`, `publication_types`): a list, or a `;`-separated string in
  tables. A bare string passed to a contract is rejected;
* blank cells and NaN are missing values.

Every `input-*.csv` written by `exports.write_csv` round-trips through `from_tables`.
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
* Paper metadata (title, abstract) comes from one deterministic representative record per unit
  (`metadata_record`); other records' metadata are not merged.
* Ambiguous and quarantined records need manual identity resolution before they can be labelled.
* Annotation integrity is checked with digests in the private key, not signatures: whoever holds
  the key can edit it consistently. `reviewed=True` records what the importer states; it is not
  proof that a human review took place.
* Selector-row validation checks metadata, not the plan content of the row (`response`).
* The `possible_duplicates` title report is advisory and needs manual review.
* One label per (question, paper). Multi-annotator agreement and adjudication are not modeled.
  Use separate datasets per annotator, or resolve labels before import.
* Concept coverage depends entirely on supplied annotations. There is no automatic concept detection.
* Known-positive recall is bounded by the reference set and is not absolute recall.
* No statistical tests or confidence intervals. With shared generations, use paired analyses.
