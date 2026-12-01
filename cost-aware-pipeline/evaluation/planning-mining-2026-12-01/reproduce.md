# Reproduction and artifact guide

Run from the dedicated repository root in PowerShell. The study used Windows Docker Desktop and the repository’s Python 3.11 production Dockerfile. The original controlled fixture is in the private study directory. Its SHA-256 is `c7ba7ae19f8c1f87995d423cb4b3843b19d9eeb4bd29ec88fc8ca9e726ec2978`. It contains an array of three records with `id`, `question`, `provenance` and a reconstructed QueryPlan in `response`. The ten supplied step strings, entity roles and routes are also inspectable in the private planning events. Do not regenerate plans between arms.

## Recorded data and verification

```powershell
$studyApp = (Resolve-Path cost-aware-pipeline).Path
$studyData = (Resolve-Path logs/planning-mining-2026-12-01).Path
$mounts = @('--rm','-e','PYTHONPATH=/app:/app/src','-v',("${studyApp}:/app:ro"),'-v',("${studyData}:/study"))
$image = 'scientific-rag-planning-study:base'
docker run @mounts --network none $image python -m scripts.planning_mining.evaluate /study --labels evaluation/planning-mining-2026-12-01/labels.jsonl --csv /study/metrics.csv
docker run @mounts --network none $image python -m scripts.planning_mining.audit /study /study/mining-live /study/mining-audit
```

The audit compares all returned document content and metadata in order. It also checks all native response-body hashes in the replay, reconciles every source attempt and checks that each mock screen response names one document. The study-level manifest inventories the files, sizes and SHA-256 digests. The final commit and full diff are recorded in the private delivery bundle to avoid a circular self-hash.

## Replaying the complete mining path

```powershell
docker run @mounts --network none -e STUDY_BASE=349c5b3883137de4c1a7ec143f0683ee49bcd4f9 $image python -m scripts.planning_mining.mining /study/frozen.json /study/new-replay --replay /study/mining-live
docker run @mounts --network none $image python -m scripts.planning_mining.audit /study /study/mining-live /study/new-replay
```

Use a new directory for every run. The runner rejects an existing run directory. The frozen provider data is reconstructed, and the adapter responses are recorded live HTTP bodies. Python and package versions, effective study routing, fixture hash, prompt hash, run ID and config hash are in each mining directory’s `environment.json`.

## Repeating source retrieval

The original raw arms used the locally available `scientific-rag-app:local` image with the named worktree mounted read-only at `/app`. Exact probe order and timestamps are in `requests.jsonl`. The new reference image can run the same commands. A fresh run may see different results as the indexes change. Reusing judgments requires an exact ID/step match.

```powershell
docker run @mounts $image python -m scripts.planning_mining.raw /study/frozen.json /study/new-control precise broad relaxed
docker run @mounts $image python -m scripts.planning_mining.raw /study/frozen.json /study/new-candidate minimal scoped
docker run @mounts -e STUDY_BASE=349c5b3883137de4c1a7ec143f0683ee49bcd4f9 $image python -m scripts.planning_mining.mining /study/frozen.json /study/new-live
```

The raw harness sends sequential public metadata requests with connect/read timeouts, bounded retries and source pacing. Its local response cache is keyed by source, expression and limit. The production client has its own pacing, fetch deadlines, optional Redis coordination, cache policy and PMC behavior. The production Entrez client warned that this isolated run had no contact email. Use an appropriate Entrez contact for future live campaigns. The study made no live model calls.

## Reading a trace

Each private raw result carries `run_id`, `question_id`, subquery number, arm, exact expression and allocated limit. Each HTTP request points to a content-addressed raw body. ESearch produces an ordered PMID list. EFetch produces a document collection which the normalizer joins back into PMID-list order. Atom entries preserve feed order. The production and raw budgets differ by design.

In the finished-mining trace, filter `events.jsonl` by the question ID. Follow `model_input`, `model_parsed`, `plan`, `gate`, `source_policy`, `http`, `before_screen`, `screen_response`, `mine_return` and `finished_mining`. The search key includes the question ID, one-based step and source. Parallel reviews can interleave. The per-paper ledger joins IDs to native metadata, request body hashes and decisions. Its prepared-chunk count refers to a step’s final return. The dedicated private `review/` directory contains the full change set.

## Retention

The versioned study includes ID-level results, grades, rationales, counts and engineering documentation. Raw metadata, full-text sections, complete accepted documents, test transcripts and the owner’s question fixture reside under the Git-ignored `logs/` directory in this worktree. Retention is local until the owner removes or archives that directory. The study has no upload or automatic expiry. Diagnostic hooks live only in the private runner process. The code-only review bundle excludes raw scientific content.
