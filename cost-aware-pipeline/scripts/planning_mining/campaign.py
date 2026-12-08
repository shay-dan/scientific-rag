"""Resumable opt-in research campaigns. The offline replay command needs no provider."""
import asyncio
from collections import defaultdict
from dataclasses import dataclass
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
    if not isinstance(event.get("reply"), dict):
        return private_record(None)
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
            raw = parse_content(content)
        except (ValueError, TypeError, KeyError, RecursionError, UnicodeError):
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


def parse_content(content):
    if isinstance(content, list):
        texts = []
        for block in content:
            if isinstance(block, str):
                texts.append(block)
            elif isinstance(block, dict):
                kind = block.get("type")
                if kind in {"reasoning", "thinking", "redacted_thinking"}:
                    continue
                if kind is not None and kind != "text":
                    raise ValueError("Unsupported content block")
                if not isinstance(block.get("text"), str):
                    raise ValueError("Malformed text block")
                texts.append(block["text"])
            else:
                raise ValueError("Unsupported content block")
        content = "".join(texts)
    if not isinstance(content, str):
        raise ValueError("Expected text content")
    match = re.fullmatch(r"\s*```(?:json)?\s*\n(.*?)\n?```\s*", content, re.DOTALL)
    raw = json.loads(match.group(1) if match else content)
    pending = [(raw, 0)]
    while pending:
        value, depth = pending.pop()
        if depth > 64:
            raise ValueError("JSON nesting limit")
        if isinstance(value, str):
            value.encode("utf-8")
        elif isinstance(value, dict):
            pending.extend((v, depth + 1) for pair in value.items() for v in pair)
        elif isinstance(value, list):
            pending.extend((v, depth + 1) for v in value)
    json.dumps(raw, allow_nan=False)
    return raw


def credential_in_values(value):
    """Scan raw strings and JSON string tokens, even in malformed/deep documents."""
    if isinstance(value, str):
        if contains_credential(value):
            return True
        for token in re.finditer(r'"(?:[^"\\]|\\.)*"', value):
            try:
                if contains_credential(json.loads(token.group())):
                    return True
            except ValueError:
                pass
        return False
    if isinstance(value, dict):
        return any(credential_in_values(v) for pair in value.items() for v in pair)
    if isinstance(value, list):
        return any(credential_in_values(v) for v in value)
    return False


def integer_measurement(value):
    return type(value) is int and 0 <= value <= 2**63 - 1


def attempt_measurement(key, value):
    if value is None:
        return True
    if key in {"attempt_index", "input_tokens", "output_tokens"}:
        return integer_measurement(value)
    if key == "status_code":
        return type(value) is int and 100 <= value <= 599
    if key == "latency_ms":
        return measurement(value) and value <= 86400000
    return False


def measurement(value):
    return ((type(value) is int and 0 <= value <= 2**63 - 1)
            or (type(value) is float and math.isfinite(value) and value >= 0))


def private_record(reply: Reply) -> dict:
    if not isinstance(reply, Reply):
        reply = Reply(None, [], {"failure_class": "adapter_error"}, trace_complete=False)
    record = safe_json({key: getattr(reply, key) for key in Reply.__dataclass_fields__})
    serialized = json.dumps(record, ensure_ascii=True)
    credential = credential_in_values(record)
    if isinstance(record["content"], list):
        # Scan reconstructable text even when the combined JSON cannot be parsed.
        text = "".join(block if isinstance(block, str) else block.get("text", "")
                       for block in record["content"]
                       if isinstance(block, str) or
                       (isinstance(block, dict) and isinstance(block.get("text"), str)))
        credential = credential or credential_in_values(text)
    try:
        credential = credential or credential_in_values(parse_content(record["content"]))
    except (ValueError, TypeError, KeyError, RecursionError, UnicodeError):
        pass  # Malformed evidence is retained safely; evaluation classifies it.
    if credential:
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
        if not record["attempts"]:
            record["trace_complete"] = False
        for attempt in record["attempts"]:
            if type(attempt.get("skipped")) is not bool:
                record["trace_complete"] = False
            for key, value in list(attempt.items()):
                if key in {"provider", "model"}:
                    valid = isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9._/-]{1,160}", value)
                elif key in {"success", "skipped"}:
                    valid = type(value) is bool
                else:
                    valid = attempt_measurement(key, value)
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
    if not measurement(cost):
        record["reported_cost"] = None
    record["trace_complete"] = record["trace_complete"] is True
    return safe_json(record)


def safe_json(value, depth=0, _active=None, _budget=None):
    """Keep JSON-safe private evidence. Nonfinite measurements remain unknown."""
    if _active is None:
        _active, _budget = set(), [0, 0]
    _budget[0] += 1
    if _budget[0] > 10000 or _budget[1] > 1000000:
        return {"unsupported_type": "size_limit"}
    if depth > 64:
        return {"unsupported_type": "nesting_limit"}
    if isinstance(value, str):
        result = value.encode("utf-8", "backslashreplace").decode("utf-8")
        _budget[1] += len(result)
        return result[:max(0, 1000000 - (_budget[1] - len(result)))]
    if type(value) is int and value.bit_length() > 4096:
        return {"unsupported_type": "oversize_integer"}
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, (dict, tuple, list)):
        if id(value) in _active:
            return {"unsupported_type": "cycle"}
        _active.add(id(value))
        try:
            if isinstance(value, dict):
                return {str(safe_json(k, depth + 1, _active, _budget)): safe_json(v, depth + 1, _active, _budget) for k, v in value.items() if _budget[0] <= 10000}
            return [safe_json(v, depth + 1, _active, _budget) for v in value if _budget[0] <= 10000]
        finally:
            _active.remove(id(value))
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
    if credential_in_values(settings) or any(contains_credential(q.question) for q in questions):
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
                            try:
                                await asyncio.wait_for(preflight_result, timeout=remaining)
                            except asyncio.TimeoutError:
                                reason = "deadline"
                                rows.extend(views)
                                continue
                    remaining = config.gateway_timeout if deadline is None else min(config.gateway_timeout, deadline - clock())
                    if remaining <= 0:
                        reason = "deadline"
                        rows.extend(views)
                        continue
                    common = {"call_id": job.id, "attempt": n + 1, "request": logical + 1}
                    events.append({**common, "kind": "started", "charge_status": "unknown"})
                    store.save(settings, events)
                    logical += 1
                    started_at = clock()
                    if on_event:
                        on_event({"kind": "started", "request": logical, "attempt": n + 1})
                    remaining = config.gateway_timeout if deadline is None else min(config.gateway_timeout, deadline - clock())
                    if remaining <= 0:
                        event = {**common, "kind": "finished", "reply": private_record(Reply(
                            None, [], {"failure_class": "deadline_before_invocation"}, trace_complete=False)),
                            "seconds": safe_json(max(0, clock() - started_at)),
                            "charge_status": "not_transmitted"}
                        events.append(event)
                        store.save(settings, events)
                        reason = "deadline"
                        status, views = evaluate(job, config, campaign_id, event)
                        rows.extend(views)
                        continue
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
                                  "gateway_attempts": sum(a.get("skipped") is False for a in record["attempts"]),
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
        skipped = sum(a.get("skipped") is True for a in traces)
        attempts = sum(a.get("skipped") is False for a in traces)
        missing_traces = logical - sum(reply["trace_complete"] for reply in replies)
        unknown = logical - sum(e.get("charge_status") == "not_transmitted" or
                                cached_reply(e)["reported_cost"] is not None
                                for e in events if e["kind"] == "finished")
        return CampaignResult(rows, reason, logical, attempts, missing_traces, skipped, len(traces), unknown)
