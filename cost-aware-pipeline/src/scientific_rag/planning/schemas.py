"""Frozen schema v1. S0 is the production contract."""
import copy
from typing import Any

from pydantic import BaseModel, Field
from ..domain import QuestionEntity, SubQuery, QueryPlan
from .configuration import Schema


class LocalExploratoryEntity(BaseModel):
    text: str = Field(min_length=2, max_length=160,
                      description="Discovered local concept or candidate; not a verified fact.")
    role: QuestionEntity.model_fields["role"].annotation

class ObjectiveStep(SubQuery):
    objective: str = Field(min_length=1, description="Scientific objective of this research direction.")
    query: str = Field(min_length=1, description="Concise search-friendly expression, not every desired outcome.")
    required_concepts: list[str] = Field(description="Essential LOCAL concepts, not global constraints.")
    optional_concepts: list[str] = Field(description="Optional synonyms, endpoints, mechanisms or methods; not mandatory AND terms.")
    exploratory_entities: list[LocalExploratoryEntity] = Field(description="Additional local hypotheses and concepts; use [] if none.")

class PrioritizedStep(ObjectiveStep):
    priority: int = Field(ge=1, le=12, description="Execution priority; 1 is highest. Prefer complementary and balanced evidence coverage.")

class ObjectivePlan(QueryPlan):
    plan: list[ObjectiveStep]

class PrioritizedPlan(QueryPlan):
    plan: list[PrioritizedStep]

SCHEMAS = {"s0": QueryPlan, "s1": ObjectivePlan, "s2": PrioritizedPlan}
STEP_SCHEMAS = {"s0": SubQuery, "s1": ObjectiveStep, "s2": PrioritizedStep}


def project_response(raw: Any, schema_id: Schema) -> Any:
    """Remove only fields absent from the target schema. Never invent fields."""
    if not isinstance(raw, dict):
        return copy.deepcopy(raw)
    projected = copy.deepcopy(raw)
    if isinstance(raw.get("plan"), list):
        fields = STEP_SCHEMAS[schema_id].model_fields
        projected["plan"] = [
            {k: copy.deepcopy(v) for k, v in item.items() if k in fields}
            if isinstance(item, dict) else copy.deepcopy(item)
            for item in raw["plan"]
        ]
    return projected
