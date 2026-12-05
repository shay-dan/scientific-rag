# Stage 1B planning consolidation acceptance

**Verdict: PARTIAL.** The planning implementation, frozen replay, production compatibility, deterministic tests and service integration passed. The production-image security gate remains red on eight high-severity Debian package findings. The code is ready for owner review. Defer the local `stage1b-planning-baseline` tag until the image gate is resolved.

## Scope and revisions

Local worktree `C:\src\scientific-rag-stage1b`, branch `research/stage-1b-planning-consolidation`, repository `shay-dan/scientific-rag`. Preflight found a clean working tree, the existing owner-created worktree, and HEAD exactly at Agent A's `680e84b22c608b9b99efbde39587ce1e06015b0c`. Both the recorded common baseline `349c5b3883137de4c1a7ec143f0683ee49bcd4f9` and Agent A's commit passed ancestry checks. The owner explicitly selected this lineage. Only this worktree was edited.

| Revision | Local changes |
|---|---|
| `d6349dd8394bb2ddb0e22d1e566679512a339007` | Planner, research runner, selectors, historical replay, notebook, tests and architecture guide |
| `60ab4c0fe3d574a2c4376edec582155b5306b117` | Sanitized progress callback and independently measured production compiler assertion |
| Report commit | This report and the roadmap. Use `git log -1 --format=%H -- cost-aware-pipeline/evaluation/stage1b-planning-2026-12-05.md` to identify the documentation revision. |

WP0 covered the repository contracts, Orchestrator, local search, model policy, routing, gateway, historical mining scripts, Docker instructions and baseline. WP1–WP2 extracted the typed configuration, frozen prompts/schemas, component recovery and selection. WP3–WP4 added generation, single-route gateway access, a durable request journal and resume. WP5 supplied the thin notebook, replay CLI, compatibility tests and owner documentation. The [architecture guide](../docs/stage1b-planning.md) maps all eight decisions and gives PowerShell and Colab instructions.

## Frozen evidence and replay

The 24 SHA-256 entries in the original handoff all matched. The checksum-list file itself hashed to `b743dc1103512be25b8eac57c86e5844444e92d2d1260ff1c2960b2108971b79`. The integrated notebook hash is `ddb0ecc311c016e8c539da88466b27a90f00c278938bcaece66f01093e362735`. The external handoff directory remains the source for large records. Both configurations, the two result exports, the selector study, review CSVs and source snapshot were inspected. The replay command verifies their checksums before reading them.

| Prompt | SHA-256 of exact UTF-8 string | Full campaign candidates | Selected | Reserve |
|---|---|---:|---:|---:|
| ponytail_v3 | `dffbfc0e552b9422f3da4607155ee2cde2636dd7a40a9aac7808c1aff58bfb23` | 10 | 10 | 0 |
| ponytail_v3_custom | `e1065dc0b1a4f6d1337b52660aee87e7b53630859f8944f310992d414dd79616` | 20 | 12 | 8 |
| ponytail_v3_hybrid | `c359575a467d8c9342a69062e5eafd1d8b74874b983e6aab58be4ea4436cf5eb` | 25 | 12 | 13 |
| **Total** | | **55** | **34** | **21** |

Every archived row matched its prompt hash. V3 also matched the production constant. The table counts the nine underlying S2 pools once. Full campaign `26f7d134ab62492ea254d25ba7fc3fc1` reproduced **27/27 projected rows and strict replays**. Smoke campaign `0fc84b4e78a8406493bbc910f64e265c` reproduced **9/9** from three usable generations, ten candidates and zero reserves. The archived historical selector is diversity. All S2 priorities were in generation order. A separate unsorted-priority regression exercises the case where first-four differs.

All **135** regenerated selector records matched their corresponding archived record, including row IDs, effective fallback, selection order, indices, reserves, rich and S0 responses, per-pool counts and metadata. There were **27** unique unordered IDs, **34** unique ordered IDs and **zero** skips. The largest absolute difference in floating-point scores/metrics was **1.1102230246251565e-16**, within the predeclared absolute tolerance of `1e-12`. All other fields used exact comparisons. The first exact-float comparison exposed the rounding difference. The expected data stayed immutable. Exported files use compact sorted-key JSON, so serialized file bytes may differ while the notebook's canonical plan IDs match.

The production consumer test passed the strict projection into the existing Orchestrator with search mocked. The gateway integration exercised the real bounded gateway with a mock HTTP transport and checked the number of requests, model, token bound and recorded usage. The resulting S0 went to mock mining. Existing tests exercised Original and V3. For the archived six-arm scoped shortlist, all 18 mappings produced the same routes and compiled expressions as the starting commit, with 17 distinct ordered plans. The independently computed SHA-256 over the ordered JSON records was `3f1da328f13078d24c7b7f66818e78a46ec5aa42fdbf168bf417eb921c2fc2f2`. Compilation includes the existing representation of a rejected expression. No Stage 2A search, gatekeeper, screening or reserve execution ran.

## Checkpoint and failure evidence

Ten offline campaign tests exercised duplicate resume, crash after raw save, persistent logical caps, shared and independent generation, manifest mismatch, typed nested 429 and timeout, deadline refusal, explicit retry limits, uncertain in-flight requests, parser versus schema failure, immutable raw history, credential quarantine, corruption, atomic replacement and writer exclusion. The test logger received count/status events. The raw and parsed data remained private. The adapter test exercised one bounded mock request. No gateway or provider usage was inferred from historical final-result counts.

The frozen notebook was also run against a mock timeout, then resumed from its temporary checkpoint. The outcome was `error` twice with one mock call. V3 leaves transient failure pending and allows an explicitly budgeted retry while preserving both attempts. The old per-call checkpoint reader was tested on a record constructed in the documented v2 format. The bundle includes actual v2 manifests and results but no original per-call checkpoint files.

The remaining ten new tests cover contract/configuration, recovery and selection, the production consumer and frozen campaigns. The matrix includes blank queries, invalid top-level shapes, all-invalid pools, malformed nested roles, non-list exploratory fields, case-sensitive global grounding, more than twelve grounded entities, budget overflow and deterministic ties. A malformed non-list exploratory field invalidates its step. A malformed entry in a valid local list can be quarantined individually. The tests enforce final validation without fabricating missing fields or source labels.

## Executed verification

Python 3.11 Docker containers ran the application tests. The existing planning-study dependency image reported Python 3.11.17, Pydantic 2.14.4, langchain-core 1.7.0, langchain-openai 1.7.2 and Ragas 0.4.3. The deployment Dockerfile also built from the canonical source archive for `d6349dd`. No changes to requirements or constraints.

| Command or run | Collected | Passed | Failed/errors | Skipped | Exit |
|---|---:|---:|---:|---:|---:|
| Agent A pre-change, `python -m unittest tests.test_planning_mining_study` | 15 | 15 | 0 | 0 | 0 |
| Full pre-change, Windows checkout bind-mounted | 1292 | 1227 | 4 failures, 1 error | 60 | 1 |
| Full pre-change, canonical Git archive | 1292 | 1233 | 0 | 59 | 0 |
| Focused Stage 1B plus Agent A | 35 | 35 | 0 | 0 | 0 |
| Stage 1B with independent compiler digest | 20 | 20 | 0 | 0 | 0 |
| Full deterministic suite at `d6349dd` | 1312 | 1253 | 0 | 59 | 0 |
| Full suite at final code `60ab4c0`, fresh production dependencies, 572.558 seconds | 1312 | 1253 | 0 | 59 | 0 |
| First service integration run | 59 | 58 | 1 error | 0 | 1 |
| Fresh service integration rerun | 59 | 59 | 0 | 0 | 0 |

Four of the Windows-bind discrepancies involved fixture hashes/benchmark replay. The checkout uses `core.autocrlf=true`. The other failure involved the existing lease deadline. The complete unmodified Git archive passed. One intermediate overlaid suite was stopped at the existing lease teardown (exit 137) and superseded by complete committed-source runs. The first service run lost a lease during the long-execution heartbeat test. It passed in the full rerun on fresh isolated PostgreSQL/pgvector 16 and Redis 7 services. The 59 opt-in integration cases were skipped during deterministic discovery and run separately. The deterministic run includes 159 Stage 20 test cases and all 15 Agent A tests.

Alembic upgraded the disposable database and verified head `20261111_0002`. A local isolated instance of the built API answered `GET /healthz` with HTTP 200. The repository defines no separate enforced lint or static type command. Python compilation and staged whitespace checks executed. The notebook's three code cells ran with its live switch off and reproduced the CLI report in local-storage mode. The hosted Colab/Drive UI and Windows-native lock implementation were not exercised.

### Reproduce on Windows

The following commands use PowerShell. Run from the repository root. Use the pre-existing dependency image for a like-for-like baseline. The final code can also run with the built application image. The canonical archive preserves fixture bytes across Windows checkouts.

```powershell
git status --short --branch
git rev-parse --show-toplevel HEAD
git worktree list
git merge-base --is-ancestor 349c5b3883137de4c1a7ec143f0683ee49bcd4f9 HEAD
git merge-base --is-ancestor 680e84b22c608b9b99efbde39587ce1e06015b0c HEAD
$handoff = 'C:\src\handoffs\scientific-rag-stage1b'
$image = 'scientific-rag-planning-study:base'
$code = '60ab4c0fe3d574a2c4376edec582155b5306b117'
$archive = Join-Path $env:TEMP 'stage1b-60ab4c0.tar'
git -c core.autocrlf=false archive --format=tar --output=$archive $code
docker run --rm --network none -v "${archive}:/source.tar:ro" -v "${handoff}:/handoff:ro" -e STAGE1B_HANDOFF=/handoff -e PYTHONPATH=/tmp/repo/cost-aware-pipeline/src -e SCIENTIFIC_RAG_GIT_SHA=$code $image sh -ec 'mkdir /tmp/repo && tar xf /source.tar -C /tmp/repo && cd /tmp/repo/cost-aware-pipeline && python -m compileall -q app src tests scripts/planning_mining model_policy.py run_api.py && python -m unittest discover -s tests -v'
Set-Location cost-aware-pipeline
$offline = @('--rm','--network','none','-v',"${PWD}:/app:ro",'-v',"${handoff}:/handoff:ro",'-e','STAGE1B_HANDOFF=/handoff')
docker run @offline $image python -m unittest -v tests.test_stage1b_planning tests.test_stage1b_campaign tests.test_planning_mining_study
docker run @offline $image python -m scripts.planning_mining.replay /handoff --output /tmp/stage1b-replay
```

The service tests used disposable containers with a shared loopback network, no published ports, a temporary PostgreSQL data volume, `RUN_INTEGRATION_TESTS=1`, `DATABASE_URL_TEST=postgresql://postgres@127.0.0.1/postgres` and `REDIS_URL_TEST=redis://127.0.0.1:6379/0`. The SQLAlchemy migration URL used the `postgresql+asyncpg` scheme. Actual commands inside the test image were `alembic upgrade head`, `alembic current --check-heads` and `python -m unittest discover -s tests/integration -t . -v`. See the repository's [Compose reproduction commands](../../CONTRIBUTING.md).

### Build, provenance and security

The production build used `docker build --build-arg GIT_SHA=d6349dd8394bb2ddb0e22d1e566679512a339007 --tag scientific-rag-stage1b-planning:d6349dd <archived-app-directory>`. Its provenance resolver returned the same full SHA and `source=build_arg`. The fresh image reported the same Python and four package versions listed above. The last code commit adds a research observer and tests to that source. Its complete suite uses the committed source tree with this image's installed dependencies.

The following source and dependency checks returned exit 0. The dependency audit printed `No known vulnerabilities found, 4 ignored` under the two existing CI exception identifiers. No new exceptions were added.

```text
trivy fs --scanners vuln,secret,misconfig --severity HIGH,CRITICAL --exit-code 1 --quiet /scan
pip-audit -r requirements.txt --ignore-vuln PYSEC-2026-3046 --ignore-vuln PYSEC-2026-2447
git diff --cached --check
```

Trivy scanned the read-only repository. The dependency audit ran in a disposable Python 3.11 container after installing the audit tool there. Staged additions were also checked for private-key headers and common credential formats. The committed notebook has no saved cell outputs. These are local checks. No remote CI run was requested.

The first Trivy image scan reached its analysis deadline. A retry on a container-local copy of the same image archive completed with exit 1 under `trivy image --timeout 20m --input /tmp/scan-image.tar --severity HIGH,CRITICAL --ignore-unfixed --exit-code 1`. It reported **8 high package findings across 3 advisory IDs and 0 critical findings** on Debian 13.7. The installed versions below matched in both the local `python:3.11-slim` base and the freshly built app image, verified with `dpkg-query -W apt libapt-pkg7.0 libssl3t64 openssl openssl-provider-legacy`.

| Debian packages | Installed | Fix version reported by Trivy | Advisory IDs | Findings |
|---|---|---|---|---:|
| apt, libapt-pkg7.0 | 3.0.3 | 3.0.4 | CVE-2026-109518 | 2 |
| libssl3t64, openssl, openssl-provider-legacy | 3.5.7-1~deb13u3 | 3.5.10-1~deb13u1 | CVE-2026-107494, CVE-2026-124709 | 6 |

The smallest follow-up is a separately authorized container-baseline refresh that supplies the patched Debian packages. Rebuild and repeat the same image scan, full tests and service checks before the tag decision. The Stage 1B branch contains no dependency or Dockerfile upgrade. All 24 frozen handoff files were hash-verified again after replay.

## Files and rollback

| Location | Files created or modified |
|---|---|
| `src/scientific_rag/planning/` | `__init__.py`, `configuration.py`, `contracts.py`, `generation.py`, `planner.py`, `prompts.json`, `prompts.py`, `schemas.py`, `selection.py`, `validation.py` |
| `scripts/planning_mining/` | `campaign.py`, `checkpoints.py`, `replay.py`, `selection_v1.py`, `selector_profiles_v1.json`, `stage1b_lab.ipynb` |
| `tests/` | `test_stage1b_campaign.py`, `test_stage1b_planning.py` |
| Documentation | `cost-aware-pipeline/docs/stage1b-planning.md`, this report and root `docs/roadmap.md` |

The complete delivery changes 21 files with 1,976 insertions and zero deletions relative to Agent A. Use `git diff --stat 680e84b HEAD` for per-file counts. The public API, Original prompt, miner, gateway implementation, compilers, production timeouts, dependencies, database schema and cache keys have no code changes. Roll back by discontinuing the opt-in research interface or reverting its local commits. There is no cache invalidation or pipeline-version change.

## Deviations and remaining questions

- Used the pre-created worktree and branch. Implemented no Orchestrator switch. Execution already accepts selected S0 and can use the existing consumer unchanged.
- Rejected candidate caps above 12 for v1. Kept local/global entity processing with validation and projection. The standalone earlier selector code and notebook were reconciled against actual output. The exact custom/hybrid strings came from the archived full configuration.
- Historical configuration and cache files remain readable. New settings fingerprint source revision, inputs and rendered text. The new runner keeps a checksummed append-only event history inside atomic snapshots, uses an OS lock, and requires explicit retry of pending attempts. A complete JSON response is required for new runs. Notebook parse-repair behavior does not enter saved-payload replay.
- The stricter private-data boundary keeps full questions and raw output out of progress logs. Audit and replay exports still contain private research data. Raw outputs that echo detectable credentials are quarantined. Cancellation across the request boundary can leave an unobserved physical attempt or unknown charge. The journal distinguishes those from observed gateway attempts.
- First-four and priority were identical for these ordered candidate pools. The shared projections are dependent observations. Historical grades and heuristic scores are not gold labels. Dedicated comparators can be omitted, metadata can inflate coverage, academic steps can lack a source, and required concepts can be overly restrictive. This stage measured reproducibility and interface compatibility. Retrieval quality, semantic support and a winning planner remain open.
- Paid inference, live academic retrieval, deployment, push, merge, PR and tag publication were outside this run. Security verification used public package/advisory services. No model charges were incurred. Any Stage 2A execution requires separate owner authorization.
