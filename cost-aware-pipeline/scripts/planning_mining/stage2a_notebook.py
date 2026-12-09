"""Thin, opt-in Stage 2A notebook interface around the frozen reference runner.

The handoff is external and immutable. All generated material belongs in an output
directory outside the checkout. Importing this module never opens a network client.
"""
from __future__ import annotations

import argparse
import hashlib
from importlib.metadata import distributions
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import time
import uuid

from scripts.mining_evaluation import MiningEvaluation
from scripts.mining_evaluation.selector_retrieval import (execution_key, inventory, load_selector_retrieval,
                                                         read_snapshot, task_sha256)
from scripts.planning_mining.checkpoints import atomic_json
from scripts.planning_mining.replay import run as replay_planning, verify_inputs
from scripts.planning_mining.stage2a_reference import build_frozen_manifest


EXPECTED = {
    "configurations": 6, "questions": 3, "mappings": 18, "distinct_plans": 17,
    "tasks": 66, "executable_tasks": 65, "compilation_failures": 1,
    "distinct_executable_search_keys": 40, "nominal_slots_distinct_plans": 340,
    "logical_slots": 360,
}


def default_output() -> Path:
    return Path.home() / "ScientificRAG-Stage2A"


def _source_root() -> Path:
    app_root = Path(__file__).resolve().parents[2]
    return app_root.parent if app_root.name == "cost-aware-pipeline" else app_root


def _git_output(*args: str) -> str | None:
    try:
        return subprocess.check_output(["git", "-C", str(_source_root()), *args],
                                       text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def environment_provenance(manifest_path: Path) -> dict:
    """Record the actual source and runtime, with explicit container Git fallback."""
    revision = _git_output("rev-parse", "HEAD") or os.environ.get("STAGE2A_SOURCE_REVISION")
    dirty_text = _git_output("status", "--porcelain", "--untracked-files=all")
    if dirty_text is None:
        dirty_env = os.environ.get("STAGE2A_SOURCE_DIRTY")
        dirty = None if dirty_env is None else dirty_env.lower() == "true"
    else:
        dirty = bool(dirty_text)
    if not revision or not re.fullmatch(r"[0-9a-f]{40}", revision) or dirty is None:
        raise ValueError("Exact source revision and dirty status required; set STAGE2A_SOURCE_REVISION "
                         "and STAGE2A_SOURCE_DIRTY=true/false when Git is unavailable")
    dependencies = {name: d.version for d in distributions()
                    if (name := d.metadata.get("Name"))}
    return dict(source_revision=revision, source_dirty=dirty,
                python_version=platform.python_version(),
                dependencies=dict(sorted(dependencies.items(), key=lambda x: x[0].lower())),
                manifest_sha256=hashlib.sha256(manifest_path.read_bytes()).hexdigest())


def prepare(handoff: Path, output: Path | None = None):
    """Verify every historical byte, replay planning, and build the frozen manifest."""
    handoff = Path(handoff).resolve()
    output = (Path(output) if output is not None else default_output()).resolve()
    if output == handoff or output.is_relative_to(handoff) or output.is_relative_to(_source_root()):
        raise ValueError("Choose an output directory outside the handoff and source checkout")
    verified = verify_inputs(handoff)
    replay = replay_planning(handoff)
    manifest, namespace, printed = build_frozen_manifest(handoff, output)
    counts = inventory(manifest)
    # This is a design acceptance gate, not a retrieval-quality result.
    for key, value in EXPECTED.items():
        if counts.get(key) != value:
            raise ValueError(f"Frozen manifest changed: {key}={counts.get(key)!r}, expected {value}")
    run_id = namespace["_retr_hash"](manifest)[:20]
    folder = output / "selector_retrieval" / run_id
    provenance_path = folder / "provenance.json"
    provenance = environment_provenance(folder / "manifest.json")
    if provenance_path.exists():
        initial = json.loads(provenance_path.read_text(encoding="utf-8"))
        if initial["manifest_sha256"] != provenance["manifest_sha256"]:
            raise ValueError("Manifest checksum changed; refuse resume")
        if initial != provenance:
            revision_key = hashlib.sha256(json.dumps(provenance, sort_keys=True).encode()).hexdigest()
            history_dir = folder / "resume-provenance"
            history_dir.mkdir(exist_ok=True)
            atomic_json(history_dir / f"{revision_key}.json", provenance)
    else:
        atomic_json(provenance_path, provenance)
        initial = provenance
    return dict(verified_files=verified, planning_replay=replay, inventory=counts,
                manifest=manifest, folder=folder, runner=namespace, preparation_log=printed,
                provenance=initial, current_provenance=provenance)


def preflight(prepared):
    """Inspect pending checkpoints without making academic requests."""
    manifest, checkpoints, source = read_snapshot(prepared["folder"], snapshot="checkpoints")
    if manifest != prepared["manifest"]:
        raise ValueError("Manifest changed since preparation")
    return dict(inventory=inventory(manifest), checkpoint_count=len(checkpoints),
                pending=len(manifest["tasks"]) - len(checkpoints), snapshot=source)


def mine(prepared, *, owner_authorized: bool = False, max_new_searches: int | None = None,
         contact: str | None = None):
    """Run at most the explicitly authorized number of new native search tasks.

    The frozen runner can issue multiple HTTP requests per task (including retries),
    so max_new_searches is a task limit, not a request or cost ceiling.
    """
    if not owner_authorized:
        raise PermissionError("Live academic mining requires explicit owner authorization")
    if max_new_searches is None or not 1 <= max_new_searches <= 40:
        raise ValueError("Set a positive max_new_searches of at most 40")
    if not contact or "@" not in contact:
        raise ValueError("Set a valid Entrez contact email before noninteractive mining")
    return prepared["runner"]["run_selector_retrieval"](
        prepared["manifest"], prepared["folder"], execute=True,
        retry_failed=False, max_new_searches=max_new_searches, contact=contact)


def mine_selected(prepared, search_ids: list[str], *, owner_authorized: bool = False,
                  contact: str | None = None, run_ids: list[str] | None = None):
    """Run a fixed <=5-key pilot through RawRun with the frozen checkpoint contract.

    Selection changes execution order only; it never edits the frozen manifest.
    The persisted allowlist makes a resumed pilot unable to add a sixth key.
    """
    if not owner_authorized:
        raise PermissionError("Live academic mining requires explicit owner authorization")
    tasks = {t["search_id"]: t for t in prepared["manifest"]["tasks"]}
    if not 1 <= len(search_ids) <= 5 or len(set(search_ids)) != len(search_ids):
        raise ValueError("Choose one to five distinct search IDs")
    if any(sid not in tasks or tasks[sid]["status"] != "ready" for sid in search_ids):
        raise ValueError("Pilot IDs must name executable frozen tasks")
    if len({execution_key(tasks[sid]) for sid in search_ids}) != len(search_ids):
        raise ValueError("Pilot IDs must name distinct physical search keys")
    active_ids = run_ids if run_ids is not None else search_ids
    if not active_ids or len(set(active_ids)) != len(active_ids) or not set(active_ids) <= set(search_ids):
        raise ValueError("This run must select a nonempty subset of the fixed pilot allowlist")
    folder = prepared["folder"]
    allowlist = folder / "pilot-allowlist.json"
    allowed = dict(search_ids=search_ids,
                   task_sha256=[task_sha256(tasks[sid]) for sid in search_ids],
                   manifest_sha256=prepared["provenance"]["manifest_sha256"])
    if allowlist.exists():
        if json.loads(allowlist.read_text(encoding="utf-8")) != allowed:
            raise ValueError("Pilot allowlist changed; refuse additional search keys")
    else:
        atomic_json(allowlist, allowed)
    manifest, existing, _ = read_snapshot(folder, snapshot="checkpoints")
    if manifest != prepared["manifest"]:
        raise ValueError("Manifest changed since preparation")
    by_id = {r["search_id"]: r for r in existing}
    pilot_keys = {execution_key(tasks[sid]) for sid in search_ids}
    if any(execution_key(tasks[sid]) not in pilot_keys for sid, r in by_id.items()
           if r.get("cache") == "miss"):
        raise ValueError("Existing physical searches exceed this pilot allowlist")
    from scripts.planning_mining.raw import RawRun, EUTILS

    pending = [tasks[sid] for sid in active_ids if sid not in by_id]
    if not pending:
        return dict(new_retrieve_invocations=0, checkpoint_count=len(by_id))
    if any(t["source"] == "pubmed" for t in pending) and (not contact or "@" not in contact):
        raise ValueError("Set a valid Entrez contact email before PubMed mining")
    native = folder / "native" / uuid.uuid4().hex
    runner = RawRun(native)
    original_get = runner.session.get

    def get_with_contact(url, **kwargs):
        if url.startswith(EUTILS):
            kwargs["params"] = {**kwargs.get("params", {}), "email": contact}
        return original_get(url, **kwargs)

    runner.session.get = get_with_contact
    count = 0
    (folder / "checkpoints").mkdir(exist_ok=True)
    try:
        for task in pending:
            start = time.monotonic()
            result = runner.retrieve(task)
            record = {**task, **result, "task_sha256": task_sha256(task),
                      "seconds": time.monotonic() - start,
                      "native_directory": str(native.relative_to(folder)),
                      "attempt_id": runner.run_id}
            checkpoint = prepared["runner"]["_retr_checkpoint"](folder, task)
            atomic_json(checkpoint, record)
            count += 1
    finally:
        runner.session.close()
    # Do not write results.json here: checkpoint files remain the authoritative snapshot.
    return dict(new_retrieve_invocations=count,
                checkpoint_count=preflight(prepared)["checkpoint_count"])


def evaluation(prepared, handoff: Path):
    selector_rows = Path(handoff) / "evidence" / "selector_rows.json"
    return MiningEvaluation(load_selector_retrieval(
        prepared["folder"], selector_rows_path=selector_rows, snapshot="checkpoints",
        label_policy="gold_only"))


HUMAN_GOLD_CONFIRMATION = "I confirm independently reviewed human labels"


def import_human_annotations(ev: MiningEvaluation, annotations: Path, private_key: Path,
                             *, confirmation: str = "") -> MiningEvaluation:
    if confirmation != HUMAN_GOLD_CONFIRMATION:
        raise PermissionError("Explicit confirmation of independently reviewed human labels required")
    key = json.loads(Path(private_key).read_text(encoding="utf-8"))
    return ev.with_annotations(annotations, key, assessor_kind="human", reviewed=True)


def inspection_frames(prepared, ev: MiningEvaluation):
    """Small DataFrames for notebook inspection; no requests or judgments."""
    import pandas as pd

    plans = {p["id"]: p for p in prepared["manifest"]["plans"]}
    planned = []
    for mapping in prepared["manifest"]["mapping"]:
        plan = plans[mapping["plan_id"]]
        for n, step in enumerate(plan["response"]["plan"], 1):
            planned.append(dict(arm=mapping["arm"], question_id=mapping["base_question_id"],
                                plan_id=plan["id"], step=n, subquery=step["query"],
                                source_type=step["source_type"],
                                external_sources=step.get("external_sources", [])))
    compiled = []
    for task in prepared["manifest"]["tasks"]:
        compiled.append({k: task.get(k) for k in ("base_question_id", "question_id", "search_id",
                                                  "subquery_text", "source", "expression", "limit",
                                                  "status", "error_type")})
    return dict(planned=pd.DataFrame(planned), compiled=pd.DataFrame(compiled),
                outcomes=ev.searches(frame=True), metrics=ev.summary(frame=True))


def export(prepared, ev: MiningEvaluation, directory: Path):
    """Export evaluated tables plus a small provenance file; raw artifacts stay private."""
    directory = Path(directory).resolve()
    if directory.is_relative_to(_source_root()):
        raise ValueError("Export outside the source checkout")
    files = ev.export(directory)
    provenance = dict(**prepared["provenance"],
                      current_runtime=prepared["current_provenance"],
                      inventory=inventory(prepared["manifest"]),
                      planning_replay=prepared["planning_replay"],
                      checkpoint_count=preflight(prepared)["checkpoint_count"],
                      judgments=ev.reports()["judgments"])
    path = directory / "provenance.json"
    path.write_text(json.dumps(provenance, indent=2), encoding="utf-8")
    files["provenance.json"] = str(path)
    return files


def main() -> None:
    parser = argparse.ArgumentParser(description="Frozen Stage 2A planning and bounded mining")
    parser.add_argument("handoff", type=Path)
    parser.add_argument("--output", type=Path, default=default_output())
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--owner-authorized", action="store_true")
    parser.add_argument("--max-new-searches", type=int)
    parser.add_argument("--pilot-search-id", action="append", default=[])
    parser.add_argument("--pilot-run-id", action="append", default=[])
    args = parser.parse_args()
    prepared = prepare(args.handoff, args.output)
    print(json.dumps(dict(verified_files=prepared["verified_files"],
                          planning_replay=prepared["planning_replay"],
                          preflight=preflight(prepared),
                          source_revision=prepared["current_provenance"]["source_revision"]), indent=2))
    if args.live:
        if args.pilot_search_id:
            print(json.dumps(mine_selected(prepared, args.pilot_search_id,
                                           owner_authorized=args.owner_authorized,
                                           contact=os.environ.get("ENTREZ_EMAIL"),
                                           run_ids=args.pilot_run_id or None)))
        else:
            mine(prepared, owner_authorized=args.owner_authorized,
                 max_new_searches=args.max_new_searches, contact=os.environ.get("ENTREZ_EMAIL"))
    ev = evaluation(prepared, args.handoff)
    exported = export(prepared, ev, args.output / "evaluation")
    print(json.dumps(dict(postflight=preflight(prepared), exported=exported), indent=2))


if __name__ == "__main__":
    main()
