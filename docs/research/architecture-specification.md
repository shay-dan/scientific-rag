# Approved architecture foundations and shared scientific planning

12 December 2026 · research specification for review. The owner approved the
Stage 0 and A1 decisions in the two tables below. Their consequences describe
the design boundary. The open choices and prototype policy are research
recommendations. They require separate implementation or rollout decisions.

## Stage 0 — formally approved foundations

| ID | Approved decision | Implication and interaction | Open implementation choice |
| --- | --- | --- | --- |
| 0.1 | Adaptive scientific research assistant. Formal systematic-review workflows are outside its product scope. | Carry the user's intent and distinguish limited evidence, contradictory evidence, and failed acquisition when reporting. Completeness claims must reflect the actual evidence process. | User-visible sufficiency vocabulary, provenance detail, and how incomplete answers are presented. |
| 0.2 | Fast, Standard and Deep modes with adaptive allocation and ceilings. | A mode bounds work, including A1.4 limits. Scientific need and remaining budget determine realized work within the mode. | Mode-specific budgets, default settings, latency objectives, and when an upgrade can be offered. |
| 0.3 | Deterministic orchestration with selective LLM scientific judgment. | Transition order and admissibility are deterministic. Models may propose interpretations, relevance assessments or refinements, and every model output carries provenance. | Which ambiguities or evidence gaps warrant model judgment and how calibrated reviewers must be. |
| 0.4 | Modular subsystems under a bounded cyclic Python state machine. | Later evidence can revisit execution or planning, subject to a transition policy and stopping budget. Stages can expose results independently of orchestration. | Concrete states, transition/event catalogue, retry and loop caps, and resumability guarantees. |
| 0.5 | Central typed research state. The orchestrator is the sole committer. | Subsystems consume pinned snapshots and return results or proposals. Only the orchestrator can advance a plan version or reserve resources. Reject stale updates explicitly. | State persistence, concurrent event ordering, fencing and audit visibility. |
| 0.6 | Global multidimensional budgets, protected synthesis and verification resources, and adaptive reserves. | Uncommitted discovery capacity excludes protected allocations and adaptive reserves. Spending an adaptive reserve needs an explicit orchestrator decision. All applicable dimensions gate work. | Units, price and latency estimates, admission/reconciliation mechanics, per-source limits, and exact reserve sizes. |
| 0.7 | Persistent scientific knowledge, versioned artifacts, targeted refresh and forced recomputation. | Reusable evidence carries immutable provenance and recipe versions. Refresh and recomputation are explicit. Question and objective assessments remain scoped. Prior context cannot by itself establish sufficiency. | Production identity, freshness, storage, retention, write contention and citation parity gates remain open. |
| 0.8 | Python, Pydantic, asyncio, PostgreSQL, pgvector, Redis, ARQ, Docker and provider adapters. Use the bounded state machine in this stack. | Existing transport, persistence, worker and provider boundaries can remain. The architecture does not require LangGraph or new microservices. | Deployment topology, repository/module boundaries, and production migration sequencing. |

## Stage A1 — formally approved scientific planning

| ID | Approved decision | Implication and interaction | Open implementation choice |
| --- | --- | --- | --- |
| A1.1 | Hierarchical scientific objectives are separate from execution actions. | Objective intent survives a change in query wording, source, ranking, or retries. One objective can lead to several execution actions. | Objective relationship types beyond hierarchy/dependency and how to represent overlapping evidence goals. |
| A1.2 | Hybrid adaptive decomposition chooses the smallest sufficient objective set. A single-objective plan is valid. | Simple questions can remain intact. Decompose when comparison, causality or other intent requires separable evidence goals. Later feedback may refine the set. | How to evaluate minimally sufficient scientific coverage across domains. |
| A1.3 | Mandatory core objective fields, optional scientific fields, separate runtime enrichment. | Consumers share a small core. Specialized measurements or study descriptors are optional. Attempt results, assessment feedback and transient evidence enrich runtime state. | Exact required fields, optional extensions, and schema evolution policy. |
| A1.4 | Adaptive objective count. Provisional initial/total ceilings are Fast 2/3, Standard 4/6 and Deep 6/10. | A valid plan can use fewer objectives. Caps apply to objective count independently of A1 action and global budget limits. | Validate the provisional values empirically and settle whether the total counts active, cumulative or leaf objectives. |
| A1.5 | Domain-agnostic typed concepts. Distinguish synonyms, related and broader/narrower concepts, user constraints and planner assumptions. Terminology resources are optional. | A bilingual alias or narrower concept can help retrieval without becoming a mandatory scientific scope change. Preserve user constraint provenance and keep inferred assumptions visible. | Identifier conventions, relation review, terminology adapters, and multilingual normalization. |
| A1.6 | Mandatory deterministic validation and conditional semantic review. Repairs are targeted and validation loops are bounded. | Structural checks run every time. Meaning changes, uncertain interpretation or reviewer disagreement can trigger scoped model or human review. A failed review can yield a qualified fallback. | Review triggers, adjudication thresholds, repair limits, and evidence for reviewer calibration. |
| A1.7 | One authoritative versioned scientific plan across subsystems. Subsystems propose changes and the orchestrator approves them. Routine independent downstream decomposition is outside the contract. | Compilers, retrieval, screening, synthesis and verification use objective IDs from the same pinned version. Runtime feedback does not silently advance the plan. | Snapshot transport, supersession of work in flight, and compatibility adapters for existing downstream decomposition. |
| A1.8 | Hybrid adaptive refinement at five levels. | In increasing scope: execution adjustment, evidence expansion, concept enrichment, objective modification and exceptional full reconstruction. A1.6 review and 0.6 admission apply to the affected scope. | Trigger thresholds, protected reserve eligibility, and proof needed for reconstruction. |
| A1.9 | Shared contract, modular versioned prompts, controlled routing, one initial planning call by default, bounded escalation and explicit fallback. | The default first plan can be produced in one call. Provider, model, prompt, route and attempt provenance identify output origin. Structural recovery can reuse a valid component only if intent survives. | Prompt wording, allowed routes, effective model identities, fallback hierarchy and evaluation budgets. |

## Interactions

The state machine starts with immutable original intent and a mode budget,
proposes a small plan, validates it, and commits a version through the
orchestrator. Execution actions and evidence observations cite that version
and its objective IDs. Feedback can request a bounded refinement while
synthesis and verification keep their protected resources. A targeted
plan change requires a transition from the current version and explicit
review where scientific meaning may change. An older plan or artifact
remains useful for audit, although it cannot authorize a new action.

The planning contract must allow database retrieval and external discovery
to serve the same objectives. Query compilation can change retrieval terms
within the action boundary. A retrieval match, model assessment or valid
citation cannot by itself establish scientific support, evidence strength
or sufficiency. Source errors and timeouts also cannot determine whether
the scientific literature is empty.

## Provisional prototype rules

- Use stable IDs and immutable Pydantic snapshots. Keep objective intent,
  runtime enrichments and action proposals separate. Carry exact version
  references with a digest of the plan.
- Give objectives a purpose, an evidence target, and explicit required
  concepts. Permit optional generic facets. Keep constraints extracted
  verbatim from the original question and keep assumptions distinct.
- Count all hierarchy nodes toward the initial ceiling. For the total
  ceiling, track distinct objective IDs ever activated in the run. Close
  retired IDs so a rename or drop does not silently reopen a budget.
- Represent action requirements as integer counts, token estimates,
  milliseconds and microdollars. Keep synthesis and verification reserves
  separately addressable. Use optional explicit adaptive reserve access for
  a proposal and leave accounting to the orchestrator.
- Gate structure before conditional review. Treat narrowed/broadened
  concepts, objective changes and reconstruction as candidates for semantic
  review even when structurally valid. The prototype does not conduct that
  review, commit state or choose a provider.

The workstream delivers an evaluable contract and compatibility evidence.
Production state storage, prompt changes, execution routing, sealed
experiments and subsystem migration remain separate approvals.

## Delivery direction and decision records

The [architecture roadmap](architecture-roadmap.md) records release
scope, implementation sequencing, and provisional configurations. This
specification retains the full Stage 0 and A1 decision contracts.

A2.3 and later architecture decisions remain paused. The owner supplied the full
definitions for the two approved A2 decisions when accepting the research closeout
at `4af5d761` on 12 December 2026. The eight Stage 0, nine A1 and two A2 decisions
make up the 19 approved architecture decisions.

## Stage A2 — formally approved scientific discovery

| ID | Approved decision | Operating requirements |
| --- | --- | --- |
| A2.1 | **Option D.** Parallel, identity-aware and adaptive scientific discovery. | Run internal retrieval and external discovery in parallel where beneficial. External discovery is the default for new investigations. Resolve identities before expensive processing, reuse valid artifacts, and assess relevance for each question. Permit bounded refinement driven by evidence gaps. Database-only suppression of external discovery remains deferred pending independent validation. |
| A2.2 | **Revised Option D.** Capability-based adaptive source routing. | Use the shared scientific plan to inform deterministic execution through a pluggable source registry. Bound concurrency and apply explicit latency constraints. |

## Release scope and latency

V1 retains PubMed and arXiv and prioritizes a complete, measurable integrated pipeline.
V1.1 adds one multidisciplinary discovery source, metadata enrichment, and bounded
PostgreSQL-backed citation traversal with beam-style pruning, cycle prevention, objective
relevance, and resource limits. Maximum depth is mode-dependent and reaches 3–4 hops in
broader investigations. PostgreSQL is the sole store for citation relationships. A citation edge supports
discovery and provenance. Evidence relevance, claim support, and sufficiency keep
their separate checks.

V2 includes additional sources, advanced retrieval, richer graph ranking, objective
experts, adaptive reasoning, and other experimentally justified optimizations.

The provisional end-to-end engineering targets are Fast 15–30 seconds, Standard
45–90 seconds, and Deep 2–5 minutes. Measure cold and warm median and P95 latency
and preserve synthesis and verification reserves. The [architecture roadmap](architecture-roadmap.md#latency-and-resource-budgets)
distinguishes these engineering objectives from validated acceptance thresholds and
existing hard deadlines.

Every future decision records its release scope, dependencies, unresolved
questions, and supporting experimental evidence. The decision must
identify provisional configurations and evidence gaps explicitly.

The [decision log](scientific-decision-log.md), [experiment registry](experiment-registry.md), [evidence matrix](evidence-matrix-2026-12-12.md) and [V1 integration plan](v1-integration-plan.md) document the consolidation. The approved Stage 0 and A1 table rows are preserved from 36e6d7f.
