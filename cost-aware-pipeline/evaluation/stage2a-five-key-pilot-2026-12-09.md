# Stage 2A five-key live mining pilot — 2026-12-09

**Status:** owner-authorized bounded pilot complete; full 40-key campaign remains pending separate approval. This report describes retrieved metadata and adapter accounting, **not** semantic claim support, scientific evidence strength, question sufficiency or a winning configuration. No model generation or paid inference occurred.

## Frozen identity and execution

| Item | Observed |
| --- | --- |
| Handoff | `SHA256SUMS.txt` and all 24 listed files verified; frozen planning replay matched 3 smoke generations/9 rows, 9 full generations/27 rows and 135 selector views, 0 skipped. |
| Frozen manifest | SHA-256 `fed5b1af57fbae4870babda95e2f565febdfb90195226f4d8122a929876b207c` before and after pilot. Six arms, three questions, 18 mappings, 17 distinct plans, 66 tasks, 65 ready, one intentional compile failure, 40 ready keys, 340 distinct-plan slots, 360 logical slots. |
| Live source revision | `05d9632923401c193011119f5c33d557a8604a45`, clean Git tree; Python 3.11.18. Exact dependency versions are in private `resume-provenance/*.json`. Initial offline preparation used clean revision `8d9bfa5c0b80ba71086fd45b5a6f6d3e00fdcece`; both are retained. |
| Output | `C:\src\scientific-rag-stage2a-private-output\campaign\selector_retrieval\ddb29c12e6aaf371e95f` (external to Git). The five-key allowlist, raw Atom/ESearch/EFetch bodies, native request logs, checkpoints and annotation-ready exports remain there. |
| Requests | Five distinct physical search keys; seven HTTP requests (two arXiv Atom, three PubMed ESearch, two PubMed EFetch), all status 200 on attempt 1; zero transport retries, zero parsed-record losses. |

The pilot ran in two resume phases: two arXiv keys first, then the three PubMed keys with the owner-approved configured Git email as the Entrez contact. Each phase reused the same manifest and persisted allowlist. The second phase skipped both existing arXiv checkpoints. The contact value is not committed or printed here; it appears only in private PubMed request parameters. The runner used its existing 3.2-second arXiv and 0.5-second PubMed pacing and one-retry policy. [Exact command and resume procedure](../../docs/research/stage2a-pilot-runbook.md).

## Native results and parsing

| Key | Question/source | Native total | Parsed / allocated | Observation |
| --- | --- | ---: | ---: | --- |
| K30 | Q1 PubMed | 0 | 0 / 5 | The unfielded `(natural remedies gout) AND (systematic review)` returned no IDs. PubMed translated `natural`, `remedies`, `gout` and `systematic review` separately; the warning list said no items found. This one expression does not establish that no relevant literature exists. |
| K04 | Q2 PubMed CAR-T efficacy | 171 | 5 / 5 | ESearch expanded DLBCL through MeSH/all-fields terms and `clinical trials` through publication type/topic/all-fields terms; EFetch returned all five requested PMIDs. |
| K05 | Q2 PubMed bispecific efficacy | 24 | 5 / 5 | ESearch mapped bispecific antibodies and `clinical studies` to supplementary concept/MeSH/publication-type/all-fields alternatives; EFetch returned all five requested PMIDs. |
| K07 | Q3 arXiv mitigation phrase | 2 | 2 / 7 | The two parsed titles include a hallucination-mitigation survey and a role-playing jailbreak/character-hallucination paper. The latter is a possible topical mismatch for factual LLM hallucinations, pending blinded review. |
| K37 | Q3 arXiv RAG/factuality | 466 | 5 / 5 | Five top-ranked records were parsed. The native total is not a count of relevant papers; only five records were fetched. |

Both arXiv responses were `application/atom+xml` (6,069 and 11,834 bytes) and parsed without loss. PubMed returned one JSON ESearch body for each query and XML EFetch bodies for the two nonempty queries. The checkpoint files retain native IDs, ranks, titles, abstracts, DOI where available, totals, PubMed translations, warnings and request/body hashes. Full source content stays private. The Q2 arms share one PMID (`40181090`) across their top five; the adapter resolves 17 parsed occurrences to **16 distinct `(question, paper)` identities**. Its identity report has zero conflicts, invalid IDs, ambiguous IDs or quarantined records. Nine cross-identifier merges reflect PMID/DOI aliases, not nine duplicate papers.

## Adapter and limits

The actual `selector_retrieval` adapter reloaded all five task-hash-validated checkpoints and mapped them to 70 logical searches: **4 `ok`, 1 `zero_results`, 1 `compile_failed`, 64 `pending`**. At the physical manifest level, 5/66 tasks have checkpoints and 61 remain pending. The compilation failure was not retried or repaired. The gold-only evaluation policy was applied; the judgment report contains **0 gold judgments, 0 judged pairs, label status `no labels`**. The campaign is incomplete, so arm-level yield or precision comparisons are not meaningful yet.

The single shared Q2 PMID is a retrieval overlap, not independent efficacy evidence. A paper returned by an arm may discuss a different treatment or study design than the selected sub-query. The Q3 role-playing paper illustrates why native totals and lexical match cannot replace blinded relevance review. No human annotation, known-positive reference set, semantic verifier or scientific outcome evaluation ran.

## Verification and handoff

The focused Stage 2A notebook and mining evaluation audit tests passed offline before live execution (45/45 at the final pilot-runner code, with a mocked mixed-source interrupted/resumed checkpoint test). The full deterministic suite from LF-preserving Git archive `cb46f434db3041c3509c856f16720e92449ec84b` ran with `--network none`: **1,424 collected, 1,365 passed, 0 failed/errors, 59 skipped** in 464.820 seconds. This resolves the earlier Windows worktree fixture-hash failures in the archived source; the previously observed lease timing failure did not reproduce. PostgreSQL/Redis opt-in integration cases were skipped by that command. The live pilot itself exercised the academic clients and evaluation adapter, with zero model calls.

The [notebook](../scripts/planning_mining/stage2a_research.ipynb) and [runbook](../../docs/research/stage2a-pilot-runbook.md) reopen the same external directory in VS Code. Re-running the five-key pilot command is idempotent at the checkpoint level and should make **zero new search invocations** while all five checkpoints remain. A crash between an HTTP response and its checkpoint is still an uncertain-request window; inspect private native logs before any retry. No further academic key is authorized by this report. Roll back the research helper through a local revert if needed; production API, cache, schema, migrations and pipeline version were not changed. Preserve the private output independently of any code rollback.
