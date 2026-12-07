# Stage 1B-R response-boundary acceptance — 2026-12-07

Scope: the owner's six residual response-boundary findings. The accepted scientific
architecture, eight decisions, campaign identity, schemas, selectors and compiler remain
unchanged. No new research campaign or production migration was performed.

## Provenance and implementation

- Worktree: `C:\src\scientific-rag-stage1b`.
- Branch: `research/stage-1b-planning-consolidation`.
- Verified clean starting HEAD: `87bea12e2f92c337dd6e5900f48c8dbd40de1aec`.
- Implementation: `3d9607bdc6aaeb3f19fb130d6ae84d68e8faa979`.
- Final response-text fix: `5191bd2159aa075fd71c137b7a2c884b7ebfc3b7`.
- Report commit: resolve with `git log -1 --format=%H -- cost-aware-pipeline/evaluation/stage1br-boundary-2026-12-07.md`.
- Supplied audit SHA256: `0ef3b37c52800f55373c8ac0e492f0387443df1a745a033392f2c4e743734ea9`.
- Supplied evidence ZIP SHA256: `123f2e35b4782573b39a250814ae0c2f2abe389bd9d452542200632076a63adb`.

The audit was read completely. Its findings were treated as hypotheses. Before modifying
implementation, the ported probes failed on the requested starting revision: Unicode and
recursion failures, escaped-credential leakage, invalid envelopes/large telemetry, mixed
content rejection, unknown trace miscounting and deadline overrun were confirmed. That
initial run collected 16 tests (six new methods plus ten unintentionally imported baseline
methods): the ten baseline methods passed; all six new methods failed, with 5 assertion
failures and 9 subcase errors. The import was then changed to a module alias to prevent
duplicate collection. Expected historical outputs were not changed.

| Finding | Targeted resolution and executed evidence |
|---|---|
| Unicode / nesting | UTF-8 and depth checks before projection; bounded safe raw evidence; parser errors on repeated resume; old poisoned finished journals replay without another call; later jobs proceed. |
| Mixed content | Text retained; recognized reasoning/thinking metadata ignored; malformed text blocks still rejected. |
| Credentials | Scan raw values, JSON string tokens and decoded JSON before new persistence; recheck cached replies before export; escaped, quoted, newline and split-block synthetic credentials quarantined. |
| Adapter / telemetry | Invalid envelopes finish as adapter errors with unknown charge; oversized/nonfinite measurements become unknown; arbitrary objects/cycles get bounded safe representations. |
| Attempts | Only literal false skipped flags count as observed; literal true flags count as skipped; unknown flags counted in neither; empty/malformed traces incomplete. |
| Preflight deadline | Async preflight wait bounded; remaining deadline recomputed before reservation/invocation; zero debits on exhaustion. |

Files changed:

- `scripts/planning_mining/campaign.py`: the response boundary and deadline/accounting fixes.
- `tests/test_stage1br_boundary.py`: ten focused regression methods with failure-injection subcases.
- `tests/test_stage1b_campaign.py`: existing observed-attempt mock now includes the actual gateway's boolean `skipped=False`; expected results unchanged.
- `docs/stage1b-planning.md`: supported boundary behavior and exact-manifest V3 limitation.
- This new acceptance report and root `docs/roadmap.md`.

Paths above are under `cost-aware-pipeline/` except the root roadmap. Git diff against the
base shows no production source, frozen prompt, schema, selector, compiler, historical
fixture, dependency, container or notebook change.

## Executed verification

Tests use Python 3.11 in the existing `scientific-rag-stage1b-planning:d6349dd` dependency
image, with current source mounted or extracted from a canonical Git archive. No import
stand-ins are used. Networking is disabled except private loopback access to disposable
PostgreSQL 16/pgvector and Redis 7 containers for integration.

| Check | Collected | Passed | Failed | Skipped |
|---|---:|---:|---:|---:|
| Focused suite, RuntimeWarning treated as error | 56 | 56 | 0 | 0 |
| Full deterministic suite, final source | 1333 | 1274 | 0 | 59 |
| Opt-in database/Redis integration | 59 | 59 | 0 | 0 |

Work began on 2026-12-06; acceptance was finalized on 2026-12-07. A session reset stopped Docker during the first final-source full run; it had no completion summary and is not counted as passed. Docker Desktop was restarted and the exact final commit was rerun. That run stalled in the unchanged `LeaseKeeperTests.test_transient_renewal_errors_do_not_cancel` during cancellation; only the task's test container was stopped (exit 137). The unchanged suite was retried with a 1,200-second process limit. This timing-sensitive regression-run issue remains recorded; no unrelated lifecycle code or test was modified.

The initial full run at `3d9607b` also passed: 1,333 collected, 1,274 passed, 59 skipped, zero failures in 543.649 seconds.

Final full-suite runtime: 363.813 seconds, exit 0. Final focused runtime: 21.490 seconds. Final integration runtime: 28.016 seconds. Compilation and
Alembic upgrade/head verification passed. The focused tests include real gateway mock
transport/legacy consumer checks, selector normalization and offline compilation.

The supplied `probes.py` and `extra.py` were also executed directly from the ZIP with only
`from bootstrap import *` replaced by ordinary stdlib imports, using real repository
modules. All 13 response trials completed both initial and resumed execution, one mock
invocation each, finished journals and exports present. The malformed Unicode/nesting
cases became parser errors; mixed content passed; invalid reply became provider_error;
unknown trace flags reported zero observed attempts. All three credential probes showed
no leak. The preflight probe reported `deadline`, zero logical calls. Identity, copy/restore,
uncertain-charge and partial-projection probes retained their accepted behavior. The
cross-revision V3 probe still fails manifest equality as intended. Initialization interruption
still fails closed with zero calls. One initial harness launch failed with NameError due to
exec namespace scoping; the corrected harness completed successfully, with no code change.

Frozen replay: all 24 checksums verified, 36/36 planner rows (9 smoke + 27 full), 135/135
selector views, zero skipped, 27 unordered plans and 34 ordered plans. Full campaign:
55 candidates, 34 selected, 21 reserves. Maximum numerical delta
`1.1102230246251565e-16`, within the frozen `1e-12` absolute tolerance. Nonnumerical
outputs match exactly. Compiler comparison passed for 18 mappings / 17 distinct plans:
`3f1da328f13078d24c7b7f66818e78a46ec5aa42fdbf168bf417eb921c2fc2f2`.

## Reproduction commands

From the worktree root in PowerShell:

```powershell
docker run --rm --network none -v "${PWD}/cost-aware-pipeline:/app:ro" -v "C:/src/handoffs/scientific-rag-stage1b:/handoff:ro" -e STAGE1B_HANDOFF=/handoff scientific-rag-stage1b-planning:d6349dd python -W error::RuntimeWarning -m unittest -v tests.test_stage1br_boundary tests.test_stage1br tests.test_stage1b_campaign tests.test_stage1b_planning tests.test_planning_mining_study
docker run --rm --network none -v "${PWD}/cost-aware-pipeline:/app:ro" -v "C:/src/handoffs/scientific-rag-stage1b:/handoff:ro" scientific-rag-stage1b-planning:d6349dd python -m scripts.planning_mining.replay /handoff
$archive = Join-Path $env:TEMP 'stage1br-boundary-final.tar'
git -c core.autocrlf=false archive --format=tar --output=$archive 5191bd2159aa075fd71c137b7a2c884b7ebfc3b7
docker run --rm --network none -v "${archive}:/source.tar:ro" -v "C:/src/handoffs/scientific-rag-stage1b:/handoff:ro" -e STAGE1B_HANDOFF=/handoff -e PYTHONPATH=/tmp/repo/cost-aware-pipeline/src scientific-rag-stage1b-planning:d6349dd sh -ec 'mkdir /tmp/repo && tar xf /source.tar -C /tmp/repo && cd /tmp/repo/cost-aware-pipeline && python -m compileall -q app src tests scripts/planning_mining model_policy.py run_api.py && timeout 1200 python -m unittest discover -s tests -v'
```

Integration used these commands against fresh temporary containers, with readiness polling
via `docker exec $dbId pg_isready -h 127.0.0.1 -U postgres` before the test container:

```powershell
$dbId = docker run -d --rm --network none --tmpfs /var/lib/postgresql/data -e POSTGRES_HOST_AUTH_METHOD=trust pgvector/pgvector:pg16
$redisId = docker run -d --rm --network "container:$dbId" redis:7-alpine
# After pg_isready succeeds:
docker run --rm --network "container:$dbId" -v "${archive}:/source.tar:ro" -e PYTHONPATH=/tmp/repo/cost-aware-pipeline/src -e DATABASE_URL=postgresql+asyncpg://postgres@127.0.0.1/postgres -e DATABASE_URL_TEST=postgresql://postgres@127.0.0.1/postgres -e REDIS_URL_TEST=redis://127.0.0.1:6379/0 -e RUN_INTEGRATION_TESTS=1 scientific-rag-stage1b-planning:d6349dd sh -ec 'mkdir /tmp/repo && tar xf /source.tar -C /tmp/repo && cd /tmp/repo/cost-aware-pipeline && alembic upgrade head && alembic current --check-heads && python -m unittest discover -s tests/integration -t . -v'
# Executed in finally, even if testing fails:
docker stop $redisId
docker stop $dbId
```

Independent evidence execution:

```powershell
docker run --rm --network none -v "${PWD}/cost-aware-pipeline:/app:ro" -v "C:/Users/Detection Team/Downloads/stage1br_independent_evidence.zip:/evidence.zip:ro" scientific-rag-stage1b-planning:d6349dd python -c 'import zipfile, json, os, pathlib, types; z=zipfile.ZipFile("/evidence.zip"); [exec(compile(z.read(name).decode().replace("from bootstrap import *", "import json, os, pathlib, types"), name, "exec"), globals()) for name in ("probes.py", "extra.py")]'
```

Execution logs are in `$env:TEMP/stage1br-boundary-{before,focused,full,integration,independent,replay}.log`; final-source verification uses the `focused-final`, `full-verified` and `integration-final` suffixes. The incomplete `full-final` and stalled `full-restarted` logs are retained as evidence.

## Limits, deviations and rollback

No scope expansion. Probe bootstrap substitutions were unnecessary because Docker supplies
the actual dependencies. The parser's 64-level guard and telemetry's signed-64-bit integer
bound apply only to malformed research response boundaries; frozen experimental semantics
are unchanged. The V3 manifest limitation is documented, with no migration or source-revision
misrepresentation. Legacy initialization interruption still requires inspection/new directory.

Credential detection is limited to configured credentials and recognized patterns; it cannot
promise detection of every unknown/obfuscated secret. Existing journals are not scrubbed or
rewritten. Raw research evidence and backups remain private. Hosted Colab/Drive and Windows
file-lock behavior were not newly exercised. Current CI and container security were not
claimed; container remediation remains separately authorized. Provider billing uncertainty
remains unknown. No automatic retries, budget changes or additional spending were introduced.

Rollback: stop the opt-in research runner, or revert the two implementation commits after preserving
private checkpoints. No production cache invalidation, pipeline-version bump or database
migration is required. No Agent B changes, paid inference, academic retrieval, merge, push,
deployment or baseline tag. Next action: owner review; no further stage is started automatically.

Final verdict: **PASS for the authorized response-boundary remediation**. All required checks completed successfully on the final source. The separate container-security gate is not assessed or cleared. The observed unrelated lease-test stall and existing V3 cross-revision limitation remain disclosed above.
