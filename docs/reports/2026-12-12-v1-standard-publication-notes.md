# Standard shared-plan publication notes

This branch exports the reviewed application, fixtures and reports from
a public main base. The production route remains the comparator and
SHARED_PLAN_STANDARD_ENABLED defaults to false. The earlier checkpoint
identifiers in the experimental reports record local validation provenance.
The frozen protocol and its fixture digest were preserved.

Read the [adversarial findings](2026-12-12-v1-standard-adversarial-review.md)
for the inherited exclusion handling, partial plan replay and remaining
A1.7 multi-objective integration requirements. A2.3 onward stays paused.
The [development protocol](2026-12-12-standard-shared-plan-evaluation.md)
describes the offline comparison. The [readiness review](2026-12-12-standard-shared-plan-evaluation-readiness.md)
records the matched configuration and remaining preflight checks. The protocol grants no live spending or
production release authorization.

The base is corrected main `c5d4566f2c568895f268beb183ac1d8fdbf0579f`,
which includes the separate [container refresh](https://github.com/shay-dan/scientific-rag/pull/38)
and [worker cancellation correction](https://github.com/shay-dan/scientific-rag/pull/37).
The runtime patch carries the same reviewed application blobs as `51cdfe8`.
[Offline diagnosis](../research/standard-offline-diagnostic-2026-12-13.md)
distinguishes the demonstrated paper-identity improvement from unmeasured
scientific planning benefits. The published main checks cover the base.
This candidate has static publication validation and no new evaluation runs.
