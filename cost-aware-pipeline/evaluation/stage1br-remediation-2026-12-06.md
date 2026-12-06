# Stage 1B-R targeted remediation

**Verdict: PASS for the targeted offline remediation.** The focused tests, frozen
replay, full deterministic suite and service integration passed. Hosted Colab/Drive
remains unverified. Container security and the final baseline tag remain separate
owner decisions.

The starting revision was `0ea70f78997d07d746e50e7f918bf0a6a8af6bcd` on the existing
`research/stage-1b-planning-consolidation` branch. The worktree was clean.
Implementation revision is `eb7915a54232bdae18bf94f4d875deae63da4f69`.
The independent audit was read completely. Its recommendations were treated as findings
to verify within the owner's seven remediation requirements.
The supplied audit file SHA-256 was
`8a80346d11a5994f92c9038267f560fe2e69e198de5144744bd58d3c063a9536`.

## Reproduced findings

Four regression cases ran against the original implementation before fixes, using the
actual Python 3.11 dependency image. Two failed assertions proved identity collision
and skipped-trace overcounting. Two errors reproduced poisoned malformed-content resume
and nonfinite cost persistence. That run also emitted the unawaited AsyncMock preflight
warning. A separate canonical archive of the starting commit reproduced the custom
provider metadata credential leak and missing v3 expansion metadata. Those two tests
reported three failing assertions because the credential test includes two subcases.

The notebook source confirmed its dependency on Git for revision lookup and the Drive
location of its active journal. The absolute budget mismatch was reproduced as a
safe refusal and retained. Historical strict validation continues to permit the
notebook's coercions before strict final validation.

## Changes and acceptance

| Finding | Resolution |
|---|---|
| H1 | New atomic journal version 4 stores a UUID independent of the configuration fingerprint. The checksum binds settings, identity and events. Resuming preserves the UUID. Two independent directories with identical settings and different replies produce disjoint selector row identities. Conflicting duplicate campaign/row keys are rejected. |
| H2 | Content-block assembly occurs inside the parser error boundary. Nonfinite JSON constants and overflowed JSON numbers fail validation before projection. Nonfinite telemetry becomes null and cost remains unknown. Finished malformed responses replay as terminal errors, and following jobs proceed. |
| M1 | Results expose total trace records, skips, observed non-skipped attempts, logical invocations, missing traces and unknown-charge request counts. Unknown-charge requests include in-flight calls. No count establishes exact physical transmission or billing. |
| M2 | Selector evaluation explicitly normalizes flat v2 and nested v3 settings. New rows include prompt hashes, raw parsed payload, strict validation audit and duration. Tests pass expanded v3 records through all selectors and the existing offline scoped compiler. |
| M3 | Notebook accepts a full owner-verified archive revision through STAGE1B_SOURCE_REVISION. Active checkpoint path is local even with Drive mounted. Notebook has explicit retry IDs and an offline saved-campaign selector cell. |
| M4 | Offline schedule summary reports generations, projected rows, allowance and whether the first schedule fits. Lifetime limits remain fixed on resume. Additional spending has no automatic path. |
| M5 | The persistence boundary inspects the entire reply for known credentials, quarantines detected credentials, allowlists trace and failure fields, and normalizes unsafe numeric values. Synthetic credentials in model labels and failure metadata are covered. |
| L2 | Static attribute inspection avoids fabricated AsyncMock preflight methods. Real preflight refusal is tested before a debit or provider call. Declared asynchronous preflights are awaited. |

Existing v3 journals retain their original configuration-derived identity. They are
upgraded on the next journal write without discarding attempts. Existing v3 identity
collisions require manual reconciliation of independently archived stores. This cannot
be inferred from equal settings. V2 campaign files and historical fixtures are read-only.
Journal format version 4 is distinct from the unchanged configuration contract v3.

Files changed are the research campaign, checkpoint and selector modules, the thin
notebook, its new `notebook_support.py`, the new `test_stage1br.py`, the architecture
guide, this report and the root roadmap. Prompts, schema semantics, selector scoring,
production gateway, source policy, compilers and API code have no changes.

## Verification

The focused command was
`python -W error::RuntimeWarning -m unittest -v tests.test_stage1br tests.test_stage1b_campaign tests.test_stage1b_planning tests.test_planning_mining_study`.
It collected and passed **46 tests**, with zero failures or skips. It emitted no
unawaited coroutine warnings.

The complete PostgreSQL/Redis integration suite collected and passed **59 tests** in
35.240 seconds, with zero failures or skips. This included the long-execution lease
renewal case raised in the audit. Migration verification reached `20261111_0002`.

Compilation and the full deterministic suite ran from implementation commit
`eb7915a54232bdae18bf94f4d875deae63da4f69` in the Python 3.11 image.
The suite collected **1,323 tests**, with **1,264 passed**, **zero failures/errors** and
**59 opt-in integration skips**, in 628.773 seconds. The separately executed integration
run covered all 59 skipped cases. This includes the existing Stage 20 and Agent A tests.

The actual frozen fixture tests reproduced **36 planner rows**, all strict replays,
**135 selector views**, **27 unordered plans**, and **34 ordered plans**. Maximum score
delta was `1.1102230246251565e-16` against tolerance `1e-12`. The 18 frozen compiler
mappings retained 17 distinct plans and digest
`3f1da328f13078d24c7b7f66818e78a46ec5aa42fdbf168bf417eb921c2fc2f2`.
All 24 handoff files were verified through the replay entry point.

All notebook code cells executed offline from an extracted Git archive without a
`.git` directory. The explicit archive revision was resolved successfully and the
live switch remained false. This exercised a clean local Python runtime. Hosted
Colab sign-in and Drive mount behavior were not executed.

Changed-source credential-pattern scanning and `git diff --check` passed. The
focused logs contain no RuntimeWarning or unawaited-coroutine warning. No paid
provider, academic source or container vulnerability service was contacted for
these checks. Container security was excluded from this remediation.

## Reproduction

From the repository root in PowerShell, create a canonical archive to preserve fixture
bytes on a Windows checkout.

```powershell
$code = 'eb7915a54232bdae18bf94f4d875deae63da4f69'
$archive = Join-Path $env:TEMP 'stage1br-code.tar'
git -c core.autocrlf=false archive --format=tar --output=$archive $code
docker run --rm --network none -v "${archive}:/source.tar:ro" -v "C:/src/handoffs/scientific-rag-stage1b:/handoff:ro" -e STAGE1B_HANDOFF=/handoff -e PYTHONPATH=/tmp/repo/cost-aware-pipeline/src scientific-rag-stage1b-planning:d6349dd sh -ec 'mkdir /tmp/repo && tar xf /source.tar -C /tmp/repo && cd /tmp/repo/cost-aware-pipeline && python -m compileall -q app src tests scripts/planning_mining model_policy.py run_api.py && python -m unittest discover -s tests -v'
```

The image supplies dependencies. All imports and tests use the extracted remediation
revision. No release image was built for this task. Integration uses new temporary
PostgreSQL 16/pgvector and Redis 7 containers sharing an isolated loopback network.
The commands are `alembic upgrade head`, `alembic current --check-heads`, and
`RUN_INTEGRATION_TESTS=1 python -m unittest discover -s tests/integration -t . -v`,
with DATABASE_URL_TEST and REDIS_URL_TEST targeting those temporary services.

## Operating limits and rollback

Back up the whole campaign directory after the runner releases its lock. Restore the
complete backup to local durable storage before resume. Copies retain identity and
therefore represent the same campaign. Independent experiments start in a new empty
directory. The archive revision environment setting is an owner-supplied provenance
assertion, not cryptographic authentication of source contents.

Raw research exports remain private. Credential detection cannot recognize every
possible unknown credential string. Provider trace records remain observations with
uncertain billing after cancellation. An absolute exhausted budget cannot be enlarged
on resume. Preserve its results and obtain authorization before additional spending.
The inherited heuristic limitations and scientific-quality questions remain open.

Rollback is to stop using the opt-in research runner or revert the remediation commit.
Preserve backups before opening v4 journals in older code, which rejects that format.
No production cache, schema migration or provider routing change is required.
Container security remediation remains separately authorized work. No baseline tag,
paid inference, academic retrieval, merge, push or deployment was performed.

The implementation commit changes seven files with 345 insertions and 25 deletions.
The subsequent documentation commit records this report and the root roadmap update.
Identify its full SHA with
`git log -1 --format=%H -- cost-aware-pipeline/evaluation/stage1br-remediation-2026-12-06.md`.
The next action is owner review of Stage 1B-R. The separately authorized container
security stage remains the recommended follow-up before considering the baseline tag.
