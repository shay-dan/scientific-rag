# External mining evaluation: audit remediation and data integrity corrections, acceptance report (2026-12-08)

## Scope and provenance

| Item | Value |
| --- | --- |
| Worktree / branch | `C:\src\scientific-rag-mining-eval`, `research/mining-evaluation` (local only, not pushed) |
| Base | `15ab96287a6e7b0388ba6530ac57c14eef5bfb02` (framework acceptance report) |
| Round 1: remediation commit | `7a5cf316326c088d59711afe7985ef4120f0a309`: code, tests, docs |
| Round 1: example outputs commit | `56e108e9a4bd0484c46d920e7ca8ad26139350a3`: regenerated example outputs |
| Round 2: integrity corrections commit | `f5858c464bf6f3d720a9bfc903fc57b34c153320`: P1–P8, tests, docs |
| Report commit | the commit that adds this file |
| Round 1 inputs | `MINING_EVALUATION_INDEPENDENT_AUDIT.md` and `MINING_EVALUATION_AUDIT_EVIDENCE.zip` (probe script, frozen handoff evidence) |
| Round 2 inputs | `MINING_EVALUATION_REMEDIATION_AUDIT.md` and `MINING_EVALUATION_REMEDIATION_EVIDENCE.zip` (`extra_probes.py`, prior probes) |

All test results below were produced at the final commit `f5858c4` unless stated otherwise.
The round 2 corrections did not change any example output: regenerating them produced
byte-identical files.
| Reference environment | Docker image `scientific-rag-mining-eval:local` (`python:3.11-slim`), run with `--network none` |

The framework was not redesigned. No planner, selector, mining algorithm or database retrieval
mechanism was added. Production code (`app/`, `src/`, the worker, the API) and the other
worktrees were not modified. There were no live searches, model or provider calls, push, merge
or deployment, and no scientific judgments were created. Every Stage 2A outcome below is
**synthetic**.

## Round 1: findings and changes

| Finding | Change | Regression tests (`tests/test_mining_evaluation_audit.py`) |
| --- | --- | --- |
| H1: the Stage 2A six-arm manifest could not be represented | New `selector_retrieval.py`. It reads the runner's `plans` / `mapping` / `tasks` and checkpoint results. One logical search is created per (mapping, task), with `physical_id` set to the task. Results are validated against the runner's `_retr_hash` (`task_sha256`). `inventory()` gives the design counts. Generation groups come from the selector rows. | `SelectorRetrievalAdapter` (always runs). `FrozenSixArmManifest` (needs `STAGE1B_HANDOFF`): it builds the manifest with the frozen runner code and checks every count and the synthetic outcomes. |
| H2: an ambiguous DOI resolved, was labelled and counted as a recall hit | Identifiers shared by a conflicting component are `ambiguous`. They never resolve, judgments on them are unmatched (`reason="ambiguous"`), and known positives on them stay in the recall denominator. A record without a native key gets an opaque `ambiguous:` key. Records whose native ID contradicts an explicit ID (PMID, or arXiv vs its DataCite DOI) are `quarantined`. | `AmbiguousIdentity` (4 tests) |
| H3: import coerced `2.9`→2 and `"False"`→reviewed; the committed CSVs did not round-trip | New `coerce.py` used by `from_tables`. Integers must be exact, booleans must be real booleans or `true`/`false`, `reviewed` is required for human judgments, and all row errors are collected. Contracts reject bare strings for lists and non-bool flags. Label provenance is explicit: gold vs provisional, `label_status`, `label_policy="gold_only"`. | `StrictImport` (6 tests, including committed example inputs round-trip) |
| H4: annotation import accepted edited evidence and pools from another dataset | Blinding key v2 binds the pool to the dataset fingerprint and holds per-item SHA-256 digests of question, title and abstract, plus a mapping digest. Import rejects a different dataset, edited evidence, empty or unknown IDs and corrupted keys. Partial files and label / rationale / annotator edits work. `allow_dataset_change=True` re-verifies item evidence. No signing framework. | `AnnotationIntegrity` (5 tests) |
| M1: invalid arXiv IDs accepted; DOI trailing punctuation collapsed | Official arXiv formats are checked: date range, digit count, number ≥ 1, version ≥ 1, and the old-style 1991-08 to 2007-03 window. DOI punctuation is kept except in free text. Bare DOIs are not URL-decoded. PMID URLs are accepted only on PubMed hosts, with ASCII digits only. | `ArxivDoiPmidNormalization` (3 tests) |
| M2: blocked searches counted as request failures; empty pages counted as zero results; no cache or physical accounting | Statuses `blocked` and `pending`; `cache`, `physical_id`, `generation_id`. `classify_outcome()` handles empty pages with a positive total and raw IDs that yield no records. New metrics: `physical_retrieve_invocations`, `logical_cache_hits`, nominal and attempted slot denominators, `outcome_coverage`, `complete`. | `SearchAccounting` (6 tests) |
| M3: overlap rows disappeared for empty arms; unjudged papers were hidden; unknown field names were ignored silently | There is now an overlap row for every arm pair and every question either arm searched, plus a pooled row. Jaccard is `None` when the union is empty. New columns: `comparable`, `searches_*`, `incomplete_*`, `unjudged_*`. Unknown `by` and filter fields raise `ValueError`. | `OverlapAndFields` (4 tests) |
| M4: planner plan IDs collided across campaigns | `planner_plan_id` includes the campaign and both the requested and the actual selector. `planner_generation_id` is added. | `PlannerProvenance` |

Intended behaviour changes covered by the original 41 tests are reflected in minimal test
edits in `tests/test_mining_evaluation.py`:

* a DOI test moved to `free_text=True`;
* `identifiers_of` now returns a 3-tuple;
* imports state `label_only=True` or pass a `dataset`;
* round-trip provenance is asserted.

No historical expectation changed.

## Round 1: independent probes (audit evidence script, Docker reference image)

| Probe | Before (15ab962) | After (7a5cf31, unchanged at f5858c4) |
| --- | --- | --- |
| Invalid arXiv IDs (`2407.9417`, `2413.12345`, `2400.12345`, `1412.12345`, `2407.00000`, `2407.09417v0`) | all accepted | all `None` (valid `0706.0001`, `1501.00001` kept) |
| DOI `10.5555/test;` | collapsed to `10.5555/test` | kept distinct |
| Ambiguous DOI lookup / label / recall | `doi:…`, label 3, recall 1.0 | `None`, no label, recall 0.0 |
| Native PMID 1001 with explicit PMID 1002 | merged into `pmid:1002` | A#1 `quarantined`, contradiction reported |
| Judgment `label=2.9, reviewed="False"` | label 2, reviewed truthy | `ContractError` |
| Committed example input CSV round trip | `ContractError` | loads |
| `concepts="compound A;marker"` | split into characters | `ContractError` |
| All-zero overlap | no rows | rows with `union=0`, `jaccard=None` |
| Relevant-only overlap with unjudged papers | hidden | `unjudged_a/b = 1` |
| `total=200`, no records | `zero_results` | `request_failed` (`empty_page_despite_positive_total`) |
| Raw IDs, no parsed records | `ContractError` | `ok`, `lost_records=2` |
| Edited title/abstract/question in annotation | accepted | `AnnotationValidationError` (3 errors) |
| Annotation from a different dataset | accepted | `AnnotationValidationError` |
| Same call ID in two campaigns | identical plan IDs | distinct |
| Pending / not-executed budget | no nominal denominator | `relevant_per_nominal_slot__den=20` |
| Circuit-open, never submitted | `request_failed`, rate 1.0 | `blocked`, 0 attempted, rate `None` |

## Round 2: data integrity corrections (P1–P8)

The second audit accepted the architecture and asked for seven narrow corrections. Each fresh
probe from `extra_probes.py` is now a regression test in `RemediationAuditProbes`
(`tests/test_mining_evaluation_audit.py`).

| Finding | Before (56e108e) | Correction | After (f5858c4) |
| --- | --- | --- | --- |
| P1: sparse annotation row bypass | A full first row satisfied the column check; a second row with only `blind_id` + `label` became a gold label | `blind_id`, `label`, `question_id`, `question`, `title` and `abstract` are required in every row; `label_only=True` (explicit) requires only `blind_id` + `label`; whole rows may still be omitted | Rejected: `row 3: missing required fields […]` |
| P2: checkpoint without hash | Accepted, attributed to the manifest task | `task_sha256` required for the reference format; `require_task_hash=False` is a legacy mode that still checks the task fields | Rejected: `no task_sha256` |
| P3: hash kept, task fields changed | Accepted | Every task field the checkpoint repeats must equal the manifest task (only the runner's outcome fields may differ); a cache origin must be a task with the same request | Rejected: `disagrees with its manifest task on ['expression', 'source']` |
| P4: stale `results.json` shadows newer checkpoint | Returned the stale PMID 1001 | Checkpoints are authoritative (file name must be the runner's hash of the task ID). A disagreeing `results.json` is rejected; `snapshot="checkpoints"` ignores it. A consistent subset export is accepted. `results.json` alone is used only without checkpoints | Rejected by default; `snapshot="checkpoints"` returns PMID 1002 |
| P5: EFetch failure erased lost IDs | `request_failed`, `lost=0` | Still `request_failed`, placeholders never papers, identified IDs counted as lost | `request_failed`, `lost=2` |
| P6: one physical record, two opaque papers | Two `unidentified:` keys, Jaccard 0.0 | Opaque keys derive from the physical record `<physical_id>#<rank>`. A cache hit's `physical_id` is its origin task. Copies that disagree are rejected. Distinct physical records are still never merged | One key, Jaccard 1.0 |
| P7: malformed PMID URL | `ValueError` raised | `urlsplit`, host and port errors mean an invalid identifier | `None`, reported in `invalid_identifiers` |
| P8: unrelated selector rows | Accepted; generation ID `unrelated|wrong` | Each mapped row must match campaign, question ID and text, prompt, schema and selector, and have a `call_id`; duplicate row IDs are rejected | Rejected with the differing fields listed |

One original test expectation changed as a direct consequence of P5:
`Adapters.test_raw_results_rows` now expects `lost_records == 2`. That count is the unparsed
EFetch record plus the fetch-failed ID; the old expectation of 1 encoded the defect. No other
test, expected hash or historical fixture changed.

The P4 probe as supplied names its checkpoint `one.json`. That name is also rejected because the
reference runner names checkpoints by task hash. The regression test uses runner-style names, so
it exercises the stale-export rule itself.

## Stage 2A frozen six-arm manifest

`tests/stage2a_reference.build_frozen_manifest` works as follows:

1. It verifies the handoff with `replay.verify_inputs`.
2. It executes the frozen notebook's `compile_queries` and the reference runner
   `cell_30_selector_retrieval.py` up to `# Safe preparation.`, with only `IPython.display`
   stubbed.
3. It builds the manifest exactly as the runner does.

Its own printout and `inventory()`:

| Count | Required | Observed |
| --- | --- | --- |
| Configurations | 6 | 6 (A–F) |
| Original questions | 3 | 3 (Q1–Q3) |
| Arm/question mappings | 18 | 18 |
| Distinct plans | 17 | 17 (D/Q2 and E/Q2 share one plan) |
| Tasks | 66 | 66 |
| Executable / compilation failures | 65 / 1 | 65 / 1 (`formulation_error`) |
| Distinct executable search keys | 40 | 40 |
| Nominal slots over distinct plans | 340 | 340 |
| Logical slots over the 18 mappings | 360 | 360 (20 per arm/question) |
| Logical searches | n/a | 70 |
| Routing changes | n/a | 9 |
| `task_sha256` equal to the runner's `_retr_hash` | n/a | all 66 |

The synthetic checkpoints cycle six outcome kinds per distinct key: ok, zero, failed,
ok-with-loss, blocked and pending. A repeated key is a `persistent_hit`. With these
checkpoints the adapter returns:

* 18 arm × question summary rows;
* statuses: ok 26, zero_results 14, blocked 12, pending 10, request_failed 7, compile_failed 1;
* pooled: `searches_attempted` 47, `logical_cache_hits` 18, `physical_retrieve_invocations` 28
  (distinct cache-miss tasks), `complete=False`;
* identical physical tasks for D/Q2 and E/Q2.

Generation groups: B, C, D and E share `ponytail_v3_hybrid` and are reported as paired. A and F
are independent. A task hash mismatch, an unknown task and a missing mapping are each rejected.

## Test results (actually executed)

All runs used the Docker reference image (Python 3.11, `--network none`) on an LF tree,
`git -c core.autocrlf=false archive f5858c4 cost-aware-pipeline`, with the verified handoff
mounted at `STAGE1B_HANDOFF=/handoff`, unless noted.

| Command | Result |
| --- | --- |
| `python -m unittest tests.test_mining_evaluation tests.test_mining_evaluation_audit` | 81 run, 81 passed, 0 skipped. 41 original, 33 from round 1 (including 4 frozen-manifest tests), 7 from round 2 |
| `py -3.10 -m unittest …` (local Windows working tree, no handoff, no pandas) | 81 run, OK, 5 skipped (4 frozen-manifest, 1 pandas) |
| Historical reproduction (`tests.test_mining_evaluation.HistoricalCompatibility`) | 3 run, 3 passed, including the 15-row `test_published_counts_reproduce` |
| Frozen six-arm manifest (`tests.test_mining_evaluation_audit.FrozenSixArmManifest`) | 4 run, 4 passed. Runs the frozen runner, then checks inventory, attribution, outcomes, physical accounting and pairing; the real selector rows pass the P8 provenance checks |
| `tests.test_stage1b_planning.FrozenCampaignTests` | 2 run, 2 passed. Asserts 135 views, 27/34 unique, 0 skipped, compiler digest `3f1da328…2fc2f2` |
| `python -m scripts.planning_mining.replay /handoff --output /tmp/replay-out` | 24 files verified; smoke 9 + full 27 = 36 rows, 36 strict-passed; 135 selector views; 27 unordered / 34 ordered; 0 skipped; max score difference 1.1e-16 |
| Benchmark regressions (`test_benchmark_infrastructure`, `test_benchmark_r6b`, `test_benchmark_replay_compat`) on LF fixtures | 75 run, 75 passed. All 6 `benchmark_r6a/manifest.json` hashes verified first; no CRLF fixture files |
| `python -m compileall -q scripts src tests` | ok |
| Round 1 prior probes (`audit_probes.py`) and round 2 fresh probes (`extra_probes.py`) | outputs as in the two probe tables; logs kept outside the repository |
| Full deterministic suite `python -m unittest discover -s tests` | 1419 run, 0 failures, 0 errors, 60 skipped (environment-gated tests; reasons not itemized in this non-verbose run), 481.6 s |

At round 1 (`56e108e`) the same focused set passed: 74 mining tests, 2 frozen campaign tests,
the 36-row / 135-view replay, 75 benchmark tests, and compileall. The full-suite run started on
`56e108e` was stopped unfinished when it was superseded by `f5858c4`.

Example outputs were regenerated with
`python -m scripts.mining_evaluation.examples evaluation/mining-evaluation-framework-2026-12-08`.
Every historical and synthetic metric value in `summary.csv`, `summary_by_configuration.csv`,
`overlap.csv` and `searches.csv` is identical to the previous outputs; only columns were added.

Not run:

* integration tests, which need live PostgreSQL and Redis and are unaffected by this offline package;
* any live mining or provider call.

## Cost and security impact

* No paid calls.
* No network access in the test containers (`--network none`).
* No secrets.
* Annotation integrity uses digests stored in the private key. This detects accidental and
  annotator-side edits. It does not resist someone who holds and rewrites the key.
  `reviewed=True` records what the importer states; it is not proof of human review.
* `task_sha256` binds a checkpoint to its task. It does not authenticate local JSON.

## Remaining limitations

* **Stage 2A results are synthetic.** The adapter has not been run against real checkpoint files
  because there are none. Its result schema and the checkpoint naming follow the reference
  runner. An unexpected field in real checkpoints would need a small mapping change.
* **Selector-row checks cover metadata only.** They check campaign, question, prompt, schema,
  selector and `call_id`, not the row's plan content (`response`). The frozen manifest's plans are
  covered by the runner replay and the compiler digest.
* **A consistent subset `results.json` is accepted.** When checkpoints exist they are used, so a
  shorter but consistent export cannot shadow anything. Only a disagreeing export is rejected.
* **Hashless legacy exports need an explicit flag.** They load only with
  `require_task_hash=False`, and their task fields are still verified.
* **The frozen-manifest test needs the handoff.** It depends on the checksum-verified handoff
  being mounted and on executing the notebook and runner source from it. Without
  `STAGE1B_HANDOFF` only the small synthetic manifest test runs.
* **Unrecorded cache makes physical counts undefined.** When any submitted search lacks a
  recorded cache value, `physical_retrieve_invocations` is undefined (`None` with `excluded`).
  It is never guessed.
* **Identity matching is exact only.** There is no fuzzy title matching. Ambiguous and
  quarantined records need manual resolution before they can be labelled.
* **Paper metadata comes from one representative record per unit.**
* **No adjudication or statistics.** Multi-annotator agreement, adjudication and statistical
  tests are still out of scope. Shared generations require paired analyses.
* **`relevant_per_allocated_slot` keeps its historical definition.** Use
  `relevant_per_nominal_slot` for the planned budget.

## Rollback

Revert `f5858c4` for round 2 only. Revert `7a5cf31` and `56e108e` as well, plus this report's
commit, for everything. This package is research tooling
and is not imported by production code. Its only consumers are the tests and the example
generator. There is no flag, cache, pipeline version or migration to change.
