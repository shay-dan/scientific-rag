"""Exact cosine instrument. Reference spans are tied to source bytes, nodes and code points."""
from __future__ import annotations

from collections import defaultdict
import math
import time

from .chunks import TOKEN, cut, tokens
from .index import cache_read, items, request, validate_vector, verify_payload
from .sources import digest, identity


def validate_cases(cases, papers, split):
    if split not in {"development", "holdout", "pilot"} or cases.get("split") != split:
        raise ValueError("split mismatch")
    ids = set()
    for q in cases["questions"]:
        if not q.get("id") or q["id"] in ids or not q["question"].strip():
            raise ValueError("invalid or duplicate question")
        ids.add(q["id"])
        if any(v not in (0, 1, 2) for v in q["judgments"].values()):
            raise ValueError("invalid paper relevance grade")
        if not set(q["judgments"]) <= set(papers):
            raise ValueError("judgment for unknown document")
        seen = set()
        for a in q["annotations"]:
            if a["id"] in seen or a["paper_id"] not in papers:
                raise ValueError("invalid annotation identity")
            seen.add(a["id"])
            target = next((b for b in papers[a["paper_id"]]["blocks"]
                           if b["source"] == a["source"] and b["path"] == a["path"]), None)
            if (target is None or not 0 <= a["start"] < a["end"] <= len(target["text"]) or
                    digest(target["text"][a["start"]:a["end"]].encode()) != a["quote_sha256"]):
                raise ValueError("annotation no longer resolves to original span")
    if not ids:
        raise ValueError("empty evaluation split")


def evidence_matches(units, annotations):
    intervals = defaultdict(list)
    for unit in units:
        for s in unit["spans"]:
            intervals[unit["paper_id"], s["source"], s["path"]].append(
                (s["offset"], s["offset"] + s["end"]-s["at"]))
    merged = {}
    total = unique = 0
    for key, spans in intervals.items():
        ranges = []
        for lo, hi in sorted(spans):
            total += hi-lo
            if ranges and ranges[-1][1] >= lo:
                ranges[-1][1] = max(ranges[-1][1], hi)
            else:
                ranges.append([lo, hi])
        unique += sum(hi-lo for lo, hi in ranges)
        merged[key] = ranges
    hits = [a["id"] for a in annotations if any(lo <= a["start"] and hi >= a["end"]
            for lo, hi in merged.get((a["paper_id"], a["source"], a["path"]), []))]
    return {"hits": hits, "misses": [a["id"] for a in annotations if a["id"] not in hits],
            "recall": len(hits)/len(annotations) if annotations else None,
            "duplicate_source_character_fraction": 1-unique/total if total else None}


def budget_context(ranking, parents, budget, expand):
    seen, units = set(), []
    remaining = budget
    for child in ranking:
        unit = parents[child["parent_id"]] if expand else child
        if unit["id"] in seen:
            continue
        seen.add(unit["id"])
        count = tokens(unit["text"])
        if count > remaining:
            stop = next(m.start() for i, m in enumerate(TOKEN.finditer(unit["text"])) if i == remaining)
            unit = {**unit, **cut(unit, 0, stop)}
            count = remaining
        units.append(unit)
        remaining -= count
        if not remaining:
            break
    return units, budget-remaining


def evaluate(plan, matrix, cases, papers, root, k, budget, *, diagnostics=False, frozen=None):
    if k <= 0 or budget <= 0:
        raise ValueError("positive K and context budget required")
    verify_payload(matrix, "dense_id")
    expected = set(items(plan))
    if (matrix.get("state") != "sealed" or matrix["index_id"] != plan["index_id"]
            or matrix["request_set"] != identity(sorted(expected)) or set(matrix["vectors"]) != expected):
        raise ValueError("dense index association mismatch")
    config = {"index_id": plan["index_id"], "dense_id": matrix["dense_id"], "k": k, "budget": budget}
    if cases["split"] == "holdout" and frozen != config:
        raise ValueError("held-out evaluation requires exact frozen settings")
    validate_cases(cases, papers, cases["split"])
    parents = {p["id"]: p for p in plan["parents"]}
    children = {c["id"]: c for c in plan["children"]}
    vectors = matrix["vectors"]
    norms = {key: validate_vector(v) for key, v in vectors.items()}
    results = []
    for q in cases["questions"]:
        spec, _ = request(plan["config"]["representation"], "query", q["question"])
        record = cache_read(root, spec)
        if record is None:
            raise ValueError("missing corresponding query embedding")
        query = record["vector"]
        qnorm = validate_vector(query)
        started = time.perf_counter()
        scores = {key: math.fsum(a*b for a, b in zip(query, vec, strict=True))/(qnorm*norms[key])
                  for key, vec in vectors.items()}
        ranking = sorted(children.values(), key=lambda c: (-scores[c["request"]["key"]], c["id"]))
        elapsed = time.perf_counter()-started
        top = ranking[:k]
        top_papers = list(dict.fromkeys(c["paper_id"] for c in ranking))[:k]
        grades = q["judgments"]
        positives = {key for key, grade in grades.items() if grade > 0}
        judged = [p for p in top_papers if p in grades]
        ideal = sorted(grades.values(), reverse=True)[:k]
        def dcg(values):
            return sum((2**g-1)/math.log2(rank+2) for rank, g in enumerate(values))
        row = {"question_id": q["id"], "domain": q.get("domain"), "rank_s": elapsed,
               "query_input_sha256": spec["input_sha256"], "candidates": len(ranking),
               "passage_at_k": evidence_matches(top, q["annotations"]),
               "known_positive_paper_recall_at_k": len(positives.intersection(top_papers))/len(positives) if positives else None,
               "judged_paper_precision_at_k": len(positives.intersection(judged))/len(judged) if judged else None,
               "judged_papers_at_k": len(judged), "paper_ndcg_at_k_unjudged_zero":
               dcg([grades.get(p, 0) for p in top_papers])/dcg(ideal) if dcg(ideal) else None}
        for expand in (False, True):
            units, used = budget_context(ranking, parents, budget, expand)
            row["parent_budget" if expand else "child_budget"] = {
                **evidence_matches(units, q["annotations"]), "tokens": used, "unit_ids": [u["id"] for u in units]}
        if diagnostics:
            row["ranking"] = [{"id": c["id"], "paper_id": c["paper_id"], "score": scores[c["request"]["key"]]}
                              for c in ranking]
        results.append(row)
    return {"config": config, "split": cases["split"], "label_status": cases["label_status"],
            "cases_sha256": identity(cases), "results": results}
