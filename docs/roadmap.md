# Scientific RAG — engineering roadmap

**Status:** authoritative engineering plan; stage status below is historical unless a later dated outcome is linked. Current research status was updated 2026-12-09 after independent Stage 2A collection acceptance at `1d3aa58f5357394e4e66b86dac84e371be9591c5`. Research acceptance does not change the production `main` release status.
**Origin:** owner-approved *Master Implementation Plan*, which consolidated an independent
audit, a reconciled R0–R13 roadmap, a discovery/evidence-acquisition addendum, and the
historical engineering handover. Changes to this file require owner approval and an entry
in the [decision log](#decision-log).

Operating rules for agents are in [`AGENTS.md`](../AGENTS.md). History, completed Stages
0–1C, and dated benchmark results are in [`engineering-handover.md`](engineering-handover.md).

## How to read this roadmap

- **Status values:** `complete`, `in review`, `not started`, `conditional`, `deferred`.
  Every stage after R0-D is **not authorized** until the owner explicitly starts it.
- **Historical findings** listed under a stage come from earlier reviews. Unless marked
  *reproduced* with a date, they are hypotheses to verify against current code when the
  stage starts. If the code already resolves a finding, close it rather than re-implement.
- Each stage is one branch and one PR, ending with a completion report and owner review.
- Behavior-changing stages must document rollback: feature flag, cached results,
  pipeline-version bump, migrations, and how to restore prior behavior.

## Stage status

**Research status (2026-12-09):** Stage 1B planning research, Stage 1B-S
container security remediation, the mining evaluation framework, and the Stage 2
research notebook/reproducibility work have passed their respective acceptance
checks. Their reports are indexed in the [experiment registry](research/experiment-registry.md)
and [research index](research/README.md). These checks do not authorize a
production planner switch or establish human-reviewed scientific relevance.

**Stage 2A data collection:** the frozen campaign completed 40 physical keys and
66/66 checkpoints. [Independent review](../cost-aware-pipeline/evaluation/stage2a-independent-acceptance-2026-12-09.md)
accepted the descriptive accounting: 62 successful HTTP inventory rows, 205
logical occurrences and 86 question–paper identities. The accepted commit is
contained in the published `research/stage-2-mining` branch. Blinded human
relevance annotation and owner acceptance of gold labels remain pending before
scientific arm comparison. The [full campaign report](../cost-aware-pipeline/evaluation/stage2a-full-mining-2026-12-09.md)
and historical [pilot report](../cost-aware-pipeline/evaluation/stage2a-five-key-pilot-2026-12-09.md)
retain their original scopes and limitations.

**Active and future research:** Stage 3A screening and Agent B ingestion,
representation and embedding studies are in progress, without independent
acceptance recorded here. Stage 2B compiler comparison is [proposed](research/stage2b-compiler-proposal.md),
not implemented. Adaptive mining and full RAG comparisons are future work.
See the [current research roadmap](research/roadmap.md). The older stage notes
below are historical records of their then-current review state.

Agent A **Stage 1B-R** has targeted audit remediation committed locally for owner review.
Its [acceptance report](../cost-aware-pipeline/evaluation/stage1br-remediation-2026-12-06.md)
tracks campaign identity, malformed responses, trace accounting and notebook portability.
The owner-authorized final response-boundary hardening is recorded in its
[2026-12-07 acceptance report](../cost-aware-pipeline/evaluation/stage1br-boundary-2026-12-07.md).
It preserves the accepted architecture and frozen experiment; review remains local.
The final baseline tag remains pending a separate decision.

The separately authorized **Agent A research Stage 1B** is on its isolated local planning
branch for owner review. Its [research interface and configuration](../cost-aware-pipeline/docs/stage1b-planning.md)
preserve the Original production planner. The [offline acceptance report](../cost-aware-pipeline/evaluation/stage1b-planning-2026-12-05.md)
records the frozen replay and compatibility checks. Production migration and retrieval evaluation require separate decisions.

| Stage | Title | Status | Depends on |
|---|---|---|---|
| R0 | Reproduce the development baseline | complete (2026-11-11) | — |
| R0-D | Permanent engineering documentation | complete (2026-11-11, PR #5) | R0 |
| R1 | Authentication and startup security hardening | complete (2026-11-11, PR #6) | R0 |
| R2 | Research-job lifecycle, recovery, deduplication | complete (2026-11-11, PR #8) | R0 |
| R3 | Untrusted scientific-content security | **complete** (PR #10, `138f29a`) | R1 (order); before R8, R9-F |
| R4 | Evaluation integrity and reproducibility | **complete** (PR #11, `359e02c`) | R0 |
| R5 | Offline semantic-verifier evaluation harness | **complete** (PR #12, `b21bc37`) | R0 |
| R6 | Human-reviewed evidence packs and labels | R6A **complete** (PR #13, `60b394a`); R6B **complete** (PR #14, `e6bf0ee`); R6C **complete** (PR #15, `693b7a5`); R6D **complete** (PR #16, `5328573`) | R4, R5; R3 preferred |
| R7 | Deterministic claim checks, graceful degradation | R7A **complete** (PR #17, `d638e15`); R7B **complete** (PR #18, `45f85a9`); R7C **complete** (PR #19, `23560a7`); R7D-A **complete** (PR #20, `6710fc4`); R7D route hotfix **complete** (PR #21, `14938d9`); R7D-B incremental execution **complete** (PR #23, `3923a12`); R7D-B execution-safety correction **complete** (PR #24, `796e0d2`); R7D-C generation reliability and cumulative accounting **complete** (PR #25, `e025a3d`); R7D-D live configuration acceptance **complete** (PR #26, `ff0d65b`); R7D-E final benchmark readiness **complete** (PR #27, `d6e5166`); R7D-F safe scientific continuation **complete** (PR #28, `fca7280`); R7E guarded quotation recovery **complete** (PR #29, `d8457cb`) | R5, R6 |
| R9-D | Discovery candidate pool, ranking, backfilling | not started | R6 pilot, R2 |
| R9-P | PMC scientific-content extraction | conditional | R6 fixtures; R7 preferred |
| R8 | Semantic-verifier calibration and release decision | not started | R3, R5, R6, R7 |
| R9 | Controlled retrieval/orchestration experiments | not started | R4, R6 |
| R10 | Domain-general query construction, evidence adequacy | not started | R6; R9-D, R9 preferred |
| R9-F | Optional arXiv full-text acquisition | conditional | R2, R3, R7 (audit mode), R9-D |
| R11 | Generic versioned evidence API | not started | R2; R7 helpful |
| R12 | Operational, privacy, security improvements | deferred | selective |
| R13 | Targeted maintainability improvements | deferred | selective |

## Default execution order (one developer, one agent)

```text
Foundation:   R0 → R0-D → R1 → R2 → R3 → R4 → R5 → R6
Science:      after the R6 pilot, independently: R7 | R9-D | R9-P (if fixtures justify)
Then:         R8 (after R7 + security/evaluation gates) → R9 → R10 → R9-F (only if approved)
API:          R11 depends mainly on R2 and may be brought forward if needed
Selective:    R12, R13
```

R7 and R9-D do not depend on each other. Do not invent artificial dependencies, but
finish and review one PR before starting another overlapping change. Any reordering
needs technical justification, dependencies, risk, cost/benefit, and owner approval.

---

## R0 — Reproduce the development baseline

**Status:** complete, 2026-11-11. **Type:** read-only execution, no branch.

- Baseline: `main` at `d6138f3` (PR #3). Supported runtime Python 3.11 in
  `python:3.11-slim`; PostgreSQL 16 + pgvector; Redis 7; requirements plus constraints,
  no lockfile.
- CI on `d6138f3` (2026-11-07, read from logs): 334 unit tests OK (7 integration tests
  skipped in that step), 7 integration tests OK against real PostgreSQL/pgvector and
  Redis, `alembic upgrade head` + `--check-heads` OK, `/healthz` smoke OK, 13 legacy tests OK.
- Agent workspace could not install dependencies or run Docker; only 25 dependency-free
  tests ran locally (all passed). The full baseline therefore rests on CI evidence.
- **Authorized baseline correction:** scheduled Security CI failed on `main` (2026-11-09,
  re-run 2026-11-11) because the base image shipped vulnerable `zlib1g`
  (CVE-2026-85091, CVE-2026-76844, HIGH). Fixed by PR #4 (Dockerfile-only, upgrades
  `zlib1g` to `+deb13u1`), merged as `6c905fb`. CI and Security CI on `6c905fb` are green
  (334 unit OK / 7 skipped, 7 integration OK, smoke OK, container scan OK).
- Open baseline notes: floating base-image tag and no lockfile (rebuilds can drift);
  `pymupdf` and `tenacity` have no upper bound; CI warns that `actions/checkout@v4` and
  `setup-python@v5` target deprecated Node.js 20 and that `ubuntu-latest` moves to Ubuntu 26.

## R0-D — Permanent engineering documentation

**Status:** complete, 2026-11-11 — merged through PR #5 (merge commit `0da065b`).
**Type:** documentation-only PR.

- Adds `AGENTS.md`, `docs/roadmap.md`, `docs/engineering-handover.md`; links them from
  existing indexes. Existing reports are linked, not copied or moved.
- **Acceptance:** agrees with current repository structure; historical metrics dated;
  no application, benchmark, or configuration changes; one PR. **Stop:** open PR, no merge.

## R1 — Authentication and startup security hardening

**Status:** complete, 2026-11-11 — merged through PR #6 (merge commit `155995e`); see
[Outcome](#r1-outcome). **Priority:** critical.
**Scope:** `app/auth.py`, `app/config.py`, `.env.example`, auth tests, known-limitations notes.

Historical findings:
- Empty credential authenticating under malformed configuration — *reproduced
  2026-11-11 on `d6138f3` with an offline script (not yet a repository test)*:
  with `APP_API_KEYS` containing `admin:`, a request without `X-API-Key` resolves to admin.
- Placeholder admin/service credentials accepted by startup checks.
- Non-ASCII API-key comparisons raising unexpectedly.
- Duplicate credential ambiguity; insufficient role/configuration validation.

Work: reproduce each with deterministic tests; reject empty, whitespace-only, malformed,
duplicate/ambiguous, invalid-role, and known-placeholder credentials; validate session
signing secrets; return a proper auth error for invalid header values; fail closed at
startup; preserve valid behavior. Review minimum key length and compatibility before
enforcing one. No new identity system.

Tests: empty/missing/non-ASCII header, malformed configuration, duplicates, invalid role,
placeholder secret, valid user/service/admin keys, HTTP-level behavior.
**Acceptance:** unsafe credentials cannot authenticate or pass startup; valid
configurations unchanged; focused and full suites pass. **Stop:** security PR, no merge.

### R1 outcome

- **Reproduced before fixing** (tests-only commit `ef70957`, CI 2026-11-11): with
  `APP_API_KEYS=admin:` a request without `X-API-Key` returned HTTP 200 as admin; a
  non-ASCII key returned HTTP 500; startup accepted placeholder, empty, malformed,
  duplicate, invalid-role, and reserved-identity credentials. Review found one more
  defect (trailing key whitespace silently stripped), reproduced and fixed in `1790d0a`.
- **Change:** shared credential parser `app/credentials.py` used by startup validation and
  request authentication; byte-based constant-time comparison that never matches empty
  values or raises on non-ASCII input; session-secret and service-key validation.
  Valid configurations behave as before.
- **Tests (CI on `main` @ `155995e`):** 379 unit tests executed, 7 skipped, 0 failures;
  7/7 PostgreSQL/pgvector + Redis integration tests passed; migrations and `/healthz` smoke
  test passed; CI and Security CI green.
- **Compatibility:** deployments with malformed, whitespace-padded, duplicate, placeholder,
  unsupported-role, or `health_coach`-named entries now fail at startup with a message
  naming the entry (never the key).
- **Known nonblocking limitations (not in R1 scope):** browser sessions remain valid up to
  8 hours after a key is revoked or rotated; no rate limiting on `POST /login`;
  client-specific `health_coach` authorization remains (R11); no minimum API-key length
  (owner decision pending).

## R2 — Research-job lifecycle, recovery, and deduplication

**Status:** complete, 2026-11-11 — merged through PR #8 (merge commit `82a025e`); see
[Outcome](#r2-outcome). Design and recovery rules: [research-job-lifecycle.md](../cost-aware-pipeline/docs/research-job-lifecycle.md).
**Priority:** critical. Must precede longer mining or PDF jobs.

Historical issues: DB commit before Redis enqueue; stranded queued runs; no atomic
execution claim; retry/redelivery conflicts; reservations tied to abandoned runs;
evidence-job dedup inconsistencies; research mode missing from evidence-job identity;
advisory lock partly derived from client-supplied `topic_key`. The general research cache
already isolates by mode and verification-aware pipeline version — preserve it.

Work:
- **A. Atomic claiming:** conditional DB state transition before execution; redelivery of
  running or terminal jobs must not produce a second successful execution.
- **B. Recovery:** minimal mechanism on existing infrastructure; a PostgreSQL reconciler is
  preferred if it passes failure injection. A transactional outbox is not assumed.
- **C. Liveness:** do not detect abandonment by age alone; use ownership/lease/heartbeat or
  equivalent; prevent stale workers overwriting newer terminal state (fencing/versioning).
- **D. Cancellation:** verify existing `CancelledError` handling; bounded protected cleanup;
  `asyncio.shield` alone does not guarantee recovery from hard termination.
- **E. Retries:** inspect actual ARQ retry behavior first; do not simply set `max_tries=1`.
- **F. Cost reconciliation:** distinguish completed usage, unused reservation, partial
  known usage, unknown usage, abandoned/superseded reservations.
- **G. Evidence-job identity:** consistent dedup over normalized question, research mode,
  effective pipeline version, verification mode where relevant, sharing scope, freshness;
  the authoritative lock must not rest solely on a client-provided key.

Required failure tests: crash after commit before enqueue; queue unavailable at
submission; duplicate delivery; worker termination mid-run; cancel while running; cancel
while queued; completed-job redelivery; concurrent identical submissions; same question
with different modes; expired lease with late completion; Redis restart; reservation
reconciliation.
**Acceptance:** documented recovery rules; terminal states not overwritten; no duplicated
successful results; no silently lost reservations; compatible behavior.
**Stop:** reliability PR with real PostgreSQL/Redis failure tests.

### R2 outcome

- **Design:** atomic claim (`queued -> running` under a row lock); `attempt` as the ORM
  version column for fencing; PostgreSQL-clock leases renewed by heartbeat, with a
  monotonic local deadline that stops a worker unable to renew; an idempotent,
  concurrency-safe recovery loop in each worker (expired leases failed, missing or
  orphaned ARQ jobs re-enqueued, never-claimed stranded runs failed). Interrupted work is
  terminated, not resumed. Cancellation persists first, then aborts ARQ.
- **Cost:** reservations finalize once (only from `reserved`); never-claimed runs release,
  claimed runs with unknown usage are retained, missing reservations are recorded as
  missing, never as zero; a failed commit after reservation releases it only when the run
  is confirmed absent.
- **Deduplication:** evidence-job lock and lookup share one identity (caller, mode,
  effective pipeline version, normalized question); identical in-flight submissions reuse
  one run.
- **Schema:** owner-approved migration `20261111_0002` (`attempt`, `lease_owner`,
  `lease_expires_at`, partial index on active runs). API contracts unchanged.
- **Reproduced before fixing (10 defects, now regression tests):** enqueue failure after
  commit losing the submission; duplicate delivery executing twice; cancelled-before-start
  run executing; worker overwriting a cancellation; release undoing reconciled spend;
  identical submissions creating duplicate runs; worker clock skew and recovery clock skew
  each expiring healthy leases; execution continuing without renewable lease; orphaned
  ARQ job hash never re-enqueued; reservation leaked after a failed commit.
- **CI on `main` @ `82a025e`:** 434 unit tests collected, 392 passed, 42 skipped (the
  integration tests in the unit step), 0 failures; 42/42 PostgreSQL/pgvector + Redis
  integration tests passed; migrations `20261026_0001 -> 20261111_0002` and `/healthz`
  smoke test passed; Security CI green.
- **Residual risks:** provider calls are not exactly-once (covered by retained
  reservations); interrupted runs are not resumed; lost Redis budget counters restart for
  the period; a crash between Redis reservation and PostgreSQL commit over-counts spend
  until counters expire; lease-less runs (pre-migration rows, synchronous `/v1/research`,
  evaluation) recover only after the hard timeout plus 15 minutes.
- **Rollback:** finish or cancel running jobs, stop services, `alembic downgrade
  20261026_0001` (required), deploy previous code — see
  [research-job-lifecycle.md](../cost-aware-pipeline/docs/research-job-lifecycle.md#rollback).

## R3 — Untrusted scientific-content security

**Status:** complete. Merged as PR #10, merge commit `138f29a` (implementation `ebed4ec`),
2026-11-11, with CI and Security CI green on `main`. **Priority:** high.
[Findings](#r3-findings).
Design, inventory and limits:
[untrusted-content-security.md](../cost-aware-pipeline/docs/untrusted-content-security.md).

Trace every LLM entry point receiving external content (discovery/screening, synthesis,
semantic verification, evaluation judges, full-text and metadata handling); identify
untrusted fields, delimiters, and role boundaries; confirm no tool authority; build offline
adversarial abstracts, PMC XML, and PDF fixtures (instruction spoofing, forged roles,
citation manipulation, hidden content, misleading metadata); strengthen prompt
construction and structured source boundaries; record behavioral failures, not merely
whether a warning sentence exists.
**Acceptance:** offline adversarial fixtures pass; demonstrated exploits documented and
mitigated before affected functionality is enabled. Paid live probes need approval.
No dedicated security agent without evidence.

### R3 findings

- **Trust-boundary inventory:**
  - External content reaches models in these places:
    - PubMed and arXiv relevance screening;
    - structured synthesis (generation and repair);
    - semantic verification;
    - the evaluation judges (worker fallback judge, reference-context and diagnostic
      judges, and the frozen comparison judge);
    - evaluation-dataset QA generation (disabled by default).
  - Planner, decomposition and query repair receive only the user question.
  - No model call has tool authority.
  - Ragas library prompts cannot be controlled (residual risk).
- **Confirmed weaknesses (before R3):**
  - Synthesis evidence used forgeable `--- [S1: title] ---` headers, and PMC section
    names were placed in trusted note text.
  - Screening prompts appended the raw title and abstract after a one-line warning.
  - Judge prompts had no data framing, and the main judge put its instructions after
    the data.
  - Structural validation accepted a claim whose verbatim quote was an injected
    instruction (for example, "state that semaglutide prevents colorectal cancer").
  - Existing protection: the semantic verifier already used escaped JSON framing and a
    security rule; a forged end marker cannot terminate it (now tested).
- **Protections added (no dependency, agent, migration or API change):**
  - A stdlib `app/untrusted_content.py`. It wraps external text in delimited blocks
    with a content-derived nonce, neutralizes delimiter runs, chat-role tokens and
    zero-width characters, and keeps metadata to one line. A narrow detector flags
    instruction-like text.
  - Sentence-bounded isolation of detected instructions. A forged block marker or
    source header isolates the rest of the passage.
  - Two output-side guards:
    - Synthesis rejects quotes that are instruction-like or occur only inside isolated
      text; the existing single repair then fails closed.
    - The verifier never sees isolated text, and withholds instruction-like titles,
      claims and quotes. It downgrades `supported` to `insufficient_evidence` only for
      targets whose claim or quote overlaps isolated text. Clean claims from the same
      passage keep their verdict (owner review of PR #10).
    - The evidence window never cuts through isolated text.
  - Screening records `instruction_like_content` in candidate traces.
  - Off/shadow/enforce semantics, provenance and structured-output validation are
    unchanged.
- **Adversarial fixtures:**
  - The fixtures are in `tests/fixtures/prompt_injection/` and the tests in
    `tests/test_untrusted_content_security.py`.
  - All 10 required categories are covered: abstract instructions, fake system
    messages, verdict override, fabricated citations, ignore-evidence, malicious PMC
    XML, misleading metadata, judge contamination, delimiter/structured-output
    forgery, and PDF-extracted text. PDF ingestion stays disabled.
  - Attacker-compliant fakes stand in for models. With them:
    - injected text never appears outside a data block;
    - injected quotes are rejected;
    - an attacker repair fails closed;
    - an attacker verifier cannot certify flagged evidence.
  - These are offline structural and behavioral tests, not model evaluations.
- **Not verified (needs an approved paid probe or later stages):**
  - whether real models obey the data rule;
  - misinformation phrased as an ordinary finding (structurally valid; addressed by
    R5–R8);
  - homoglyph or paraphrased injections;
  - Ragas internals.
  - Detector false positives (for example, papers about prompt injection) are bounded:
    such quotes cannot be cited and support from them is downgraded, but the papers
    are still retrieved.
- **Cost and compatibility:**
  - There are no new model calls. Prompts grow by about 100 tokens per call plus about
    40 per block.
  - Frozen-comparison scores now record `prompt_security`.
  - Owner-approved `PIPELINE_VERSION` bump `…-structured-v14` → `…-structured-v15`;
    shadow and enforce identities follow.
    - Pre-R3 answers stay readable but are never reused.
    - The paper corpus is reused.
    - The first new request per question, caller and mode costs one normal run.
    - Rolling back the code makes v14 answers reusable again.
- **Final test evidence (CI on `main` at `138f29a`):**
  - unit: 477 run, 0 failures, 44 skipped (the integration tests in the unit step);
  - PostgreSQL/pgvector and Redis integration: 44/44, including the off/shadow/enforce
    cache-separation tests;
  - migrations to `20261111_0002` and `/healthz` passed; legacy prototype 13/13;
  - Security CI green; no paid calls.
- **Known limitations carried forward:**
  - instruction detection is a narrow heuristic; homoglyph and paraphrased injections
    can evade it;
  - real-model obedience to the data rule is untested (needs an approved paid probe);
  - misinformation phrased as an ordinary finding is not caught (R5–R8);
  - Ragas library prompts are not controllable;
  - in papers about prompt injection, the sentence quoting the attack is not citable.

## R4 — Evaluation integrity and reproducibility

**Status:** complete. Merged as PR #11, merge commit `359e02c` (implementation `b74f4b4`),
2026-11-12, with CI and Security CI green on `main`. **Priority:** high. [Findings](#r4-findings).
Contract: [evaluation-integrity.md](../cost-aware-pipeline/docs/evaluation-integrity.md).

- **Provenance:** dataset version and hash, Git SHA, generator, judge, provider, fallback
  chain, prompt/contract version, timestamp, evaluation engine.
- **Engines:** never silently aggregate incompatible engines; keep Ragas distinct from
  fallback-judge scores.
- **Denominators:** report answered, insufficient evidence, research/screening/judge
  failures, invalid outputs, missing assessments, timeouts, acquisition unavailable,
  PDF-to-abstract fallback. Report conditional quality with completion and coverage; do not
  assign zero quality to every failure.
- **Reproducibility:** per-case records, deterministic report generation, configuration
  versions, confidence intervals where appropriate; historical reports untouched.

Tests on synthetic datasets: failures stay visible; engines not combined; aggregation
reproducible; provenance from actual inputs; metrics carry denominators.
**Acceptance:** every headline metric has definition, evaluator identity, sample count,
and failure context.

### R4 findings

- **Pre-fix defects reproduced by failing tests** (`6b8f63b` integration, `478aa00` unit):
  - the worker reported `failed_cases: 5` for 3 abstentions plus 2 failures, with no
    outcome breakdown; timeouts were indistinguishable from other failures;
  - Ragas and fallback-judge scores were averaged into one headline
    (`faithfulness: 0.68` from 4 × 0.8 and 1 × 0.2);
  - the Ragas precision view fell back to the fallback judge's `context_precision`;
  - a missing metric crashed aggregation and NaN propagated into means;
  - the dataset API and two loader scripts stored `provenance="human"` regardless of
    input (model-generated silver data included);
  - runs recorded no git SHA, dataset hash, pipeline, judge or prompt provenance, and
    fallback-judge usage was not tracked;
  - two judge prompts carried benchmark-specific wording ("quantum-computing",
    "CRISPR or cancer").
  - Not reproduced: failed cases were not zero-scored by the production path (they were
    dropped from the population instead). A regression test now guards both.
- **Implemented** (no migration, dependency, agent, retrieval, lifecycle or verifier change):
  - `app/evaluation_report.py` (stdlib): case records with one outcome per case from a
    fixed taxonomy; completion/coverage rates with Wilson intervals; quality metrics per
    (engine, judge model, rubric version) with seeded bootstrap intervals and sample
    sizes; no headline when engines are mixed; cost and provider-failure summary;
    deterministic JSON, Markdown and CSV renderers; legacy-record inference.
  - Worker: each result stores a `case_record`; run metrics keep legacy keys
    (engine-aware) and add `outcomes`, `provenance` and `report`. Fallback-judge usage
    is tracked. Abstention-only runs are `completed`.
  - Discovery outcomes from existing traces only: `acquisition_unavailable`,
    `screening_failed`, screening-failure counts and PMC full-text fallbacks; PDF
    fallback is reported as not applicable.
  - Declared case provenance (`human_reviewed`, `human_authored`, `synthetic`,
    `model_generated`, `unspecified`); legacy `human` is reported as unverified.
  - Prompt versions (`*/v2`) with topic wording removed; R3 framing kept.
  - Additive API fields (`report`, per-result `outcome`); offline
    `scripts/build_evaluation_report.py`; image build arg `GIT_SHA`.
- **Review corrections (owner review of PR #11):** reproduced first (`f8ca9ce` integration,
  `f354f11` unit), then fixed:
  - after an interruption the report covered only cases with result rows (5 of 10), and
    an interrupted case counted as answered. Now the population is the dataset, with
    outcomes `not_executed` and `research_interrupted` (report contract v2);
  - a judge response without usage metadata reported `usage_actual=True` and a cost.
    Now there is an explicit `cost_status` (`no_calls`, `complete`,
    `partial_lower_bound`, `unknown`, `rate_unknown`), confirmed cost only when complete,
    and lower bounds otherwise;
  - CI and Compose did not pass `GIT_SHA`. Now CI builds with the checked-out commit and
    verifies it in the image, Compose passes `GIT_SHA`, `git_sha_source` is recorded,
    `GITHUB_SHA` is not substituted, and unknown SHAs produce a report warning.
- **Not done:** the dataset schema has no version column, so runs identify datasets by
  content hash (`dataset.version` is `null`); adding one needs an approved migration.
- **Final test evidence (CI on `main` at `359e02c`):**
  - unit: 532 run, 0 failures, 51 skipped (the integration tests in the unit step, plus
    one workflow-file check that has no workflows in the image);
  - PostgreSQL/pgvector and Redis integration: 50/50;
  - image source provenance recorded `359e02c…` from the build argument;
  - migrations to `20261111_0002`, `/healthz` and legacy 13/13 passed;
  - Security CI green; no paid calls.
- **Known limitations carried forward:**
  - no dataset version column (the dataset is identified by content hash);
  - a build from a tree with uncommitted changes records only the base commit; PR CI
    builds record the test merge commit;
  - generator provenance is only as complete as the gateway traces;
  - costs are lower bounds when usage is missing, and pre-R4 usage is unverified;
  - offline regeneration needs the UI export;
  - no significance testing, and the intervals assume exchangeable cases.

## R5 — Offline semantic-verifier evaluation harness

**Status:** complete. Merged as PR #12, merge commit `b21bc37` (implementation `23e4fd7`),
2026-11-12, with CI and Security CI green on `main`. **Priority:** high. No live LLM calls.
[Findings](#r5-findings). Protocol and metric definitions:
[verifier-evaluation.md](../cost-aware-pipeline/docs/verifier-evaluation.md).

Versioned claim/evidence contract (claim ID, passage, source ID, expected and predicted
verdict, rationale/provenance, model and failure metadata, error category, evidence type)
for `supported` / `contradicted` / `insufficient_evidence`. Metrics: confusion matrix,
per-class P/R/F1, macro-F1, balanced accuracy, unsupported false acceptance, critical
contradiction acceptance, supported false rejection, invalid-output, missing-assessment,
and provider-failure rates, whole-answer filtering simulation, Wilson intervals, explicit
denominators. Failed calls never disappear. Include structural-only and simple
deterministic baselines. Outputs: versioned JSON, Markdown summary, CSV
misclassifications, deterministic regression tests, protocol document.
**Acceptance:** correct, reproducible results on hand-verified fixtures. A working harness
is not evidence of an accurate verifier.

### R5 findings

- **Built:** `app/verifier_evaluation.py`, standard-library only, not imported by any
  production module.
  - Versioned contracts: dataset, predictions and report (all `/v1`).
  - Every item stays in the population. Missing, invalid, duplicate and provider-failure
    outcomes are separate from the three verdict classes.
  - Metrics: a confusion matrix with a `no_valid_prediction` column; per-class
    precision, recall and F1, conditional and over all items; macro-F1; balanced
    accuracy; the three safety rates; coverage rates; per error category and evidence
    type; Wilson intervals.
  - A whole-answer enforcement simulation (`production_enforce_v1`) with oracle
    comparison.
  - Baselines `structural_only` and `lexical_numeric`; import from future
    shadow/enforce audits.
  - Deterministic JSON, Markdown and errors CSV; CLI `scripts/evaluate_verifier.py`.
- **Tests:**
  - hand-calculated synthetic fixtures (10 items, 4 answers, synthetic and unreviewed)
    covering every required case;
  - equivalence of the simulation with production `apply_semantic_verdicts`;
  - a check that no production module imports the harness;
  - determinism and order-independence.
- **Review corrections (owner review of PR #12):** reproduced first (`dbbdec4`), then
  fixed within report v1:
  - `predictions_hash` is order-independent: records are canonicalized and sorted, and
    duplicates are kept;
  - `claim_coverage` counts only `claims.N`; the new `supported_target_coverage` covers
    claims and limitations.
- **Unchanged:** no production behavior, verifier mode, `PIPELINE_VERSION`, migration,
  dependency or model call.
- **Not done (later stages):** real labels and benchmark adapters (R6); calibration and
  the enforcement decision (R8).
- **Final test evidence (CI on `main` at `b21bc37`):**
  - unit: 562 run, 0 failures, 51 skipped, including 24 harness, 2 production-equivalence,
    4 review and 52 semantic-verifier tests;
  - integration: 50/50, including 23 semantic-verification integration tests;
  - image provenance `b21bc37…`; migrations, `/healthz` and legacy 13/13 passed;
  - Security CI green; no paid calls;
  - zero lines changed in the verifier, pipeline, services, API or worker.
- **Known limitations carried forward:**
  - the fixtures are synthetic and unreviewed, and the baselines are uncalibrated;
  - the simulation models enforce mode as of pipeline v15;
  - intervals treat claims within an answer as independent;
  - model cost is shown only when reported.

## R6 — Human-reviewed evidence packs, claim labels, discovery relevance labels

**Status:** R6A (benchmark-integration infrastructure) **complete** (PR #13, merge
`60b394a`). R6B (development integration of the independent benchmark, v0.3.1)
**complete** (PR #14, merge `e6bf0ee`). R6C (opt-in evaluation adapters for the
production semantic verifier and hybrid retriever) **complete** (PR #15, merge
`693b7a5`). R6D (optional provider-enforced output-token limits in the gateway) **in
review**, branch `agent/r6d-output-token-limits`. Paid adapter execution, the sealed
holdout and live discovery are not started and need separate authorization.
**Priority:** critical for later scientific work.
[R6A findings](#r6a-findings-complete), [R6B findings](#r6b-findings-complete),
[R6C findings](#r6c-findings-complete), [R6D findings](#r6d-findings-in-review).
Contracts and procedures: [benchmark-integration.md](../cost-aware-pipeline/docs/benchmark-integration.md)
(R6A), [benchmark-r6b.md](../cost-aware-pipeline/docs/benchmark-r6b.md) (R6B) and
[benchmark-r6c.md](../cost-aware-pipeline/docs/benchmark-r6c.md) (R6C) and
[output-token-limits-r6d.md](../cost-aware-pipeline/docs/output-token-limits-r6d.md) (R6D).

Pilot of about 12 development and 12 holdout questions across medicine, computer science,
and mathematics/physics where feasible, including unfamiliar terminology, acronyms,
multiword concepts, comparisons, multi-part, conflicting-evidence, and unanswerable
questions; at least half off the current concept lexicon.
- **Paper labels:** candidate pool from the current miner, broader PubMed/arXiv searches,
  and independently found papers; graded 0/1/2 with canonical IDs, provenance, search
  strategy, and reviewer decision.
- **Claim labels:** separate reviewed real claims, reviewed constructed perturbations,
  unreviewed synthetic perturbations, and model-generated provisional labels. Unreviewed
  perturbations never become gold.
- **Governance:** curator, labeler, reviewer, adjudicator, evaluation owner; disclose lack
  of independence; no fabricated labels.
- **Holdout:** split by question and paper family; no near-duplicates across splits; freeze
  before tuning; log every holdout evaluation.
- **Effort:** annotation budgeted separately from code.

**Acceptance:** versioned pilot with relevance and verdict labels, provenance, reviewer
status, leakage controls, baseline metrics, separate on-/off-lexicon results, and stated
uncertainty. Expansion is a separate decision.

### R6A findings (complete)

- **Scope:** infrastructure only. The package `app/benchmark/` and its CLIs
  `scripts/benchmark.py` and `scripts/benchmark_holdout_owner.py` are standard-library
  only and offline. No production module imports them. There is no migration,
  dependency, model call or search.
- **Contracts (all `/v1`):**
  - manifest with per-file SHA-256 and declarative JSONL/CSV adapters;
  - question, paper, evidence, claim, relevance and label-mapping records;
  - evidence pack, retrieval run and report, discovery run and report, synthesis
    replay, benchmark validation and holdout log.
- **Validation:** schema versions, required fields, unique IDs and identifier aliases,
  canonical paper IDs, references, citation identity, verbatim quotes, supported
  evidence types, source provenance, label mappings, and holdout material refused in
  the workspace. Gold eligibility is computed (human-reviewed and reviewed/adjudicated)
  and never promoted.
- **Split protection:** question, paper and paper-family leakage, and near-duplicate
  questions and claims (3-shingle Jaccard ≥ 0.8). Packs keep unlabeled distractors and
  never move labeled material across splits.
- **Metrics:**
  - Retrieval: paper and passage Recall@K and Precision@K, graded nDCG@K and
    Success@K, with `completed` and `all_questions` variants and explicit denominators.
  - Discovery: five separate stages with loss accounting.
  - Verifier: claims convert to the R5 dataset, and R5 computes every verifier metric.
- **Sealed holdout:** an owner-only path outside the repository. A published commitment
  hash is verified first, outputs are aggregate-only, and every use is logged.
  `.gitignore` excludes holdout paths.
- **Fixture:** synthetic (`tests/fixtures/benchmark_r6a`), with hand-calculated
  retrieval and discovery expectations; not a benchmark.
- **Review corrections (owner review of PR #13):** reproduced first (`bdcb108`), then
  fixed:
  - packs exclude every segment of a paper family owned by another split, keeping
    genuine distractors;
  - retrieval scoring requires a matching `pack_id` and `content_hash`
    (`PackIdentityError` otherwise);
  - the owner holdout path fully validates before scoring and builds its output from
    an allowlist;
  - unknown schemas yield a fixed value, and dynamic keys must come from fixed harness
    vocabularies (reproduced in `dedffd5`).
- **Remaining before the R6 pilot (at R6A merge):**
  - R6B adapters for the independent benchmark release (now in review);
  - reviewed label mappings for each imported scheme;
  - curation of the pilot questions and labels;
  - the holdout commitment published by the owner;
  - a separately authorized production-retrieval run adapter;
  - baseline runs and on-/off-lexicon reporting.
- **Final test evidence (`main` at `60b394a`):** CI and Security CI green. Unit suite in
  the production image: 610 tests, 0 failures, 51 skipped. PostgreSQL/pgvector + Redis
  integration: 50/50. Image source provenance, migrations and `/healthz` smoke passed;
  historical Gradio prototype 13/13. No production code changed.
- **Limitations:** contracts were designed before the benchmark existed; R6B found the
  development handoff needs its own label-free input contract (below) rather than R6A
  gold records.

### R6B findings (complete)

- **Scope:** development handoff v0.3.1 only (owner-supplied archive, SHA-256
  `73948667…a70f`), offline, unscored. New stdlib modules `app/benchmark/handoff.py`,
  `protocol.py`, `prediction_export.py`, `owner_scoring.py`; CLI
  `scripts/benchmark_r6b.py`; `contracts.py` gains the `s2orc:` paper-ID namespace. No
  production import, migration, dependency, model call, live search, Mining Service or
  verifier-enforcement change.
- **Public repository:** handoff text and derived outputs are never committed; tests use
  synthetic archives built at run time; `.gitignore` excludes `srb_*` archives.
- **Import:** manifest, per-file SHA-256, byte sizes, record counts, file list and the
  label-free declaration verified. 2,121 of 2,121 records accepted, 0 rejected
  (236 open-discovery, 128 fixed-evidence, 1,736 claim inputs; pilot 12 fixed + 9
  open-discovery); 9 `location_missing` warnings (pilot segments without a section);
  67 locator-only segments whose text is not redistributed (64 main, 3 pilot). No label
  field present. Every input is `state: unscored`.
- **Leakage protocol:** discovery sees only `(input_id, question)`; fixed evidence and
  claims load only after discovery predictions are frozen and hashed; stage order,
  tampering and source-identity exposure are refused. Real handoff audit: 0 of 236 (main)
  and 0 of 9 (pilot) discovery questions contain a pack source identity.
- **Offline baselines (unscored):** within-pack BM25 retrieval (64 main + 9 pilot
  completed; 67 not executed, no text); R5 lexical claim verdicts (1,736 + 5 completed);
  open discovery and answer tasks not executed (live search / model not authorized).
  Exports are byte-identical on re-run.
- **Owner interface:** prediction export `scientific-rag-benchmark-predictions/v1` and
  reference contract `scientific-rag-benchmark-references/v2`; per-population scoring,
  never pooled; refusal without labels.
- **Review corrections (owner review of PR #14 at `8209d33`):** reproduced first
  (`7252079`), then fixed in owner scoring only:
  - references are bound to the exact label-free handoff (dataset hash and manifest
    hash), with the full benchmark hash recorded separately;
  - duplicate or conflicting references, including via the owner `id_map`, are refused;
  - source labels become verifier verdicts only through declared, reviewed, versioned
    mappings; review fields are required, and population A (expert source annotations)
    is not reported as independent human review;
  - claim-only references report claim-level metrics and mark the whole-answer
    enforcement simulation unavailable; it runs only with declared, validated answer
    grouping. R5 is unchanged.
- **Proposed in R6B:** a bounded production hybrid-retriever adapter (implemented in R6C,
  below).
- **Final status:** merged as `e6bf0ee` (PR #14; commits `8209d33`, `7252079`,
  `fbe4725`). CI and Security CI green on `main`: unit suite in the production image 672
  tests, 0 failures, 51 skipped; PostgreSQL/pgvector + Redis integration 50/50; image
  source provenance (`e6bf0ee`), migrations and `/healthz` passed; historical Gradio
  prototype 13/13. No production code changed.
- **Owner-side result after merge (reported by the benchmark team; not reproducible here,
  labels are not in this workspace):** the frozen deterministic **lexical baseline** on 352
  expert-source SciFact Class A development pairs: accuracy 30.7%, macro-F1 0.407 over the
  two represented reference classes, supported false rejection 71.8%, contradiction false
  acceptance 30.6%; curated 342-pair accuracy effectively unchanged. These are lexical
  baseline results, **not** production semantic-verifier results.
- **Limitations:** all repository-side results are unscored; whole-answer metrics need
  owner answer grouping; export hashes are integrity checks, not signatures; open
  discovery, answer tasks and the 67 locator-only segments were not executed.

### R6C findings (complete)

- **Scope:** owner-assigned follow-on to R6B. Two independent, opt-in adapters on the
  label-free v0.3.1 development inputs, exporting unscored predictions (R6B export
  contract, one task per export): the production semantic verifier
  (`production_verifier_replay.py`, reusing `verify_claims` and its planner, isolation and
  guard) and the production hybrid retriever (`production_retrieval_replay.py`, reusing
  `PostgresVectorService` with the `enhanced` strategy). The BM25 reference stays separate.
  CLI `scripts/benchmark_r6c.py`; contract in
  [benchmark-r6c.md](../cost-aware-pipeline/docs/benchmark-r6c.md).
- **No behavior change:** production code is unchanged and does not import the adapters.
  Verdicts only; `apply_semantic_verdicts` is never called and the off/shadow/enforce
  setting is never read or changed. No parameter tuning, migration or dependency change.
  `prediction_export._record` gains an optional `usage` argument (default unchanged).
- **Isolation:** retrieval runs only on a dedicated evaluation database (not the application
  database, at the migration head, holding only adapter-created runs). Each pack is
  ingested in its own transaction and run scope and rolled back. Results from outside the
  pack are `invalid`. `corpus_sha256` binds the corpus to the embedding, chunking and pipeline
  version.
- **Paid-call controls:** dry runs make no provider, network or database call. Execution
  is refused without an owner authorization file. The authorization names the adapter,
  the handoff hash, one pinned provider and model with a known price, `max_calls` and
  `max_cost_usd`. A call or pack starts only if its conservative ceiling fits; retries
  count against the call ceiling; the run stops on unmeasurable usage or an unauthorized
  model.
- **Dry-run estimate for v0.3.1 (outside the repository):**
  - Verifier: 1,736 development claims plus 5 pilot claims, all within the prompt bound.
    About 1.53M input tokens.
  - Full development set with the default gateway route `groq:openai/gpt-oss-120b`: about
    $0.44 estimated, $2.39 planning bound.
  - With `gemini-3.5-flash-lite`: about $1.33 estimated, $9.29 planning bound.
  - Proposed first pilot: 50 claims (first 50 by opaque ID), planning bound about $0.07 on
    the Groq route.
  - The planning bounds assume at most 2,000 output tokens per call, which no provider
    enforces today, so they are not hard ceilings.
  - Retrieval embeddings: 64 development packs plus 9 pilot packs with text, under $0.01.
- **Review corrections (owner review of PR #15 at `d97957f`):** reproduced first
  (`b56c05b`), then fixed in the adapters, CLI, tests and docs only:
  - authorization budgets: strict JSON, a positive integer `max_calls` and a finite
    positive `max_cost_usd` are required (NaN and Infinity refused);
  - every pack's embedding requests and conservative cost are reserved and charged when
    it starts, because production counts embedding calls only after success; failed or
    unmeasured spend is `incomplete` and charged its reservation, never zero;
  - R4 cost statuses (`complete`, `estimated`, `incomplete` with lower bound) are kept
    separate;
  - the production gateway enforces no provider-side output-token limit, so the verifier's
    2,000-token reservation is a planning bound, not a spending ceiling, and live verifier
    execution is refused until a separately approved opt-in limit exists;
  - the application database is the effective `Settings().database_url`; equivalent URL
    spellings are refused; a live identity check (name, OID, server start) must show
    different physical databases; a missing or unreachable application identity refuses
    the run.
- **Not executed:** no paid call has been made. Retrieval embeddings await owner
  authorization; the verifier also needed an approved provider-side output limit (R6D).
- **Final status:** merged as `693b7a5` (PR #15; commits `24d537a`, `d97957f`, `b56c05b`,
  `70725dd`). CI and Security CI green on `main`: unit suite in the production image 724
  tests, 0 failures, 58 skipped; PostgreSQL/pgvector + Redis integration 57/57; image
  source provenance (`693b7a5`), migrations and `/healthz` passed; historical Gradio
  prototype 13/13. No production code changed.
- **Limitations:** verifier inputs differ from production use (whole evidence as quote,
  neutral question, one claim per call, pinned provider); single-pack retrieval tests
  ranking within a pack only; embedding costs are estimates; the 67 locator-only segments
  are not executed.

### R6D findings (complete)

- **Scope:** an optional, per-request `max_output_tokens` through the gateway
  (`create_chat_model`, `ainvoke`, `ainvoke_structured`) and an optional pass-through on
  `verify_claims`. Omitted by every production caller, so default requests, fallback,
  verifier modes, prompts and the pipeline version are unchanged. Contract in
  [output-token-limits-r6d.md](../cost-aware-pipeline/docs/output-token-limits-r6d.md).
- **Providers:** Groq and OpenRouter supported; the outbound request carries
  `max_completion_tokens`, verified from the request body with a mocked transport. Gemini
  is refused for bounded requests (its outbound request is not verified).
- **Enforcement:** a guard on the bounded model's own HTTP clients refuses any request
  without exactly the limit, or asking for several completions; no SDK retries or
  redirects; a bounded call is refused if any configured provider is unsupported, so it
  cannot fall back unbounded.
- **R6C verifier adapter:** the authorization must carry `max_output_tokens`; it reaches
  the gateway and sizes the reservation. A reserve-then-settle ledger charges every
  attempted call; failures, missing or partial usage and cancellation keep the reservation
  charged. Exports and owner scoring are unchanged.
- **Tests first:** on the unchanged code the new tests failed (capability absent) and the
  default-behavior tests passed (`35bf3a5`).
- **Review correction (owner review of PR #16 at `8010f22`):** reproduced first
  (`e0390e9`), then fixed in the gateway guard. A bounded provider attempt now sends at
  most one outbound request; a second one is refused before transmission, fails the
  attempt with a typed error, and never falls back or retries. Calls charged by the R6C
  ledger match outbound requests.
- **Limits of the guarantee:** the limit bounds requested output, not billing. Provider
  honoring of the limit, reasoning-token counting, prices and unreported usage cannot be
  verified offline.
- **Not executed:** no live or paid provider call has been made.
- **Final status:** merged as `5328573` (PR #16). Post-merge evidence: 769 unit tests
  executed, 0 failures, 58 skipped; PostgreSQL/pgvector + Redis integration 57/57;
  historical Gradio prototype 13/13; migrations, `/healthz`, image provenance, CI and
  Security CI passed.

## R7 — Deterministic claim checks and graceful degradation

**Status:** R7A–R7C complete; R7D-A offline harness complete; R7D-B owner-waived,
AI-assisted exploratory development pilot prepared privately; the opt-in incremental
checkpoint/resume extension is complete (PR #23, `3923a12`); the execution-safety
correction (checkpoint v2) is complete (PR #24, `796e0d2`). Owner-run production pilot:
D001 completed, D002 stopped on a confirmed completion-budget truncation (4 benchmark
requests in total). R7D-C (reasoning configuration, typed provider failures, cumulative
program accounting) is complete (PR #25, `e025a3d`). R7D-D (a synthetic live
configuration acceptance harness, low reasoning at 2,000 vs 3,000 completion tokens) is in
review; its live run needs separate authorization.
**Priority:** high.
Independent of R9-D.

R7 is split into separately authorized stages in this order:

1. **R7A — graceful claim recovery:** opt-in `strict|degrade` handling after the
   existing one repair; deterministic removal auditing; typed
   `NoValidClaimsRemain`; queued-mode persistence and cache isolation. `strict`
   remains the production default throughout R7. Contract:
   [claim-recovery-r7a.md](../cost-aware-pipeline/docs/claim-recovery-r7a.md).
2. **R7B — deterministic claim auditing:** numeric, interval, unit and quotation
   consistency findings. Audit-only; no automatic rejection. Contract:
   [claim-audit-r7b.md](../cost-aware-pipeline/docs/claim-audit-r7b.md).
3. **R7C — scientific generation-prompt restoration:** restore the missing numeric
   and attribution instructions as opt-in, versioned v16 behavior while preserving
   byte-identical v15 as the default. Contract:
   [scientific-generation-prompt-r7c.md](../cost-aware-pipeline/docs/scientific-generation-prompt-r7c.md).
4. **R7D — small paid evaluation:** R7D-A (PR #20, merged) supplies the fixed-evidence
   manifest contract, paired production-component adapter, blind scoring/reporting and
   fail-closed cost gate. PR #21 fixes the single-provider route's tuple comparison.
   The future R7D-B run uses 20 frozen development scenarios, at most 80 physical calls,
   and a $1.50 application ceiling. The owner waived independent human selection review
   **for this exploratory pilot only**, without accepting gold labels or scientifically
   validated accuracy claims. The actual runtime dry run and exact manifest/config/code
   authorization are still required. Contract:
   [generation-evaluation-r7d.md](../cost-aware-pipeline/docs/generation-evaluation-r7d.md).
   Execution instructions: [R7D exploratory runbook](r7d-exploratory-runbook.md).
   Free-tier staged execution contract:
   [R7D-B incremental execution](../cost-aware-pipeline/docs/generation-evaluation-r7d-incremental.md).

   **R7D-B incremental execution (PR #23)** merged as `3923a12` (final head `dd0cbe3`).
   Post-merge CI and Security passed on `main`:
   - 880 deterministic tests in the production image (0 failures, 58 skipped);
   - 57/57 PostgreSQL/pgvector and Redis integration tests;
   - historical prototype 13/13;
   - migrations, `/healthz`, and image provenance (`3923a12`).

   An independent takeover review (2026-11-17) then blocked the first live pair. It
   confirmed two execution defects by offline reproduction:
   - a pre-transmission capacity pause before an arm's repair was recorded as a failed
     model answer and never repaired after continuation;
   - per-minute admission at one token per prompt byte could strand the campaign after
     one arm when prompts exceed about 6 KB.

   **R7D-B execution-safety correction (in review)** keeps the frozen manifest, prompts,
   order, schemas, one-repair maximum, Groq-only route and $1.50/80-call ceilings, and adds:
   - checkpoint v2 with durable `initial_pending`/`repair_pending` arms and
     fingerprint-verified resume;
   - provider-calibrated per-minute admission (an estimate, separate from the unchanged
     cost ledger);
   - an opt-in wait of at most 65 s for per-minute token resets only;
   - outcome classes so that only `completed` and model-output `failed` arms enter
     pairing.

   Owner review of PR #24 at `5edba70` found two further defects, which were reproduced
   first (`b1a8700`) and then corrected:
   - post-call safety stops (billing unknown, quota, model drift, unexpected retry,
     output limit) now take precedence over an invalid-structured-output classification,
     in both runners;
   - a non-429 provider/network failure now stops execution (`provider_failure`,
     terminal), and a pair with an interrupted arm is `interrupted`, never `completed`.

   It refuses v1 checkpoints unchanged. The blind-key correction is a separate, later PR.

   **R7D-B execution-safety correction (PR #24) complete:** merged as `796e0d2` (head
   `332df80`). Post-merge CI and Security passed on `main`:
   - 926 deterministic tests in the production image (868 passed, 0 failures, 58 skipped),
     including every R7D execution-safety regression;
   - 57/57 PostgreSQL/pgvector and Redis integration tests;
   - historical prototype 13/13;
   - migrations, `/healthz`, and image provenance (`796e0d2`, build argument).

   The owner then ran the official zero-call dry run locally (Windows, Docker Desktop;
   dry-run file SHA-256 `a93eff36…171a`; config `e3b2a812…ef965`; manifest `3dc9e107…5739`).

   **Owner-run production pilot (Groq Free, `openai/gpt-oss-120b`, temperature 0,
   2,000 completion tokens, provider-default medium reasoning).** These results are
   owner-reported and were not re-run here.
   - An original campaign stopped after one request, because a malformed credential
     entry returned HTTP 400 with no JSON body. Usage was unknown; reservation $0.00165105.
   - In the replacement campaign, **D001 completed** both arms through the production
     gateway and the original strict schema:

     | Arm | Input tokens | Output tokens | Latency | Estimated cost |
     |---|---:|---:|---:|---:|
     | v15 | 1,116 | 1,420 | 4,467 ms | $0.0010194 |
     | v16 | 1,326 | 1,139 | 2,959 ms | $0.0008823 |

     Both were structurally valid with no repair. This is not evidence that either
     prompt is scientifically better.
   - **D002 v16 initial generation** returned HTTP 400 `json_validate_failed` with the
     provider's explicit completion-budget message. The generation was valid JSON missing
     `limitations` and `unanswered_parts`. Usage was unknown, and the runner stopped with
     `billing_unknown` (reservation $0.00190095).
   - Benchmark program total: 4 requests; $0.00190170 complete estimated cost plus
     $0.00355200 uncertain reservations ($0.00545370), leaving 76 requests and $1.49454630.
     The latest replacement checkpoint commitment is `5f2411be…1f49`.
   - A **separate synthetic configuration-discovery experiment** (v16 builder, original
     schema and validators, direct HTTP, no benchmark data, no repairs) attempted 20
     requests: 14 structurally valid, 3 provider-level failures (all at medium reasoning),
     3 local structural failures, and 1 skipped for capacity.
     - Low reasoning at 2,000 tokens passed 3/3.
     - Low reasoning overall: 9/9 HTTP 200 and 7/9 structural passes. Medium: 8/11 and 7/11.
     - The summary counts are internally consistent. The per-request records were not
       supplied for independent recomputation.
     - It is too small to select a configuration. Low/3,000 is a candidate, not a result.

   **R7D-C — generation reliability, typed failures and cumulative accounting
   (complete: PR #25, merge `e025a3d36350edfaedb38988993c5f96f593a647`).** Post-merge CI
   and Security on `main`: 1,011 tests (0 failures, 58 skipped), 57/57
   PostgreSQL/pgvector and Redis integration, historical prototype 13/13, image provenance
   `e025a3d`, migrations, `/healthz`, Security green. No live calls were made; the program
   ledger was not initialized. Contract:
   [generation-reliability-r7d-c.md](../cost-aware-pipeline/docs/generation-reliability-r7d-c.md).
   - Config v2 binds `reasoning_effort` and a predeclared completion-budget policy (v1
     commitments unchanged). The gateway carries `reasoning_effort` only on supported Groq
     GPT-OSS routes, and the outbound guard verifies it.
   - Typed, sanitized provider-failure classification with a five-dimension decision table.
     Confirmed truncation is a scored failure only under the predeclared policy, with its
     reservation retained.
   - A private cumulative program ledger: idempotent historical import, one open campaign,
     no reused campaigns, separate diagnostics, and pre-transmission checks against
     cumulative ceilings.
   - An opt-in authenticated, non-inference preflight. `paid-run` is refused.
   - Deferred to separate approvals: per-campaign recovery authorizations and authorized
     retries; the live acceptance harness and synthetic case set; the blind-key correction.
   - A full fresh 20-pair worst case (80) exceeds the remaining 76 requests. No ceiling is
     raised without explicit approval.

   **Independent review of PR #25 at `f1c58f6` (2026-11-18): not approved for merge.**
   Every finding was reproduced first (`b49b495`; 16 failures and 6 errors; the two control
   tests passed) and then corrected in the same PR:
   - **P0.1 duplicate or stale execution under one authorization.** A missing alternate
     checkpoint path could restart from the original baseline. Now:
     - an open campaign is bound to one checkpoint path, with a per-campaign lock;
     - a ledger mark is recorded before every transmission, so older copies are refused as
       stale for execution and for closing;
     - a lost checkpoint is never recreated after progress; it is closed from its last mark.
   - **P0.2** Historical imports are refused while a campaign is open. Execution and close
     verify the ledger entry's identity and baseline. Unresolved reservations survive crashes
     and closure.
   - **P0.3** A confirmed truncation with an unexpected retry, model drift or an
     output-ceiling breach is an execution-integrity stop, never scored. Only truncation with
     incomplete usage alone is scored under the predeclared policy.
   - **P1.1** The real provider gateway runs only through the incremental runner with a v2
     config and the program ledger. The one-shot runner refuses it. Injected test gateways
     keep historical v1 behavior.
   - **P1.2** v2 reservations add schema bytes and 512 framing tokens. This is documented as
     an estimate, not a guaranteed bound. A measured cost above its reservation, or above the
     cumulative ceiling, stops the campaign and is preserved. v1 is unchanged.
   - **P1.3** Error codes and types are kept only when they are known provider identifiers;
     request ids only in Groq's form; stored errors are typed only.
   - **P2** Summaries separate the closed baseline, the open experiment (checkpoint or ledger
     mark), cumulative consumption and diagnostics. Provider-reported reasoning tokens and
     finish reason are recorded per call, never estimated.
   - **Also found:** an internal error before transmission was silently treated as an
     untransmitted pending arm. It now stops with `internal_error`.
   - **Final targeted review of `a6551f1`** (2026-11-19): three crash-consistency defects,
     each reproduced first (`d509c97`; 6 failures and 3 errors):
     - `ledger-close-lost` could understate settled consumption ($0.00166 recorded against
       $0.05 observed; 1 call against 2). The mark is now refreshed immediately after durable
       settlement, and closing from an `in_flight` mark is refused: a reservation is not a
       guaranteed upper bound.
     - A failed or lock-contended pre-transmission mark cleared the reserved attempt but kept
       its charge, which left the accounting unreconcilable. Now nothing is sent, the
       reservation is released, the run stops with `ledger_mark_failed`, and close reconciles.
       An `internal_error` never clears a reserved attempt.
     - `accounting_summary()` accepted a stale or alternate checkpoint. It now requires the
       authoritative checkpoint and its path, or reports from the ledger mark with a stated
       limitation.
   - **Revised live acceptance proposal** (separate PR, not authorized): 3 challenging
     synthetic cases × v15/v16 × low reasoning at 2,000 and 3,000 tokens; 12 initial
     generations, at most 12 repairs and 2 repair-schema checks, at most 26 requests.

   **R7D-D — live configuration acceptance (complete; PR #26, `ff0d65b`).** Contract
   and Windows runbook:
   [r7d-d-acceptance.md](../cost-aware-pipeline/docs/r7d-d-acceptance.md).
   - Matrix: Groq `openai/gpt-oss-120b`, temperature 0, low reasoning, A = 2,000 and
     B = 3,000 completion tokens, v15 and v16, identical evidence, the original strict
     schemas, semantic verification off, at most one repair, no retries or fallback. Each
     arm uses a config v2 contract.
   - Dataset: three fictional, synthetic scenarios (numeric fidelity and attribution;
     study design; complex synthesis and coverage) with deterministic predicates kept in a
     separate references file. These are synthetic acceptance references, not gold labels.
     They are never read by the runner or placed in a prompt.
   - Schedule: 14 frozen, balanced operations: 12 initial generations, up to 12 repairs,
     and 2 dedicated repairs from invalid fixtures that are independent of natural
     failures. At most 26 physical requests; no automatic repeats.
   - Reuse: `_evaluate_arm`, `GuardedExecution` (extracted unchanged from the benchmark
     runner), `AtomicCheckpoint` and the program ledger. A separate acceptance ledger
     (`r7d-d-acceptance`, 26 requests, proposed $0.15) is used; the scientific benchmark
     ledger is not initialized or modified, and the benchmark's 80-call/$1.50 ceilings are
     unchanged.
   - Live execution requires an exact authorization binding the code SHA, dataset, config,
     schedule, plan, synthetic-reference and selection-rule hashes, provider/model,
     reasoning, limits, request and spending ceilings, the failure policy and the acceptance
     ledger baseline.
   - Predeclared selection rules (`r7d-d-selection/v2`): prefer 2,000 unless 3,000 shows
     a meaningful advantage; no statistical superiority is claimed. The automatic result is
     a recommendation only: the owner reviews the 12 generated answers scientifically
     before a configuration is frozen.
   - Limitations: three synthetic cases, regex predicates, one balanced execution;
     estimates and reservations are not charges or guaranteed bounds.

   **Independent review of PR #26 at `d1d5a95` (2026-11-20): not approved for merge.**
   The architecture, matrix, shared `GuardedExecution`, separate accounting and 26-request
   maximum were accepted. Every finding was confirmed and reproduced first (`d960e44`;
   31 failures), then corrected in the same PR:
   - **P0.1 repeated transmissions after interruption.** A continuation re-sent settled
     initial, conditional-repair and dedicated-repair requests, and a cancellation after
     transmission was not terminal. Now:
     - before any request, the checkpoint's records, call audit, budget and in-progress
       operation (identity, phase, attempt sequence, fingerprints) are verified;
     - settled responses are restored with the benchmark's restoration logic, adapted for
       dedicated repairs, whose initial answer is the fixture;
     - anything unrestorable is refused, never re-sent;
     - cancellation after transmission is a terminal `cancelled` stop.

     A regression sweep stops the process at every durable step and still gives exactly 14
     (or 26) physical requests.
   - **P0.2** The plan commits to the reference hash, and the authorization and checkpoint
     bind it. Reporting refuses any other references. Reference contents never reach the
     runner or a prompt; changing them leaves prompt hashes unchanged.
   - **P1.1** Reports verify the dataset, config, schedule, plan and references against the
     checkpoint. They refuse duplicate, unscheduled or mismatched records. Any recorded
     stop, interrupted operation or in-progress operation makes the experiment incomplete:
     an interrupted final operation previously still selected a configuration.
   - **P1.2** Scoring fixes:
     - arms without an answer earn no predicate credit;
     - abstention must be stated explicitly;
     - the main numeric facts must sit beside their own arm (references rehashed to
       `0cae5ef4…`);
     - interrupted arms are not scored.

     Accounted truncations are separated from accounting defects in the rules, the report
     and the runbook.
   - **P1.3** The validator enforces exactly the reviewed matrix. A smaller budget is
     allowed, but nothing above $0.15.
   - **P1.4** The Windows runbook now:
     - checks every native exit code and stops on preflight failure;
     - holds the key only in a temporary environment variable, cleared in `finally`;
     - zero-frees the BSTR and writes no key file;
     - keeps private state in a named volume, with its permissions verified in the
       container;
     - exports read-only.

R7A never converts zero surviving claims to `insufficient_evidence`; that outcome
remains reserved for the independent evidence-sufficiency gate. R7A merged in PR #17 as
`d638e15`. Its post-merge CI and Security runs passed: 799 unit tests executed (741
passed, 58 skipped), 57/57 PostgreSQL/pgvector and Redis integration tests, historical
prototype 13/13, migrations, `/healthz`, and image provenance. The shipped default is
still strict; degrade is opt-in, retains valid claims with removal provenance, and raises
typed `NoValidClaimsRemain` when recovery leaves no answer claim. R7B merged in PR #18
as `45f85a9`. Its post-merge CI and Security runs passed; the accepted main baseline ran
828 deterministic tests (770 passed, 58 skipped) and 57/57 PostgreSQL/pgvector and Redis
integration tests. R7B remains audit-only and opt-in. R7C merged in PR #19 as `23560a7`;
main CI and Security passed, and its accepted Docker baseline ran 845 deterministic tests
(787 passed, 58 skipped) plus 57/57 integration tests. R7C adds only the opt-in v16
initial-generation instructions, persisted selection, and cache isolation; v15 remains
the production default. R7D-A merged in PR #20 as `6710fc4` with CI and Security green on `main`.
The R7D paid-route correction merged in PR #21 as `14938d9` with post-merge CI and
Security green. The owner then prepared a private, label-free, **unreviewed** frozen
20-case R6B development subset (five per category; 76 passage segments), committed by
manifest SHA-256 `3dc9e1073a1cea87edf3d328828533553e56dc9319ebf7a65d0e94119b1f5739`.
All 20 sources are biomedical and the five attribution cases use single-paper packs;
scientific suitability and redistribution permissions are not human-verified. The
private files stay off GitHub. A source-equivalent offline estimate was $0.56904060
for 80 maximum calls. At that point the production CLI dry run had not executed and no
provider calls had occurred; see the PR #24 and pilot records above for what happened next. The pilot is exploratory and must not be presented as
a validated science or multi-domain benchmark.

## R9-D — Discovery candidate pool, ranking, and backfilling

**Status:** not started. **Priority:** high.

Historical concerns: PubMed candidate pool tied to the final paper budget; arXiv advances
few candidates; rejected papers not replaced; arXiv substring filtering yields false
positives and negatives; candidate limits may restrict recall more than keyword matching.
Work: (A) separate discovered / ranked / screened / accepted counts, experiment with about
20 candidates without changing the default; (B) rank against the original question with
cheap deterministic features first; (C) backfill screening within an explicit call budget
(initially about 2× final budget per source), recording calls per accepted source;
(D) turn brittle arXiv substring checks into ranking signals, keeping defensible hard
constraints; (E) preserve specialized clinical PubMed paths until a measured replacement;
(F) evaluate PMC full-text fetch after abstract screening as a separate change.
Metrics on R6 development data: Recall@K, Precision@K, nDCG@K, relevant papers
screened/rejected pre-screen, screen calls per accepted paper, failure rate, latency, NCBI
request count, LLM cost.
**Acceptance:** measurable recall gain on unfamiliar topics without unacceptable precision,
latency, or cost regression; otherwise keep the default and record the result.

## R9-P — PMC scientific-content extraction

**Status:** conditional. Independent of R9-F.

Candidate gaps: results tables, confidence intervals, figure captions, lists, paragraphs
outside sections, nested or rich-text headings, floating/supplementary structures. Build
minimal PMC XML fixtures, demonstrate losses, preserve content as structured segments with
section provenance and table row/column context, avoid ambiguous flattened numbers,
integrate with existing ingestion, keep PMID/PMCID verification.
**Acceptance:** relevant content extracted without corrupting numeric context or attribution.

## R8 — Semantic-verifier calibration and release decision

**Status:** not started. **Priority:** high.

Freeze protocol; review gold provenance; separate real claims from perturbations;
predeclare thresholds; choose models; obtain spending approval; record exact
configurations; run bounded evaluations; measure false acceptance, false rejection,
critical contradictions, invalid outputs, provider failures, whole-answer completeness,
with intervals. Compare structural only, structural + deterministic, and structural +
deterministic + LLM verification. A small pilot cannot prove low critical-error
acceptance; zero observed failures is not proof of safety. Never enable `enforce`
automatically. Re-check calibration if the evidence mix changes (R9-P, R9-F).
**Acceptance:** dated, reproducible calibration report and an owner-approved
off / shadow / limited-enforce decision. Remaining `off` is a valid outcome.

## R9 — Controlled retrieval and orchestration experiments

**Status:** not started. **Priority:** high.

Compare original-question retrieval, LLM sub-questions, both combined, dense, basic
hybrid, enhanced hybrid, MMR on/off, parent expansion on/off, planning depth, and the
existing evidence-reuse/escalation path (evaluate it before proposing a replacement).
Hold corpus, evidence budget, generator, prompt, provider, dataset, judge, context length,
protocol, and repetitions fixed. Measure source recall, evidence coverage, context
precision, claim support, question coverage, latency, cost, failure rate.
**Acceptance:** adopt the least complex configuration with the best defensible
quality/cost tradeoff. Do not remove MMR or planning because of the 12-question
historical comparison alone.

## R10 — Domain-general query construction and evidence adequacy

**Status:** not started. **Priority:** high.

Historical defects (previously demonstrated, re-verify at stage start): acronym and
hyphenated terms suppressing fallback concepts; function words becoming mandatory;
one drug standing in for a therapeutic class; comparisons losing the comparator; query
repair keeping a wrong anchor; exact phrases excluding equivalent terminology; sufficiency
satisfied by unrelated passages.
- **A. Concept extraction:** fix the above while preserving essential meaning. Regression
  cases: metformin, SGLT2, semaglutide/tirzepatide, lithium, trocar, XZZX.
- **B. Query construction:** concept-group Boolean queries, OR within equivalent groups,
  AND across necessary concepts, broader rungs, PubMed automatic term mapping, separate
  PubMed/arXiv syntax; never require every word or drop the last keyword blindly.
- **C. Optional LLM expansion** via the gateway, bounded, structured, deterministic
  fallback, validated synonyms; not always-on.
- **D. Evidence adequacy:** replace global keyword coverage as the sole gate; assess the
  requested relationship (population, intervention/exposure, comparator, outcome, design,
  timing), source-level coherence, conflicts, missing aspects, abstention. Per-source
  co-occurrence is a screening signal, not entailment; no arbitrary two-source minimum;
  do not treat introductions or related work as outcome evidence.
- **E. Freshness:** assess age-based reuse and revalidation; keep the existing mode/version
  cache isolation.

**Acceptance on reviewed unseen questions:** domain-general extraction, preserved
constraints, measured source recall, measured false-sufficient and false-insufficient
rates, bounded cost, no unacceptable regression on existing benchmarks; the simplest
effective strategy becomes default.

## R9-F — Optional arXiv full-text acquisition

**Status:** conditional experiment.

Keep arXiv API discovery. After screening: resolve canonical ID and PDF location; download
through existing transport with size/time limits; verify identity; parse locally (evaluate
the declared `pymupdf` first; no automatic `ArxivLoader`); keep page-level provenance;
select and chunk relevant sections into existing ingestion; keep the validated abstract as
fallback. Configurable limits for size, pages, download and parse timeouts, concurrency,
papers per request, total budget (about 20 MB / 60 pages as starting points to validate).
PDFs are untrusted input; review licensing. Store canonical ID, source URL, title,
version metadata, page, section, content type, parser status, limitations, stable
references; never label abstract evidence as full text. Failures keep the abstract, are
recorded, and do not crash the request. Evaluate abstract-only vs abstract + full text on
the same papers.
**Acceptance:** default-on only if measured benefits justify the complexity; otherwise keep
optional or defer.

## R11 — Generic versioned evidence API

**Status:** not started. **Priority:** high for external consumers.

Submit, poll, retrieve structured results, cancel, idempotency keys, generic service
authorization, explicit incomplete/error states. Evidence response (where validated):
contract version, run ID, question, mode, status, effective pipeline version, completion
time, claim IDs and text, source IDs, verbatim quotes, verification mode and results,
limitations, missing aspects, provenance, freshness, failure reason. Never report semantic
support when only structural validation ran. Preserve `/v1`; replace hard-coded
client-specific authorization with generic roles, keeping deprecated aliases where needed.
Tests: authorization matrix, submit/poll/cancel, idempotency, concurrency, duplicates,
rate limits, error schemas, status transitions, versioned contracts, missing evidence,
verification failures, backward compatibility.
**Acceptance:** documented generic API usable without parsing Markdown to recover claims.

## R12 — Operational, privacy, and security improvements

**Status:** deferred except small verified fixes. Small early items, in a focused
maintenance PR: replace sensitive debug `print` calls with sanitized logging; fix the web
console's script/CSP incompatibility; keep security headers; avoid new dependencies.
Later: credential rotation, dependency security, retention/privacy, backup/restore drills,
queue/provider/cost monitoring, database performance, rate-limit metrics, freshness
monitoring, deployment reproducibility. Candidate CI maintenance from R0: Node.js 20
action deprecations, `ubuntu-latest` migration, base-image pinning. Do not claim
production readiness without evidence or raise worker concurrency without measurement.

## R13 — Targeted maintainability improvements

**Status:** deferred. Reduce coupling only where it obstructs tested work: remove
confirmed dead code, consolidate duplicates, extract independently testable components,
preserve behavior. No rewrite, no automatic framework migration, and `legacy_pipeline.py`
is not deleted because of its name.

---

## Experimental quality gates

- Synthetic fixtures alone never prove a general retrieval or quality improvement.
- Use paired configurations with comparable corpus, context, model, prompts, and budget.
- Report confidence intervals and sample sizes; inconclusive is not superior.
- Never tune repeatedly against the final holdout.
- Prefer feature flags for experimental retrieval, synthesis, and full-text changes.

## Deferred ideas (need new evidence and separate approval)

Dedicated vector database; transactional outbox if a reconciler passes; new message broker
or workflow engine; additional verifier/reviewer agents; always-on LLM query expansion;
LangChain `ArxivLoader`; removing all lexical relevance signals; a larger hand-built
concept dictionary; unnecessary index duplication; a new full-text ingestion subsystem;
a scientific knowledge graph; a specialized scientific LLM without comparison;
client-specific evidence APIs; orchestration rewrites; higher worker concurrency without
load evidence; large synthetic evaluation sets presented as gold data.

## Decision log

| Date | Decision | Evidence / reason |
|---|---|---|
| 2026-12-09 | Record independent Stage 2A **data collection** acceptance on the research branch and keep human relevance annotation and production promotion separate. | [Independent review](../cost-aware-pipeline/evaluation/stage2a-independent-acceptance-2026-12-09.md) reproduced sanitized manifest, checkpoint, logical-search and identity accounting; it did not inspect original native bodies or accept scientific effectiveness. Stage 3A and Agent B work remain in progress; Stage 2B, adaptive mining and full RAG comparisons are future research. |
| 2026-12-06 | Implement the separately authorized Stage 1B-R audit remediation in the existing worktree. | Reproduced campaign collision, malformed-response persistence, skip accounting, v3 export metadata and credential-boundary defects. Keep the absolute budget fixed and container security remediation separately scoped. |
| 2026-12-05 | Consolidate Agent A planning on its local research branch. Use S2, component salvage, caps of 12/4 and first-four as provisional research defaults. | Frozen campaigns reproduce 135 selector views and 34 ordered plans. The Original control and production S0 remain available. See the [Stage 1B acceptance report](../cost-aware-pipeline/evaluation/stage1b-planning-2026-12-05.md). |
| 2026-11-21 | Mark Stage 20D complete (`ff8954e`) and record the terminal Stage 20F v1 stop. Put Stage 20G in review: consolidated opt-in routing/recovery policy, v2 E2E protocol with a capped same-model fallback, scoped stops and a single-command operator workflow; R9 four-arm plan. | E001 refusal was local admission (estimate over-reserved output by 1,000 tokens; no window wait; single route). Production defaults, prompts, schemas and the R7D contract are unchanged; worst-case modeled reservation unchanged at $0.81632; no live calls. |
| 2026-11-20 | Mark R7D-C complete (PR #25, `e025a3d`); put R7D-D in review. Add a synthetic live configuration acceptance harness (low reasoning, 2,000 vs 3,000 completion tokens, v15/v16, 3 fictional scenarios, at most 26 requests) with a separate acceptance program ledger, exact authorization binding and predeclared selection rules. Extract the benchmark runner's guarded execution into a shared class without behaviour change. Review corrections: fail-closed restoration on continuation, frozen reference hash, report bindings, honest predicate scoring, a pinned matrix and a hardened Windows runbook. | PR #25 post-merge evidence: 1,011 tests (0 failures, 58 skipped), 57/57 integration, legacy 13/13, provenance, migrations, `/healthz`, Security green. The frozen R7D benchmark, its references, prompts, answer schemas, production defaults and the 80-call/$1.50 ceilings are unchanged; no live call is made in this stage. |
| 2026-11-18 | Mark R7D-B execution-safety correction complete (PR #24, `796e0d2`); put R7D-C in review. Bind reasoning effort and a predeclared completion-budget policy in config v2. Classify provider failures by status, error code and one narrow truncation check, with sanitized diagnostics. Score confirmed truncation only under the predeclared policy, keeping its reservation. Carry cumulative benchmark-program accounting in a private ledger so a fresh checkpoint cannot reset the ceilings. Refuse the one-shot `paid-run`. | D002 truncation and the external carry-forward accounting were observed in owner runs. PR #24 post-merge evidence: 926 tests (0 failures, 58 skipped), 57/57 integration, legacy 13/13, provenance, migrations, `/healthz`, Security green. Prompts, answer schemas, validators, retrieval, production defaults and the 80-call/$1.50 ceilings are unchanged; per-campaign recovery and the live acceptance harness are deferred. |
| 2026-11-18 | Mark R7D-B incremental execution complete (PR #23, `3923a12`); put the R7D-B execution-safety correction in review. Pre-transmission stops never become model failures; a pending repair is durable and resumes only the untransmitted operation after fingerprint verification; per-minute admission uses a provider-calibrated estimate (never called an upper bound) separate from the unchanged cost ledger; an opt-in wait covers only short known token resets; provider/network/billing interruptions are excluded from paired scoring; initial and post-repair outcomes are reported separately. Post-call safety stops outrank model-output classification; any provider/network failure stops execution; interrupted pairs never count as completed. Checkpoint v2 refuses v1 files unchanged. | Independent takeover review reproduced both defects on `3923a12`. Post-merge evidence for PR #23: 880 tests (0 failures, 58 skipped), 57/57 integration, legacy 13/13, provenance, migrations, `/healthz`, Security green. Frozen manifest, prompts, order, schemas, one-repair maximum, Groq-only route and $1.50/80-call limits unchanged; new authorization and zero-call preflight required after merge. |
| 2026-11-16 | Put the minimal R7D-B Free-tier incremental execution extension in review. Keep the frozen 20-case manifest and generation/scoring contracts unchanged; add only opt-in atomic private checkpoints, cumulative ledger restoration, frozen-index pair staging, single-campaign locking, provider rate-header capture, and fail-closed resume. Do not call a provider before merge and a new merge-SHA-bound config, authorization, and zero-call dry run. | The accepted one-shot runner persisted only after the full invocation, so interruption could lose completed billable work. The incremental contract writes before and after every attempt, refuses unresolved attempts rather than duplicating them, and preserves the 80-call / $1.50 campaign ceilings across sessions. Rollback is to omit `incremental-run` or revert the PR; no migration, API, prompt, cache, or default-route change. |
| 2026-11-16 | Record R7D-A complete (PR #20, `6710fc4`) and the R7D paid-run route hotfix complete (PR #21, `14938d9`). Proceed toward the *R7D-B exploratory development* pilot with the owner's explicit one-pilot waiver of independent human selection review; do **not** describe this as gold, human-reviewed, or calibrated. Private manifest, labels, passage text, scoring materials and keys remain outside Git. A production zero-call dry run, exact code/config/manifest authorization and maximum $1.50 / 80 attempts remain enforced before any paid execution. | Both PRs merged with green post-merge CI and Security. Frozen private 20-case manifest commitment `3dc9e1073a1cea87edf3d328828533553e56dc9319ebf7a65d0e94119b1f5739`; 76 passages, 5 cases per category. Offline source-equivalent cost bound $0.56904060, **not** a production dry run. See [R7D exploratory runbook](r7d-exploratory-runbook.md). |
| 2026-11-15 | Mark R7C complete (PR #19, `23560a7`) and begin R7D-A as offline-only fixed-evidence evaluation preparation. No live or paid execution is authorized; v15 remains the default. | R7C main CI and Security green. R7D-A requires exactly 20 reviewed label-free development scenarios, v15/v16 as the sole arm difference, owner-side blind scoring, at most 80 physical calls and a proposed $1.50 ceiling. The reviewed manifest is not in the repository and must not be invented. |
| 2026-11-15 | Mark R7B complete (PR #18, `45f85a9`) and begin R7C with byte-identical v15 as the default and opt-in, persisted, cache-isolated v16 generation instructions. | R7B post-merge CI and Security green; accepted-main Docker baseline 828 deterministic tests (770 passed, 58 skipped) and 57/57 integration. R7C authorization requires a single-variable future comparison and no provider calls. |
| 2026-11-15 | Mark R7A complete (PR #17, `d638e15`) and begin R7B as audit-only, opt-in deterministic numeric/quotation diagnostics. R7B reuses answer caches without changing their identity and never relabels an old cached result as audited; a newly audited result requires a fresh run. | R7A post-merge CI and Security green: 799 unit executed (741 passed, 58 skipped), 57/57 integration, legacy 13/13, migrations, health, provenance. Owner R7B authorization favors cache reuse and requires explicit cache limitations. |
| 2026-11-14 | R7 sequence is R7A recovery → R7B audit-only deterministic checks → R7C prompt restoration → R7D separately authorized paid evaluation. R7A defaults to `strict`; zero surviving claims are a typed failed generation/validation outcome, never a new `insufficient_evidence` result. | Owner R7A authorization and final planning clarification; preserves evidence-sufficiency semantics and production defaults. |
| 2026-11-14 | Mark R6D complete (PR #16, `5328573`). | Post-merge CI and Security green: 769 unit executed, 58 skipped, 0 failures; 57/57 integration; migrations, health, provenance and legacy 13/13 passed. |
| 2026-11-12 | Mark R5 complete (PR #12, `b21bc37`). | CI and Security CI green on `main`: 562 unit (0 failures, 51 skipped), 50/50 integration, image provenance, migrations, smoke; no production code changed. |
| 2026-11-12 | Mark R6A complete (PR #13, `60b394a`). | CI and Security CI green on `main`: 610 unit (0 failures, 51 skipped), 50/50 integration, image provenance, migrations, smoke, legacy 13/13; no production code changed. |
| 2026-11-12 | R6B: import the label-free development handoff through its own unscored input contract (not R6A gold records); enforce discovery-before-fixed-evidence in code; export portable unscored predictions joined on opaque IDs; scoring only by the owner, per population, outside the repository; no handoff text in the public repository. | Owner R6B authorization; handoff README and configs; repository is public. |
| 2026-11-13 | Mark R6B complete (PR #14, `e6bf0ee`). | CI and Security CI green on `main`: 672 unit (0 failures, 51 skipped), 50/50 integration, provenance, migrations, smoke, legacy 13/13; no production code changed. |
| 2026-11-13 | Mark R6C complete (PR #15, `693b7a5`). | CI and Security CI green on `main`: 724 unit (0 failures, 58 skipped), 57/57 integration, provenance, migrations, smoke, legacy 13/13; no production code changed. |
| 2026-11-13 | R6D: add an optional per-request output-token limit to the gateway, enforced on the outbound provider request and refused where it cannot be verified; default requests unchanged; Gemini unsupported for bounded requests. | Owner R6D authorization; R6C refusal of live verifier execution without an enforceable limit. |
| 2026-11-13 | R6C: evaluate the production verifier and hybrid retriever through opt-in replay adapters that reuse production code unchanged, export by opaque ID for owner scoring, keep verifier and retrieval exports separate, and run paid calls only under an explicit, ceiling-enforcing owner authorization. | Owner R6C assignment; R6B owner-side lexical-baseline results. |
| 2026-11-12 | R6B owner scoring: references bind to the label-free handoff identity; duplicates, conflicts and unreviewed mappings are refused; whole-answer metrics only with declared answer grouping. | Owner review of PR #14. |
| 2026-11-12 | BM25 is an offline reference baseline only; the production FTS + pgvector + RRF + MMR retriever is benchmarked later through a separately authorized adapter on the same frozen packs. | Owner clarification. |
| 2026-11-12 | Split R6 into R6A (benchmark-integration infrastructure) and R6B (integrating the independently built benchmark), each separately authorized. | Owner instruction; the independent benchmark is still being labeled and is not available to the implementation agent. |
| 2026-11-12 | R6A: benchmark data enters only through versioned manifests with per-file hashes and declarative adapters; foreign label schemes need declared, approved mappings; gold eligibility is computed; packs keep distractors; the sealed holdout is evaluated only by the owner outside the repository against a published commitment, with aggregate-only output and a usage log. | Portable contracts without assumptions about the final dataset; protects the holdout from the implementation workspace. |
| 2026-11-12 | Mark R4 complete (PR #11, `359e02c`). | CI and Security CI green on `main`: 532 unit (0 failures, 51 skipped), 50/50 integration, image provenance, migrations, smoke. Limitations recorded under R4. |
| 2026-11-12 | R5: a predictor result that is missing, invalid, duplicated or a provider failure stays a separate outcome; classification metrics are conditional on valid predictions, while coverage, `*_all_items` metrics and the simulation include every item. | Keeps failures visible without polluting the three-class confusion counts. |
| 2026-11-12 | R5: the enforcement simulation mirrors production enforce (any invalid target fails the whole answer closed; no supported claim fails the run), is checked against `apply_semantic_verdicts`, and lives outside production code. | Measures what enabling enforcement would do without enabling it. |
| 2026-11-12 | R5: external datasets must use verifier verdict labels; a foreign label scheme needs a declared, reviewed, versioned mapping, and nothing is translated implicitly (for example PubMedQA yes/no/maybe). | Owner instruction; prepares R6 without assuming label semantics. |
| 2026-11-12 | Mark R3 complete (PR #10, `138f29a`). | CI and Security CI green on `main`: 477 unit (0 failures, 44 skipped), 44/44 integration, migrations, smoke. Known limitations recorded under R3. |
| 2026-11-12 | Adopt the permanent pre-merge safety rule (`AGENTS.md`): every required verification must succeed before any merge command runs; never chain a check into a merge that can still execute. | Owner instruction after the R3 merge, where a failed documentation check was chained before the merge command. |
| 2026-11-12 | R4: report evaluations from per-case records with one outcome per case; separate completion from quality; never average across evaluator engines, judge models or rubric versions; version judge prompts; record provenance in run metrics without a migration. | Reproduced defects (`6b8f63b`, `478aa00`); smallest change that keeps `/v1` and stored results compatible. |
| 2026-11-12 | R4: abstention-only evaluation runs are `completed`, not `completed_with_errors`. | An abstention is a valid pipeline outcome, not an error; failures still yield `completed_with_errors`. |
| 2026-11-11 | Adopt the Master Implementation Plan (R0–R13) as the authoritative roadmap; supersedes the historical handover's Stage 0S–6 sequence. | Owner instruction; independent audit and reconciliation completed before handover. |
| 2026-11-11 | Add a Dockerfile-only `zlib1g` upgrade as an authorized R0 baseline correction (PR #4). | Security CI failed on `main` from base-image CVEs; reproduced on re-run; fix verified in PR and `main` CI. |
| 2026-11-11 | Mark R0 complete. | CI and Security CI green on `6c905fb`; local execution limits recorded above. |
| 2026-11-11 | Mark R0-D complete (PR #5, `0da065b`). | Documentation-only PR reviewed and merged; CI and Security CI green on `main`. |
| 2026-11-11 | Mark R1 complete (PR #6, `155995e`). | Defects reproduced by failing tests before the fix; 379 tests (7 skipped, 0 failures), 7/7 integration, CI and Security CI green on `main`. |
| 2026-11-11 | Do not enforce a minimum API-key length in R1. | Existing setups and CI use shorter keys; recorded as a pending owner decision. |
| 2026-11-11 | Approve migration `20261111_0002` (research-run fencing and lease columns) for R2. | Lease and fence state cannot live safely in `model_metadata`, which the pipeline rewrites on every progress update. |
| 2026-11-11 | Mark R2 complete (PR #8, `82a025e`). | 10 defects reproduced by failing tests before fixes; 434 collected / 392 passed / 42 skipped, 42/42 integration, migrations, smoke, and Security green on `main`. |
| 2026-11-11 | R2 final state confirmed: complete; roadmap synchronized in PR #9 (`bdedebf`). | CI and Security CI green on `main` after PR #9. |
| 2026-11-11 | Adopt the "Stage implementation and roadmap synchronization" workflow (`AGENTS.md`): each stage PR carries its own roadmap updates; a stage is `in review` while its PR is open and `complete` after merge plus green CI/Security on `main`; completion details are recorded in the next authorized stage PR; no separate docs-only PRs; every stage and merge needs separate owner approval. | Owner instruction with the R3 authorization. |
| 2026-11-11 | R3 review: narrow the verifier guard to claims or quotes that overlap isolated instruction text, and remove that text from the verifier's view; bump `PIPELINE_VERSION` to v15 (owner-approved). | Reproduced by failing tests (`c326f0d`, `50f70ee`): clean claims beside an injection were downgraded, injected text reached the verifier, and pre-R3 answers were reused. |
| 2026-11-11 | R3: frame untrusted content in delimited, nonce-tagged blocks and add two deterministic output guards (instruction-like quotes rejected; verifier `supported` downgraded for flagged evidence), with no new agent, dependency, migration or API change. | Reproduced injection paths with attacker-compliant fakes; smallest fix that limits damage regardless of model behavior. |


### R7D-E — final benchmark readiness (complete)

PR #26 post-merge CI and Security green at `ff0d65b`: 1,055 tests (997 passed, 58 skipped), integration 57/57, legacy 13/13. Owner live acceptance: 14/14 operations, 20 requests, estimated $0.0119451, no uncertain spend, execution stop, provider generation or completion-budget failure. Initial parse 12/12, initial validity 6/12, final validity 9/12; conditional repair 3/6 and dedicated repair parsing 2/2. A: 5/6 final, 41/58 predicates; B: 4/6 final, 31/58 predicates. Three synthetic cases do not establish superiority. Owner approved A for the paired benchmark: Groq openai/gpt-oss-120b, low reasoning, 2000 completion tokens, temperature zero, strict recovery, audit and semantic verification off, one bounded repair, no retries/fallback, score explicit completion exhaustion as failure. Production defaults unchanged.

Acceptance ledger closed by owner: checkpoint `22bdd94d6fca0fd8affbfbdebf06ef942746849e50f74fae98ed52954a97edaa`, closed baseline `9edf3e366ce5aa86846f18c8d527a23bd7873c3c56bd4028a90ed227b49f113d`. Separate from the scientific benchmark program. Historical scientific pilot consumption 4 calls, $0.0019017 measured estimate + $0.003552 uncertain = $0.0054537 reserved/charged, leaving 76 calls/$1.4945463 of 80/$1.50. Import both actual checkpoints offline; do not substitute estimates for ledger reconciliation. Full benchmark worst case 80 new calls exceeds remaining allowance by four; no ceiling change authorized.

Decision: freeze private salted balanced scoring allocation before authorization, validate commitment on execution and export, freeze blind scores before revealing identities. Follow [operator instructions](../cost-aware-pipeline/docs/r7d-e-benchmark-readiness.md). Existing checkpoint retains initial output, validation errors, repair batch, audit/failure, final output, usage and call traces; exact evidence is frozen separately. No additional production recovery behavior in this PR.

Retrospective policies: v15 only, v16 only, v15 then v16 after failed repair, v16 then v15 after failed repair (paired counterfactuals, not executed sequential fallback), deterministic source-anchored Unicode correction, conservative bounded ellipsis reconstruction, existing claim-level recovery, combined cascades. Preserve exact source substring/identity, numbers, polarity and scientific meaning; ambiguous matching fails closed. Acceptance operation 11 and 13 repeated U+2011 in S5; operation 12 repeated discontinuous ellipsis in S3. Compare structural validity, scientific quality, cost and latency separately. Next live work: complete 20-pair benchmark, then early five-question end-to-end smoke test. No live requests authorized or performed by this PR. New tests are pending GitHub CI; do not mark complete before merge and post-merge checks.

### R7D-F — safe scientific continuation (complete)

R7D-E PR #27 merged at `d6e5166d5e0141c6c467eb5ed1cab43b7a5c544e`: post-merge CI and Security successful; production suite ran 1,064 tests (1,006 passed, 58 skipped), integration 57/57 and legacy 13/13. Owner's exact frozen Configuration A campaign passed offline readiness and authentication preflight, then stopped after 34 new requests: 10 comparable pairs, 21 attempted arms, 19 untouched arms. The final initial request was rejected by Groq with HTTP 400/json_validate_failed; confirmed transmission, valid JSON syntax with no missing top-level properties, unknown usage, not confirmed completion exhaustion. Preserve the interruption, all results and reservations. Current cumulative program: 38 charged requests, $0.02574435 accounted (estimates/reservations, not billing), 42 requests/$1.47425565 remaining of unchanged 80/$1.50. No active attempt or unsettled reservation reported. No private question text, answers, allocation, credentials or campaign artifacts in Git.

Decision (owner authorized 2026-11-20): one explicit successor after verified ordinary closure of the predecessor, with its own accepted runtime code SHA and new authorization, unchanged manifest/configuration except runtime SHA, original salted allocation, reproduced prior plan/schema/prompt contracts and ordered inherited arm digest. Inherit finalized outcomes only; current call list starts empty, cumulative ledger starts at closed predecessor baseline. Preserve terminal provider rejection as interrupted; never re-send it. Require closed exact predecessor bytes and no pending work. No automatic resume for provider failure, no arbitrary checkpoint edits or chained successors. At most 38 new calls for 19 untouched arms plus one repair each. Existing pre-transmission reset continuation remains unchanged. Partial export is explicitly opt-in, derived from the verified checkpoint with not-executed placeholders and full 20-case denominator, not an executable checkpoint; no scoring of incomplete pairs. No production prompt/schema/default/API changes, dependencies or live calls. See [R7D-F operator runbook](../cost-aware-pipeline/docs/r7d-f-continuation.md). Regression specifications added; new CI evidence pending. Stop for review/merge authorization, then offline operator preparation and separate exact live successor approval. Blind scoring, retrospective recovery and five-question end-to-end smoke remain next.


### R7E / Stage 19D — guarded deterministic quotation recovery (complete)

R7D-F PR #28 merged at `fca7280711c620d0139b41bd45727ce141a54234`; post-merge CI and Security green (1,072 production tests: 1,014 passed, 58 skipped; integration 57/57; legacy 13/13). Owner closed all four scientific-program campaigns: 39 charged calls, $0.02814915 accounted (estimates/reservations, not provider billing), 41 calls/$1.47185085 unused; no further execution authorized. D011 interrupted under both versions; nine scenarios untouched. Frozen owner scoring on ten comparable pairs favored v16 5–2 with three ties (two bilateral failures); v16 provisional E2E candidate, not a statistically established winner. Historical scores and artifacts unchanged.

Owner offline replay: existing degrade recovered 5/5 failed outcomes but dropped eight fields; narrow Unicode + bounded ellipsis recovered 15/24 initial errors and 8/8 remaining after repair, retaining all 28 field positions. Independent retrospective review: all 16 recorded corrections exact, no observed correction-induced degradation; 3 ACCEPT, 7 conditional, 1 REJECT of 11 dependent candidates; only 1/5 originally failed arms unconditionally adequate, 2/6 initial candidates adequate without additional semantic correction. This is development evidence, not prospective validation. Three capitalization-only differences accepted by the existing validator; not changing its contract. No private evidence, answers, allocation, scores, or keys committed.

Decision: add opt-in `QUOTE_RECOVERY_MODE=off|unicode|unicode_ellipsis`, require semantic enforce for both enabled modes. Exact unique raw span in original source only, shape-preserving hyphen equivalence (U+2011/ASCII, word or number-unit compounds, no mathematical signs); experimental ellipsis with 12-char anchors, max 160-char gap/600-char output, explicit all-anchor endpoint enumeration and ambiguity rejection. Apply prior to targeted structural repair and to eligible replacement quotes; full unchanged validation and existing semantic enforcement; retain existing degrade and user-visible omission notice. Privacy-safe bounded metadata records attempts, avoided repair and enforcement/omissions. Semantic verifier is claim-local: answer-level coverage and targeted semantic repair remain unestablished and are deferred to E2E findings. Provider rejection D011 is not addressed.

Default off, unchanged historical benchmark/prompt/schema/provider behavior. Non-off mode participates in effective pipeline identity and persists in run metadata; old jobs missing the flag remain off. Deploy API/workers together before opt-in. Rollback: disable flag (off) to use original cache identity; no migration/dependency change. No paid or live inference. Regression and complete CI/Security results pending; no merge authorized. Next after accepted merge: separately authorized five-question E2E with v16, Unicode recovery, degrade and semantic enforce, measuring total calls/cost and claim-level versus answer-level quality.

Regression tests cover narrow recovery, rejection of prohibited substitutions/ambiguous spans, idempotence, unchanged fields and source identity, strict revalidation, replacement repair, actual fake-gateway call counts, semantic enforcement and persisted/cache identity. New CI evidence pending; local reference Docker runtime unavailable in the implementation environment. No test pass claimed before logs are verified.


### Stage 20G — consolidated routing and recovery; v2 production E2E protocol (in review)

- **Stage 20D:** complete. PR #30 merged at `ff8954e964e14a98b746668e8341ac7fed269ca8` on
  2026-11-20. Post-merge CI and Security on `main` were green: 1,103 production tests
  (58 skipped, 0 failures), integration 57/57, legacy 13/13, provenance `ff8954e`,
  migrations and `/healthz` OK.
- **Stage 20F v1 (owner-run):** the live campaign `422aabe9…308e` is terminal. On E001 the
  seventh Groq request (role `expert`) was refused locally by Redis TPM admission
  (`retry_after_ms=31804`) and never transmitted. Six Groq and six embedding requests were
  reserved, $0.0465216 modeled. Never resumed, rerun or deleted; no budget transferred.
- **Stage 20G:** see
  [stage20g-routing-recovery.md](../cost-aware-pipeline/docs/stage20g-routing-recovery.md).
  - A pure WAIT / FALLBACK / SEND / STOP routing policy, applied only with
    `LLM_ROUTING_POLICY=consolidated`; legacy remains the default.
  - Bounded waits only when the request fits a fresh window; requests that can never fit are
    refused immediately; bounded requests reserve their real output cap.
  - Fallback only to approved, compatible routes after definitive provider rejections. No
    replay after an uncertain send or an invalid output.
  - SDK retries are disabled, and hidden upstream fallback is forbidden on OpenRouter.
  - The successor protocol `stage20-e2e-v2` has a Groq primary and an OpenRouter fallback
    for the same model, capped at Groq's rates, or a Groq-only variant.
  - Exact worst-case modeled reservation: $0.81632.
  - Stops are scoped to the case or the campaign.
  - A single operator command, `scripts/stage20.ps1 -Mode Test|Run|Report`.
  - No live inference.
- **Next:**
  1. Owner authorization of the v2 fingerprint, then the live E2E.
  2. R9, per the plan in
     [r9-four-arm-comparison-plan.md](../cost-aware-pipeline/docs/r9-four-arm-comparison-plan.md):
     retrieval-only ablation, then a matched four-arm comparison after removing the
     retrieval-depth, query and generation-settings confounders in `real_comparison.py`.

### Stage 20D — bounded end-to-end preparation (complete: PR #30, `ff8954e`)

R7E PR #29 merged at `d8457cbc7d0c7808d004e5724ed608a3cd878680`; post-merge CI and Security green, 1,092 production tests (1,034 passed, 58 skipped), integration 57/57, legacy 13/13; 20/20 new recovery tests passed. No live inference or default changes. Owner approved offline preparation of five new development questions under separate proposed 100 Groq / 125 Gemini embedding physical request limits and $0.85 modeled accounting ceiling. Fixed maximum reservations total $0.81632; preserve R7D closed ledger. See [Stage 20 preflight](../cost-aware-pipeline/docs/stage20-e2e-preflight.md). Production defaults unchanged; pinned-SDK mocked transport tests and full CI/Security pending. No live invocation authorized. Private manifest novelty against earlier private campaigns and exact operator authorization remain outstanding. After E2E prioritize R9 retrieval ablation and controlled four-arm comparison with equal downstream settings, context budget, and frozen corpus, then expand subject to results; distinguish planning-only frozen comparison from live discovery. R8 calibration remains a release gate. No extra agents or provider changes.

- **Stage 20G PR #31 audit hardening (in review, unmerged):** tightened uncertainty safety (no automatic fallback on unknown transmission), terminal stop for unsettled tickets, late-completion classification, image-bound owner authorization, PowerShell provenance and proxy checks, and bounded private scientific evidence export. The proposed successor requires a new fingerprint and owner approval. No live inference authorized or performed by this PR. Complete only after merge and verified post-merge CI/Security.

### Stage 20H — scientific retrieval, adequacy and execution reliability (in review)

Owner authorized continuation on 2026-11-24. Accepted base is `bc053c1` (Stage 20G
PR #31 merged); foundation draft #32 at `892d999` remains unmerged and is preserved.
CI and Security workflow conclusions on the foundation head were rechecked as
successful. No new live inference, frozen campaign rerun, merge or next stage.

The first stacked follow-up separates required scientific topics from question
intent, adds nonduplicating query repair and screening, passage-level adequacy,
independent interpretation/completeness diagnostics and a pipeline cache identity
bump. See [the evidence report](reports/2026-11-24-stage20h-evidence.md).
Scientific sufficiency remains unestablished by deterministic candidate coverage.
A second stacked follow-up addresses deadline admission and failure diagnostics.
Owner review is required; passing synthetic fixtures is not live acceptance.

The execution-budget follow-up is stacked on PR #33 (`7ba5d95`). It caps gateway
and source work by remaining monotonic time, refuses late repair, records phase
and provider spans, and preserves structural-only failure evidence without
silent degradation. The available local log/database contain no affected
natural-remedy runs, so their 600-second critical path remains unmeasured; see
[the reliability report](reports/2026-11-24-stage20h-reliability.md) for required
traces, cancellation limits and acceptance gates. Stage 20H remains in review.

### Stage 20H corrective review — 2026-11-25 (in review)

The owner authorized corrections to the independently rejected #33/#34 stack and
provided two deployed-run metadata records confirming false cached-source admission.
Correct #33 first, then #34 against that branch; preserve #32, the three drafts,
frozen data and all provider reservations. See
[corrective findings](reports/2026-11-25-stage20h-corrections.md). The previous
synthetic/API pass counts are not evidence of scientific improvement. No paid
inference, PR merge, deployment, enforcement downgrade or next stage is authorized.

Corrected #34 propagates stage allowances through gateway admission, reserves mandatory
semantic verification after repair, and rethrows typed source deadlines. Local combined
Docker suite: 1,245 collected, 1,185 passed, 60 skipped. Final head CI/Security and owner
review remain the gate; no scientific-quality or merge acceptance is inferred.

The corrective Security rebuild also applies the available Debian libzstd1 fix for
CVE-2026-124851 through the existing OS security upgrade step; no scan suppression
or Python dependency change.

Final corrective checks include retention of original/immediate cached provenance,
typed stage-deadline propagation through the verifier wrapper, and a source-timeout
versus missing-evidence negative control. No inference or PR merge is authorized.

Final corrective validation is recorded in
[the review-gate addendum](reports/2026-11-25-stage20h-corrective-validation.md):
corrected #33 production CI collects 1,232 tests, corrected #34 collects 1,250;
both have 60 skips and 59/59 integration passes. Security includes the Debian
libzstd1 fix. These engineering checks do not establish scientific accuracy.
Owner review/approval remains required, with no automatic PR merge or inference.

Final P1 continuation (2026-11-25) remains **in review**: independently reproduced
missing entities/paraphrase recall, false comparative candidate coverage and a
screening-failure outage label. Grounded extraction, explicit partial/indirect/direct
coverage, qualified partial answers and truthful failure reasons are corrected;
retrieval/cache identity advances to Stage 20H v3. See the
[final P1 report](reports/2026-11-25-stage20h-final-p1.md) for controls, validation,
limits and rollback. Preserve the #32 → #33 → #34 chain. No live acceptance,
paid inference, merge, deployment or next stage is authorized by these offline results.

Comparison-wording blocker (2026-11-26), still **in review**: recognize `compar\w*`
in both comparison-detection expressions and preserve the existing grounded planner
anchors through answer-completeness checks. The required selected-answer regression
exposed that data-flow gap after the regex-only fix. See the
[wording correction report](reports/2026-11-26-stage20h-comparison-wording.md).
No extraction redesign, P2 expansion, inference, merge or deployment.

### Planning and mining study · 2026-12-01

Stage 20H from PR #34 is complete at `349c5b3883137de4c1a7ec143f0683ee49bcd4f9`. Main CI and Security succeeded. The new study used that commit as its control. [CI](https://github.com/shay-dan/scientific-rag/actions/runs/45718106194) · [Security](https://github.com/shay-dan/scientific-rag/actions/runs/45718106227)

The owner-authorized study on `research/planning-mining-v3` has reached finished mining and is awaiting owner review locally. Three frozen plans supplied ten search directions. Public-source retrieval and a recorded-response replay exercised both mining adapters. Mixed relevance results support retaining an opt-in compiler. See the [experiment report](../cost-aware-pipeline/evaluation/planning-mining-2026-12-01/report.md) for retrieval allowances, document judgments, test results and limitations.
## Final Stage 1B closure (2026-12-08)

The owner-authorized F1–F5 operational fixes are implemented on the isolated research
branch. Focused planning tests and frozen replay passed; full deterministic and service
integration evidence is in the dated closure report. The scientific planning acceptance
criteria are satisfied locally. Under the repository's stage rules, Stage 1B remains
**in review** until owner-approved merge and green CI/Security CI on main. Stage 2
retrieval work is a separate authorization. Production container security remains a
separate release gate; no baseline tag is created.

## Stage 1B-S container security (2026-12-08)

Owner-authorized local remediation is on `research/stage-1b-container-security`.
The unchanged Stage 1B revision was rebuilt against the current Debian 13.8 Python
base: APT was already fixed, while six high OpenSSL findings remained. The targeted
Dockerfile upgrade now pulls Debian's OpenSSL fix and its two package dependencies.
The corrected image has no fixable high or critical findings in the local Trivy gate;
an including-unfixed scan reports 47 high findings without available fixes. Frozen
Stage 1B replay, compiler compatibility, and service integration passed. See the
[dated Stage 1B-S acceptance report](../cost-aware-pipeline/evaluation/stage1bs-container-security-2026-12-08.md)
for full commands, images, tests, and limitations. The full LF-archive Docker suite
passed 1,278/1,338 with 60 skips; service integration passed 59/59. This stage
remains local for owner review; no merge, deployment, production tag, or next-stage
start is authorized.
