"""Reparse saved native bodies and join strategy-masked document judgments by native ID."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
from statistics import mean
from .raw import digest, pubmed_records


def rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines()]


def dataset(study):
    for folder in (study / "raw-control", study / "raw-candidate"):
        requests = defaultdict(list)
        for req in rows(folder / "requests.jsonl"):
            requests[req["search_id"]].append(req)
        for row in rows(folder / "results.jsonl"):
            native = requests[row.get("original_search_id", row["search_id"])]
            # Include chapters mixed with journal articles, using the original response bytes.
            if row["source"] == "pubmed" and row["raw_ids"] and not row.get("error"):
                fetch = next(r for r in reversed(native) if r["endpoint"].endswith("/efetch.fcgi"))
                row["records"] = pubmed_records((folder / fetch["body"]).read_bytes(), row["raw_ids"])
            actual = requests[row["search_id"]]
            row["http_requests"] = len(actual)
            row["retries"] = sum(r["attempt"] > 1 for r in actual)
            yield row


def pool(data):
    pooled = {}
    for row in data:
        for doc in row["records"]:
            if doc.get("loss"):
                continue
            key = row["question_id"], doc["id"]
            record = pooled.setdefault(key, dict(question=key[0], doc=doc, steps=set()))
            record["steps"].add(row["subquery"])
    return sorted(pooled.values(), key=lambda r: digest((r["question"] + r["doc"]["id"]).encode()))


def save_jsonl(path, items):
    with path.open("w", encoding="utf-8") as out:
        for item in items:
            out.write(json.dumps(item, ensure_ascii=False) + "\n")


def prepare(data, out):
    save_jsonl(out / "normalized.jsonl", data)
    queue = [dict(question=r["question"], identifier=r["doc"]["id"], steps=sorted(r["steps"]),
                  title=r["doc"]["title"], abstract=r["doc"]["abstract"], publication_types=r["doc"]["types"])
             for r in pool(data)]
    save_jsonl(out / "judgment-queue.jsonl", queue)


def metrics(data, labels):
    by_key = {(l["question"], l["identifier"]):l for l in labels}
    groups = defaultdict(list)
    for row in data:
        groups[row["arm"], row["question_id"]].append(row)
    for (arm, question), group in groups.items():
        local, global_, ids, covered = [], [], [], set()
        native_returned = missing = losses = 0
        for row in group:
            native_returned += len(row["raw_ids"] or [])
            for doc in row["records"]:
                if doc.get("loss"):
                    losses += 1
                    continue
                ids.append(doc["id"])
                missing += int(not doc["abstract"])
                label = by_key[question, doc["id"]]
                grade = label["steps"][str(row["subquery"])]
                local.append(grade)
                global_.append(label["overall"])
                if grade >= 2:
                    covered.add(row["subquery"])
        assert native_returned == len(ids) + losses
        budget = sum(r["limit"] for r in group)
        sub_sets = [{d["id"] for d in r["records"] if not d.get("loss")} for r in group]
        overlap = [len(a & b) / len(a | b) for i,a in enumerate(sub_sets) for b in sub_sets[i+1:] if a | b]
        yield dict(arm=arm, question=question, budget=budget, searches=len(group),
                   http_requests=sum(r["http_requests"] for r in group), cache_hits=sum(r["cache"] == "hit" for r in group),
                   retries=sum(r["retries"] for r in group), external_errors=sum(bool(r.get("error")) for r in group),
                   native_total_per_query="|".join(str(r["total"]) for r in group), returned=native_returned,
                   parsed=len(ids), parse_losses=losses, missing_abstracts=missing, unique=len(set(ids)),
                   duplicate_fraction=round(1-len(set(ids))/len(ids), 3) if ids else None,
                   mean_pairwise_jaccard=round(mean(overlap), 3) if overlap else None,
                   relevant_occurrences=sum(x >= 2 for x in local), direct_occurrences=local.count(3),
                   unique_relevant=len({identifier for identifier, grade in zip(ids, local) if grade >= 2}),
                   unique_direct=len({identifier for identifier, grade in zip(ids, local) if grade == 3}),
                   local_grades="|".join(str(local.count(i)) for i in range(4)),
                   question_grades="|".join(str(global_.count(i)) for i in range(4)),
                   local_precision_at_allowance=sum(x >= 2 for x in local)/budget,
                   question_precision_at_allowance=sum(x >= 2 for x in global_)/budget,
                   dimension_coverage=f"{len(covered)}/{len(group)}",
                   zero_results=sum(r["total"] == 0 for r in group), translation_warning_queries=sum(bool(r["warnings"]) for r in group),
                   unique_expressions=len({r["expression"] for r in group}), seconds=round(sum(r["seconds"] for r in group), 3))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("study", type=Path)
    parser.add_argument("--labels", type=Path)
    parser.add_argument("--csv", type=Path)
    args = parser.parse_args()
    data = list(dataset(args.study))
    prepare(data, args.study)
    if args.labels:
        results = list(metrics(data, rows(args.labels)))
        with args.csv.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=results[0])
            writer.writeheader()
            writer.writerows(results)
