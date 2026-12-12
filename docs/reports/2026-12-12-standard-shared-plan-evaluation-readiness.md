# Standard shared-plan evaluation readiness review

12 December 2026. This review applies to the frozen
[48-submission development protocol](2026-12-12-standard-shared-plan-evaluation.md).
It preserves its eight authored cases, paired order, endpoints under review,
and scoring denominators. Fixture SHA-256
`2a35d64e61483fdf97cbd143dbfdcf507f876b4428612ea2332f202d86c41caa`.

## Configurations and limits

| Property | Control | Candidate |
|---|---|---|
| Executable and orchestration | Accepted shared application tree, PostgreSQL/pgvector, Redis and ARQ, queued Standard, one submission at a time | Same executable, stack, mode and scheduling |
| Feature selector | `SHARED_PLAN_STANDARD_ENABLED=false` | `SHARED_PLAN_STANDARD_ENABLED=true` in the isolated fixture deployment only |
| Provider/model, embeddings and sources | No external route or provider/model ID. Scripted model responses, deterministic local 768-dimensional fixture vectors, and frozen PubMed/arXiv responses at the transport boundaries | Identical fixture code, data and dispatch configuration |
| External physical requests and provider spend | 0 maximum external model, embedding, source and judge requests. Estimated USD 0, maximum USD 0 in provider charges | Same zero-egress ceiling and budget |
| Submission count | 8 cases × 3 cache states, 24 scheduled submissions | Same 24. Warm cache hits can avoid worker execution |
| Standard limits | 2 plan steps, 3 papers per source, 6 retrieval documents, 8 context documents and 2 synthesis subquestions. Configuration defaults to a 600 s worker pipeline deadline | Same limits. A different number of observed operations is an outcome |
| Prompt and verification | Same pinned prompt and verifier configuration. Suggested fixture profile follows code defaults v15, semantic off, strict claim recovery, audit off and quote recovery off. Structural citation checks remain active | Same prompt, grounding, deadline and verification controls |
| Isolation | A dedicated PostgreSQL and Redis snapshot, queue, same synthetic principal and separate storage from the candidate | Same artifact bytes and principal semantics in an independent namespace |

The protocol does not provide a runner revision, a transcript of fixture
replies, or materialized storage snapshots. The comparison can be matched
as specified, and the accepted application exposes the needed selector and
cache actions. Actual fixture identity and comparability still need a static
preflight on a sealed run manifest before execution. The existing tests
exercise both queue routes with local fixtures. They do not execute the 48
slots. The 48 slots do not define a hard global limit on local fixture
invocations. Per-role mock calls and timing are intended measurements.

For interpretation, the maintained dormant defaults route Groq
`openai/gpt-oss-120b` (query-repair default `openai/gpt-oss-20b`), then
OpenRouter `qwen/qwen3.6-35b-a3b`, then Gemini. Gemini orchestration and
expert roles default to `gemini-3.6-flash`, planning, gatekeeping and QA
to `gemini-3.5-flash-lite`, and query repair to `gemini-2.5-flash-lite`.
The maintained pgvector embedding default is `gemini-embedding-2` at
768 dimensions. Environment overrides can change these defaults. They
supply no live comparison pin or price schedule.

The existing 8-call Standard reservation input is a logical generation
estimate with semantic verification off. It cannot be multiplied by the
number of slots to infer a physical transmission ceiling. Legacy provider
fallback, admission, source requests, embeddings, retry accounting and
verification are separate. The default `$0.20` Standard reservation is an
operational reservation and supplies no invoice or live trial spend ceiling.
A separate live revision would have to pin provider, model, route, role,
prices, token and physical-attempt caps, and a fail-closed ledger before
live requests could be considered.

## Cache controls, deadlines and stop conditions

The application has one existing queued HTTP surface for all three states.
Use authenticated `POST /ui/research` for both arms when the runner profile
is recorded. Its `cached` action selects `use_cached_answer`, and its
`fresh` action selects `regenerate_answer`. The `extend` action bypasses
source reuse and is outside this comparison. `POST /v1/evidence/jobs`
can stage a queued Standard job, but its contract has no selectable
regeneration action. The synchronous `POST /v1/research` stays the
unmodified control API and cannot exercise the queued candidate.

Restore a clean snapshot for cold. Restore an identical accepted
evidence/source-cache snapshot with no matching answer for warm evidence.
Restore each arm's post-cold snapshot for warm answer, using the same
synthetic actor, question, mode and that arm's version namespace. Preserve
the empty seed for D06 and keep warm-answer misses in the denominator.
Capture each restore hash. Pin identical queue, lease, pacing and HTTP
admission settings. In particular, the UI path charges submission quota
even for answer-cache checks, while the default daily cap is ten research
runs. A full same-day fixture block therefore needs a recorded, matched
isolated quota profile or a prerandomized multi-window schedule. Verify that
quota and one-second polling cannot create unequal throttling.

Measure submit-to-terminal including queue wait with one-second polling.
Use the 600 s Standard deadline as the per-slot observation cutoff even if
job recovery is still pending. Forty-eight serialized observations permit
up to 28,800 s (8 hours) of observation windows, plus restore, setup and
cleanup time. This is an arithmetic envelope, not a global worker kill
timer. The provisional Standard latency target is 45–90 seconds. The
default research worker function allowance is 900 s across modes, with a
120 s lease and 30 s heartbeat. Tiered defaults include 150 s per mining
source, 90 s targeted PubMed fetch and a 90 s gateway call ceiling. The
dormant provider attempt timeouts are Groq 20 s, OpenRouter 12 s and Gemini
45 s, subject to admission and the remaining stage budget. Keep synthesis
and verification reserves.

Retain terminal outcomes, deadline censoring, pre-transmission blocks,
uncertain transmission and partial work. Stop each timed-out slot and
settle or fence its job before restoring another state. Do not replace a
failed slot with an extra submission. Stop the run and preserve the trace
if external egress is attempted, a fixture or snapshot digest mismatches,
arm configuration drifts, cache state leaks between arms, or a prior job
cannot be safely settled. End once the 48 booked slots have terminal or
explicit unexecuted dispositions. These preflight and failure rules apply
equally to each arm.

## Scientific scoring

- Score selected native-source coverage against each authored required
  paper group. Preserve both paper identities in D03, both conflicting
  observations in D04 and the single identity under duplicate delivery in
  D08. Score missing outputs as zero for cases with a denominator. D06
  tests clean-zero abstention separately.
- Report terminal completion, justified insufficiency, cancellation,
  operational failure and deadline outcomes over every booked slot. For
  citation validity, check resolvable source IDs and normalized verbatim
  quotations, recording missing or invalid links and all-valid answers
  separately from missing answers.
- Have two reviewers blinded to route grade delivered atomic claims against
  the authored questions and passages as supported, contradicted or
  insufficient evidence. Preserve both judgments and the adjudication.
  Keep evidence strength and question-level sufficiency separate. This
  evaluates fidelity to synthetic reference cases.
- Report paired differences with denominators, intention-to-treat and
  successful-answer analyses, and cold and warm median and nearest-rank
  P95 (at eight cases, the maximum observed). Distinguish cache hits,
  blocked work, fixture calls, deadlines and failures. Do not infer
  runtime superiority or real-world scientific quality from this set.

The runner manifest, fixture replies, snapshot digests and paired quota
profile remain pre-execution checks. No comparison was run and A2.3 onward
remains paused.
