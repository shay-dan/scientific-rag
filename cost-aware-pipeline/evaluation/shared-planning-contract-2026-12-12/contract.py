"""Research-only shared scientific planning contracts.

No execution, model routing, state mutation, or persistence is provided here.
"""
from __future__ import annotations

from hashlib import sha256
import json
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.schemas import ResearchMode

Identifier = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,95}$")]
Text = Annotated[str, StringConstraints(pattern=r"\S", max_length=10_000)]
Digest = Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]
Positive = Annotated[int, Field(gt=0)]
Count = Annotated[int, Field(ge=0)]

QuestionKind = Literal["theoretical", "descriptive", "comparative", "causal", "quantitative", "exploratory"]
RefinementLevel = Literal[
    "execution_adjustment", "evidence_expansion", "concept_enrichment",
    "objective_modification", "plan_reconstruction",
]
BudgetPool = Literal["ordinary", "adaptive", "synthesis", "verification"]
ActionKind = Literal["database_lookup", "external_search", "fetch", "refresh", "recompute",
                     "screen", "synthesize", "verify", "retry", "reprioritize"]


class Contract(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True, revalidate_instances="always")


def fingerprint(value: object) -> str:
    data = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256(data.encode("utf-8")).hexdigest()


class UserConstraint(Contract):
    id: Identifier
    exact_text: Text
    scope: Literal["global", "targeted"] = "global"


class ScientificIntent(Contract):
    question_id: Identifier
    original_question: Text
    kind: QuestionKind
    user_constraints: tuple[UserConstraint, ...] = ()


class ScientificConcept(Contract):
    id: Identifier
    label: Text
    origin: Literal["user", "planner", "terminology"]
    reference: Text | None = None


class ConceptLink(Contract):
    source: Identifier
    target: Identifier
    kind: Literal["synonym", "related", "broader", "narrower"]
    # For broader/narrower, the source has this relationship to the target.
    reference: Text | None = None


class PlannerAssumption(Contract):
    id: Identifier
    statement: Text
    rationale: Text


class ScientificFacet(Contract):
    name: Identifier
    description: Text


class ScientificObjective(Contract):
    id: Identifier
    purpose: Text
    evidence_target: Text
    required_concepts: Annotated[tuple[Identifier, ...], Field(min_length=1)]
    parent_id: Identifier | None = None
    depends_on: tuple[Identifier, ...] = ()
    optional_concepts: tuple[Identifier, ...] = ()
    constraint_ids: tuple[Identifier, ...] = ()
    assumption_ids: tuple[Identifier, ...] = ()
    facets: tuple[ScientificFacet, ...] = ()


class ModelProvenance(Contract):
    provider: Identifier
    model_id: Text
    route_policy_version: Identifier
    prompt_id: Identifier
    prompt_version: Identifier
    attempt: Positive
    fallback_reason: Text | None = None


class PlanRef(Contract):
    plan_id: Identifier
    revision: Positive
    sha256: Digest


class ScientificPlan(Contract):
    schema_version: Literal["scientific-plan/v1"] = "scientific-plan/v1"
    plan_id: Identifier
    revision: Positive
    mode: ResearchMode
    intent: ScientificIntent
    objectives: Annotated[tuple[ScientificObjective, ...], Field(min_length=1)]
    concepts: tuple[ScientificConcept, ...]
    concept_links: tuple[ConceptLink, ...] = ()
    assumptions: tuple[PlannerAssumption, ...] = ()
    previous: PlanRef | None = None
    origin: Literal["fixture", "deterministic", "model"] = "deterministic"
    provenance: ModelProvenance | None = None

    @model_validator(mode="after")
    def bind_model_provenance(self) -> Self:
        if (self.origin == "model") != (self.provenance is not None):
            raise ValueError("model_origin_requires_exactly_one_provenance_record")
        return self

    @property
    def ref(self) -> PlanRef:
        return PlanRef(plan_id=self.plan_id, revision=self.revision, sha256=fingerprint(self.model_dump(mode="json")))


class DependencyRef(Contract):
    kind: Literal["objective", "concept", "action", "artifact"]
    id: Identifier
    sha256: Digest | None = None

    @model_validator(mode="after")
    def bind_immutable_artifact(self) -> Self:
        if (self.kind == "artifact") != (self.sha256 is not None):
            raise ValueError("only_artifact_refs_require_an_immutable_digest")
        return self


class RuntimeEnrichment(Contract):
    id: Identifier
    plan: PlanRef
    objective_id: Identifier
    kind: Literal["evidence_observation", "terminology_candidate", "execution_feedback"]
    detail: Text
    evidence: tuple[DependencyRef, ...] = ()
    provenance: ModelProvenance | None = None


class Resources(Contract):
    source_calls: Count = 0
    model_calls: Count = 0
    input_tokens: Count = 0
    output_tokens: Count = 0
    wall_ms: Count = 0
    micro_usd: Count = 0

    def plus(self, other: Resources) -> Resources:
        return Resources(**{d: getattr(self, d) + getattr(other, d) for d in type(self).model_fields})

    def fits(self, ceiling: Resources) -> bool:
        return all(getattr(self, d) <= getattr(ceiling, d) for d in type(self).model_fields)


class BudgetRequirements(Contract):
    pool: BudgetPool
    resources: Resources


class BudgetSnapshot(Contract):
    """Remaining uncommitted allocations at the orchestrator's review boundary."""
    remaining_global: Resources
    ordinary: Resources
    adaptive: Resources
    synthesis: Resources
    verification: Resources

    @model_validator(mode="after")
    def protect_reserves(self) -> Self:
        if not self.ordinary.plus(self.adaptive).plus(self.synthesis).plus(self.verification).fits(self.remaining_global):
            raise ValueError("allocated_reserves_exceed_remaining_global_budget")
        return self


class ActionParameter(Contract):
    name: Identifier
    value: Text


class ExecutionAction(Contract):
    id: Identifier
    plan: PlanRef
    objective_id: Identifier | None = None
    kind: ActionKind
    parameters: tuple[ActionParameter, ...] = ()
    dependencies: tuple[DependencyRef, ...] = ()
    constraint_ids: tuple[Identifier, ...] = ()
    budget: BudgetRequirements
    fingerprint: Digest

    @property
    def expected_fingerprint(self) -> str:
        """Hash intent binding and effects, omitting the action ID and budget reservation."""
        return fingerprint({
            "contract": "execution-action/v1",
            "plan": self.plan.model_dump(mode="json"),
            "objective_id": self.objective_id,
            "kind": self.kind,
            "parameters": sorted((p.name, p.value) for p in self.parameters),
            "dependencies": sorted((d.kind, d.id, d.sha256 or "") for d in self.dependencies),
            "constraint_ids": sorted(self.constraint_ids),
        })


class ValidationIssue(Contract):
    code: Identifier
    severity: Literal["error", "review"] = "error"
    subject: Identifier | None = None
    detail: Text


class ConstraintTransfer(Contract):
    constraint_id: Identifier
    old_objective_id: Identifier
    new_objective_id: Identifier


class RefinementProposal(Contract):
    id: Identifier
    base: PlanRef
    level: RefinementLevel
    rationale: Text
    targets: tuple[Identifier, ...]
    actions: tuple[ExecutionAction, ...] = ()
    enrichment: tuple[RuntimeEnrichment, ...] = ()
    replacement: ScientificPlan | None = None
    transfers: tuple[ConstraintTransfer, ...] = ()
    reconstruction_reason: Literal["whole_plan_invalid", "unrecoverable_coverage_failure"] | None = None
    provenance: ModelProvenance | None = None
