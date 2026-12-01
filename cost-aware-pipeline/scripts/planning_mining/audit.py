"""Audit a finished mining replay against observed live responses without network access."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from .evaluate import rows, save_jsonl
from .raw import arxiv_records, digest, pubmed_records


def audit(study, live, replay):
    original = rows(live / "events.jsonl")
    observed = rows(replay / "events.jsonl")
    expected = {r["question_id"]: r for r in original if r["event"] == "finished_mining"}
    results = {}
    ledger = []
    steps = defaultdict(list)
    paper_sources = {}
    for event in observed:
        key = event["search"]
        if event["event"] == "http" and event["bodyfile"]:
            body = (replay / event["bodyfile"]).read_bytes()
            if digest(body) + ".body" != event["bodyfile"]:
                raise ValueError("raw response digest mismatch")
            params = dict(event["params"])
            parsed = []
            if event["status"] == 200 and event["endpoint"].endswith("/efetch.fcgi") and params.get("db") == "pubmed":
                parsed = pubmed_records(body, params["id"].split(","))
            elif event["status"] == 200 and event["endpoint"] == "export.arxiv.org/api/query":
                _, parsed = arxiv_records(body)
            for paper in parsed:
                paper_sources[key, paper["id"]] = dict(metadata=paper, bodyfile=event["bodyfile"])
        if event["event"] == "screen_response" and len(event["matching_document_ids"]) != 1:
            raise ValueError("ambiguous screening attribution")
        if event["event"] == "mine_return":
            inspector = event["inspector"]
            prepared = Counter(d["metadata"]["doc_id"] for d in event["documents"])
            for attempt in inspector["attempts"]:
                if attempt.get("returned_count", 0) != len(attempt.get("candidates", [])):
                    raise ValueError("unexplained source record loss")
                for candidate in attempt.get("candidates", []):
                    native = candidate.get("pmid") or candidate["arxiv_id"]
                    identifier = ("PMID:" if "pmid" in candidate else "arxiv:") + native
                    ledger.append(dict(question=event["question_id"], search=key, attempt=attempt["attempt"],
                                       expression=attempt["search_term"], candidate=candidate, id=identifier,
                                       native=paper_sources.get((key, native)), prepared_chunks_in_step=prepared[identifier]))
            steps[event["question_id"]].append(dict(search=key, returned=inspector["returned_count"],
                  screened=inspector["screened_count"], chunks=sum(prepared.values()), accepted_ids=list(prepared),
                  attempts=len(inspector["attempts"]), stop=inspector.get("retry_ladder_stopped")))
        if event["event"] == "finished_mining":
            q = event["question_id"]
            if expected[q]["inventory"] != event["inventory"] or expected[q]["counts"] != event["counts"]:
                raise ValueError("replay changed final inventory or accounting")
            results[q] = dict(counts=event["counts"], live_seconds=expected[q]["seconds"],
                              replay_seconds=event["seconds"], steps=steps[q])
    if set(results) != set(expected) or set(results) != {"Q1", "Q2", "Q3"}:
        raise ValueError("incomplete frozen question set")
    save_jsonl(study / "paper-ledger.jsonl", ledger)
    summary = dict(questions=results, matched_final_inventories=len(results),
                   live_http_requests=sum(r["event"] == "http" for r in original),
                   replay_http_responses=sum(r["event"] == "http" for r in observed),
                   linked_screen_responses=sum(r["event"] == "screen_response" for r in observed))
    (study / "mining-summary.json").write_text(json.dumps(summary, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("study", type=Path)
    parser.add_argument("live", type=Path)
    parser.add_argument("replay", type=Path)
    args = parser.parse_args()
    audit(args.study, args.live, args.replay)
