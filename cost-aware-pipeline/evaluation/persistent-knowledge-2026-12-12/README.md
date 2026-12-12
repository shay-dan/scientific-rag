# Persistent scientific knowledge research candidate

Sources `330b3cbd9adccc2d7d5f773f79fab92228dbf807`,
`4072040f46362288938c7ba170ccaa23da3ed1d7`, and
`ccf0d2628405c039ad3bd8054d7f383660a9e48a`. The export includes the exact
standalone resolver and its authored identity tests, along with aggregate
replay and validity results. Production runtime and schema are outside it.

The resolver normalizes typed DOI, PMID, PMCID and arXiv identifiers. It joins
explicitly admitted aliases and abstains on conflicts or insufficient
provenance. Separate preprint versions, journal editions and correction
notices retain their identities. Exact identifiers are necessary for this
prototype. Historical references remain pinned in the scratch design.

Across four frozen discovery campaigns, 321 abstract occurrences yielded
173 distinct native anchors. Exact-byte reuse reduced parse, chunk and
embedding builds from 232 to 173 each. The identity-aware replay with a
simulated pre-acquisition validator reduced mock acquisitions from 321 to
173. All 321 run evidence references were retained. The validator was
simulated, and no actual provider saving can be inferred.

The bounded validity benchmark matched 52/52 expected outcomes across
43 explicit references, six weak distinct-registration controls, and
three perturbations. The scratch migration rehearsal matched 18/18 retrieval
comparisons and preserved 19/19 historical citations. Contributor assertions,
weak controls, scratch layouts and workload caps limit external validity
and do not establish natural rare-error rates, production rank equivalence,
rights for shared storage, or runtime latency. At 10,000 synthetic papers,
p95 for a representative transaction mix rose from 80.59 ms with one worker
to 264.68 ms with four workers, motivating contention review.

[Replay aggregates](results.json) and [validity aggregates](../persistent-knowledge-validity-2026-12-12/identity-results.json)
are historical. Run the standalone synthetic tests, if later authorized,
from this directory using `python -m unittest -v test_identity` with Python
3.11. This publication pass did no evaluation. The private replay bodies,
credential-bearing scratch setup, scoped store and migration harness,
and row-level provider metadata projection are held separately. The aggregate
store, scaling and migration findings cannot be independently rebuilt
from this export. This candidate does not authorize source discovery
suppression, a schema migration, or activation.
