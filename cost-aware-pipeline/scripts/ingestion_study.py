"""Command-line entry point for the isolated ingestion experiment."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from app.ingestion_research.index import embed_authorized, estimate, items, prepare, seal
from app.ingestion_research.measurement import evaluate
from app.ingestion_research.parsing import parse_paper
from app.ingestion_research.sources import acquire, identity, read_json, write_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path, help="private artifact directory, outside tracked sources")
    sub = parser.add_subparsers(dest="action", required=True)
    acq = sub.add_parser("acquire")
    acq.add_argument("identifiers", type=Path, help="JSON array of identifiers, without any question associations")
    prep = sub.add_parser("prepare")
    prep.add_argument("manifest", type=Path)
    prep.add_argument("--coverage", choices=["F0", "F1", "F2", "F3"], required=True)
    prep.add_argument("--chunking", choices=[f"C{i}" for i in range(8)], required=True)
    prep.add_argument("--representation", choices=[f"E{i}" for i in range(6)], required=True)
    prep.add_argument("--diagnostics", action="store_true")
    for cmd in ("estimate", "embed", "seal", "evaluate"):
        p = sub.add_parser(cmd)
        p.add_argument("index", type=Path)
        if cmd in {"estimate", "embed", "evaluate"}:
            p.add_argument("--cases", type=Path, required=cmd == "evaluate")
        if cmd == "embed":
            p.add_argument("--approved-set", required=True)
            p.add_argument("--max-calls", type=int, required=True)
            p.add_argument("--max-usd", type=float, required=True)
        if cmd == "evaluate":
            p.add_argument("--dense", type=Path, required=True)
            p.add_argument("--frozen-settings", type=Path)
            p.add_argument("--k", type=int, default=5)
            p.add_argument("--budget", type=int, default=1024)
            p.add_argument("--diagnostics", action="store_true")
    args = parser.parse_args()
    if args.action == "acquire":
        manifest = acquire(read_json(args.identifiers), args.root)
        result = {"manifest_sha256": manifest["manifest_sha256"],
                  "outcomes": [(p["paper_id"], p["status"]) for p in manifest["papers"]]}
    elif args.action == "prepare":
        plan = prepare(read_json(args.manifest), args.root, args.coverage, args.chunking,
                       args.representation, args.diagnostics)
        result = {"index_id": plan["index_id"], "state": plan["state"], "parents": len(plan["parents"]),
                  "children": len(plan["children"])}
    else:
        plan = read_json(args.index)
        cases = read_json(args.cases) if getattr(args, "cases", None) else None
        questions = cases["questions"] if cases else []
        if args.action == "estimate":
            result = estimate(items(plan, questions))
        elif args.action == "embed":
            events = embed_authorized(plan, args.root, questions, approved_set=args.approved_set,
                                      max_calls=args.max_calls, max_usd=args.max_usd)
            result = {"validated": sum(e["decision"] == "validated" for e in events), "events": len(events)}
        elif args.action == "seal":
            matrix = seal(plan, args.root)
            result = {"dense_id": matrix["dense_id"], "state": matrix["state"]}
        else:
            manifest = read_json(args.root / "manifests" / (plan["manifest"] + ".json"))
            from app.ingestion_research.index import verify_payload
            verify_payload(manifest, "manifest_sha256")
            if plan["manifest"] != manifest["manifest_sha256"]:
                raise ValueError("manifest association mismatch")
            papers = {r["paper_id"]: parse_paper(r, args.root) for r in manifest["papers"]}
            frozen = read_json(args.frozen_settings) if args.frozen_settings else None
            report = evaluate(plan, read_json(args.dense), cases, papers, args.root, args.k, args.budget,
                              diagnostics=args.diagnostics, frozen=frozen)
            target = args.root / "reports" / (identity(report) + ".json")
            write_json(target, report)
            result = {"report": str(target), "questions": len(report["results"])}
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
