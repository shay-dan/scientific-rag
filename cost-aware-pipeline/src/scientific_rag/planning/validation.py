"""Validate the projected schema and recover only complete, representable components."""
import copy
from typing import Any

from pydantic import ValidationError

from ..domain import QuestionEntity, QueryPlan
from .configuration import Schema, ValidationPolicy
from .contracts import Candidate
from .schemas import LocalExploratoryEntity, SCHEMAS, STEP_SCHEMAS


def _errors(exc):
    return exc.errors(include_url=False, include_context=False)


def validate_research_plan(result: Any, max_steps: int, policy: ValidationPolicy, schema_id: Schema = "s0",
                           question: str = "", *, max_execution_steps: int = 4) -> tuple[list[Candidate] | None, dict]:
    """Returns (validated candidate pool, audit). Never calls a model."""
    if not 1 <= max_execution_steps <= max_steps <= 12:
        raise ValueError("Invalid schema v1 caps")
    if policy not in {"strict", "salvage_valid_steps", "salvage_valid_components"}:
        raise ValueError(f"Unknown policy: {policy}")
    model = SCHEMAS[schema_id]
    step_model = STEP_SCHEMAS[schema_id]
    audit = {"validation_policy": policy, "schema": schema_id,
             "raw_step_count": None, "valid_step_count": 0,
             "invalid_steps": [], "invalid_entities": [], "invalid_local_entities": [],
             "invalid_grounded_entities": [], "schema_recovered": False,
             "original_validation_error": None, "strict_valid": False,
             "over_candidate_budget": False, "over_execution_budget": False,
             "candidate_overflow": [], "valid_entities": []}
    try:
        strict = model.model_validate(result)
        audit["strict_valid"] = True
    except ValidationError as exc:
        strict = None
        audit["original_validation_error"] = str(exc)
        audit["strict_errors"] = _errors(exc)
    def fail(message):
        audit["error"] = message
        return None, audit
    if not isinstance(result, dict) or not isinstance(result.get("plan"), list):
        return fail("Expected a JSON object with a plan list")
    audit["raw_step_count"] = len(result["plan"])
    audit["over_candidate_budget"] = len(result["plan"]) > max_steps
    audit["over_execution_budget"] = len(result["plan"]) > max_execution_steps
    if strict is None and policy == "strict":
        return fail(audit["original_validation_error"])
    valid = []
    for i, raw in enumerate(result["plan"]):
        item = copy.deepcopy(raw)
        # Recover malformed nested exploratory records without inventing roles.
        if policy == "salvage_valid_components" and schema_id != "s0" and isinstance(item, dict) and isinstance(item.get("exploratory_entities"), list):
            kept = []
            for j, entity in enumerate(item["exploratory_entities"]):
                try:
                    kept.append(LocalExploratoryEntity.model_validate(entity).model_dump())
                except ValidationError as exc:
                    audit["invalid_local_entities"].append({"step_index": i, "index": j, "raw": entity, "errors": _errors(exc)})
            item["exploratory_entities"] = kept
        try:
            step = step_model.model_validate(item)
            if not step.query.strip():
                raise ValueError("Blank search query")
            valid.append({"index": i, "step": step.model_dump()})
        except (ValidationError, ValueError) as exc:
            audit["invalid_steps"].append({"index": i, "raw_step": raw, "errors": _errors(exc) if isinstance(exc, ValidationError) else str(exc)})
    audit["valid_step_count"] = len(valid)
    if policy == "strict" and audit["invalid_steps"]:
        return fail("Strict policy: invalid or blank search step")
    if not valid:
        return fail("No valid research steps remain; no internal-knowledge fallback")
    # In step-only recovery, preserve the original entity contract.
    raw_entities = result.get("entities", [])
    if policy == "salvage_valid_components":
        entities = []
        if not isinstance(raw_entities, list):
            audit["invalid_entities"].append({"index": None, "raw": raw_entities, "errors": "Expected entity list"})
            raw_entities = []
        for i, item in enumerate(raw_entities):
            try:
                entities.append(QuestionEntity.model_validate(item).model_dump())
            except ValidationError as exc:
                record = {"index": i, "raw": item, "errors": _errors(exc)}
                audit["invalid_entities"].append(record)
                if isinstance(item, dict) and isinstance(item.get("text"), str) and item["text"] and item["text"] in question:
                    audit["invalid_grounded_entities"].append(record)
    else:
        try:
            # Check entities, including the production max-length constraint.
            entities = [e.model_dump() for e in QueryPlan.model_validate({"plan": [], "entities": raw_entities}).entities]
        except ValidationError as exc:
            audit["entity_validation_error"] = _errors(exc)
            return fail(str(exc))
    audit["valid_entities"] = entities
    audit["candidate_overflow"] = valid[max_steps:]
    pool = valid[:max_steps]
    audit["candidate_count"] = len(pool)
    audit["schema_recovered"] = strict is None or bool(audit["invalid_steps"] or audit["invalid_entities"] or audit["invalid_local_entities"])
    return pool, audit
