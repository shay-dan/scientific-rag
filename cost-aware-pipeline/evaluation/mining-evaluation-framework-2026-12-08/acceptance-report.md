# Acceptance report — external mining evaluation framework (2026-12-08)

## Revision

| Item | Value |
| --- | --- |
| Worktree / branch | `C:\src\scientific-rag-mining-eval` / `research/mining-evaluation` (verified; no new branch or worktree) |
| Base | `137cbbb95c771c202bf927697c48facc5d4d3008`, clean working tree |
| Implementation commit | `0505ca4b4001fcb177017170519ad0c1797d66bd` |
| Example outputs commit | `1a5c229f3e23cf1ec3a610a7a0ed6dd9dfebe50e` |
| This report | committed after the two commits above |
| Push / merge / deploy | none |

Every change is a new file: 52 files and 5,222 insertions before this report. No existing file was modified.

## Deliverables

* Package `cost-aware-pipeline/scripts/mining_evaluation/`, stdlib only, with Pandas optional:
  `identity.py`, `contracts.py`, `dataset.py`, `metrics.py`, `blinding.py`, `adapters.py`, `exports.py`,
  `synthetic.py`, `examples.py`, and `__init__.py` (the `MiningEvaluation` notebook facade).
* Tests: `cost-aware-pipeline/tests/test_mining_evaluation.py` (41 tests).
* Documentation: `cost-aware-pipeline/docs/mining-evaluation.md`. It covers definitions, denominators, missing-data rules, WP5 encoding and limitations.
* Example outputs: `synthetic/` (SYNTHETIC) and `historical-planning-mining-2026-12-01/` (unreviewed model labels) in this folder.

## Work packages

* **WP0: review and reuse.**
  * Reviewed `planning_mining/raw.py`, `evaluate.py`, `mining.py`, `replay.py`, `campaign.py` and `selection_v1.py`, the `planning/` package and the 2026-12-01 study artifacts.
  * No existing PMID/DOI/arXiv normalization or cross-source deduplication existed. `evaluate.py` deduplicated by raw native ID within (arm, question).
  * The new code consumes the existing formats through adapters: `raw.py` `results.jsonl`, the published `searches.jsonl`/`labels.jsonl`, and Stage 1B planner row fields.
  * No existing module was changed. The frozen Stage 1B planning code, prompts, schemas and selectors are not imported or modified.
* **WP1: identity.**
  * PMID, DOI and arXiv normalization. arXiv versions merge, and DataCite arXiv DOIs are treated as aliases.
  * Union-find merging on exact identifiers only, which reconciles PubMed and arXiv records through a shared DOI.
  * A component that would join two distinct identifiers of one kind is not merged. It is reported as a conflict, and bare lookups by the ambiguous identifier return nothing.
  * Records without identifiers get unique `unidentified:` keys.
  * Title matches are advisory only.
  * `paper_table()` maps each paper to its queries, plans, searches and configurations.
* **WP2: contracts.**
  * `ExperimentConfiguration`, `ResearchQuestion`, `SearchExecution` (5 statuses), `DiscoveredPaper`, `SearchOccurrence`, `RelevanceJudgment` (0-3, or `None` for unjudged; assessor kind and review flag; `is_gold`), `KnownPositive`, `ConceptAnnotation`, `MetricValue`, `EvaluationResult`.
* **WP3: metrics.**
  * All requested metrics are implemented, each with a numerator, denominator, excluded count and note.
  * A zero denominator gives `None`, not 0.
  * Relevant yields are flagged as lower bounds when labels are incomplete.
  * Known-positive recall is labelled reference-set recall.
  * Marginal contribution is reported two ways: leave-one-out and in execution order.
  * Arm overlap is reported per question and pooled, for all papers and for relevant papers only.
  * Concept and comparator coverage come from explicit annotations only, with statuses covered / not_observed / unassessed.
* **WP4: blinding.**
  * HMAC-keyed reproducible ordering and opaque IDs.
  * The annotator file carries question, title and abstract only, with formula-safe CSV.
  * A private key maps entries back to arms, plans, queries and searches.
  * CSV/JSON import validates unknown IDs, wrong questions, out-of-range labels and conflicting duplicates; any error rejects the whole file. Blank labels stay unjudged.
  * Comparisons can be pooled or grouped by any search or configuration field.
  * CSV and JSON exports are provided, and every table method accepts `frame=True`.
* **WP5: compatibility.**
  * Prompt, schema, selector, query strategy, screening and adaptive/reserve arms are encoded as configuration data.
  * `generation_group` records arms that share an upstream generation, and `generation_report()` flags them as paired rather than independent.
  * `configuration_from_planner_row` groups the S0/S1/S2 projections and selector views of a shared-projection campaign into one generation group.
  * None of the mechanisms themselves is implemented.

## Test results (executed here)

Reference environment: an image built from this worktree with the repository `Dockerfile` (`python:3.11-slim`, requirements + constraints), tagged `scientific-rag-mining-eval:local`.

| Command | Collected | Passed | Failed | Errors | Skipped |
| --- | --- | --- | --- | --- | --- |
| `docker run --rm -v <tests>:/app/tests:ro scientific-rag-mining-eval:local python -m unittest tests.test_mining_evaluation -v` | 41 | 41 | 0 | 0 | 0 |
| `docker run --rm -v <tests>:/app/tests:ro scientific-rag-mining-eval:local python -m unittest discover -s tests` | 1379 | 1313 | 3 | 1 | 62 |
| `docker run --rm scientific-rag-mining-eval:local python -m compileall -q app src model_policy.py run_api.py scripts/mining_evaluation` | — | ok | — | — | — |

The three failures and one error in the full suite predate this work. They are not caused by it:

* Failing tests:
  * `test_benchmark_infrastructure` (one failure and one error);
  * `test_benchmark_r6b` (one failure);
  * `test_benchmark_replay_compat` (one failure).
* Cause: `hash_mismatch` on `tests/fixtures/benchmark_r6a/*`. This Windows worktree has `core.autocrlf=true`, so `git ls-files --eol` shows the fixtures as `i/lf w/crlf`, and their SHA-256 values differ from the manifest.
* The same 4 tests fail identically in a container with `scripts/mining_evaluation` deleted: 75 run, 3 failures, 1 error.
* CI checks out LF files; that run was not reproduced here.

Coverage of the WP6 test requirements:

* duplicate and ambiguous identities;
* missing and invalid identifiers;
* incomplete and conflicting labels;
* zero denominators and empty scopes;
* empty, failed, uncompiled and unexecuted (reserve) searches;
* papers shared across arms;
* blinding reproducibility and seed dependence;
* blinding leakage;
* CSV and JSON annotation round trips;
* import validation;
* hand-computed metric values;
* Pandas frames (pandas 3.1.2 is present in the image, so the test ran);
* byte-identical example regeneration.

Historical compatibility tests re-derive the published `searches`, `parsed`, `unique`, `duplicate_fraction`, `budget`, `zero_results` and `question_grades` for all 15 rows of `planning-mining-2026-12-01/metrics.csv`. All match.

Integration tests (`RUN_INTEGRATION_TESTS=1`) were not run. The package has no database, Redis or API code.

## Cost, security, production impact

* Paid LLM calls: 0. Live PubMed/arXiv requests: 0. Network access during tests: none.
* No production, API, worker, prompt, schema, selector, migration or dependency changes.
* No relevance labels were created. Synthetic labels are marked `assessor_kind="synthetic"`, and historical labels are imported as unreviewed `model` judgments; `gold_judgments` = 0 for both.
* External titles and abstracts are treated as untrusted data: CSV cells that begin with formula characters are neutralized.

## Limitations

* Only exact identifiers reconcile papers. A PubMed record without a DOI is not linked to its arXiv preprint.
* The model is one label per (question, paper). There is no inter-annotator agreement or adjudication.
* No significance testing. Arms with shared generations need paired analyses.
* The historical re-tabulation uses question-level `overall` grades. The study's step-level grades are not modeled.
* `relevant_per_allocated_slot` counts slots of failed searches as consumed allocation, as documented. Other conventions can be computed from the `__num` and `__den` columns.
* `docs/roadmap.md` was not updated, because this is a research assignment and not a roadmap stage.
