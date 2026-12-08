"""Stage 2A adapter: the frozen six-arm selector-retrieval manifest and its checkpoints.

Input formats are those of the reference runner ``cell_30_selector_retrieval.py``
(``prepare_selector_retrieval`` / ``run_selector_retrieval``), read without importing it:

* ``manifest``: ``arms``, ``question_ids``, ``campaign_id``, ``compiler``, ``budget``,
  ``plans`` (distinct routed ordered plans; ``id`` = plan ID, ``base_question_id``,
  ``question``), ``mapping`` (one row per arm/question naming its ``plan_id``) and
  ``tasks`` (compiled searches *per distinct plan*; ``question_id`` holds the plan ID).
* ``results``: checkpoint records ``{**task, **outcome, task_sha256, ...}`` (the runner's
  ``results.json`` or ``checkpoints/*.json``), possibly partial.

Each physical task is attributed to every arm whose mapping names its plan (logical
search ``"<arm>|<task search_id>"``), with ``physical_id`` = task search ID so that
physical accounting counts it once. Questions are the true ``base_question_id``. Tasks
without a checkpoint are ``pending``. Nothing here performs a search.
"""
from __future__ import annotations

from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
from typing import Iterable

from .adapters import _paper, classify_outcome
from .coerce import to_int
from .contracts import (ContractError, ExperimentConfiguration, ResearchQuestion, SearchExecution,
                        SearchOccurrence)
from .dataset import MiningDataset

NOT_RUN_BY_DESIGN = {"no_budget": "no_budget", "no academic search tasks": "no_academic_search_tasks"}


def task_sha256(task: dict) -> str:
    """The runner's ``_retr_hash`` of a task (binds a checkpoint to its manifest task)."""
    return hashlib.sha256(json.dumps(task, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode()).hexdigest()


def execution_key(task: dict) -> tuple:
    """The runner's ``_retr_key``: identical request content (source, expression, limit)."""
    return task.get("source"), task.get("expression"), task.get("limit")


def _validate(manifest: dict) -> tuple[dict, dict]:
    errors = []
    plans = {p["id"]: p for p in manifest["plans"]}
    if len(plans) != len(manifest["plans"]):
        errors.append("duplicate plan IDs")
    expected = {(a, q) for a in manifest["arms"] for q in manifest["question_ids"]}
    seen = Counter((m["arm"], m["base_question_id"]) for m in manifest["mapping"])
    missing = sorted(expected - set(seen))
    if missing:
        errors.append(f"arm/question mappings missing: {missing}")
    if any(n > 1 for n in seen.values()) or set(seen) - expected:
        errors.append("duplicate or unexpected arm/question mappings")
    for m in manifest["mapping"]:
        plan = plans.get(m["plan_id"])
        if plan is None:
            errors.append(f"mapping {m['arm']}/{m['base_question_id']} names unknown plan {m['plan_id']}")
        elif plan["base_question_id"] != m["base_question_id"]:
            errors.append(f"plan {m['plan_id']} belongs to {plan['base_question_id']}, not {m['base_question_id']}")
    tasks = defaultdict(list)
    ids = Counter(t["search_id"] for t in manifest["tasks"])
    if any(n > 1 for n in ids.values()):
        errors.append("duplicate task search IDs")
    for t in manifest["tasks"]:
        if t["question_id"] not in plans:
            errors.append(f"task {t['search_id']} names unknown plan {t['question_id']}")
        tasks[t["question_id"]].append(t)
    unused = sorted(set(plans) - {m["plan_id"] for m in manifest["mapping"]})
    if unused:
        errors.append(f"plans not used by any mapping: {unused}")
    if errors:
        raise ContractError("; ".join(errors))
    return plans, tasks


def inventory(manifest: dict) -> dict:
    """Structural counts of a manifest: logical attribution vs. distinct plans and requests."""
    plans, tasks = _validate(manifest)
    by_plan_arms = defaultdict(list)
    for m in manifest["mapping"]:
        by_plan_arms[m["plan_id"]].append(f"{m['arm']}/{m['base_question_id']}")
    statuses = Counter(t["status"] for t in manifest["tasks"])
    ready = [t for t in manifest["tasks"] if t["status"] == "ready"]
    logical = [t for m in manifest["mapping"] for t in tasks[m["plan_id"]]]
    return dict(
        campaign_id=manifest.get("campaign_id"), compiler=manifest.get("compiler"), budget=manifest.get("budget"),
        configurations=len(manifest["arms"]), questions=len(manifest["question_ids"]),
        mappings=len(manifest["mapping"]), distinct_plans=len(plans), tasks=len(manifest["tasks"]),
        task_statuses=dict(sorted(statuses.items())), executable_tasks=len(ready),
        compilation_failures=statuses.get("formulation_error", 0),
        distinct_executable_search_keys=len({execution_key(t) for t in ready}),
        nominal_slots_distinct_plans=sum(t.get("limit", 0) for t in manifest["tasks"]),
        logical_searches=len(logical), logical_slots=sum(t.get("limit", 0) for t in logical),
        shared_plans={p: sorted(arms) for p, arms in sorted(by_plan_arms.items()) if len(arms) > 1},
        routing_changes=sum(len(m.get("routing_changes") or ()) for m in manifest["mapping"]))


def _records_by_task(manifest: dict, results) -> dict:
    if results is None:
        return {}
    items = results.values() if isinstance(results, dict) else results
    tasks = {t["search_id"]: t for t in manifest["tasks"]}
    out, errors = {}, []
    for r in items:
        sid = r.get("search_id")
        if sid not in tasks:
            errors.append(f"checkpoint {sid!r} is not a task of this manifest")
            continue
        if "task_sha256" in r and r["task_sha256"] != task_sha256(tasks[sid]):
            errors.append(f"checkpoint {sid} was recorded for a different task (task_sha256 mismatch)")
            continue
        if sid in out and out[sid] != r:
            errors.append(f"conflicting checkpoints for {sid}")
        out[sid] = r
    if errors:
        raise ContractError("; ".join(errors))
    return out


def from_selector_retrieval(manifest: dict, results=None, *, selector_rows: Iterable[dict] | None = None,
                            judgments=(), known_positives=(), concept_annotations=(), **options) -> MiningDataset:
    """Build a dataset with one configuration per arm and one logical search per arm and task.

    ``selector_rows`` (optional, the frozen ``selector_rows.json``) adds question-level
    generation IDs (campaign + planner ``call_id``) and arm-level generation groups;
    without them generation pairing is reported as not recorded rather than guessed.
    """
    plans, tasks = _validate(manifest)
    records = _records_by_task(manifest, results)
    rows_by_id = {r["id"]: r for r in (selector_rows or ())}
    campaign = manifest.get("campaign_id")
    configs, generation = {}, {}
    for m in manifest["mapping"]:
        row = rows_by_id.get(m.get("selector_row_id"))
        if selector_rows is not None and row is None:
            raise ContractError(f"selector row {m.get('selector_row_id')} not found")
        group = None
        if row is not None:
            generation[m["arm"], m["base_question_id"]] = f"{row['campaign_id']}|{row['call_id']}"
            group = (f"{row['campaign_id']}:{row['prompt_variant']}:{row.get('generation_schema')}:"
                     f"r{row.get('repetition')}" if row.get("schema_mode", "shared_projection") == "shared_projection"
                     else None)
        config = ExperimentConfiguration(
            m["arm"], label=f"{m['prompt']} / {m['schema']} / {m['selector']}", planner_prompt=m["prompt"],
            schema=m["schema"], selector=m["selector"], query_strategy=manifest.get("compiler"),
            screening=manifest.get("screening"), generation_group=group,
            attributes=dict(campaign_id=campaign, budget=manifest.get("budget"),
                            gate_mode=manifest.get("gate_mode"),
                            apply_source_policy=manifest.get("apply_source_policy")))
        if configs.setdefault(m["arm"], config) != config:
            raise ContractError(f"arm {m['arm']} has inconsistent settings across questions")
    searches, occurrences = [], []
    for m in sorted(manifest["mapping"], key=lambda m: (m["base_question_id"], m["arm"])):
        for t in tasks[m["plan_id"]]:
            sid = f"{m['arm']}|{t['search_id']}"
            limit = to_int(t.get("limit"), "limit")
            if t["status"] == "ready":
                outcome = classify_outcome(records.get(t["search_id"]), expression=t.get("expression"))
            elif t["status"] == "formulation_error":
                outcome = dict(status="compile_failed", kept=[], lost=0, cache=None, physical_hint=None,
                               error=t.get("error_type") or "formulation_error")
            elif t["status"] in NOT_RUN_BY_DESIGN:
                outcome = dict(status="not_executed", kept=[], lost=0, cache=None, physical_hint=None,
                               error=NOT_RUN_BY_DESIGN[t["status"]])
            else:
                raise ContractError(f"unknown task status {t['status']!r} for {t['search_id']}")
            searches.append(SearchExecution(
                search_id=sid, configuration_id=m["arm"], question_id=m["base_question_id"],
                source=t.get("source") or "none", status=outcome["status"], plan_id=m["plan_id"],
                query_id=f"{m['plan_id']}.{t['subquery']}" if t.get("subquery") is not None else None,
                expression=t.get("expression"), allocated_slots=limit,
                native_total=to_int((records.get(t["search_id"]) or {}).get("total"), "total"),
                order=to_int(t.get("subquery"), "subquery"), lost_records=outcome["lost"], error=outcome["error"],
                cache=outcome["cache"], physical_id=t["search_id"],
                generation_id=generation.get((m["arm"], m["base_question_id"])),
                execution_key=json.dumps(list(execution_key(t)), ensure_ascii=False)))
            for r in outcome["kept"]:
                occurrences.append(SearchOccurrence(sid, to_int(r.get("rank"), "rank", required=True),
                                                    _paper(t["source"], r)))
    questions = {}
    for p in plans.values():
        q = ResearchQuestion(p["base_question_id"], p.get("question"))
        if questions.setdefault(q.question_id, q) != q:
            raise ContractError(f"plans disagree on the text of question {q.question_id}")
    return MiningDataset(configs.values(), searches, occurrences, judgments, known_positives, questions.values(),
                         concept_annotations, **options)


def load_selector_retrieval(folder, *, selector_rows_path=None, **options) -> MiningDataset:
    """Read a runner folder: ``manifest.json`` plus ``results.json`` or ``checkpoints/*.json``."""
    folder = Path(folder)
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    if (folder / "results.json").exists():
        results = json.loads((folder / "results.json").read_text(encoding="utf-8"))
    else:
        results = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((folder / "checkpoints").glob("*.json"))]
    rows = json.loads(Path(selector_rows_path).read_text(encoding="utf-8")) if selector_rows_path else None
    return from_selector_retrieval(manifest, results, selector_rows=rows, **options)
