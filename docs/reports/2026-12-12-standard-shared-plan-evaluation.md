# Frozen Standard shared-plan development comparison

Protocol `standard-shared-plan-dev-v1`, frozen 12 December 2026.
Candidate runtime checkpoint `1273045bcd6b21949ec6da6976e21db511df5cbd`.
The production comparator is the existing Standard route with the flag
off on that same executable. Control lineage is maintained main
`790e9f076dfc420f4dcfa16b2289eb1c3e9a4af8`. The initial engineering
checkpoint was `312d508b05d35374cc7262c76aba12fd62386df5`.

[Authored fixture set](../../cost-aware-pipeline/evaluation/datasets/standard-shared-plan-dev-2026-12-12.json)

Dataset SHA-256 `2a35d64e61483fdf97cbd143dbfdcf507f876b4428612ea2332f202d86c41caa`

## Frozen population and execution

Eight authored cases D01–D08 cover direct evidence, comparative population
and study restrictions, distinct papers with identical passages, conflicting
findings, an unmeasured outcome, a clean zero, source unavailability and
same-paper duplicate delivery. Paper IDs, passages, exclusions and expected
behavior are synthetic development reference material. This set contains
no independent validation of real-world scientific correctness.

Use the existing queued Standard HTTP entry point, ARQ worker, PostgreSQL
and Redis. Install the same pinned executable, OS package and dependency
record in both environments. Keep the same mode caps, prompts, verification
settings, routing, pacing, source timeouts, content snapshot, credential-free
fixtures and fixture tokens. Swap only `SHARED_PLAN_STANDARD_ENABLED`.
Use the real repositories and admission paths with frozen source and model
transport boundaries in an internal-only network. Do not use another backend
for one arm.

Preallocate and retain 48 submission slots across eight cases, two arms
and three states. Within each state run the control first on odd-numbered
cases and the candidate first on even-numbered cases. Use synchronous
submission and terminal observation within each paired case and isolate each
arm's storage. Keep query text, actor identity within the isolated environment,
poll interval, worker count, machine limits and Redis/PostgreSQL baselines
matched. Preserve one timestamp record per scheduled slot.

| State | Preparation |
|---|---|
| Cold | Restore clean run, source and cache state. Start the worker and then submit with no matching answer or evidence. Use the default existing cached-answer mode. |
| Warm evidence, fresh answer | Restore an identical predeclared accepted synthetic evidence and source-cache snapshot in each arm, with no matching completed answer. Use the same existing regenerate-answer mode. The D06 seed is empty. Use the same fixed fixture snapshot across arms to avoid making one arm's earlier outputs the other's input. |
| Warm answer | Restore the state immediately after that arm's cold case and submit the same question, actor and mode in the same cache namespace. Record hits, misses, failed prior runs and any new execution as observed. |

Archive the typed queue intent, provider route and cache scope of each arm.
Set a fixed 1-second status polling interval and use the same configured
Standard execution deadline in both arms. Record a missing terminal result
at the deadline as timed out and keep its observed lower-bound latency.
Infrastructure interruptions and attempted repeated requests receive their
own row. Keep each original slot in the intention-to-treat tally.

## Measurements and scoring

| Measurement | Frozen numerator and denominator |
|---|---|
| Scientific evidence coverage | Per case, fraction of required groups containing at least one eligible selected native source. D03, D04 and D08 guard against identity collapse or inflation. Score cases with a declared group in the primary coverage denominator, including empty outputs as zero. Report no-evidence cases separately. Record source acceptance, indexing and selected context counts independently. |
| Answer completion | Count `completed`, `insufficient_evidence`, failure, cancellation and deadline outcomes over every scheduled slot. Score requested elements and qualified or abstaining answers against the case rubric. Report semantically appropriate abstentions separately from operational failures. |
| Citation validity | Count cited claim-to-source links with a valid source ID and normalized verbatim quotation over submitted links. Report invalid/missing links and per-answer all-valid rates. Answers with no appropriate evidentiary claim have no citation denominator. Separately report failed or missing answers per scheduled slot. |
| Scientific support | Two reviewers blinded to route label the atomic delivered claims against the frozen passage and question as supported, contradicted or insufficient evidence. Preserve both initial scores and an adjudicated result with rationale. Record evidence strength and question-level sufficiency separately. Assessment applies to the synthetic fixture. |
| Provider requests | Count transmitted physical LLM and embedding requests, including retries, repair, verification and fallback. Record calls blocked before transmission, uncertain transmission and PubMed/arXiv fetch attempts separately. Keep logical plan actions separate from physical attempts. |
| Token consumption and cost | Record input/output tokens and provider-reported usage per physical attempt where available, with embedding and LLM usage separated. Record billable amounts, estimates, reservations and retained unknown usage in separate columns. Offline fixture amounts are simulated when provided. Unknown usage stays unknown. No live-provider cost can be inferred from these fixtures. |
| End-to-end latency | Measure monotonic submit-to-terminal observation, including queue wait. Also retain queue, planner, discovery, screening, retrieval, synthesis and verification intervals, and approximate provider pacing and inference spans separately. Report median and nearest-rank P95 for cold and both warm states by arm. With eight cases per state P95 is the maximum observed value. Report censored and failed events beside latency summaries. |

Prespecify paired candidate-minus-control differences for each eligible case.
Report per-case values, unweighted arm medians and paired differences plus
descriptive wins, ties and losses. For quality, also show successful-answer
comparisons beside the intention-to-treat analysis and give the corresponding
denominators. Keep null and unfavorable results. This small diagnostic set
can show regressions or establish that the measurement surface works. Report
uncertainty transparently and leave representative scientific and latency
validation open. Standard 45–90 seconds remains a provisional engineering
objective. Preserve synthesis and verification reserves during any later
authorized representative run.

## Artifacts and authorization

Freeze manifest, runtime SHA, pipeline namespace, image/dependency identities,
source fixture SHA, cache snapshot identities, ordered run map, reviewer rubric
and raw sanitized per-slot rows before unblinding. A changed fixture,
rubric, route, operating profile or runtime requires a dated protocol revision.
The current runtime's persisted plan summary is diagnostic. For replay on
this controlled fixture set, capture the in-memory effective action inputs and
canonical digest in a scoped review artifact tied to the known input file.
General persistent plan replay requires separate design and privacy review.

Protocol preparation validates the fixture schema, group references and hash
only. A comparison campaign has not run. This protocol grants no live
provider, spending, holdout, deployment or promotion authorization.
