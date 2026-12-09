# Frozen Stage 2A five-key pilot

**Historical runbook:** this records the first five keys and their then-current
authorization. The full frozen campaign subsequently completed and passed
[independent collection review](../../cost-aware-pipeline/evaluation/stage2a-independent-acceptance-2026-12-09.md).
Use the [reproducibility guide](reproducibility.md) to reopen all 66 checkpoints
offline; this pilot procedure is not a request to run more searches.

The persistent private campaign is `C:\src\scientific-rag-stage2a-private-output\campaign`. Its frozen runner folder is `selector_retrieval\ddb29c12e6aaf371e95f`. The manifest SHA-256 is `fed5b1af57fbae4870babda95e2f565febdfb90195226f4d8122a929876b207c`. Initial preparation verified 24 handoff files and replayed 3 smoke generations, 9 full generations, 27 full projections and 135 selector views with no model request. The manifest contains 6 configurations, 3 questions, 18 mappings, 17 plans, 66 tasks, 65 ready tasks, 1 compilation failure, 40 distinct ready keys, 340 distinct-plan slots and 360 logical slots. These are design counts, not retrieval outcomes. The [query inspection](../../cost-aware-pipeline/evaluation/stage2a-query-inspection-2026-12-09.md) explains the five selected keys.

## Exact selected tasks

| Key | Source | Frozen search ID | Limit |
| --- | --- | --- | ---: |
| K30 | PubMed | `Q1.4fd91868f044ccb7a36c.1.pubmed.scoped` | 5 |
| K04 | PubMed | `Q2.0fdb9fcf1064d591d596.1.pubmed.scoped` | 5 |
| K05 | PubMed | `Q2.0fdb9fcf1064d591d596.2.pubmed.scoped` | 5 |
| K07 | arXiv | `Q3.b9049818736ea7db3ef6.1.arxiv.scoped` | 7 |
| K37 | arXiv | `Q3.1817c9225e3a392e47ec.1.arxiv.scoped` | 5 |

The selected-key runner persists this exact allowlist beside the unchanged manifest. A restart skips checkpointed tasks, and a changed allowlist is rejected. The run is sequential and uses the existing `RawRun` source clients. It can make 5–8 native HTTP requests without retry (one ESearch per PubMed task, one EFetch per nonempty PubMed result, one arXiv request per arXiv task), with a theoretical maximum of 16 if each eligible request uses its single retry. Each request uses 5-second connection and 20-second read timeouts. The code spaces PubMed requests by 0.5 seconds and arXiv requests by 3.2 seconds; it retries only HTTP 429/502/503/504 once when the reported delay is at most 20 seconds, and opens a source circuit after three failures or a longer cooldown. A crash after an HTTP response but before its checkpoint can leave an uncertain physical request; inspect `native/*/requests.jsonl` before resuming. The runner is **not** an exact HTTP request or cost cap.

NCBI's no-key policy allows at most three requests per second and asks for an `email` and `tool` parameter; arXiv's legacy API terms require at most one request per three seconds and one connection at a time. The runner's sequential 0.5/3.2-second spacing stays below those individual limits, assuming no other concurrent use from the same host. [NCBI E-utilities](https://www.ncbi.nlm.nih.gov/books/NBK25497/) · [arXiv API terms](https://info.arxiv.org/help/api/tou.html).

## Programmatic command

Run from `C:\src\scientific-rag-stage2-docs` in PowerShell. The owner approved using the configured Git email as the Entrez contact; the command passes it to the container without writing it to the manifest. The owner has authorized only these five keys. The Docker image supplies Python 3.11 and repository-constrained dependencies.

```powershell
$env:ENTREZ_EMAIL = git config user.email
$revision = git rev-parse HEAD
$dirty = if (git status --porcelain) { 'true' } else { 'false' }
docker run --rm -v "${PWD}\cost-aware-pipeline:/app:ro" `
  -v "C:\src\handoffs\scientific-rag-stage1b:/handoff:ro" `
  -v "C:\src\scientific-rag-stage2a-private-output:/research" `
  -e STAGE1B_HANDOFF=/handoff -e STAGE2A_SOURCE_REVISION=$revision `
  -e STAGE2A_SOURCE_DIRTY=$dirty -e ENTREZ_EMAIL `
  scientific-rag-stage1bs:after python -B -m scripts.planning_mining.stage2a_notebook `
  /handoff --output /research/campaign --live --owner-authorized `
  --pilot-search-id Q1.4fd91868f044ccb7a36c.1.pubmed.scoped `
  --pilot-search-id Q2.0fdb9fcf1064d591d596.1.pubmed.scoped `
  --pilot-search-id Q2.0fdb9fcf1064d591d596.2.pubmed.scoped `
  --pilot-search-id Q3.b9049818736ea7db3ef6.1.arxiv.scoped `
  --pilot-search-id Q3.1817c9225e3a392e47ec.1.arxiv.scoped
```

Use the same command to resume **only this pilot**. For offline inspection, omit `--live`, `--owner-authorized` and all `--pilot-search-id` options and add `--network none` to `docker run`. No call to a model or paid inference provider occurs. Raw HTTP bodies, checkpoint JSON, `results.json` if generated, paper identities, full questions, and private annotation mappings remain in the external directory. The repository contains only the sanitized query inventory and aggregate report.

If no Entrez contact email is available yet, keep the same five `--pilot-search-id` values and add `--pilot-run-id Q3.b9049818736ea7db3ef6.1.arxiv.scoped --pilot-run-id Q3.1817c9225e3a392e47ec.1.arxiv.scoped` to execute only the two arXiv keys. The other three remain pending under the same fixed allowlist. Remove `--pilot-run-id` after supplying the contact email to resume the remaining PubMed keys. This does not alter the manifest or authorize a sixth search key.

## VS Code handoff

Open [`stage2a_research.ipynb`](../../cost-aware-pipeline/scripts/planning_mining/stage2a_research.ipynb) in the existing `C:\src\scientific-rag-stage2-docs` worktree with a Python 3.11 kernel. Set `STAGE1B_HANDOFF=C:\src\handoffs\scientific-rag-stage1b` and `STAGE2A_OUTPUT=C:\src\scientific-rag-stage2a-private-output\campaign` in the notebook environment. Run all cells with `LIVE_MINING=False` to verify checksums, reuse the same manifest/checkpoints, inspect DataFrames and export current metrics. To resume only the already authorized pilot, copy the five IDs above into `PILOT_SEARCH_IDS`, set `LIVE_MINING=True`, `OWNER_AUTHORIZED=True` and `ENTREZ_EMAIL`; completed checkpoints will be skipped. Do not use the full-campaign `MAX_NEW_SEARCHES` path without new owner authorization. Set `HUMAN_GOLD_CONFIRMATION` only after independent human review and owner acceptance of the annotation protocol.
