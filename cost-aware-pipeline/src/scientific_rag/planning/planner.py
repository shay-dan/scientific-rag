"""Project a single parsed generation, validate, ground and select. Entirely offline."""
from copy import deepcopy
from typing import Any

from ..domain import QuestionEntity, QueryPlan, SubQuery
from .configuration import PlannerConfig, Schema
from .contracts import ExperimentalSelector, PlanningResult
from .schemas import SCHEMAS, project_response
from .selection import BASELINE_SELECTORS, select_steps
from .validation import validate_research_plan


def plan_from_raw(raw: Any, question: str, schema: Schema, config: PlannerConfig,
                  experimental_selector: ExperimentalSelector | None = None) -> PlanningResult:
    projected = project_response(raw, schema)
    pool, audit = validate_research_plan(
        projected, config.max_candidates, config.validation_policy, schema, question,
        max_execution_steps=config.max_execution,
    )
    grounded, exploratory = [], []
    for item in audit["valid_entities"]:
        entity = QuestionEntity.model_validate(item)
        (grounded if entity.text in question else exploratory).append(entity)
    if audit["invalid_grounded_entities"]:
        audit["anchor_warning"] = "Malformed original-question entities quarantined; inspect anchor coverage before mining."
    if config.entity_policy == "strict" and exploratory:
        audit["error"] = "Non-verbatim explicit entity under strict entity policy"
    if len(grounded) > 12:
        audit["error"] = "More than 12 grounded entities; production contract cannot preserve all anchors"
    result = PlanningResult(deepcopy(raw), schema, pool or [], [], [], audit["candidate_overflow"],
                            grounded, exploratory, config.selection_policy, None, audit, None, None)
    if result.error is not None:
        return result

    context = dict(question=question, grounded_entities=[e.model_dump() for e in grounded])
    if config.selection_policy in BASELINE_SELECTORS:
        selection = select_steps(pool, question, config.selection_policy, config.max_execution)
    elif experimental_selector is not None:
        selection = experimental_selector(deepcopy(pool), context, config.max_execution, config.selection_policy)
    else:
        raise ValueError("Research selector requires an experimental implementation")
    selected, reserves, actual = selection
    if (not 1 <= len(selected) <= config.max_execution or
            sorted(selected + reserves, key=lambda x: x["index"]) != pool):
        raise ValueError("Selector failed to partition the validated pool")
    rich = {"plan": [x["step"] for x in selected], "entities": context["grounded_entities"]}
    result.rich_plan = SCHEMAS[schema].model_validate(rich, strict=True)
    production_steps = [{k: v for k, v in step.items() if k in SubQuery.model_fields} for step in rich["plan"]]
    result.production_plan = QueryPlan.model_validate({"plan": production_steps, "entities": rich["entities"]}, strict=True)
    result.selected, result.reserves, result.actual_selector = selected, reserves, actual
    return result
