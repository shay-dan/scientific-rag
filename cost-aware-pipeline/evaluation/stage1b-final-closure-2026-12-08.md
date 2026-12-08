# Stage 1B final closure acceptance — 2026-12-08

Base `582ecf3d798469950fee30c73bb1d526a10bde13`; branch
`research/stage-1b-planning-consolidation`; implementation
`6e2e0eae8da445b2bf45c810ab332c9bcfeb62da`. Report commit is the latest commit
for this file. Starting tree was clean. Work remains local for owner review.

The supplied independent audit and 14-entry evidence ZIP were read. Before correction,
five new regression methods reproduced eight failures across F1–F5. The F3 probe used
16 shared levels to avoid an unbounded stress run. The corrections explicitly dispatch
typed final text and reasoning blocks, recheck time after reservation/callback, bound
custom-object traversal and cycles, verify V4 manifest fingerprint, and validate trace
fields by domain. A known non-invocation is recorded as `not_transmitted`, consumes its
already reserved logical allowance and does not become an unknown charge. No automatic
retry or budget change was added. F1 mixed cases and all earlier response probes pass.

Changed files since the start: `scripts/planning_mining/campaign.py`,
`checkpoints.py`, `tests/test_stage1b_closure.py`, this report and root
`docs/roadmap.md`. These are under `cost-aware-pipeline/` except the roadmap.
The original Agent A baseline `680e84b` has no existing production-source changes
in this branch; its 27 changed tracked paths consist of new research files and
reports plus the roadmap. Frozen prompts, schemas, selectors, fixtures and compiler
were not edited.

Verification (Python 3.11 in `scientific-rag-stage1b-planning:d6349dd`, with
network disabled for tests and disposable loopback Postgres/Redis for integration):

- Focused: `python -W error::RuntimeWarning -m unittest -v tests.test_stage1b_closure tests.test_stage1br_boundary tests.test_stage1br tests.test_stage1b_campaign tests.test_stage1b_planning tests.test_planning_mining_study` — **61 collected, 61 passed, 0 failed/skipped**, 16.118 s. Docker mounts source and the frozen handoff; `STAGE1B_HANDOFF=/handoff`.
- Full: `python -m compileall -q app src tests scripts/planning_mining model_policy.py run_api.py` then `timeout 1200 python -m unittest discover -s tests -v` from canonical Git archive of the implementation commit — **1,338 collected, 1,279 passed, 0 failed, 59 skipped**, 360.177 s; exit 0.
- Integration: `alembic upgrade head`, `alembic current --check-heads`, `RUN_INTEGRATION_TESTS=1 python -m unittest discover -s tests/integration -t . -v` on disposable PostgreSQL 16/pgvector and Redis 7 — **59 collected, 59 passed, 0 failed/skipped**, 17.113 s.

Frozen checks in the focused suite: 24/24 checksums, 9 smoke + 27 full = 36
historical rows, 135 selector views, 0 skipped, 27 unordered/34 ordered,
55 candidates, 34 selected/21 reserves, 18 shortlist mappings and 17 distinct
plans. Exact compiler digest:
`3f1da328f13078d24c7b7f66818e78a46ec5aa42fdbf168bf417eb921c2fc2f2`.

Publication readiness: `origin` is the HTTPS GitHub repository
`github.com/shay-dan/scientific-rag.git` (no credential-bearing URL). A read-only
fetch of `main` returned `349c5b3883137de4c1a7ec143f0683ee49bcd4f9`;
at implementation commit `6e2e0ea`, this branch was 10 commits ahead, 0 behind that fetched main. The subsequent report commits add to the ahead count; refresh before publication. `git merge-tree`
reported no conflict markers. `git ls-remote --heads` failed on a subsequent network
attempt, so remote research-branch existence is unverified. At the implementation snapshot, nine local commits followed Agent A baseline;
use `git log 680e84b..HEAD` for the current full history. The 27 changed paths contain no private campaign journals, results,
credentials, research ZIPs or large new files. Pattern scans of all 27 tracked paths
and nine commit patches found no private-key, token or assigned-secret patterns.
This is a heuristic scan, not a guarantee against every secret form. No remote write
was attempted.

After owner authorization and a fresh remote fetch, recommended publication commands:

```powershell
git fetch --no-tags origin main
git ls-remote --heads origin research/stage-1b-planning-consolidation
git rev-list --left-right --count origin/main...HEAD
git merge-tree (git merge-base HEAD origin/main) origin/main HEAD
# Review the output; publish only after separate owner approval:
git push -u origin research/stage-1b-planning-consolidation
```

Limitations: V3 journals still require their exact original manifest/revision;
there is no silent migration. Custom-object size markers deliberately replace
excessive evidence; unknown provider billing remains unknown. Hosted notebook and
actual paid provider response shapes were not tested. The inherited container image
security findings remain a separate release blocker. Rollback is to stop the opt-in
research runner or revert the local implementation commit after preserving private
checkpoint backups. No production cache, pipeline version or schema migration changes.
No Agent B worktree, paid inference, academic retrieval, push, merge, deployment or tag.
Scientific planning verdict **PASS locally**; production release gate **BLOCKED**
by separately tracked container security. The roadmap stays **in review** until merge
and green CI/Security CI under AGENTS.md.
