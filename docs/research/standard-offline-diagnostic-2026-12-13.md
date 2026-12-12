# Standard-mode offline evaluation diagnosis

13 December 2026. Accepted closure `3494087a388030edf42897b69fe55114249b7156`.
Accepted main `c5d4566f2c568895f268beb183ac1d8fdbf0579f`.
Runtime under comparison `51cdfe8f7324a7d25ff42e78099b6acc9b4ca2a0`.

## Original protocol and failure stage

All 48 frozen runs abstained. A diagnostic replay used the original fixture
bytes and published runtime for 32 submissions, covering both variants and
the cold and warm-evidence lanes of every authored case. An observer wrapped
the original sufficiency functions and passed through their return values.
All 32 abstained. Status, cache hit, evidence IDs, source outcomes, reuse
decision, stub calls and plan presence matched on all 224 replay comparisons.
The original 16 warm-answer rows had the same seven recorded fields as their
cold counterparts. Each was a cache miss and ran the same dependency calls.
The warm-answer condition was therefore diagnosed from the original ledger
without resubmission.

The common stopping point was `Orchestrator.execute_full_study` in
`cost-aware-pipeline/src/scientific_rag/legacy_pipeline.py`. After source
discovery, screening and the PostgreSQL reuse check, the orchestrator uses
`_source_sufficiency` on the combined documents. Every replay had
`sufficient=false` and `qualified_synthesis_eligible=false`. That branch
returns before run-scoped indexing and final retrieval, synthesis, and
citation validation. The single query embedding per abstention served the
reuse check. D04 and D05 reused evidence in both warm-evidence lanes, with
the same gate outcomes. No observations implicate divergent variant
configuration, retrieval ranking, or worker errors in these abstentions.

| Case | What reached the final gate in both variants | Exact gate reason and classification |
|---|---|---|
| D01 | PubMed accepted P1. arXiv distractor rejected. | Zero topical passages. Required `fictional alder sensor`, `did calibration`, and `uncalibrated sensor`; P1 matched none contiguously. Fixture text diverged from literal matching, and the shared relation parser promoted the auxiliary phrase and classified the comparator as disease. |
| D02 | PubMed accepted the intended P1. The older adult and nonrandomized distractors were screened out. | Zero topical passages. Required `adults`, `adolescents`, `adolescents after 2020`, `fictional alder`, `juniper training`, and `task`. P1 matched four, including `adults` via the negated adult-participant statement, but lacked contiguous `adolescents after 2020` and `juniper training`. The parser required the excluded population as positive, treated the temporal phrase as a population, and did not derive comparison arms. |
| D03 | Both PubMed identities remained distinct at the gate. | Zero topical passages. The required literal `same reference target` occurred in neither title nor passage, which used `reference target`. This fixture did not reach the deduplication step it was intended to exercise. |
| D04 | Both conflicting records were accepted. The fresh arXiv record was topical. | The required set was empty and the subject unresolved. Heuristics captured `two fictional quartz panel studies consistently report` and its article-prefixed form as overlong spans. With unresolved subject, one topical passage could not admit synthesis. The generic reason was “no single eligible passage retains all topic constraints.” |
| D05 | PubMed accepted the energy-only P1. | The required set was empty and the subject unresolved, with the captured span `fictional juniper machine comparison establish that it` and its article-prefixed form. Zero topical passages. The same generic gate reason as D04 applied. Failure rates were genuinely unmeasured, but this run stopped on subject eligibility, so it did not demonstrate outcome-sensitive abstention. |
| D06 | Both sources returned zero, exhausting the bounded deterministic query ladder. The subject was also unresolved. | Zero eligible sources. Both source diagnostics and the aggregate outcome were `query_repair_exhausted`. The source fixture was intentionally empty. The runtime did not return the `no_candidates` label assumed by the clean-zero control. |
| D07 | PubMed was unavailable by fixture design. arXiv accepted A1. | Zero topical passages. A1 matched `panel` and lacked `it establish long term stability`. The shared parser required that clause as a literal subject. The fixture measured accuracy only. It did not establish stability or exercise a qualified partial answer. |
| D08 | arXiv accepted two deliveries of the same A1 paper. | Zero topical passages. The required contiguous `repeated measurements of the reference target` did not occur in the title or passage. The passage inserted its reported values and used “for” before the target. Fixture wording prevented the intended same-paper deduplication test. |

D01–D05 and D07–D08 had aggregate outcome `insufficient_anchor_coverage`.
The candidate and control share these eligibility and exclusion behaviors.
The broader issue involves parsing polarity, dates, context, comparisons and
partial questions. The corrected positive fixtures use grounded subject
hints and native-shaped texts so they exercise the unchanged gate.
No thresholds, runtime code, or architecture were changed.

The replay's negative-control report keeps D05 and D06 separate from positive
scoring. All eight D05/D06 arm-state rows abstained. The D05 outcome matched
the pinned replay diagnostic in four of four rows. D06 missed the narrower
reason assertion in four of four rows, because clean fixture zeroes exhausted
the query ladder. This was recorded as a negative-control diagnostic failure.
The other original abstentions remain in the case ledger and serve as
reproductions of the reported limits.

## Positive smoke and successor protocol

The four-slot smoke completed first. Both arms ran one cold queued Standard
job through real PostgreSQL/pgvector retrieval and structured answer
validation. Both cited the authored paper and returned the same run ID from
answer cache on the second submission. The two hits made no scripted
model, source or embedding calls. All four scored slots passed, with an
independently checked plan, source, action and passage digest on candidate
evidence. Cold observed wall times were 1,137.56 and 2,096.89 ms for
control and candidate, respectively. The corresponding hits took 61.55 and
23.36 ms.

The separately pinned `standard-shared-plan-dev-v2-successor` used three
synthetic cases, two variants and cold, warm evidence and warm answer
conditions, for 18 submissions. The nine per-arm quotas and 12 starting lane
digests were frozen before submission. Both arms used the published
candidate checkout with the switch off for the legacy control and on for
Standard in the candidate. The corrected-main `app/job_lifecycle.py` blob
was mounted read-only in both positive runs and the follow-up. Its SHA-256
was `4e7d061dbdd900de7de9134ae085d96af3f248bea5eec88035c983efe4127d30`.
The isolated app dependency image and PostgreSQL and Redis images were pinned
by local image ID. This held the comparison environment fixed and did not
repeat the corrected-main security image build.

The runner submitted via HTTP and processed jobs through the actual ARQ
worker after migrating freshly created PostgreSQL databases to
`20261111_0002`. Each lane used an isolated Redis namespace. Warm evidence
preloaded PostgreSQL fixture records and separately labelled fixture-source
cache markers. Warm answers reused the matching arm's exact cold post-run
snapshot. Model replies, external adapters and 768-dimensional embeddings
were scripted. Production model/network behavior was outside the protocol.
The harness used v15 generation, strict structural claim recovery, semantic
and quote recovery off, one active submission and a 600-second per-slot
ceiling. It fenced and stopped on infrastructure, deadline, input/snapshot
or outbound-call errors. It recorded scientific-path failures as outcomes
and did not retry them.

Scoring required a nonempty completed answer, complete authored evidence
and citation groups, persisted production source-ID and verbatim quote
validation, candidate evidence lineage, and the appropriate worker versus
cache behavior. Latency includes the one-second status polling interval
and local scheduling. Rates from these fixtures do not measure live
scientific quality, semantic claim support, provider latency or equivalence.

| Case | Cache condition | Legacy control | Shared-plan candidate |
|---|---|---|---|
| P01 | Cold | Completed, 2/2 identities cited | Completed, 2/2 |
| P01 | Warm evidence | Completed, 2/2 | Completed, 2/2 |
| P01 | Warm answer | Same-run hit, 2/2 | Same-run hit, 2/2 |
| P02 | Cold | Insufficient evidence | Insufficient evidence |
| P02 | Warm evidence | Completed, 1/2 identities cited | Failed in scripted repair |
| P02 | Warm answer | Miss, insufficient evidence | Miss, insufficient evidence |
| P03 | Cold | Completed, 1/1, PubMed unavailable | Completed, 1/1, PubMed unavailable |
| P03 | Warm evidence | Completed, 1/1, PubMed unavailable | Completed, 1/1, PubMed unavailable |
| P03 | Warm answer | Same-run hit, 1/1 | Same-run hit, 1/1 |

Twelve of 18 slots passed the frozen score. There were 13 completed
submissions, four abstentions and one recorded job failure. There were no
harness errors or unexecuted slots. P01 and P03 passed all cache conditions
in both arms, including one externally unavailable fixture source for P03.
All six warm-evidence slots reused PostgreSQL evidence, with fresh mining
still enabled. All four successful answer-cache hits made zero scripted
calls. Across slots including cache copies, the legacy control validated
10/10 delivered claims and the candidate validated 9/9, with 9/9 candidate
evidence rows carrying valid lineage. The control's extra valid citation
result came from its partial P02 answer and did not fulfill authored
two-source coverage.

The successor ledger records every slot, including timings and dependency
calls. Median observed latency including all outcomes by condition was
1,119.56/1,064.97 ms cold, 1,066.04/1,058.29 ms warm evidence, and
56.91/24.22 ms warm answer for control/candidate. The warm-answer group
includes one miss per arm. There were zero external provider requests and
zero blocked egress attempts in each run.

## P02 fixture correction and remaining runtime finding

The initial identical arXiv passage contained 74 characters, below the
existing 80-character relevance-screen precondition. Neither original cold
slot called the relevance model; both ended `all_candidates_rejected`.
The seeded warm snapshots bypassed that acquisition precondition and both
identities reached topical eligibility. The control's final context kept one.
The candidate sent both identical claim texts to structural validation.
Validation correctly flagged the second claim as a duplicate. The scripted
repair supplied `claims.0` instead of the requested `claims.2`; production
rejected it with `ValueError`. That candidate failure was caused by the
fixture's invalid repair response.

A separate four-slot identity control lengthened the identical abstract
while keeping the two distinct native IDs and one repeated acquisition.
The synthesis transport authored distinct North/South attributions against
the same verbatim quote. Both variants completed cold and warm-evidence
runs without repair. The control persisted and cited only P02-A2 in both,
while the candidate persisted and cited both papers with two actions per
passage cold and three per passage warm. The candidate met the full score
in both slots. The control missed the two-identity score in both.

Code inspection confirms the legacy final-context deduplication key in
`ResearchAgent.run_research` uses source label and passage text. The shared
variant includes the canonical source fingerprint and unions action IDs.
This is an observable legacy comparator limitation with unchanged runtime
behavior. The four-slot control verifies identity retention for the fixture;
it does not establish recall or live answers for other corpora. The follow-up
repair adapter did not run. It matches target names as JSON keys even though
the actual repair prompt encodes them as values. A future repair-specific
replay needs a corrected and verified adapter before use. The scored
follow-up exercises no repair behavior.

## Reproducibility and closure

Each ledger and every originally frozen file was verified by SHA-256. The
original protocol, launch manifest, submission ledger and report remain
byte-for-byte unchanged. The original, diagnostic, smoke, successor and identity-control
bundles are preserved in the restricted research archive. This export
includes the exact per-case dispositions, aggregate scores and ledger
digests. Raw ledgers, internal launch paths and exact runtime snapshots
remain in the archive.
The scorer returned success for the smoke and reported failed score gates
for the successor and identity control. Any rerun requires a fresh output
directory and the pinned checkout and images. Keep the input and output
files of these completed runs immutable.

| Run | Launch manifest SHA-256 | Submission ledger SHA-256 |
|---|---|---|
| Original | `e21a9a58adb2e1e7a2c4d92f4328a8dc28d64857e4a7e954d6387fb8e58ff96b` | `77a76a1437c167e91127aa58ce635a00098b0ed8fca774768bfffe9cee2f38c9` |
| Diagnosis | `298a90f46e33ead48ae378496302518d1d9fd083a85d2ccf7d208d33ff851d2f` | `f4a0bc8db91934657bc927cd35b51e816c6c01c006fa9b4f7118b1cdcbe0bd3d` |
| Smoke | `b10d861c4949a88663718a111a0358ecf111ebd2f38616a9760be0f29f3d6b60` | `da4c47d17db7420229322a8eff2c3f096ff2da711b4626891e599882ed1469e8` |
| Successor | `474e826b7122615b6f69a53f2f251648179f1d6f381e4bd3989aec337d8e2e35` | `d2ce7f04c7db0500fa1b187f5e086d4dd4cb64265a4350dc1df455ecf24e7635` |
| Identity control | `7e0558ba7da03bcf6bab917ade7cf7048a751b47ea0e3f7a819f920ada442a4c` | `c4fdaef8e2a8e685bbc46ddb6e036158643341610fe2d6f092571522b37e75f6` |

The legacy path remains the experimental comparator and the shared-plan
switch remains disabled by default. A2.3 onward stays paused. The controlled
runs used no paid calls, holdout data, deployment or prototype integration.
