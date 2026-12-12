"""Internal scientific plan and bounded lineage for the opt-in Standard route."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from typing import Literal
from uuid import uuid4

from langchain_core.documents import Document

from .domain import QueryPlan
from .query_quality import QueryAnchors, extract_anchors, query_is_valid

SHARED_PLAN_VARIANT = "shared-plan-v1"
SHARED_PLAN_CACHE_NAMESPACE = "shared-plan-v1-r2"
LINEAGE_KEY = "shared_plan_lineage"
# The existing source policy selects among these capabilities. An adapter can
# replace this registry without changing the scientific plan or the miner.
DISCOVERY_CAPABILITIES = {"pubmed": "biomedical", "arxiv": "preprints"}


@dataclass(frozen=True)
class Constraint:
    id: str
    start: int
    end: int
    role: str


@dataclass(frozen=True)
class Objective:
    id: str
    purpose: str
    evidence_target: str = field(repr=False)
    constraint_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class PlanAction:
    id: str
    kind: Literal["discovery", "reuse", "retrieval"]
    objective_ids: tuple[str, ...]
    query: str = field(repr=False)
    limit: int
    source: str | None = None
    step: int | None = None
    source_cache: bool | None = None
    query_origin: Literal["proposal", "original_intent"] = "proposal"

    def __post_init__(self) -> None:
        if not self.id or not self.query.strip() or self.limit < 1:
            raise ValueError("Invalid scientific plan action")
        if self.kind not in ("discovery", "reuse", "retrieval"):
            raise ValueError("Unknown scientific plan action")
        if self.kind == "discovery":
            if self.source not in DISCOVERY_CAPABILITIES or self.step is None or self.source_cache is None:
                raise ValueError("Invalid discovery capability or scope")
        elif self.source is not None or self.step is not None or self.source_cache is not None:
            raise ValueError("Only discovery actions carry external source parameters")


@dataclass(frozen=True)
class PlanRef:
    id: str
    version: int
    revision: int
    digest: str


@dataclass(frozen=True)
class EvidenceLink:
    plan: PlanRef
    action_ids: tuple[str, ...]
    objective_ids: tuple[str, ...]
    native_identity: bool
    source_document_id: str | None
    parent_document_id: str | None
    representation: Literal["abstract", "full_text", "passage"]
    content_digest: str


@dataclass(frozen=True)
class ScientificPlan:
    id: str
    original_intent: str = field(repr=False)
    objectives: tuple[Objective, ...]
    constraints: tuple[Constraint, ...]
    actions: tuple[PlanAction, ...]
    mode: Literal["standard"] = "standard"
    producer: str = "legacy-query-plan"

    def __post_init__(self) -> None:
        if not self.id or not self.original_intent.strip() or self.mode != "standard":
            raise ValueError("Invalid scientific plan scope")
        objective_ids = {objective.id for objective in self.objectives}
        constraint_ids = {constraint.id for constraint in self.constraints}
        if (not self.objectives or "" in objective_ids or "" in constraint_ids
                or len(objective_ids) != len(self.objectives)
                or len(constraint_ids) != len(self.constraints)
                or len({action.id for action in self.actions}) != len(self.actions)):
            raise ValueError("Duplicate or empty scientific plan identifiers")
        if any(not (0 <= item.start < item.end <= len(self.original_intent)) for item in self.constraints):
            raise ValueError("Constraint is outside the original intent")
        if any(not set(item.constraint_ids) <= constraint_ids for item in self.objectives):
            raise ValueError("Unknown objective constraint")
        if any(not item.objective_ids or not set(item.objective_ids) <= objective_ids
               or len(item.objective_ids) != len(set(item.objective_ids)) for item in self.actions):
            raise ValueError("Unknown or duplicate objective binding")
        discovery = [(action.step, action.source) for action in self.actions if action.kind == "discovery"]
        if len(discovery) != len(set(discovery)):
            raise ValueError("Ambiguous discovery action")

    @property
    def ref(self) -> PlanRef:
        canonical = json.dumps(asdict(self), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        return PlanRef(self.id, 2, 1, hashlib.sha256(canonical.encode("utf-8")).hexdigest())

    def for_kind(self, kind: str) -> tuple[PlanAction, ...]:
        return tuple(action for action in self.actions if action.kind == kind)


def project_scientific_plan(
    question: str, filtered: QueryPlan, proposal_slots: dict[int, int], *,
    max_steps: int, papers_per_source: int, retrieval_limit: int,
    max_retrievals: int, refresh_sources: bool, anchors: QueryAnchors | None = None,
) -> ScientificPlan:
    """Bind existing vetted execution steps to one original-intent objective."""
    if not 1 <= len(filtered.plan) <= max_steps or max_retrievals < 1:
        raise ValueError("Scientific plan exceeds the existing mode budget")
    if anchors is None:
        anchors = extract_anchors(
            question, " ".join(step.query for step in filtered.plan), entity_hints=filtered.entities,
        )
    constraints = []
    seen_anchors = set()
    for entity in filtered.entities:
        start = question.find(entity.text)
        anchor = (start, start + len(entity.text), entity.role)
        if start >= 0 and anchor not in seen_anchors:
            seen_anchors.add(anchor)
            constraints.append(Constraint(f"c{len(constraints) + 1}", *anchor))
    objective = Objective("o1", "answer original investigation", question, tuple(x.id for x in constraints))
    bindings = (objective.id,)
    actions = []
    if not refresh_sources:
        actions.append(PlanAction(
            "reuse", "reuse", bindings, question, max(papers_per_source * 2, 4), query_origin="original_intent",
        ))
    retrievals = 0
    for index, step in enumerate(filtered.plan):
        slot = proposal_slots.get(id(step))
        if slot is None:
            raise ValueError("Filtered action has no authoritative proposal")
        if step.source_type == "academic":
            for source in step.external_sources:
                actions.append(PlanAction(
                    f"p{slot}-{source}", "discovery", bindings, step.query, papers_per_source,
                    source=source, step=index, source_cache=not refresh_sources,
                ))
        if retrievals < max_retrievals:
            preserves_anchors = query_is_valid(step.query, anchors)
            actions.append(PlanAction(
                f"p{slot}-retrieve", "retrieval", bindings,
                step.query if preserves_anchors else question, retrieval_limit,
                query_origin="proposal" if preserves_anchors else "original_intent",
            ))
            retrievals += 1
    return ScientificPlan(str(uuid4()), question, (objective,), tuple(constraints), tuple(actions))


class PlanTrace:
    """Per-attempt observations, with no additional admission or resource ledger."""

    def __init__(self, plan: ScientificPlan) -> None:
        self.plan = plan
        self.ref = plan.ref
        self.actions = {item.id: item for item in plan.actions}
        self.outcomes: dict[str, str] = {}
        self.search_observations: dict[str, tuple[str, ...]] = {}

    def observe_discovery(self, action: PlanAction, outcome: str, diagnostics: dict) -> None:
        self.outcomes[action.id] = outcome
        self.search_observations[action.id] = tuple(
            item["strategy"] for item in diagnostics.get("attempts", ())
            if item.get("strategy") in {"deterministic_precise", "deterministic_broad"}
        )

    def discovery_action(self, step: int, source: str) -> PlanAction:
        return next(
            action for action in self.plan.for_kind("discovery")
            if action.step == step and action.source == source
        )

    def action_ids(self, document: Document) -> tuple[str, ...]:
        lineage = document.metadata.get(LINEAGE_KEY)
        if not isinstance(lineage, dict) or lineage.get("plan_id") != self.ref.id:
            return ()
        ids = lineage.get("action_ids")
        if not isinstance(ids, list):
            return ()
        return tuple(item for item in ids if isinstance(item, str) and item in self.actions)

    def bind(self, document: Document, *action_ids: str) -> Document:
        ids = tuple(dict.fromkeys((*self.action_ids(document), *action_ids)))
        return document.model_copy(update={"metadata": {
            **document.metadata, LINEAGE_KEY: {"plan_id": self.ref.id, "action_ids": list(ids)},
        }})

    def evidence(self, document: Document) -> EvidenceLink:
        ids = self.action_ids(document)
        metadata = document.metadata
        kind = metadata.get("type")
        return EvidenceLink(
            plan=self.ref,
            action_ids=ids,
            objective_ids=tuple(dict.fromkeys(
                objective for action_id in ids for objective in self.actions[action_id].objective_ids
            )),
            native_identity=bool(metadata.get("doc_id") or metadata.get("id")),
            source_document_id=metadata.get("source_document_id"),
            parent_document_id=metadata.get("parent_document_id"),
            representation=kind if kind in ("abstract", "full_text") else "passage",
            content_digest=hashlib.sha256(document.page_content.encode("utf-8")).hexdigest(),
        )

    def summary(self) -> dict:
        return {
            "plan": asdict(self.ref),
            "mode": self.plan.mode,
            "producer": self.plan.producer,
            "digest_scope": "in_memory_execution_plan",
            "replayable": False,
            "objectives": [{"id": item.id, "constraint_ids": list(item.constraint_ids)}
                           for item in self.plan.objectives],
            "constraints": [asdict(item) for item in self.plan.constraints],
            "actions": [
                {"id": item.id, "kind": item.kind, "source": item.source,
                 "objective_ids": list(item.objective_ids), "limit": item.limit, "step": item.step,
                 "query_origin": item.query_origin,
                 "source_cache": item.source_cache, "capability": DISCOVERY_CAPABILITIES.get(item.source),
                 "outcome": self.outcomes.get(item.id, "not_started"),
                 "search_observations": list(self.search_observations.get(item.id, ()))}
                for item in self.plan.actions
            ],
        }
