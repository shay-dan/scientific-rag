"""Prepare and seal immutable exact-cosine experiment indexes. Production tables are never opened."""
from __future__ import annotations

import json
import math
from pathlib import Path
import sqlite3
import time

from .chunks import CHUNK_VERSION, TOKENIZER, chunk, embedding_input, tokens
from .parsing import PARSER_VERSION, parse_paper
from .sources import digest, identity, read_json, write_json

MODEL = "gemini-embedding-2"
DIM = 768
MAX_PROVIDER_TOKENS = 8192
# Standard text tariff, in integer microdollars per million input tokens.
USD_PER_MILLION = 0.20
FORMAT_VERSION = "asymmetric-search/v1"


def request(arm, role, text):
    if role == "query" and arm != "E0":
        text = "task: search result | query: " + text
    spec = {"model": MODEL, "dimensions": DIM, "version": FORMAT_VERSION, "representation": arm,
            "role": role, "input_sha256": digest(text.encode()), "backend": "gemini"}
    return {**spec, "key": identity(spec)}, text


def verify_payload(payload, field):
    if payload.get(field) != identity({k: v for k, v in payload.items() if k != field}):
        raise ValueError(f"{field} verification failed")


def prepare(manifest, root: Path, coverage, strategy, arm, diagnostics=False):
    verify_payload(manifest, "manifest_sha256")
    if manifest.get("schema") != "scientific-rag/acquisition-v1":
        raise ValueError("unknown acquisition schema")
    if arm not in {"E0", "E1", "E2", "E3", "E4", "E5"}:
        raise ValueError("unknown representation")
    papers, parents, children = {}, [], []
    metrics = []
    for row in manifest["papers"]:
        start = time.perf_counter()
        paper = parse_paper(row, root)
        parse_s = time.perf_counter() - start
        start = time.perf_counter()
        ps, cs = chunk(paper, coverage, strategy)
        by_id = {p["id"]: p for p in ps}
        for c in cs:
            spec, text = request(arm, "document", embedding_input(arm, c, paper, by_id[c["parent_id"]]))
            c.update(request=spec, embedding_input=text)
        metrics.append({"paper_id": row["paper_id"], "parse_s": parse_s, "chunk_format_s": time.perf_counter()-start,
                        "parents": len(ps), "children": len(cs), "parsed_blocks": len(paper["blocks"]),
                        "discarded_nodes": len(paper["discarded"])})
        papers[row["paper_id"]] = paper
        parents.extend(ps)
        children.extend(cs)
    config = {"coverage": coverage, "chunking": strategy, "representation": arm, "model": MODEL,
              "dimensions": DIM, "format": FORMAT_VERSION, "parser": PARSER_VERSION,
              "chunk_version": CHUNK_VERSION, "tokenizer": TOKENIZER}
    plan = {"schema": "scientific-rag/document-index-v1", "state": "prepared", "config": config,
            "manifest": manifest["manifest_sha256"], "parents": parents, "children": children,
            "documents": {key: {k: v for k, v in p.items() if k not in {"blocks", "discarded", "legacy_sections"}}
                          for key, p in papers.items()}}
    plan["index_id"] = identity(plan)
    target = root / "prepared" / plan["index_id"]
    write_json(target / "index.json", plan)
    write_json(target / "timings.json", metrics)
    if diagnostics:
        write_json(target / "parsed.json", papers)
    return plan


def validate_vector(values):
    if not isinstance(values, (list, tuple)) or len(values) != DIM:
        raise ValueError("expected one 768-dimensional vector")
    if any(isinstance(n, bool) or not isinstance(n, (int, float)) or not math.isfinite(n) for n in values):
        raise ValueError("nonfinite or nonnumeric vector component")
    norm = math.hypot(*values)
    if not math.isfinite(norm) or norm < 1e-12 or abs(norm-1.0) > 0.02:
        raise ValueError("invalid Gemini normalized vector norm")
    return norm


def items(plan, questions=()):
    verify_payload(plan, "index_id")
    rows = {}
    for child in plan["children"]:
        spec, text = request(plan["config"]["representation"], "document", child["embedding_input"])
        if spec != child["request"]:
            raise ValueError("document association mismatch")
        rows[spec["key"]] = spec, text
    for q in questions:
        spec, text = request(plan["config"]["representation"], "query", q["question"])
        rows[spec["key"]] = spec, text
    return rows


def estimate(rows):
    # Reserve a whole model input window for every physical request; research tokens
    # are suitable for paired context budgets, not provider billing.
    return {"requests": len(rows), "max_tokens_per_request": MAX_PROVIDER_TOKENS,
            "research_tokens": sum(tokens(s) for _, s in rows.values()),
            "max_cost_usd": round(len(rows)*MAX_PROVIDER_TOKENS*USD_PER_MILLION/1_000_000, 8),
            "request_set": identity(sorted(rows)), "model": MODEL, "dimensions": DIM,
            "timeout_seconds_per_call": 30, "retry_count": 0, "fallback": None}


def cache_read(root, spec):
    file = root / "vectors" / (spec["key"] + ".json")
    if not file.exists():
        return None
    row = read_json(file)
    verify_payload(row, "sha256")
    if row["request"] != spec:
        raise ValueError("cached representation mismatch")
    validate_vector(row["vector"])
    return row


def seal(plan, root):
    rows = items(plan)
    if not rows:
        raise ValueError("empty index")
    vectors = {}
    for key, (spec, _) in rows.items():
        record = cache_read(root, spec)
        if record is None:
            raise ValueError("incomplete embeddings; index stays prepared")
        vectors[key] = record["vector"]
    matrix = {"schema": "scientific-rag/dense-index-v1", "state": "sealed", "index_id": plan["index_id"],
              "request_set": identity(sorted(rows)), "vectors": vectors}
    matrix["dense_id"] = identity(matrix)
    write_json(root / "sealed" / (matrix["dense_id"] + ".json"), matrix)
    return matrix


def gemini_call(text):
    import os
    import requests
    # Explicitly one text per REST request. No SDK backoff, batching, or model fallback.
    with requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:embedContent",
        headers={"x-goog-api-key": os.environ["GOOGLE_API_KEY"]},
        json={"model": f"models/{MODEL}", "content": {"parts": [{"text": text}]},
              "outputDimensionality": DIM}, timeout=(5, 25), allow_redirects=False,
    ) as response:
        if response.status_code != 200:
            raise ValueError(f"embedding HTTP {response.status_code}")
        data = response.json()
    return data["embedding"]["values"], data.get("usageMetadata")


def embed_authorized(plan, root, questions, *, approved_set, max_calls, max_usd, call=gemini_call):
    """A persistent reservation survives exceptions and crashes. Ambiguous calls cannot replay."""
    if plan["config"]["representation"] == "E0":
        raise ValueError("E0 requires original production transport; unavailable for this live runner")
    rows = items(plan, questions)
    budget = estimate(rows)
    if (not rows or approved_set != budget["request_set"] or max_calls < len(rows)
            or not math.isfinite(max_usd) or max_usd < budget["max_cost_usd"]):
        raise ValueError("request set or budget not authorized")
    if any(len(text.encode()) > MAX_PROVIDER_TOKENS for _, text in rows.values()):
        raise ValueError("input exceeds conservative UTF-8 byte limit")
    directory = root / "vectors"
    directory.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(root / "attempts.sqlite3", timeout=5)
    events = []
    try:
        with db:
            db.execute("CREATE TABLE IF NOT EXISTS attempts (key TEXT PRIMARY KEY, request_set TEXT, started REAL, "
                       "state TEXT, elapsed REAL, usage TEXT)")
        for key, (spec, text) in rows.items():
            if cache_read(root, spec) is not None:
                events.append({"key": key, "decision": "cache_hit"})
                continue
            try:
                with db:
                    db.execute("INSERT INTO attempts VALUES (?, ?, ?, 'reserved', NULL, NULL)",
                               (key, approved_set, time.time()))
            except sqlite3.IntegrityError as exc:
                raise ValueError("existing or uncertain attempt; reconcile before retry") from exc
            start = time.perf_counter()
            values, usage = call(text)
            norm = validate_vector(values)
            row = {"request": spec, "vector": values, "norm": norm, "vector_count": 1,
                   "elapsed_s": time.perf_counter()-start, "provider_usage": usage,
                   "reserved_usd": MAX_PROVIDER_TOKENS*USD_PER_MILLION/1_000_000}
            row["sha256"] = identity(row)
            write_json(directory / (key + ".json"), row)
            with db:
                db.execute("UPDATE attempts SET state='validated', elapsed=?, usage=? WHERE key=?",
                           (row["elapsed_s"], json.dumps(usage), key))
            events.append({"key": key, "decision": "validated"})
    finally:
        db.close()
        write_json(root / "runs" / f"{approved_set}-{time.time_ns()}.json", events)
    return events
