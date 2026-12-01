"""Paired offline coverage and chunk measurements on a frozen acquisition manifest."""
import argparse
from collections import Counter
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]
from app.ingestion_research.chunks import chunk, coverage, embedding_input, tokens
from app.ingestion_research.measurement import evidence_matches
from app.ingestion_research.index import verify_payload
from app.ingestion_research.parsing import parse_paper
from app.ingestion_research.sources import digest, read_json, write_json


def run(root, manifest):
    verify_payload(manifest, "manifest_sha256")
    report = {"manifest": manifest["manifest_sha256"], "embedding_requests": 0, "papers": []}
    for record in manifest["papers"]:
        start = time.perf_counter()
        paper = parse_paper(record, root)
        row = {"id": paper["paper_id"], "status": record["status"], "parse_s": time.perf_counter()-start,
               "blocks": dict(Counter(b["kind"] for b in paper["blocks"])), "arms": {}, "chunking": {}}
        # One original-source numeric span per block. Mechanical preservation probes only.
        import re
        probes = []
        for block in paper["blocks"]:
            number = re.search(r"\d+(?:\.\d+)?(?:\s?(?:%|mm|mg|kg))?", block["text"])
            if number:
                probes.append({"id": str(len(probes)), "paper_id": paper["paper_id"], "source": block["source"],
                               "path": block["path"], "start": number.start(), "end": number.end(),
                               "quote_sha256": digest(number.group().encode())})
        row["numeric_probes"] = probes
        for arm in ("F0", "F1", "F2", "F3"):
            units = [dict(u, paper_id=paper["paper_id"]) for u in coverage(paper, arm)]
            row["arms"][arm] = {"characters": sum(len(u["text"]) for u in units),
                                "numeric": evidence_matches(units, probes)}
        for strategy in ("C0", "C2", "C3", "C5"):
            start = time.perf_counter()
            parents, children = chunk(paper, "F3", strategy)
            by_id = {p["id"]: p for p in parents}
            row["chunking"][strategy] = {"parents": len(parents), "children": len(children),
                "elapsed_s": time.perf_counter()-start, "numeric": evidence_matches(children, probes),
                "representation_tokens": {arm: sum(tokens(embedding_input(arm, c, paper, by_id[c["parent_id"]]))
                    for c in children) for arm in ("E0", "E1", "E2", "E3", "E4", "E5")}}
        report["papers"].append(row)
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("manifest", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    write_json(a.output, run(a.root, read_json(a.manifest)))
