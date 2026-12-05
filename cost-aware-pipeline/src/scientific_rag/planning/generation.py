"""Prepare all logical requests offline. Gateway access requires an explicit live adapter."""
from dataclasses import dataclass
import json
import os
from typing import Any, Protocol

from langchain_core.messages import HumanMessage

from .configuration import PlannerConfig, Question, Schema
from .prompts import PROMPTS, instructions, sha256, validate_prompt
from .schemas import SCHEMAS


def digest(value: Any) -> str:
    return sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False))


@dataclass(frozen=True)
class Generation:
    question: Question
    prompt: str
    schema: Schema
    targets: tuple[Schema, ...]
    repetition: int
    rendered: str

    @property
    def id(self) -> str:
        return f"{self.question.id}.{self.prompt}.{self.schema}.r{self.repetition}"


def schedule(questions: list[Question], config: PlannerConfig) -> list[Generation]:
    if not questions or len({q.id for q in questions}) != len(questions) or any(not q.question.strip() for q in questions):
        raise ValueError("Expected nonblank questions with distinct IDs")
    shared = config.schema_mode == "shared_projection"
    schemas = ("s2",) if shared else config.schema_arms
    arms = [(name, sid) for name in config.planner_variants for sid in schemas]
    for name in config.planner_variants:
        validate_prompt(name, PROMPTS[name])
    formats = {sid: instructions(sid, config) for sid in schemas}
    result = []
    for index, question in enumerate(questions):
        for rep in range(1, config.repetitions + 1):
            for name, sid in (reversed(arms) if (index + rep - 1) % 2 else arms):
                rendered = PROMPTS[name].format(question=question.question, format_instructions=formats[sid])
                result.append(Generation(question, name, sid, config.schema_arms if shared else (sid,), rep, rendered))
    return result


def manifest(jobs: list[Generation], config: PlannerConfig, code_version: str) -> dict:
    if not code_version.strip() or code_version == "unknown":
        raise ValueError("Supply an identifiable source revision")
    return {
        "checkpoint_contract": "v3", "schema_version": 1, "selector_version": 1,
        "code_version": code_version, "settings": config.model_dump(mode="json"),
        "schema_hashes": {sid: digest(model.model_json_schema()) for sid, model in SCHEMAS.items()},
        "prompt_hashes": {name: sha256(PROMPTS[name]) for name in config.planner_variants},
        "generations": [{"id": j.id, "question_sha256": sha256(j.question.question),
                         "rendered_sha256": sha256(j.rendered), "schema": j.schema,
                         "targets": list(j.targets)} for j in jobs],
    }


@dataclass
class Reply:
    content: str | list | None
    attempts: list[dict]
    failure: dict | None = None
    reported_cost: float | None = None
    trace_complete: bool = True


class Provider(Protocol):
    async def __call__(self, job: Generation, config: PlannerConfig) -> Reply: ...


class GatewayProvider:
    """Use a dedicated research process with explicit single-provider environment settings."""
    def __init__(self, *, live: bool = False, gateway=None):
        if not live:
            raise ValueError("Live gateway is disabled")
        from .. import llm_gateway
        self.gateway = gateway or llm_gateway

    def preflight(self, config: PlannerConfig) -> None:
        gw = self.gateway
        if (gw.routing_mode() != "legacy" or gw.provider_order("orchestrator") != (config.provider,)
                or gw.model_for(config.provider, "orchestrator") != config.model
                or gw.provider_timeout_seconds(config.provider) != config.attempt_timeout
                or float(os.getenv("LLM_REQUEST_TIMEOUT_SECONDS", "90")) != config.gateway_timeout):
            raise ValueError("Research gateway route, model or timeout differs from manifest")
        gw.validate_max_output_tokens(config.max_output_tokens)

    async def __call__(self, job: Generation, config: PlannerConfig) -> Reply:
        from ..provider_failures import describe_provider_failure
        self.preflight(config)
        gw = self.gateway
        token = gw.begin_trace(capture_rate_limits=True)
        failure, content, cost = None, None, None
        try:
            message = await gw.ainvoke("orchestrator", 0, lambda model: model,
                                       [HumanMessage(content=job.rendered)], max_output_tokens=config.max_output_tokens)
            content = message.content
            usage = message.response_metadata.get("token_usage") or {}
            cost = usage.get("cost") if isinstance(usage, dict) else None
        except Exception as exc:
            failure = describe_provider_failure(exc, SCHEMAS[job.schema])
        finally:
            trace = gw.end_trace(token)
        fields = ("attempt_index", "provider", "model", "success", "skipped", "input_tokens", "output_tokens",
                  "status_code", "latency_ms")
        attempts = [{k: a.get(k) for k in fields} for a in trace]
        return Reply(content, attempts, failure, cost if type(cost) in (int, float) else None)
