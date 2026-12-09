"""Complete only the owner-authorized remainder of the frozen Stage 2A campaign.

The frozen runner and manifest remain authoritative. This driver checks each newly
submitted physical key before permitting the next one.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import time

from scripts.mining_evaluation.selector_retrieval import execution_key, read_snapshot
from scripts.planning_mining import stage2a_notebook as lab


def _files(folder: Path) -> dict[str, str]:
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (folder / "checkpoints").glob("*.json")}


def complete(prepared: dict, *, contact: str, max_new_keys: int = 35,
             pause_seconds: float = 3.2) -> dict:
    if max_new_keys != 35:
        raise ValueError("This command is restricted to the authorized 35-key remainder")
    if not contact or "@" not in contact:
        raise ValueError("Entrez contact email required")
    folder = prepared["folder"]
    manifest_path = folder / "manifest.json"
    initial_sha = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
    if initial_sha != "fed5b1af57fbae4870babda95e2f565febdfb90195226f4d8122a929876b207c":
        raise ValueError("Frozen manifest checksum mismatch")
    manifest, before, _ = read_snapshot(folder, snapshot="checkpoints")
    if manifest != prepared["manifest"] or len(before) != 5:
        raise ValueError("Expected exactly five intact pilot checkpoints")
    tasks = {t["search_id"]: t for t in manifest["tasks"]}
    before_ids = {r["search_id"] for r in before}
    if any(tasks[r["search_id"]]["status"] != "ready" or r.get("error") for r in before):
        raise ValueError("Pilot checkpoint has a failed or nonready task")
    before_hashes = _files(folder)
    pilot_keys = {execution_key(tasks[sid]) for sid in before_ids}
    if len(pilot_keys) != 5:
        raise ValueError("Pilot must contain five distinct physical keys")
    all_keys = {execution_key(t) for t in manifest["tasks"] if t["status"] == "ready"}
    if len(all_keys) != 40 or len(all_keys - pilot_keys) != 35:
        raise ValueError("Frozen physical-key inventory changed")
    submitted = set()
    previous = {r["search_id"] for r in before}
    for index in range(35):
        if index:
            time.sleep(pause_seconds)
        native_before = {p.name for p in (folder / "native").iterdir() if p.is_dir()}
        lab.mine(prepared, owner_authorized=True, max_new_searches=1, contact=contact)
        if hashlib.sha256(manifest_path.read_bytes()).hexdigest() != initial_sha:
            raise RuntimeError("Manifest changed during mining")
        current_hashes = _files(folder)
        if any(current_hashes.get(name) != digest for name, digest in before_hashes.items()):
            raise RuntimeError("Pilot checkpoint changed during mining")
        _, current, _ = read_snapshot(folder, snapshot="checkpoints")
        new = [r for r in current if r["search_id"] not in previous]
        previous.update(r["search_id"] for r in new)
        misses = [r for r in new if r.get("cache") == "miss"]
        if len(misses) != 1:
            raise RuntimeError(f"Expected one new physical key, found {len(misses)}")
        key = execution_key(tasks[misses[0]["search_id"]])
        if key in pilot_keys or key in submitted or key not in all_keys:
            raise RuntimeError("Unexpected or repeated physical key")
        submitted.add(key)
        native_after = [p for p in (folder / "native").iterdir()
                        if p.is_dir() and p.name not in native_before]
        if len(native_after) != 1:
            raise RuntimeError("Expected exactly one native attempt directory")
        request_path = native_after[0] / "requests.jsonl"
        requests = [json.loads(line) for line in request_path.read_text(encoding="utf-8").splitlines()] \
            if request_path.exists() else []
        if not requests or any(r.get("status") != 200 or r.get("error") for r in requests):
            raise RuntimeError("Provider request failed or was rate limited; campaign stopped")
        if any(r.get("error") for r in new if tasks[r["search_id"]]["status"] == "ready"):
            raise RuntimeError("Search or parser failure; campaign stopped")
        print(f"Checked physical key {index + 1}/35; new checkpoints {len(new)}; "
              f"HTTP requests {len(requests)}; total checkpoints {len(current)}", flush=True)
    # Cache hits and the intentional compile failure may follow the final miss.
    lab.mine(prepared, owner_authorized=True, max_new_searches=1, contact=contact)
    _, final, _ = read_snapshot(folder, snapshot="checkpoints")
    if len(final) != 66 or len(submitted) != 35:
        raise RuntimeError("Campaign is not checkpoint complete")
    return dict(checkpoints=len(final), original_checkpoints=len(before_hashes),
                new_physical_keys=len(submitted), manifest_sha256=initial_sha)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("handoff", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    prepared = lab.prepare(args.handoff, args.output)
    print(json.dumps(complete(prepared, contact=os.environ.get("ENTREZ_EMAIL", ""))), flush=True)


if __name__ == "__main__":
    main()
