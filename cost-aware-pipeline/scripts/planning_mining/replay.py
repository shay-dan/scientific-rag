"""Replay the immutable Stage 1B handoff and compare every saved selector record offline."""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path

from scientific_rag.planning.configuration import Question
from scientific_rag.planning.generation import schedule
from scientific_rag.planning.planner import plan_from_raw
from scientific_rag.planning.prompts import PROMPTS, sha256
from scientific_rag.planning.schemas import project_response
from scientific_rag.planning.selection import BASELINE_SELECTORS

from .checkpoints import atomic_json, read_json, read_v2_config
from .selection_v1 import replay_selectors

FULL = "26f7d134ab62492ea254d25ba7fc3fc1"
SMOKE = "0fc84b4e78a8406493bbc910f64e265c"
CHECKSUM_LIST = "b743dc1103512be25b8eac57c86e5844444e92d2d1260ff1c2960b2108971b79"


def same(actual, expected, label):
    if actual != expected:
        raise ValueError(f"Historical replay mismatch at {label}")


def verify_inputs(root: Path):
    data = (root / "SHA256SUMS.txt").read_bytes()
    same(hashlib.sha256(data).hexdigest(), CHECKSUM_LIST, "SHA256SUMS.txt")
    lines = data.decode().splitlines()
    for line in lines:
        expected, name = line.split("  ", 1)
        same(hashlib.sha256((root / name).read_bytes()).hexdigest(), expected, name)
    return len(lines)


def rebuild_audit(raw, job, schema, config):
    views = {}
    for method in BASELINE_SELECTORS:
        result = plan_from_raw(raw, job.question.question, schema, config.model_copy(update={"selection_policy": method}))
        if result.error:
            raise ValueError(f"Unexpected validation failure on {job.id}/{schema}")
        views[method] = dict(actual_selector=result.actual_selector,
                             selected_indices=[c["index"] for c in result.selected],
                             reserve_steps=result.reserves, schema_response=result.rich_plan.model_dump(),
                             response=result.production_plan.model_dump())
    view = views[config.selection_policy]
    return {
        **result.audit, "raw_parsed_plan": project_response(raw, schema),
        "entity_policy": config.entity_policy, "candidate_steps": result.candidate_pool,
        "grounded_entities": [e.model_dump() for e in result.grounded_entities],
        "exploratory_entities": [e.model_dump() for e in result.exploratory_globals],
        "selection_views": views, "selected_step_count": len(view["selected_indices"]),
        **{k: v for k, v in view.items() if k != "response"},
    }


def replay_campaign(directory, campaign):
    manifest, config = read_v2_config(directory / f"planner_configuration_{campaign}.json")
    saved = read_json(directory / f"planner_results_{campaign}.json")
    jobs = schedule([Question.model_validate(q) for q in manifest["questions"]], config)
    by_id = {(row["call_id"], row["schema"]): row for row in saved}
    same(len(by_id), len(saved), "distinct projection IDs")
    rebuilt, candidates, selected, reserves = {}, Counter(), Counter(), Counter()
    strict_count = 0
    for job in jobs:
        raw = by_id[job.id, job.schema]["raw_parsed_plan"]
        for sid in job.targets:
            original = by_id[job.id, sid]
            audit = rebuild_audit(raw, job, sid, config)
            strict = rebuild_audit(raw, job, sid, config.model_copy(update={"validation_policy": "strict"}))
            view = audit["selection_views"][config.selection_policy]
            variant = f"{job.prompt}__{sid}"
            row = original.copy()  # Preserve historical provider provenance and measured duration.
            row.update(audit, id=f"{job.question.id}.{variant}.r{job.repetition}", variant=variant,
                       schema_mode=config.schema_mode, schema=sid, generation_schema=job.schema, call_id=job.id,
                       base_question_id=job.question.id, question=job.question.question, repetition=job.repetition,
                       prompt_variant=job.prompt, prompt_sha256=sha256(PROMPTS[job.prompt]),
                       provider=config.provider, model=config.model, campaign_id=campaign,
                       status="ok", response=view["response"], steps=len(view["selected_indices"]),
                       strict_replay_ok=True, strict_replay_audit=strict, recovered_vs_strict=False,
                       strict_replay_error=None, selection_policy=config.selection_policy)
            for field in row:
                same(row[field], original[field], f"{row['id']}.{field}")
            rebuilt[row["id"]] = row
            strict_count += 1
            if sid == job.schema:
                candidates[job.prompt] += audit["candidate_count"]
                selected[job.prompt] += row["steps"]
                reserves[job.prompt] += len(view["reserve_steps"])
                same([x["step"]["priority"] for x in audit["candidate_steps"]],
                     list(range(1, audit["candidate_count"] + 1)), job.id + ".priority")
    same(len(rebuilt), len(saved), "reconstructed row count")
    ordered_rows = [rebuilt[r["id"]] for r in saved]
    return ordered_rows, manifest, dict(generations=len(jobs), rows=len(saved), strict_passed=strict_count,
                                        candidates=dict(candidates), selected=dict(selected), reserves=dict(reserves))


def run(root: Path, output: Path | None = None):
    root = root.resolve()
    if output is not None and (output.resolve().is_relative_to(root) or output.exists()):
        raise ValueError("Choose a new output directory outside the handoff")
    verified = verify_inputs(root)
    directory = root / "evidence"
    same(dict(PROMPTS), read_json(root / "reference/exact_prompts.json"), "prompt inventory")
    smoke_rows, _, smoke = replay_campaign(directory, SMOKE)
    rows, config, full = replay_campaign(directory, FULL)
    views, skipped = replay_selectors(rows, {FULL: config})
    expected = read_json(directory / "selector_rows.json")
    same(len(views), len(expected), "view count")
    deltas = []
    for view, golden in zip(views, expected, strict=True):
        same(view.keys(), golden.keys(), "selector fields")
        same(view["metrics"].keys(), golden["metrics"].keys(), "metric fields")
        for key in golden.keys() - {"metrics", "heuristic_score"}:
            same(view[key], golden[key], f"{golden['id']}.{key}")
        for key, value in {**golden["metrics"], "heuristic_score": golden["heuristic_score"]}.items():
            actual = view["heuristic_score"] if key == "heuristic_score" else view["metrics"][key]
            if isinstance(value, float):
                if not math.isclose(actual, value, rel_tol=0.0, abs_tol=1e-12):
                    raise ValueError(f"Historical score mismatch at {golden['id']}.{key}")
                deltas.append(abs(actual - value))
            else:
                same(actual, value, f"{golden['id']}.{key}")
    same(skipped, read_json(directory / "skipped_rows.json"), "skipped rows")
    report = {"report_version": 1, "fixture_sha256": CHECKSUM_LIST, "verified_files": verified,
              "smoke": smoke, "full": full, "selector_views": len(views), "skipped": len(skipped),
              "max_score_absolute_difference": max(deltas), "score_absolute_tolerance": 1e-12,
              "unique_ordered": len({r["ordered_plan_id"] for r in views}),
              "unique_unordered": len({r["blind_id"] for r in views})}
    if output:
        output.mkdir(parents=True, mode=0o700)
        for name, data in [(f"planner_results_{SMOKE}", smoke_rows), (f"planner_results_{FULL}", rows),
                           ("selector_rows", views), ("skipped_rows", skipped), ("report_v1", report)]:
            atomic_json(output / f"{name}.json", data)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("handoff", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.handoff, args.output), indent=2))


if __name__ == "__main__":
    main()
