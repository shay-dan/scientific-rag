
# Scientific RAG

Scientific RAG is an evidence-grounded research system for discovering scientific
literature, retrieving relevant passages, and producing source-aware reports.

The project combines a production-oriented RAG application with an experimental
research framework for systematically investigating scientific discovery,
retrieval quality, agentic orchestration, evidence grounding, and computational
efficiency.

The application integrates PubMed and arXiv mining, PostgreSQL full-text and
pgvector retrieval, structured synthesis, optional semantic claim verification,
and cost-aware LLM orchestration.

[Watch the 55-second demo](cost-aware-pipeline/docs/demo/scientific-rag-demo.mp4) ·
[Open the maintained application](cost-aware-pipeline/) ·
[Browse the documentation](docs/README.md) ·
[Active research branch](https://github.com/shay-dan/scientific-rag/tree/research/stage-2-mining) ·
[Research experiment registry](https://github.com/shay-dan/scientific-rag/blob/research/stage-2-mining/docs/research/experiment-registry.md)

[![Scientific RAG animated preview](cost-aware-pipeline/docs/demo/scientific-rag-preview.gif)](cost-aware-pipeline/docs/demo/scientific-rag-demo.mp4)

> **Project status:** advanced research prototype under active development.
> It is not a clinically validated medical system and must not be used as a
> substitute for professional judgment. Semantic verification is implemented,
> but live accuracy calibration is unfinished and the default mode remains `off`.

## Research objectives

The project investigates a central question:

**Which components of a scientific RAG system improve evidence quality,
retrieval effectiveness, answer reliability, and cost efficiency?**

Rather than assuming that larger models, more retrieval steps, or additional
agents necessarily improve results, the research framework evaluates individual
components through controlled comparisons, ablation studies, and reproducible
experiments.

Research areas include:

- Scientific question decomposition and research planning.
- Prompt design, structured planning schemas, and sub-query selection.
- Source-specific query compilation for PubMed and arXiv.
- Scientific paper discovery, relevance screening, and adaptive mining.
- Document parsing, scientific table representation, and evidence preservation.
- Chunking, embeddings, sparse and dense retrieval, and hybrid search.
- Fusion, reranking, diversity, and context construction.
- Structured answer synthesis, citation correctness, and claim verification.
- Quality, latency, token usage, and cost trade-offs.
- Controlled comparisons of naive, hybrid, and agentic RAG architectures.

## Current research progress

Active experiments are maintained separately from the default application branch.

See the [active research branch](https://github.com/shay-dan/scientific-rag/tree/research/stage-2-mining)
for experimental implementations, research notebooks, evaluation tools,
methodology, and dated acceptance reports.

### Completed research milestones

| Milestone | Evidence |
| --- | --- |
| Planning framework | Configurable prompts, schemas, validation, and selection |
| Planning experiments | 9 underlying full-campaign generations and 27 schema projections |
| Selector comparison | 5 strategies, 135 evaluation views, 34 distinct ordered plans |
| Mining evaluation framework | Independently audited identity, attribution, metrics, and annotation contracts |
| Research reproducibility | Offline replay, persistent checkpoints, resumable experiments, and Jupyter notebooks |
| Container security remediation | Accepted targeted remediation with successful CI and Security checks |
| Stage 2A external mining | Completed and independently reviewed six-arm scientific discovery campaign |

The planning experiments used shared schema projections rather than independent
generations for every schema. Selector results are exploratory heuristic
comparisons, not proof of scientific relevance superiority.

### Stage 2A: scientific paper discovery

The frozen Stage 2A campaign compared six planning and selection configurations
under a common query compiler and equivalent nominal record budgets.

| Experimental measurement | Result |
| --- | ---: |
| Configurations | 6 |
| Research questions | 3 |
| Arm/question comparisons | 18 |
| Distinct execution plans | 17 |
| Completed task checkpoints | 66/66 |
| Distinct physical search keys | 40 |
| Successful HTTP requests | 62/62 |
| Distinct-plan paper occurrences | 185 |
| Logical arm-attributed occurrences | 205 |
| Unique question–paper identities | 86 |
| Logical zero-result searches | 14 |
| Intentional compilation failures | 1 |

Independent review reproduced the descriptive accounting, paper identity
resolution, cache attribution, overlap tables, and evaluation outputs.

**The data collection milestone is accepted. Scientific relevance evaluation
remains pending, and no winning configuration has been established.**

The collected papers form a blinded annotation pool. Independent human
relevance judgments are required before drawing conclusions about the
scientific effectiveness of the compared configurations.

- [Full Stage 2A campaign report](https://github.com/shay-dan/scientific-rag/blob/research/stage-2-mining/cost-aware-pipeline/evaluation/stage2a-full-mining-2026-12-09.md)
- [Independent Stage 2A acceptance](https://github.com/shay-dan/scientific-rag/blob/research/stage-2-mining/cost-aware-pipeline/evaluation/stage2a-independent-acceptance-2026-12-09.md)
- [Query inspection report](https://github.com/shay-dan/scientific-rag/blob/research/stage-2-mining/cost-aware-pipeline/evaluation/stage2a-query-inspection-2026-12-09.md)
- [Research notebook](https://github.com/shay-dan/scientific-rag/blob/research/stage-2-mining/cost-aware-pipeline/scripts/planning_mining/stage2a_research.ipynb)

### Research roadmap

| Research area | Status |
| --- | --- |
| Planning architecture | Implemented and accepted |
| Prompt and schema experiments | Exploratory studies completed |
| Sub-query selection | Exploratory comparison completed |
| External scientific mining | Stage 2A data collection accepted |
| Scientific relevance annotation | Pending independent human judgments |
| Source-specific query compilation | Proposed controlled comparison |
| Scientific paper screening | Research in progress |
| Document ingestion and representation | Research in progress |
| Chunking and embedding experiments | Research in progress |
| Sparse, dense, and hybrid retrieval | Further controlled experiments planned |
| Adaptive mining and replanning | Planned |
| Answer synthesis and verification | Existing implementation; further evaluation planned |
| End-to-end RAG architecture comparison | Planned expanded controlled study |

The detailed methodology, experimental configurations, limitations, and decisions
are maintained in the research documentation:

- [Research documentation index](https://github.com/shay-dan/scientific-rag/blob/research/stage-2-mining/docs/research/README.md)
- [Experiment registry](https://github.com/shay-dan/scientific-rag/blob/research/stage-2-mining/docs/research/experiment-registry.md)
- [Scientific and architectural decision log](https://github.com/shay-dan/scientific-rag/blob/research/stage-2-mining/docs/research/decision-log.md)
- [Research roadmap](https://github.com/shay-dan/scientific-rag/blob/research/stage-2-mining/docs/research/roadmap.md)
- [Reproducibility guide](https://github.com/shay-dan/scientific-rag/blob/research/stage-2-mining/docs/research/reproducibility.md)

## Key application capabilities

The following capabilities belong to the maintained application on the
default branch:

- PubMed and arXiv discovery with source-specific query construction and retries.
- PostgreSQL full-text search plus pgvector cosine similarity.
- Reciprocal-rank fusion (RRF), semantic MMR, and parent/child passage retrieval.
- Structured claims with source IDs and verbatim evidence quotations.
- Optional semantic claim verification in `off`, `shadow`, or `enforce` mode.
- Groq → OpenRouter → Gemini routing with bounded fallback and observability.
- Redis-backed ARQ jobs for research and evaluation work.
- Fast, Standard, and operator-enabled Deep research budgets.
- Per-run cost reservations, provider usage traces, and operational dashboards.
- Ragas evaluation, claim-level diagnostics, frozen-corpus comparisons, and
  regression datasets.

The production-oriented application is in
[`cost-aware-pipeline/`](cost-aware-pipeline/). Earlier Gradio and package-based
prototypes are retained under [`legacy/`](legacy/README.md) for provenance.

Experimental research capabilities are not automatically promoted into the
maintained application.

## Application architecture

```mermaid
flowchart LR
    U[Browser UI / REST client] --> API[FastAPI + HTMX]
    API --> PG[(PostgreSQL + pgvector)]
    API --> R[(Redis)]
    R --> W[ARQ worker]
    W --> P[Planner and gatekeeper]
    P --> M[PubMed / arXiv mining]
    M --> PG
    PG --> H[FTS + vector search]
    H --> F[RRF + MMR + parent context]
    F --> S[Structured synthesis]
    S --> V[Source/quote validation]
    V -. optional .-> SV[Semantic claim verifier]
    V --> PG
    SV --> PG
    P --> G[Provider-agnostic LLM gateway]
    S --> G
    SV --> G
    G --> GROQ[Groq]
    G --> OR[OpenRouter]
    G --> GEM[Gemini]
```

The API persists work before enqueueing it. The worker performs planning, mining,
retrieval, synthesis, and optional verification; Redis transports jobs, while
PostgreSQL remains the system of record.

## Research architecture

The experimental research framework separates external scientific discovery
from internal knowledge retrieval, allowing individual stages to be evaluated
without changing the entire system.

```mermaid
flowchart TD
    Q[Scientific research question]

    subgraph A["Agent A — External scientific discovery"]
        P[Planning and decomposition]
        SEL[Sub-query selection]
        C[Source-specific query compilation]
        M[PubMed / arXiv mining]
        SC[Scientific relevance screening]
        AD[Adaptive mining and feedback]

        P --> SEL --> C --> M --> SC
        SC -. future adaptive feedback .-> AD
        AD -. replanning .-> P
    end

    subgraph B["Agent B — Knowledge ingestion"]
        F[Document fetching and parsing]
        REP[Document and table representation]
        CH[Chunking and evidence mapping]
        E[Embedding and indexing]

        F --> REP --> CH --> E
    end

    subgraph R["Internal retrieval and answer generation"]
        DB[(Scientific knowledge database)]
        IR[Sparse / dense / hybrid retrieval]
        RR[Fusion and reranking]
        CTX[Context construction]
        SYN[Evidence synthesis]
        VER[Claim and citation verification]

        DB --> IR --> RR --> CTX --> SYN --> VER
    end

    Q --> P
    SC --> F
    E --> DB
    VER --> OUT[Source-aware scientific report]
```

This diagram describes the research decomposition and intended experimental
boundaries, not a claim that every experimental component is production-ready.

## Historical evaluation findings

The committed historical experiments are exploratory, not a production quality
baseline. Their Silver references were model-generated and model-audited rather
than independently human-reviewed ground truth.

### RAG architecture comparison

A 12-question frozen-corpus comparison dated 2026-10-30 produced the following
descriptive overall scores:

| Configuration | Overall score |
| --- | ---: |
| Hybrid Basic | 0.925 |
| Naive RAG | 0.904 |
| Hybrid Enhanced | 0.896 |
| Agentic Fast | 0.863 |

The comparison used one run per configuration, automated Silver ground truth,
and unequal context budgets. It does not show that Agentic RAG is unnecessary
when external scientific mining is enabled.

### Internal retrieval ablation

A 12-case retrieval ablation dated 2026-10-30 measured mean source recall:

| Retrieval configuration | Mean source recall |
| --- | ---: |
| Dense | 0.9514 |
| Hybrid Basic | 0.9514 |
| MMR alone | 0.7847 |
| Hybrid + MMR + RRF | 0.9097 |

Parent expansion had no measurable effect on the short-passage snapshot.

These findings motivate further controlled comparisons rather than automatic
adoption of increasingly complex retrieval pipelines.

### Structured synthesis validation

A v14 structured-synthesis gate dated 2026-11-04 completed all three Fast cases.

| Metric | Result |
| --- | ---: |
| Faithfulness | 1.000 |
| Context precision | 0.833 |
| Context recall | 0.700 |
| Answer relevancy | 0.883 |

The 0.90 relevancy gate was missed because one case scored 0.784.

These results demonstrate why the project measures architectural complexity
rather than assuming that more retrieval steps or agents necessarily produce
better answers.

Detailed reports:

- [Engineering case study — architecture decisions, measured results, trade-offs, and limitations](cost-aware-pipeline/docs/engineering-case-study.md)
- [Retrieval ablation](cost-aware-pipeline/evaluation/retrieval-ablation-12x5-report.md)
- [Frozen RAG comparison conclusions](cost-aware-pipeline/evaluation/rag-comparison-conclusions.md)

## Evaluation methodology

The research framework emphasizes:

- Fixed experimental inputs and explicit comparison baselines.
- Versioned prompts, configurations, and dataset identities.
- Controlled search, context, and inference budgets.
- Separation of exploratory development and held-out evaluation.
- Distinction between synthetic checks, heuristic scores, Silver judgments,
  and independently reviewed human labels.
- Blinded relevance assessment.
- Paper identity resolution and deduplication.
- Checkpoint persistence and resumable experimental execution.
- Cost, latency, token usage, and provider request accounting.
- Regression testing and independent implementation review.
- Documented limitations and negative results.

Engineering acceptance does not establish scientific superiority. Experimental
findings are interpreted within their dataset, methodology, and evaluation
constraints.

Raw provider responses, credentials, private annotation mappings, and
restricted source documents are kept outside the public repository.

## Quick start with Docker

Requirements:

- Docker Engine with the Compose plugin (Docker Desktop is suitable on Windows).
- A Gemini API key for embeddings.
- An Entrez email for PubMed.
- Optional Groq and OpenRouter keys for the complete fallback chain.

Research calls may incur provider charges. Saved results and the bundled demo do
not start model calls.

### Linux and macOS

```bash
git clone https://github.com/shay-dan/scientific-rag.git
cd scientific-rag/cost-aware-pipeline
cp .env.example .env
# Edit .env and replace every required placeholder.
docker compose up --build
```

### Windows PowerShell

```powershell
git clone https://github.com/shay-dan/scientific-rag.git
Set-Location .\scientific-rag\cost-aware-pipeline
Copy-Item .env.example .env
notepad .env
docker compose up --build
```

At minimum, configure `GOOGLE_API_KEY` (or `GEMINI_API_KEY`), `ENTREZ_EMAIL`,
`POSTGRES_PASSWORD`, `APP_API_KEYS`, and a 32-character
`APP_SESSION_SECRET`. Never commit `.env` or API keys.

When the services are healthy, open:

- Application: <http://localhost:8000>
- OpenAPI documentation: <http://localhost:8000/docs>
- Evaluation interface: <http://localhost:8000/evaluation>

Sign in with the key portion of an `APP_API_KEYS` entry such as
`admin:your-long-random-key`. Submit a question, choose Fast or Standard, and
follow the live stage updates. Deep is hidden unless an operator explicitly sets
`ENABLE_DEEP_RESEARCH=true`.

Stop the stack with `Ctrl+C`, or run `docker compose down` from another terminal.

## Development and verification

The supported runtime is Python 3.11. Docker is the most reproducible path:

```powershell
Set-Location .\cost-aware-pipeline
docker build --tag scientific-rag-local:latest .
docker run --rm `
  --volume "${PWD}\tests:/app/tests:ro" `
  scientific-rag-local:latest `
  python -m unittest discover -s tests -v
```

The PostgreSQL/pgvector and Redis integration checks are opt-in because they need
live services. See [CONTRIBUTING.md](CONTRIBUTING.md) for complete commands,
environment setup, and contribution expectations.

The repository uses GitHub Actions for continuous integration and security checks.
Research branches include dated acceptance reports describing the exact tested
revision, execution environment, observed results, and verification limitations.

## Research environment

Research notebooks and experimental tooling are available on the
[active research branch](https://github.com/shay-dan/scientific-rag/tree/research/stage-2-mining).

The research workflow supports Python 3.11, Jupyter, VS Code, and reproducible
offline execution.

The Stage 2A notebook provides historical planning replay, frozen manifest
construction, bounded external mining, checkpoint recovery, evaluation,
blinded annotation, and experiment export.

Some historical experiments require separately preserved handoff data or
authorized local research artifacts that are not included in the public
repository. Consult the
[reproducibility guide](https://github.com/shay-dan/scientific-rag/blob/research/stage-2-mining/docs/research/reproducibility.md)
before attempting to reproduce a campaign.

Live experimental execution requires explicit configuration and authorization.

## Technology stack

| Layer | Technologies |
| --- | --- |
| Application | Python 3.11, FastAPI, HTMX |
| Database | PostgreSQL, pgvector |
| Background jobs | Redis, ARQ |
| Scientific discovery | PubMed, arXiv |
| Retrieval | Full-text search, cosine similarity, RRF, MMR |
| Model providers | Groq, OpenRouter, Gemini |
| Evaluation | Ragas, custom scientific evaluation frameworks |
| Research environment | Jupyter, VS Code, Docker |
| Infrastructure | Docker Compose, GitHub Actions |
| Data migrations | Alembic |

## Repository map

```text
scientific-rag/
├── README.md                 # Project entry point
├── CONTRIBUTING.md           # Development and contribution guide
├── .github/workflows/        # Active CI and security checks
├── docs/                     # Documentation index and release notes
├── cost-aware-pipeline/      # Maintained FastAPI application
│   ├── app/                  # API, services, persistence, worker, UI
│   ├── src/scientific_rag/   # Research pipeline and LLM gateway
│   ├── tests/                # Unit, contract, and integration tests
│   ├── scripts/              # Evaluation and operational tools
│   ├── evaluation/           # Curated fixtures and experiment reports
│   ├── migrations/           # Alembic migrations
│   └── docs/                 # Detailed technical and validation notes
└── legacy/                   # Preserved historical prototypes
```

Additional research documentation, notebooks, experimental implementations,
and evaluation reports are maintained on the active research branch.

## Branch organization

| Branch | Purpose |
| --- | --- |
| `main` | Maintained application and historical evaluation evidence |
| [`research/stage-2-mining`](https://github.com/shay-dan/scientific-rag/tree/research/stage-2-mining) | Consolidated scientific research baseline |
| [`research/stage-1b-planning-consolidation`](https://github.com/shay-dan/scientific-rag/tree/research/stage-1b-planning-consolidation) | Planning framework and historical replay milestone |
| [`research/mining-evaluation`](https://github.com/shay-dan/scientific-rag/tree/research/mining-evaluation) | Scientific mining evaluation framework |
| [`research/stage-2-reproducibility`](https://github.com/shay-dan/scientific-rag/tree/research/stage-2-reproducibility) | Research documentation, notebook, and mining campaign |

Research implementations are promoted into the maintained application only
after separate scientific, engineering, compatibility, and security review.

## Documentation

### Application and engineering

- [Documentation index](docs/README.md)
- [Engineering roadmap](docs/roadmap.md)
- [Project history](docs/engineering-handover.md)
- [Instructions for coding agents](AGENTS.md)
- [Application and operations manual](cost-aware-pipeline/README.md)
- [Semantic claim verification](cost-aware-pipeline/docs/semantic-claim-verifier.md)
- [Security and privacy review](cost-aware-pipeline/docs/security-privacy-review-2026-10-24.md)
- [Known limitations](docs/known-limitations.md)
- [Future release readiness](docs/release-readiness.md)
- [Historical implementations](legacy/README.md)

### Scientific research

- [Active research branch](https://github.com/shay-dan/scientific-rag/tree/research/stage-2-mining)
- [Research documentation index](https://github.com/shay-dan/scientific-rag/blob/research/stage-2-mining/docs/research/README.md)
- [Experiment registry](https://github.com/shay-dan/scientific-rag/blob/research/stage-2-mining/docs/research/experiment-registry.md)
- [Research architecture](https://github.com/shay-dan/scientific-rag/blob/research/stage-2-mining/docs/research/architecture.md)
- [Scientific decision log](https://github.com/shay-dan/scientific-rag/blob/research/stage-2-mining/docs/research/decision-log.md)
- [Research roadmap](https://github.com/shay-dan/scientific-rag/blob/research/stage-2-mining/docs/research/roadmap.md)
- [Reproducibility guide](https://github.com/shay-dan/scientific-rag/blob/research/stage-2-mining/docs/research/reproducibility.md)

## Limitations

Scientific RAG remains an experimental research system.

Current limitations include incomplete human relevance judgments, limited
experimental sample sizes, changing external academic indexes, provider model
variability, and unfinished scientific accuracy calibration.

Reported historical and exploratory results should not be interpreted as
clinical validation, exhaustive literature coverage, or guarantees of
scientific correctness.

## License

The repository does not currently declare a software license. Reuse terms remain
a maintainer decision until a license is selected.
