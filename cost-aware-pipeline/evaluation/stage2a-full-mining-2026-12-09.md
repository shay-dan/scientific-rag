# Frozen Stage 2A full mining campaign — 2026-12-09

**Status:** retrieval complete; independent relevance annotation pending. This is a descriptive metadata retrieval report, not a scientific effectiveness ranking. No planner generation, embedding or paid inference call was made.

## Identity and execution

The 24-file historical handoff passed checksum verification and frozen replay. The manifest SHA-256 remained `fed5b1af57fbae4870babda95e2f565febdfb90195226f4d8122a929876b207c`: 6 configurations, 3 questions, 18 arm/question mappings, 17 distinct plans, 66 tasks, 65 executable tasks, 1 intentional compilation failure, 40 distinct executable search keys, 340 distinct-plan record slots and 360 logical slots. The unchanged source used for the live remainder was clean revision `4c0d9b42ce5b5e2320f161083ae0939f0ce6521a`; the five-key pilot used clean revision `05d9632923401c193011119f5c33d557a8604a45`. Python was 3.11.18; selected dependency versions were pandas 3.1.2, requests 2.34.2, biopython 1.88, pydantic 2.14.4, httpx 0.29.0 and numpy 2.4.6. Full dependency lists, initial and resumed source provenance are in the private `provenance.json` and `resume-provenance/` files.

The owner authorized 35 more physical keys after the five-key pilot. The guarded driver submitted one new key per iteration, checked the checkpoint and native HTTP log, and retained the original five checkpoint hashes. It archived only `pilot-allowlist.json` as `pilot-allowlist-completed.json` outside Git. The request log spans 2026-12-09 07:51:08–08:17:02 UTC+02:00, including the earlier pilot. The completed private root is `C:\src\scientific-rag-stage2a-private-output\campaign`; the frozen runner folder is `selector_retrieval\ddb29c12e6aaf371e95f`. Raw bodies, request parameters including the Entrez contact, complete questions, checkpoints, full evaluation tables and annotation key remain outside Git.

## Measured retrieval

| Unit | Count |
| --- | ---: |
| Physical `RawRun.retrieve` invocations | 40 (5 pilot + 35 remainder) |
| HTTP requests | 62: 26 PubMed ESearch, 22 PubMed EFetch, 14 arXiv Atom |
| HTTP statuses / retries | 62 status 200; 0 retries; 0 transport or parser failures |
| Physical task checkpoints | 66/66: 40 misses, 25 persistent cache hits, 1 intentional non-submission |
| Logical searches | 70: 55 ok, 14 zero results, 1 compilation failure |
| Returned occurrences | 185 distinct-plan checkpoint records; 205 logical arm-attributed occurrences |
| Resolved `(question, paper)` identities | 86: Q1 21, Q2 38, Q3 27 |
| Duplicate occurrence counts | 99 beyond the 86 identities at distinct-plan level; 119 at logical arm-attribution level |
| Cross-arm overlap | 43 identities found in at least two arms: Q1 13, Q2 20, Q3 10 |
| Identity and label checks | 0 invalid, ambiguous or quarantined identities; 0 gold or provisional judgments |

The 20 extra logical occurrences come from the D/Q2 and E/Q2 shared execution plan. The adapter's 70 logical rows include 41 `miss` attributions because that same physical task is attributed to both arms; native request logs and checkpoint keys establish **40** physical invocations. The 60 cross-identifier merges in the identity report are PMID/DOI alias resolution, not 60 additional duplicate papers. There were no parsed-record losses.

| Arm | Q1 occurrences / unique | Q2 occurrences / unique | Q3 occurrences / unique | Zero-result logical searches |
| --- | ---: | ---: | ---: | ---: |
| A | 8 / 8 | 12 / 11 | 12 / 12 | 0; plus Q2 compilation failure |
| B | 11 / 11 | 20 / 16 | 5 / 5 | 2 |
| C | 5 / 5 | 20 / 18 | 7 / 7 | 3 |
| D | 9 / 9 | 20 / 17 | 5 / 5 | 4 |
| E | 10 / 10 | 20 / 17 | 5 / 5 | 2 |
| F | 10 / 10 | 15 / 14 | 11 / 11 | 3 |

Q1 used PubMed and had 4 zero-result logical searches; Q2 used PubMed and had the sole compilation failure; Q3 used arXiv and had 10 zero-result logical searches. All 14 zero results have successful native HTTP responses with zero source total; none was relaxed or retried. The intentional Q2 failure was not submitted. The [sanitized per-query outcomes](stage2a-query-outcomes-2026-12-09.csv) give all 70 arm/question/sub-query rows with source, status, native total, occurrence count, cache attribution and marginal discovery. The exact unchanged expressions and sub-query relationships are in the [query inspection report](stage2a-query-inspection-2026-12-09.md) and its inventory. Native responses and full checkpoint records remain private.

The adapter's `marginal_by_query.csv` contains 70 configuration-scoped rows. Fifteen query rows add zero new papers within their arm and question; the largest observed increment is seven papers. The zero increments include empty searches, the compilation failure and queries whose records were already found by an earlier query. They are **discovery counts**, not relevance judgments. `overlap.csv` records all pairwise arm intersections; for example D/E have 26 shared of 37 pooled question–paper identities (Jaccard 0.703), reflecting substantial shared upstream plans and physical cache reuse. No arm has been selected as scientifically better.

## Annotation and limits

The gold-only evaluation adapter exported 86 unlabeled `(question, paper)` items to `annotation-round-1/annotation-blinded.csv` and `.json`; `annotation-PRIVATE-key.json` is stored beside them outside Git and must not be shared with annotators. [Annotation criteria and import gate](../../docs/research/stage2a-annotation-guide.md) describe owner review. The current judgment report says `no labels`, with zero judged pairs. Precision, relevant yield and recall cannot be estimated from these retrieval counts. Search indices and ranking can change; this is one bounded metadata retrieval on three questions, with dependent arms and no held-out or known-positive set.

Offline evaluation export was loaded from authoritative checkpoints with `label_policy="gold_only"`; it verified complete manifest identity and zero identity conflicts. The runner preserved existing 3.2-second arXiv and 0.5-second PubMed pacing, one retry ceiling and source circuit logic. The guarded driver would have stopped on any non-200 response, new ready-task error, changed pilot checkpoint or changed manifest; none occurred. No production API, cache, schema, migration or pipeline behavior changed. The private campaign should be retained independently of any code rollback.
