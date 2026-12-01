# Identifier-based ingestion study, 1 December 2026

Research branch `research/ingestion-embedding` started clean at `349c5b3883137de4c1a7ec143f0683ee49bcd4f9`. The assigned 50-question, 58-publication release was unavailable. The checked-in benchmark-v1.json has ten cases. No development selection, held-out evaluation, or live provider comparison has taken place.

## Five-publication pilot

The pilot deliberately includes both PRISMA statements, the 2020 explanation and elaboration, and two unrelated machine-learning papers. All five identifiers resolved. PMID 19621072, 33781993 and 33782057 yielded primary-identity-checked JATS. The latter reported PMC article version 1. The other two supplied no explicit version field and are pinned by raw SHA-256. arXiv 1706.03762v7 and 2407.21783v3 yielded abstract metadata. Their nonexclusive distribution licenses fell outside the automatic full-text reuse policy. Publication licenses and request dates are in the private acquisition manifest.

| Coverage on identical frozen bytes | Text characters | Numeric spans addressable |
|---|---:|---:|
| F0 production section selector plus available abstracts | 21,194 | 26 / 495 |
| F1 available abstracts | 2,247 | 2 / 495 |
| F2 main text and available abstracts | 194,166 | 265 / 495 |
| F3 including tables and captions | 218,132 | 495 / 495 |

The instrument selected the first numeric match in each parsed block containing a number and checked its source hash, node and range. The denominator comes from the parser itself. F3 is a consistency check and cannot detect an omitted source block, an incorrect table association or a mistranscribed equation. F0 counts only traceable matches. Production joins and whitespace normalization can make retained text harder to align. The large companion guideline contributes 731 of 1,108 parsed blocks. Coverage depends heavily on that article. Three unreviewed pilot questions also have manually located, hash-verified original-node spans. F0 and F1 exposed none of those exact locations, F2 exposed two, and F3 exposed all three. The additional location is a checklist table cell specifying which search strategies to report. These are pre-retrieval availability measurements.

| F3 chunking | Children | E3 formatted input, research tokens |
|---|---:|---:|
| C0 production character boundaries | 668 | 76,680 |
| C2 flat 512 | 80 | 47,699 |
| C3 recursive 256 / 1,024 | 212 | 52,048 |
| C5 section-aware 256 / 1,024 | 245 | 51,500 |

Research tokens are Unicode word runs or individual punctuation marks. Every arm uses this definition for context budgets. Provider billing uses its own tokenizer. The prepared F3/C5/E3 pilot document index is 1,660,754 bytes with 144 parents and 245 children. Its SHA-256 identity is `152a16427173eddeacd4a62ab1e6363b18c026540717802c7303a8b811345be8`. Aggregate acquisition request duration on this run was 42.94 s. Per-document parsing ranged from 0.012 to 3.85 s including cold imports. The pilot made zero embedding calls and incurred $0 in provider charges. Live embedding and ranking latency remain unmeasured.

## Implementation decisions

Production uses three PMC sections capped at 4,000 characters, with readability and section filters. A targeted clinical branch skips PMC enrichment. arXiv mining returns the abstract. F0 runs the original PMC parser and selector after identifier acquisition, bypassing planning and screening. Its abstract comes from the frozen source metadata, which can differ in whitespace or labeling from production Entrez. C0 uses the production splitters and 2,500/500 and 500/75 character limits and overlaps. The original PostgreSQL adapter embeds child text and supplies explicit Content objects, task_type and 768 dimensions. Its cardinality and dimension checks precede persistence. It groups documents by run and fingerprint and deduplicates segments by text hash. Completed-answer caching includes question, actor, mode and effective pipeline version. The existing retrieval ablation varies retrieval strategies on a snapshot.

Google documents asymmetric task instructions and excludes task_type for Embedding 2. The research adapter submits one text per physical request and checks its association, dimension, finiteness and near-unit norm. E0 remains available in production and as a representation control. An offline pinned-SDK wire capture confirmed batchEmbedContents with two separately associated inputs, each carrying taskType. An injected HTTP 400 produced ClientError. Its live success or failure remains unknown. [Embedding documentation](https://ai.google.dev/gemini-api/docs/embeddings)

A corpus manifest hashes the acquisition outcomes and raw response hashes. Prepared indexes bind the manifest, code-format versions, configuration, original text, complete document embedding inputs and source offsets. A separate immutable dense artifact requires every document vector. Exact cosine resolves ties by child identity. The evaluator reports judged-paper precision, known-positive paper recall and nDCG at K unique papers, passage-span recall at K children, and recall and duplicated source characters before and after unique-parent expansion under a shared budget. Unjudged papers have zero gain for nDCG. Query text is supplied at execution and represented by a hash in diagnostics.

Production selection remains open. No existing production functions were modified. All implementation functions are additions. Re-index by preparing a fresh manifest or representation and sealing the resulting index after validation. Rollback selects the previous artifact and stops the research CLI. The application requires no migration, cache invalidation, provider change or deployment.

## Reproduction

From the application directory build the checked-out Dockerfile. Mount the private artifact directory as /study. Use the same raw bytes to reproduce the exact identity. A fresh acquisition records a different timestamp and manifest.

~~~sh
docker build -t scientific-rag-ingestion:study .
# In the image, with /study mounted and cwd /app
python scripts/ingestion_study.py --root /study acquire /study/ids.json
M=/study/manifests/c317593a4479cc7e98a35c9e8c8cc58a993dca1823a723c6ed8e5dcc162a76f8.json
python scripts/ingestion_pilot.py /study "$M" /study/paired-pilot.json
python scripts/ingestion_study.py --root /study prepare "$M" --coverage F3 --chunking C5 --representation E3 --diagnostics
I=/study/prepared/152a16427173eddeacd4a62ab1e6363b18c026540717802c7303a8b811345be8/index.json
python scripts/ingestion_study.py --root /study estimate "$I"
python -m unittest tests.test_ingestion_study -v
python -m unittest discover -s tests -v
~~~

The acquisition input is a JSON array of the five identifiers above with PMID: or arxiv: prefixes. The raw spool, index, parsed source-location map, per-paper numeric annotations, complete paired results and test logs live in the ignored data/ingestion-study directory at repository root. Use a private directory with appropriate access controls. Diagnostics include source text. Public distribution requires paper-specific review and attribution.

The estimate for document vectors alone is 245 sequential requests to Google Gemini, gemini-embedding-2, 768 dimensions, up to 8,192 provider tokens per request. At $0.20 per million text tokens the reservation ceiling is $0.401408. The adapter sets 5 s connect and 25 s read timeouts, zero retries and no fallback. Requests without reported usage retain their reservation. Query vectors and other configurations need a separate estimate. The production control is never substituted on rejection. [Google pricing](https://ai.google.dev/gemini-api/docs/pricing#gemini-embedding-2)

To evaluate an authorized dense run, pass the same private cases file to estimate and embed. It contains split, label_status and questions with id, question, judgments (paper IDs mapped to grades 0–2), and annotations (id, paper_id, source SHA, path, half-open start/end and quote_sha256). Reserve only an explicitly approved request set. Seal the prepared index and pass its dense file to evaluate. Freeze index_id, dense_id, k and budget after development selection and before owner-side holdout release. Retain the SQLite attempt ledger with the vector cache across restarts.

## Remaining validation

Official benchmark mappings and original-location passage judgments are required for selection. The five-paper corpus has no ranked question-level results. The exact-cosine integration with deterministic fixture vectors tests association and arithmetic only. A chunk-by-context interaction and per-domain held-out scores require licensed inputs, the real splits and authorized vector generation. A separate identifier-only arXiv check acquired 2104.11816v1 as HTML (71 blocks, seven sections) and 2504.02787v1 as a version-stamped PDF (487 blocks including the abstract, zero recovered section headings) after the HTML title check failed. Both check records are outside the five-paper measurements. PDF layout sorting has no OCR or reliable table reconstruction. MathML flattening, span-bearing table layouts, JATS abstract variants and rights outside the conservative allowlist need source-reviewed validation. These limitations preclude choosing a production configuration from the pilot.


## Executed checks

| Command inside the Python 3.11 image | Collected | Passed | Failed or errored | Skipped |
|---|---:|---:|---:|---:|
| Baseline `python -m unittest tests.test_pgvector_retrieval -v` | 64 | 64 | 0 | 0 |
| Focused `python -m unittest tests.test_ingestion_study -v` | 8 | 8 | 0 | 0 |
| Committed sources, `python -m unittest discover -s tests -v` | 1285 | 1225 | 0 | 60 |
| Isolated PostgreSQL 16/pgvector and Redis 7, `python -m unittest discover -s tests/integration -t . -v` | 59 | 59 | 0 | 0 |

The full run took 545.829 s. The integration run took 51.924 s after a successful Alembic upgrade. Compilation of the added modules passed. The final Windows bind-mounted run had three failures and one error among 1,285 tests. Six historical JSONL/CSV fixtures had CRLF worktree bytes and LF Git blobs. To reproduce the successful run, export the application with `git -c core.autocrlf=false archive --format=tar --output=source.tar HEAD:cost-aware-pipeline`, extract inside the Linux image, and run discovery there with PYTHONPATH pointing to its src directory. The full raw logs include both outcomes. CI on main has not been run for this local research branch.
