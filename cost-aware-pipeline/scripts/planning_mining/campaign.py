"""Resumable opt-in research campaigns. The offline replay command needs no provider."""
import asyncio
from collections import defaultdict
from dataclasses import asdict, dataclass
import json
import math
import inspect
import os
import re
import time
from typing import Callable

from scientific_rag.planning.configuration import PlannerConfig, Question
from scientific_rag.planning.generation import Generation, Provider, Reply, digest, manifest, schedule
from scientific_rag.planning.planner import plan_from_raw
from scientific_rag.planning.prompts import sha256
from scientific_rag.planning.prompts import PROMPTS
from scientific_rag.provider_failures import PROVIDER_RATE_LIMIT, TRANSIENT_INFRASTRUCTURE_FAILURE, describe_provider_failure

from .checkpoints import CampaignStore
from .selection_v1 import coverage_select


@dataclass
class CampaignResult:
    rows: list[dict]
    status: str
    logical_calls: int
    recorded_gateway_attempts: int
    requests_without_complete_trace: int
    skipped_gateway_attempts: int = 0
    trace_records: int = 0
    unknown_charge_requests: int = 0


def projection(raw, job: Generation, sid, config):
    args = (raw, job.question.question, sid)
    result = plan_from_raw(*args, config, coverage_select)
    strict_config = config.model_copy(update={"validation_policy": "strict"})
    strict = plan_from_raw(*args, strict_config, coverage_select)
    return {
        **result.audit,
        "raw_parsed_plan": raw,
        "strict_replay_audit": strict.audit,
        "status": "validation_error" if result.error else "ok",
        "candidate_steps": result.candidate_pool,
        "selected_indices": [x["index"] for x in result.selected],
        "reserve_steps": result.reserves, "steps": len(result.selected), "actual_selector": result.actual_selector,
        "grounded_entities": [e.model_dump() for e in result.grounded_entities],
        "exploratory_entities": [e.model_dump() for e in result.exploratory_globals],
        "schema_response": result.rich_plan.model_dump() if result.rich_plan else None,
        "response": result.production_plan.model_dump() if result.production_plan else None,
        "strict_replay_ok": strict.production_plan is not None, "strict_replay_error": strict.error,
    }


def failure_status(failure):
    if failure["failure_class"] == PROVIDER_RATE_LIMIT or failure.get("provider_error_code") == "insufficient_quota":
        return "quota_pending"
    if failure["failure_class"] == TRANSIENT_INFRASTRUCTURE_FAILURE:
        return "transient_pending"
    return "provider_error"


def cached_reply(event):
    fields = Reply.__dataclass_fields__
    return private_record(Reply(**{key: event["reply"].get(key, field.default)
                                  for key, field in fields.items()}))


def evaluate(job, config, campaign_id, event):
    if event["kind"] == "started":
        return "in_flight", []
    reply = cached_reply(event)
    failure = reply["failure"]
    status = failure_status(failure) if failure else "ok"
    if not failure:
        content = reply["content"]
        try:
            if isinstance(content, list):
                content = "".join(block if isinstance(block, str) else block["text"] for block in content)
            # Accept a complete JSON document, optionally inside a Markdown code fence.
            match = re.fullmatch(r"\s*```(?:json)?\s*\n(.*?)\n?```\s*", content or "", re.DOTALL)
            raw = json.loads(match.group(1) if match else content)
            json.dumps(raw, allow_nan=False)
        except (ValueError, TypeError, KeyError):
            status = "parser_error"
    rows = []
    for sid in job.targets:
        view = projection(raw, job, sid, config) if status == "ok" else {"status": status, "failure": failure}
        rows.append({
            "id": f"{job.question.id}.{job.prompt}__{sid}.r{job.repetition}",
            "call_id": job.id, "base_question_id": job.question.id, "schema": sid,
            "campaign_id": campaign_id, "variant": f"{job.prompt}__{sid}", "question": job.question.question,
            "provider": config.provider, "model": config.model, "provenance": "research_campaign_v3",
            "generation_schema": job.schema, "schema_mode": config.schema_mode,
            "prompt_variant": job.prompt, "repetition": job.repetition,
            "prompt_sha256": sha256(PROMPTS[job.prompt]), "seconds": event.get("seconds"),
            "selection_policy": config.selection_policy, **view,
        })
    return ("ok" if any(r["status"] == "ok" for r in rows) else rows[0]["status"]), rows


def contains_credential(text: str) -> bool:
    keys = [v for k, v in os.environ.items() if v and k.endswith(("_API_KEY", "_ACCESS_TOKEN"))]
    return any(key in text for key in keys) or bool(re.search(
        r"(?:Bearer\s+[\w.-]{12,}|(?:sk-|gsk_)[\w-]{16,})", text, re.IGNORECASE))


def private_record(reply: Reply) -> dict:
    record = asdict(reply)
    serialized = json.dumps(record, ensure_ascii=False, default=lambda obj: type(obj).__name__)
    if contains_credential(serialized):
        record.update(content=None, attempts=[], reported_cost=None, trace_complete=False,
                      content_sha256=sha256(serialized),
                      failure={"failure_class": "credential_quarantine"})
    fields = {"attempt_index", "provider", "model", "success", "skipped", "input_tokens",
              "output_tokens", "status_code", "latency_ms"}
    attempts = record["attempts"]
    if not isinstance(attempts, list) or any(not isinstance(a, dict) for a in attempts):
        record["attempts"] = []
        record["trace_complete"] = False
    else:
        record["attempts"] = [{k: v for k, v in a.items() if k in fields} for a in attempts]
        for attempt in record["attempts"]:
            for key, value in list(attempt.items()):
                if key in {"provider", "model"}:
                    valid = isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9._/-]{1,160}", value)
                elif key in {"success", "skipped"}:
                    valid = type(value) is bool
                else:
                    valid = value is None or (type(value) in (int, float) and math.isfinite(value) and value >= 0)
                if not valid:
                    attempt[key] = None
                    record["trace_complete"] = False
    if record["failure"] is not None:
        failure = record["failure"]
        if not isinstance(failure, dict) or not isinstance(failure.get("failure_class"), str):
            record["failure"] = {"failure_class": "adapter_error"}
        else:
            record["failure"] = {k: v for k, v in failure.items()
                                 if k in {"failure_class", "http_status", "provider_error_code",
                                          "provider_error_type", "transmission"}}
    cost = record["reported_cost"]
    if type(cost) not in (int, float) or not math.isfinite(cost) or cost < 0:
        record["reported_cost"] = None
    record["trace_complete"] = record["trace_complete"] is True
    return safe_json(record)


def safe_json(value):
    """Keep JSON-safe private evidence. Nonfinite measurements remain unknown."""
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {str(k): safe_json(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [safe_json(v) for v in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return {"unsupported_type": type(value).__name__}


async def run_campaign(store: CampaignStore, questions: list[Question], config: PlannerConfig,
                       code_version: str, *, provider: Provider | None = None, live: bool = False,
                       retry_ids: frozenset[str] = frozenset(), deadline: float | None = None,
                       clock: Callable[[], float] = time.monotonic,
                       on_event: Callable[[dict], None] | None = None) -> CampaignResult:
    jobs = schedule(questions, config)
    settings = manifest(jobs, config, code_version)
    if contains_credential(json.dumps(settings)) or any(contains_credential(q.question) for q in questions):
        raise ValueError("Credential in campaign input")
    if retry_ids - {j.id for j in jobs}:
        raise ValueError("Unknown retry ID")
    if live and (provider is None or not config.max_logical_calls):
        raise ValueError("Live mode requires a provider and a positive absolute call budget")

    with store.locked():
        events = store.load(settings)
        campaign_id = store.campaign_id
        history = defaultdict(list)
        for event in events:
            history[event["call_id"]].append(event)
        logical = sum(e["kind"] == "started" for e in events)
        reason = None
        rows = []
        for job in jobs:
            prior = history[job.id]
            status, views = evaluate(job, config, campaign_id, prior[-1]) if prior else ("pending", [])
            n = sum(e["kind"] == "started" for e in prior)
            if prior and status != "ok" and job.id not in retry_ids:
                if status in ("in_flight", "quota_pending", "transient_pending"):
                    reason = reason or status
            eligible = not prior or (status != "ok" and job.id in retry_ids)
            if live and eligible and reason is None:
                remaining = config.gateway_timeout if deadline is None else min(config.gateway_timeout, deadline - clock())
                if logical >= config.max_logical_calls:
                    reason = "budget_exhausted"
                elif n >= config.max_attempts_per_call:
                    reason = "attempt_limit"
                elif remaining <= 0:
                    reason = "deadline"
                else:
                    if inspect.getattr_static(provider, "preflight", None) is not None:
                        preflight_result = provider.preflight(config)
                        if inspect.isawaitable(preflight_result):
                            await preflight_result
                    common = {"call_id": job.id, "attempt": n + 1, "request": logical + 1}
                    events.append({**common, "kind": "started", "charge_status": "unknown"})
                    store.save(settings, events)
                    logical += 1
                    started_at = clock()
                    if on_event:
                        on_event({"kind": "started", "request": logical, "attempt": n + 1})
                    try:
                        reply = await asyncio.wait_for(provider(job, config), timeout=remaining)
                    except Exception as exc:
                        reply = Reply(None, [], describe_provider_failure(exc), trace_complete=False)
                    record = private_record(reply)
                    event = {**common, "kind": "finished", "reply": record,
                             "seconds": safe_json(max(0, clock() - started_at)),
                             "charge_status": "unknown" if record["reported_cost"] is None else "provider_reported"}
                    events.append(event)
                    store.save(settings, events)  # Durable raw response before parsing or projection.
                    if on_event:
                        on_event({"kind": "finished", "request": logical, "attempt": n + 1,
                                  "gateway_attempts": sum(not a.get("skipped", False) for a in record["attempts"]),
                                  "charge_status": event["charge_status"]})
                    status, views = evaluate(job, config, campaign_id, event)
                    if status in ("quota_pending", "transient_pending"):
                        reason = status
            rows.extend(views)
        store.export(rows)
        expected_rows = sum(len(j.targets) for j in jobs)
        if reason is None:
            if len(rows) < expected_rows:
                reason = "pending"
            elif any(row["status"] != "ok" for row in rows):
                reason = "completed_with_errors"
            else:
                reason = "complete"
        replies = [cached_reply(e) for e in events if e["kind"] == "finished"]
        traces = [a for reply in replies for a in reply["attempts"]]
        skipped = sum(bool(a.get("skipped", False)) for a in traces)
        attempts = len(traces) - skipped
        missing_traces = logical - sum(reply["trace_complete"] for reply in replies)
        unknown = logical - sum(reply["reported_cost"] is not None for reply in replies)
        return CampaignResult(rows, reason, logical, attempts, missing_traces, skipped, len(traces), unknown)
