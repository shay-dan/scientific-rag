# Verification record

All counts below come from executions in the dedicated worktree. The deterministic container had networking disabled. The live integration network contained dedicated PostgreSQL 16/pgvector and Redis 7 containers, with no published ports. Existing migrations ran against the temporary database. Unittest discovery reported zero deselections and zero expected failures.

| Run | Collected | Passed | Failures / errors | Skipped | Seconds |
| --- | ---: | ---: | ---: | ---: | ---: |
| Baseline with Windows fixture bytes | 1,277 | 1,213 | 3 / 1 | 60 | 476.389 |
| Baseline with committed fixture bytes | 1,277 | 1,217 | 0 / 0 | 60 | 462.296 |
| Red reproductions before implementation | 5 | 0 | 3 / 2 | 0 | 0.221 |
| PubMed chapter red reproduction | 1 | 0 | 1 / 0 | 0 | 0.009 |
| Final focused planning, formulation and adapter tests | 90 | 90 | 0 / 0 | 0 | 8.113 |
| Full deterministic suite on finished production code | 1,292 | 1,232 | 0 / 0 | 60 | 504.196 |
| Full delivery including final diagnostic and audit code | 1,292 | 1,232 | 0 / 0 | 60 | 422.161 |
| Opt-in PostgreSQL and Redis, initial candidate | 59 | 59 | 0 / 0 | 0 | 39.989 |
| Opt-in PostgreSQL and Redis, final candidate | 59 | 59 | 0 / 0 | 0 | 47.348 |
| Three frozen mining journeys, live academic APIs with mocked LLMs | 3 | 3 | 0 / 0 | 0 | see mining-summary.json |
| Three frozen mining journeys, network-isolated recorded-response audit | 3 | 3 | 0 / 0 | 0 | see mining-summary.json |

The first exploratory local-image run took 574.159 seconds and reported 21 failure and 33 error outcomes across 48 distinct failing tests, with 60 skips among 1,277 tests. The existing image had configuration effects inconsistent with a clean baseline. The newly built reference image isolated four remaining failures to byte-hash checks on historical R6A fixtures. Git reported LF index bytes and CRLF working-tree bytes. Mounting the archived Git fixture bytes passed all four without changing their manifests, source files or tests. An intermediate regression run with 11 new tests also passed (1,288 collected, 1,228 passed and 60 skipped in 539.315 seconds). The red reproductions included two expected import errors for the then-absent experimental compiler.

The final focused suite includes all 15 added tests plus the pre-existing query-quality and pgvector adapter suites. Other collected deterministic tests also exercise provider routing, source policy, malformed outputs, screen rejection, timeouts, cache behavior and API contracts. Frozen mining integration supplies a separate transport-level acceptance check. A repeated real database run was initially delayed by automatic approval review’s usage limit and subsequently completed. Compilation of the application, study scripts and tests succeeded.

## Executed commands

The following PowerShell variables shorten the exact Docker arguments. Full transcripts and the disposable Compose configuration are in the private `tests/` directory. The baseline snapshot contains only the maintained application's pre-change tests.

```powershell
$studyApp = (Resolve-Path cost-aware-pipeline).Path
$studyOut = (Resolve-Path logs/planning-mining-2026-12-01).Path
$studyImage = 'scientific-rag-planning-study:base'
$canonical = "${studyOut}\canonical\cost-aware-pipeline\tests\fixtures\benchmark_r6a:/app/tests/fixtures/benchmark_r6a:ro"
$baselineTests = "${studyOut}\baseline-suite:/app/tests:ro"
$src = "${studyApp}\src:/app/src:ro"
$scripts = "${studyApp}\scripts:/app/scripts:ro"
$tests = "${studyApp}\tests:/app/tests:ro"

docker build --tag scientific-rag-planning-study:base cost-aware-pipeline
git -c core.autocrlf=false archive --format=tar --output="$studyOut/canonical/fixtures.tar" 349c5b3883137de4c1a7ec143f0683ee49bcd4f9 cost-aware-pipeline/tests/fixtures/benchmark_r6a
tar -xf "$studyOut/canonical/fixtures.tar" -C "$studyOut/canonical"

docker run --rm --network none -e PYTHONPATH=/app:/app/src -v $baselineTests $studyImage python -m unittest discover -s tests -v
docker run --rm --network none -e PYTHONPATH=/app:/app/src -v $baselineTests -v $canonical $studyImage python -m unittest discover -s tests -v
docker run --rm --network none -e PYTHONPATH=/app:/app/src -v $src -v $scripts -v $tests -v $canonical $studyImage python -m unittest tests.test_planning_mining_study tests.test_query_quality tests.test_pgvector_retrieval -v
docker run --rm --network none -e PYTHONPATH=/app:/app/src -v $src -v $scripts -v $tests -v $canonical $studyImage python -m unittest discover -s tests -v
docker run --rm --network none -e PYTHONPYCACHEPREFIX=/tmp/checkcache -v "${studyApp}:/app:ro" $studyImage python -m compileall -q app src tests scripts/planning_mining model_policy.py run_api.py

docker compose -p scientific-rag-mining-study -f "$studyOut/tests/compose.yaml" up -d --wait
docker run --rm --network scientific-rag-mining-study_default -e DATABASE_URL=postgresql+asyncpg://scientific_rag@db/scientific_rag $studyImage alembic upgrade head
docker run --rm --network scientific-rag-mining-study_default -e RUN_INTEGRATION_TESTS=1 -e DATABASE_URL_TEST=postgresql://scientific_rag@db/scientific_rag -e REDIS_URL_TEST=redis://redis:6379/0 -v $src -v $tests $studyImage python -m unittest discover -s tests/integration -t . -v
```

The two red test entry points were `python -m unittest tests.test_planning_mining_study -v` and `python -m unittest tests.test_planning_mining_study.MiningDefects.test_mining_parses_pubmed_book_document_as_secondary_evidence -v`. They used the then-current source and test files before their respective fixes.
