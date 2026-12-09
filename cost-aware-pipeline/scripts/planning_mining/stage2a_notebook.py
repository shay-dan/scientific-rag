"""Thin, opt-in Stage 2A notebook interface around the frozen reference runner.

The handoff is external and immutable. All generated material belongs in an output
directory outside the checkout. Importing this module never opens a network client.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import tempfile

from scripts.mining_evaluation import MiningEvaluation
from scripts.mining_evaluation.selector_retrieval import inventory, load_selector_retrieval, read_snapshot
from scripts.planning_mining.replay import run as replay_planning, verify_inputs
from tests.stage2a_reference import build_frozen_manifest


EXPECTED = {
    "configurations": 6, "questions": 3, "mappings": 18, "distinct_plans": 17,
    "tasks": 66, "executable_tasks": 65, "compilation_failures": 1,
    "distinct_executable_search_keys": 40, "nominal_slots_distinct_plans": 340,
    "logical_slots": 360,
}


def default_output() -> Path:
    return Path(tempfile.gettempdir()) / "scientific-rag-stage2a"


def _source_root() -> Path:
    app_root = Path(__file__).resolve().parents[2]
    return app_root.parent if app_root.name == "cost-aware-pipeline" else app_root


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
    return dict(verified_files=verified, planning_replay=replay, inventory=counts,
                manifest=manifest, folder=folder, runner=namespace, preparation_log=printed)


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
    return prepared["runner"]["run_selector_retrieval"](
        prepared["manifest"], prepared["folder"], execute=True,
        retry_failed=False, max_new_searches=max_new_searches, contact=contact)


def evaluation(prepared, handoff: Path):
    selector_rows = Path(handoff) / "evidence" / "selector_rows.json"
    return MiningEvaluation(load_selector_retrieval(
        prepared["folder"], selector_rows_path=selector_rows, snapshot="checkpoints"))


def export(prepared, ev: MiningEvaluation, directory: Path):
    """Export evaluated tables plus a small provenance file; raw artifacts stay private."""
    directory = Path(directory).resolve()
    if directory.is_relative_to(_source_root()):
        raise ValueError("Export outside the source checkout")
    files = ev.export(directory)
    manifest_path = prepared["folder"] / "manifest.json"
    provenance = dict(manifest_sha256=hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
                      inventory=inventory(prepared["manifest"]),
                      planning_replay=prepared["planning_replay"],
                      checkpoint_count=preflight(prepared)["checkpoint_count"],
                      label_policy="gold_only; unreviewed labels are provisional")
    path = directory / "provenance.json"
    path.write_text(json.dumps(provenance, indent=2), encoding="utf-8")
    files["provenance.json"] = str(path)
    return files
