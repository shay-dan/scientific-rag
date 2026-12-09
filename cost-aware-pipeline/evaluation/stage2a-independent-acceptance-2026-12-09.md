# Stage 2A — Independent campaign acceptance

**Review date:** 2026-12-09. **Source revision asserted by Git archive:** `1d3aa58f5357394e4e66b86dac84e371be9591c5`. **Decision:** PASS for frozen campaign data collection, sanitized evidence consistency, and readiness for blinded annotation. Scientific effectiveness and production promotion remain unaccepted.

## Independent checks

- ZIP SHA-256 `8fe3821218b0eec9f59f0d30ef5d3d83e8ab8c769d6468bb73ff4d21a295b6fb`; CRC passed; all 29 listed hashes matched.
- TAR: 562 entries, 518 files, commit comment matches the declared revision. All 23 changed-path after-image Git blob prefixes matched after CRLF-to-LF normalization. Reverse patch check passed on normalized changed files; raw reverse patch fails because of line endings. This checks archive/patch consistency, not authenticated Git ancestry.
- Frozen manifest SHA-256 `fed5b1af57fbae4870babda95e2f565febdfb90195226f4d8122a929876b207c`. Inventory reproduced: 6 arms, 3 questions, 18 mappings, 17 distinct plans, 66 tasks, 65 executable tasks, one compilation failure, 40 executable keys, 340 distinct-plan slots, 70 logical tasks, 360 logical slots.
- All 66 checkpoint task hashes, expression hashes, invariant summarized fields and task memberships match the manifest. All 25 persistent-cache copies match their physical origin's execution key, records and native total. Original checkpoint hashes agree with the supplied inventory; original files are absent and their bytes cannot be independently hashed.
- Independently reconstructed all 205 logical occurrences from manifest mappings and sanitized checkpoint identifiers. Native IDs (arXiv versions collapsed) give 86 distinct question–paper identities, also 86 globally unique IDs in this snapshot. No DOI linked two different native IDs in the sanitized data. All 86 paper attribution rows match their occurrences, sources, arm/plan/query/search memberships and best rank. All 70 logical outcomes match status, allocation and count.
- Ran the actual archived mining evaluation adapter on reconstructed sanitized checkpoints (manifest invariants restored; no invented titles/abstracts). All 18 summary rows (15 supplied columns), 60 overlap rows and 70 marginal rows match exported values. Identity report reproduces 86 identified, 60 PMID/DOI alias merges, no reported conflicts.
- Native response inventory: 62 rows, 62 unique body hashes, all HTTP 200, attempt 1, no error; endpoint patterns per physical key agree with records. This verifies inventory consistency, not original transport or raw parser execution.
- Independent Python 3.13.5 unittest run: `tests.test_mining_evaluation tests.test_mining_evaluation_audit` — 81 collected, 77 passed, 4 skipped, exit 0. No provider calls. No dependency stand-ins used for this run. The final Codex focused Docker run reports 60 passes; full suite on intermediate `cb46f434db3041c3509c856f16720e92449ec84b` reports 1,365 passes and 59 skips. Neither full pinned Docker nor service suite was independently run here.

## Reproduced discovery measurements

| Unit | Count |
|---|---:|
| Physical search keys executed | 40 |
| PubMed ESearch / EFetch / arXiv | 26 / 22 / 14 |
| Physical keys with records / zero results | 31 / 9 |
| Records returned at physical-key level | 117 |
| Distinct-plan occurrences after cache reuse | 185 |
| Logical occurrences after arm attribution | 205 |
| Logical successful / zero / compile failure | 55 / 14 / 1 |
| Unique question–paper units | 86 |
| Found in multiple arms | 43 |
| Marginal query rows adding zero papers | 15 |

| Arm | Q1 unique | Q2 unique | Q3 unique | Total unique (question scoped) | Occurrences | Exclusive to arm | Zero logical searches |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 8 | 11 | 12 | 31 | 32 | 15 | 0 |
| B | 11 | 16 | 5 | 32 | 36 | 4 | 2 |
| C | 5 | 18 | 7 | 30 | 32 | 5 | 3 |
| D | 9 | 17 | 5 | 31 | 34 | 0 | 4 |
| E | 10 | 17 | 5 | 32 | 35 | 0 | 2 |
| F | 10 | 14 | 11 | 35 | 36 | 19 | 3 |

Every arm has 60 nominal slots across 3 questions. A additionally has the sole compile failure. D/E share Q2's execution plan; logical misses and arm-level physical counts cannot be summed to obtain campaign request cost.

The 14/70 logical zero rate is 20%; the physical zero rate is 9/40 = 22.5%. Q1: 4/23 logical zero searches, 21 identities. Q2: zero empty searches, one compile failure, 38 identities. Q3: 10/23 logical zero searches, 27 identities. Q3 and arXiv are confounded here, so no independent source effect can be inferred. No quality ranking follows from yield or exclusivity.

## Annotation acceptance

CSV and JSON match exactly: 86 unique blind IDs, 86 distinct question/title/abstract combinations; question distributions 21/38/27 match independently reconstructed identity counts; every row has an abstract and the correct original question text. All labels, rationales and annotator fields are empty. Only the expected eight columns occur, with no explicit arm, plan, rank, source ID or occurrence-count fields. No formula-prefix evidence fields detected. HMAC mapping and paper-to-blinded-row correspondence cannot be independently verified without private mapping and original metadata; do not distribute that mapping to annotators. Keep silver judgments separate and use explicit human-gold import confirmation only after genuine review.

## Decision and limits

Accept the completed collection and descriptive accounting. No demonstrated blocker requiring further mining or a new Codex assignment. Preserve the frozen campaign. Publish the accepted research code on its separate research branch after a local status/ancestry check; do not merge to production. Obtain independent human judgments on the blinded pool before scientific comparison. Report pooled relevance coverage rather than exhaustive recall; no known-positive set or holdout exists for this campaign. Treat three questions and shared planner generations as exploratory, not independent arm-level replications.

The original handoff, native body bytes, full original checkpoints, initial pilot hash snapshot and private annotation mapping were not provided. Historical handoff checks, raw parser loss claims, original pilot preservation and exact annotation binding therefore remain reported or indirectly corroborated rather than independently reproduced. The sanitized evidence is sufficient for descriptive accounting, not a full live campaign replay.

Stage 2B proposal is appropriate in principle: fixed plans, routing and budgets, source-specific compiler variants, interleaved fresh controls and blind judgments. Do not choose compiler winners using counts alone, and do not compare a newly mined arm against an older source snapshot without acknowledging index-time drift. Defer further assignments until the owner has accepted the Stage 2A milestone.
