"""Stage 2A adapter: the frozen six-arm selector-retrieval manifest and its checkpoints.

Input formats are those of the reference runner ``cell_30_selector_retrieval.py``
(``prepare_selector_retrieval`` / ``run_selector_retrieval``), read without importing it:

* ``manifest``: ``arms``, ``question_ids``, ``campaign_id``, ``compiler``, ``budget``,
  ``plans`` (distinct routed ordered plans; ``id`` = plan ID, ``base_question_id``,
  ``question``), ``mapping`` (one row per arm/question naming its ``plan_id``) and
  ``tasks`` (compiled searches *per distinct plan*; ``question_id`` holds the plan ID).
* ``results``: checkpoint records ``{**task, **outcome, task_sha256, ...}`` (the runner's
  ``checkpoints/*.json`` or its ``results.json`` export), possibly partial. Every record must
  carry ``task_sha256`` equal to the runner's hash of its manifest task, and every task field
  it repeats (source, expression, limit, ...) must equal the manifest's.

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
# Fields the runner writes over the task (``{**task, **result}``); all other task fields are
# invariant and must be repeated unchanged in a checkpoint.
RESULT_FIELDS = frozenset({"records", "total", "error", "cache", "warnings", "translation", "raw_ids",
                           "original_search_id"})
# Selector-row fields the runner matched when it built each mapping.
SELECTOR_ROW_FIELDS = (("base_question_id", "base_question_id"), ("prompt_variant", "prompt"),
                       ("schema", "schema"), ("selector", "selector"))
_MISSING = object()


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


def _records_by_task(manifest: dict, results, *, require_task_hash: bool = True) -> dict:
    """Validate checkpoint records against their manifest tasks.

    ``require_task_hash=False`` is a compatibility mode for hashless legacy exports only;
    the invariant task fields are verified in both modes.
    """
    if results is None:
        return {}
    items = results.values() if isinstance(results, dict) else results
    tasks = {t["search_id"]: t for t in manifest["tasks"]}
    out, errors = {}, []
    for r in items:
        if not isinstance(r, dict):
            errors.append("checkpoint record is not an object")
            continue
        sid = r.get("search_id")
        if sid not in tasks:
            errors.append(f"checkpoint {sid!r} is not a task of this manifest")
            continue
        task = tasks[sid]
        if "task_sha256" not in r:
            if require_task_hash:
                errors.append(f"checkpoint {sid} has no task_sha256 (required for the reference runner format)")
                continue
        elif r["task_sha256"] != task_sha256(task):
            errors.append(f"checkpoint {sid} was recorded for a different task (task_sha256 mismatch)")
            continue
        changed = sorted(k for k, v in task.items() if k not in RESULT_FIELDS and r.get(k, _MISSING) != v)
        if changed:
            errors.append(f"checkpoint {sid} disagrees with its manifest task on {changed}")
            continue
        origin = r.get("original_search_id")
        if origin is not None and (origin not in tasks or execution_key(tasks[origin]) != execution_key(task)):
            errors.append(f"checkpoint {sid} names cache origin {origin!r}, which is not a task with the same request")
            continue
        if sid in out and out[sid] != r:
            errors.append(f"conflicting checkpoints for {sid}")
        out[sid] = r
    if errors:
        raise ContractError("; ".join(errors))
    return out


def _selector_rows(manifest: dict, plans: dict, selector_rows) -> dict:
    """Index the optional selector rows and bind each mapped row to the manifest's metadata."""
    rows, errors = {}, []
    for r in selector_rows:
        if r.get("id") in rows:
            errors.append(f"duplicate selector row ID {r.get('id')!r}")
        rows[r.get("id")] = r
    for m in manifest["mapping"]:
        row = rows.get(m.get("selector_row_id"))
        where = f"selector row {m.get('selector_row_id')} ({m['arm']}/{m['base_question_id']})"
        if row is None:
            errors.append(f"{where} not found")
            continue
        expected = [("campaign_id", manifest.get("campaign_id")),
                    *((field, m.get(name)) for field, name in SELECTOR_ROW_FIELDS),
                    ("question", plans[m["plan_id"]].get("question"))]
        wrong = [f"{field}={row.get(field)!r} (manifest {value!r})" for field, value in expected
                 if row.get(field) != value]
        if wrong:
            errors.append(f"{where} does not match the manifest: {', '.join(wrong)}")
        elif not row.get("call_id"):
            errors.append(f"{where} has no call_id")
    if errors:
        raise ContractError("; ".join(errors))
    return rows


def from_selector_retrieval(manifest: dict, results=None, *, selector_rows: Iterable[dict] | None = None,
                            require_task_hash: bool = True, judgments=(), known_positives=(),
                            concept_annotations=(), **options) -> MiningDataset:
    """Build a dataset with one configuration per arm and one logical search per arm and task.

    ``selector_rows`` (optional, the frozen ``selector_rows.json``) adds question-level
    generation IDs (campaign + planner ``call_id``) and arm-level generation groups;
    without them generation pairing is reported as not recorded rather than guessed.
    """
    plans, tasks = _validate(manifest)
    records = _records_by_task(manifest, results, require_task_hash=require_task_hash)
    rows_by_id = _selector_rows(manifest, plans, selector_rows) if selector_rows is not None else {}
    campaign = manifest.get("campaign_id")
    configs, generation = {}, {}
    for m in manifest["mapping"]:
        row = rows_by_id.get(m.get("selector_row_id"))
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
                cache=outcome["cache"], physical_id=outcome["physical_hint"] or t["search_id"],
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


def read_snapshot(folder, *, snapshot: str = "auto") -> tuple[dict, list[dict], str]:
    """Read ``manifest.json`` and the authoritative result records of a runner folder.

    Precedence: ``checkpoints/*.json`` are authoritative. The runner writes each checkpoint
    before it re-exports ``results.json`` (and moves replaced checkpoints to ``history/``,
    which is not read), so an interrupted run can leave a stale export.

    * ``snapshot="auto"`` (default): use the checkpoints when any exist, and reject a
      ``results.json`` that disagrees with them (a stale or edited export) instead of
      silently choosing one. With no checkpoints, use ``results.json`` (an export-only copy).
    * ``snapshot="checkpoints"``: use the checkpoints and ignore ``results.json``.

    Each checkpoint's file name must be the runner's hash of its task ``search_id``.
    Returns ``(manifest, records, source)`` where ``source`` names what was read.
    """
    if snapshot not in ("auto", "checkpoints"):
        raise ValueError("snapshot must be 'auto' or 'checkpoints'")
    folder = Path(folder)
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    paths = sorted((folder / "checkpoints").glob("*.json"))
    checkpoints, errors = [], []
    for path in paths:
        record = json.loads(path.read_text(encoding="utf-8"))
        sid = record.get("search_id") if isinstance(record, dict) else None
        if path.stem != task_sha256(sid):
            errors.append(f"checkpoint file {path.name} does not belong to task {sid!r}")
        checkpoints.append(record)
    export = folder / "results.json"
    exported = json.loads(export.read_text(encoding="utf-8")) if export.exists() else None
    if not paths:
        if snapshot == "checkpoints" or exported is None:
            return manifest, [], "none"
        return manifest, exported, "results.json"
    if snapshot == "auto" and exported is not None:
        by_id = {r.get("search_id"): r for r in checkpoints}
        stale = sorted(str(r.get("search_id")) for r in exported if by_id.get(r.get("search_id")) != r)
        if stale or len(exported) != len({r.get("search_id") for r in exported}):
            errors.append(f"results.json disagrees with the authoritative checkpoints for {stale or 'duplicate tasks'} "
                          "(stale or edited export); pass snapshot='checkpoints' to use the checkpoints only")
    if errors:
        raise ContractError("; ".join(errors))
    return manifest, checkpoints, "checkpoints"


def load_selector_retrieval(folder, *, selector_rows_path=None, snapshot: str = "auto", **options) -> MiningDataset:
    """Read a runner folder (see ``read_snapshot`` for the snapshot precedence)."""
    manifest, results, _ = read_snapshot(folder, snapshot=snapshot)
    rows = json.loads(Path(selector_rows_path).read_text(encoding="utf-8")) if selector_rows_path else None
    return from_selector_retrieval(manifest, results, selector_rows=rows, **options)
