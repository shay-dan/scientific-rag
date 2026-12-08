"""Adapters from existing artifacts and plain rows into evaluation contracts.

* ``from_tables``: generic dict rows (for example ``DataFrame.to_dict("records")``).
* ``from_raw_results``: rows written by ``scripts/planning_mining/raw.py`` (results.jsonl).
* ``load_planning_mining_study``: the published ``evaluation/planning-mining-2026-12-01``
  artifacts (searches.jsonl + labels.jsonl). Its labels are *unreviewed model judgments*
  and are imported as ``assessor_kind="model", reviewed=False`` — never as gold.
* ``configuration_from_planner_row``: a Stage 1B planner/selector row (read-only).
"""
from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Callable, Iterable

from .coerce import convert, is_missing, to_bool, to_int, to_mapping, to_str, to_strings
from .contracts import (CACHE_VALUES, ConceptAnnotation, ContractError, DiscoveredPaper, ExperimentConfiguration, KnownPositive,
                        RelevanceJudgment, ResearchQuestion, SearchExecution, SearchOccurrence)
from .dataset import MiningDataset

HISTORICAL_STUDY = "planning-mining-2026-12-01"


def read_jsonl(path) -> list[dict]:
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8-sig").splitlines() if line.strip()]


S, I, B, L, M = to_str, to_int, to_bool, to_strings, to_mapping
_REQ = {"required": True}
SPECS = {
    "configuration": {**{f: (S, {}) for f in ("label", "planner_prompt", "schema", "selector", "query_strategy",
                                             "screening", "adaptive_policy", "generation_group")},
                      "configuration_id": (S, _REQ), "attributes": (M, {})},
    "search": {**{f: (S, {}) for f in ("plan_id", "query_id", "expression", "error", "execution_key", "cache",
                                      "physical_id", "generation_id")},
               **{f: (S, _REQ) for f in ("search_id", "configuration_id", "question_id", "source", "status")},
               **{f: (I, {}) for f in ("allocated_slots", "native_total", "order")},
               "lost_records": (I, {"default": 0}), "reserve": (B, {"default": False})},
    "paper": {**{f: (S, {}) for f in ("native_id", "pmid", "doi", "arxiv_id", "title", "abstract")},
              "source": (S, _REQ), "year": (I, {}), "publication_types": (L, {})},
    "judgment": {"question_id": (S, _REQ), "paper_ref": (S, _REQ), "label": (I, {}),
                 **{f: (S, {"default": ""}) for f in ("assessor", "rationale", "provenance")},
                 "assessor_kind": (S, {"default": "unknown"}), "reviewed": (B, {"default": False})},
    "known_positive": {"question_id": (S, _REQ), "paper_ref": (S, _REQ),
                       "reference_source": (S, {"default": ""}), "note": (S, {"default": ""})},
    "question": {"question_id": (S, _REQ), "text": (S, {}), "concepts": (L, {}), "comparators": (L, {})},
    "concept": {**{f: (S, _REQ) for f in ("question_id", "paper_ref", "concept")}, "present": (B, _REQ),
                "kind": (S, {"default": "concept"}), "annotator": (S, {"default": ""})},
}


def from_tables(configurations: Iterable[dict], searches: Iterable[dict], occurrences: Iterable[dict],
                judgments: Iterable[dict] = (), known_positives: Iterable[dict] = (), questions: Iterable[dict] = (),
                concept_annotations: Iterable[dict] = (), **options) -> MiningDataset:
    """Build a dataset from flat rows with strict, non-truncating conversion (see ``coerce``).

    Occurrence rows carry DiscoveredPaper fields inline. A judgment with
    ``assessor_kind="human"`` must state ``reviewed`` explicitly (true/false); otherwise
    ``reviewed`` defaults to false. All row errors of a table are reported together.
    """
    def build(rows, kind, make):
        out, errors = [], []
        for n, row in enumerate(rows, 1):
            try:
                out.append(make(row, convert(row, SPECS[kind], f"{kind} row {n}")))
            except ContractError as exc:
                errors.append(str(exc) if str(exc).startswith(kind) else f"{kind} row {n}: {exc}")
        if errors:
            raise ContractError("; ".join(errors))
        return out

    def judgment(row, data):
        if data.get("assessor_kind") == "human" and is_missing(row.get("reviewed")):
            raise ContractError("human judgment must state reviewed explicitly (true or false)")
        return RelevanceJudgment(**{"label": None, **data})

    def occurrence(row, data):
        rank = to_int(row.get("rank"), "rank", required=True)
        search_id = to_str(row.get("search_id"), "search_id", required=True)
        return SearchOccurrence(search_id, rank, DiscoveredPaper(**data))

    return MiningDataset(build(configurations, "configuration", lambda r, d: ExperimentConfiguration(**d)),
                         build(searches, "search", lambda r, d: SearchExecution(**d)),
                         build(occurrences, "paper", occurrence),
                         build(judgments, "judgment", judgment),
                         build(known_positives, "known_positive", lambda r, d: KnownPositive(**d)),
                         build(questions, "question", lambda r, d: ResearchQuestion(**d)),
                         build(concept_annotations, "concept", lambda r, d: ConceptAnnotation(**d)), **options)


def _year(date) -> int | None:
    match = re.search(r"\b(1[89]\d\d|20\d\d)\b", str(date or ""))
    return int(match.group(1)) if match else None


def search_status(*, expression, error, total, returned) -> str:
    """Status for summary rows that list returned identifiers only (historical study)."""
    if not expression:
        return "compile_failed"
    if error:
        return "request_failed"
    if not returned:
        return "request_failed" if total else "zero_results"
    return "ok"


def classify_outcome(result: dict | None, *, expression) -> dict:
    """Classify one recorded runner outcome (raw.py result row or Stage 2A checkpoint).

    Returns ``status``, ``kept`` records, ``lost`` count, ``error``, ``cache`` and the
    ``physical_id`` hint (``original_search_id`` of a cache hit).
    """
    if result is None:
        return dict(status="pending", kept=[], lost=0, error=None, cache=None, physical_hint=None)
    cache = result.get("cache")
    if cache is not None and cache not in CACHE_VALUES:
        raise ContractError(f"unknown cache value {cache!r}")
    error = result.get("error")
    out = dict(kept=[], lost=0, error=error, cache=cache, physical_hint=result.get("original_search_id"))
    if not expression:
        return dict(out, status="compile_failed", cache=cache if cache == "not_submitted" else None)
    records = result.get("records") or []
    raw_ids = result.get("raw_ids") or []
    if error:
        if cache == "not_submitted":
            return dict(out, status="blocked")
        # A failed fetch after a successful ID search (PubMed ESearch ok, EFetch failed) leaves
        # placeholder rows: they are not usable papers, but the identified IDs are lost records.
        return dict(out, status="request_failed", lost=max(len(records), len(raw_ids)))
    if cache == "not_submitted":
        return dict(out, status="blocked", error="not_submitted")
    kept = [r for r in records if r.get("id") and not r.get("loss")]
    returned = max(len(records), len(raw_ids))
    if returned == 0:
        total = result.get("total")
        if total is None:
            return dict(out, status="request_failed", error="no_records_and_no_native_total")
        if to_int(total, "total") > 0:
            return dict(out, status="request_failed", error="empty_page_despite_positive_total")
        return dict(out, status="zero_results")
    return dict(out, status="ok", kept=kept, lost=returned - len(kept))


def _paper(source, r) -> DiscoveredPaper:
    return DiscoveredPaper(source=source, native_id=to_str(r.get("id"), "id"), doi=r.get("doi") or None,
                           title=r.get("title"), abstract=r.get("abstract"), year=_year(r.get("date")),
                           publication_types=tuple(t for t in (r.get("types") or ()) if t))


def from_raw_results(rows: Iterable[dict], configurations: Iterable[ExperimentConfiguration] | None = None, *,
                     configuration_of: Callable[[dict], str] = lambda r: r["arm"],
                     generation_group: str | None = None, judgments=(), known_positives=(), questions=(),
                     **options) -> MiningDataset:
    """Convert ``raw.py`` result rows (one row per logical search, not for Stage 2A).

    Records with a ``loss`` marker, and returned IDs without records, count as lost.
    ``cache=not_submitted`` with an error (open circuit) is ``blocked``, not a request.
    Cache hits keep their logical search and point at the original physical search.
    """
    rows = list(rows)
    configs = {c.configuration_id: c for c in (configurations or [])}
    searches, occurrences = [], []
    for row in rows:
        cid = configuration_of(row)
        configs.setdefault(cid, ExperimentConfiguration(cid, query_strategy=row.get("arm"),
                                                        generation_group=generation_group))
        outcome = classify_outcome(row, expression=row.get("expression"))
        searches.append(SearchExecution(
            search_id=row["search_id"], configuration_id=cid, question_id=row["question_id"], source=row["source"],
            status=outcome["status"], plan_id=row.get("plan_id") or f"{row['question_id']}:plan",
            query_id=f"{row['question_id']}.{row['subquery']}" if row.get("subquery") is not None else None,
            expression=row.get("expression"), allocated_slots=to_int(row.get("limit"), "limit"),
            native_total=to_int(row.get("total"), "total"), order=to_int(row.get("subquery"), "subquery"),
            lost_records=outcome["lost"], error=outcome["error"], cache=outcome["cache"],
            physical_id=outcome["physical_hint"] or row["search_id"],
            execution_key=json.dumps([row["source"], row.get("expression"), row.get("limit")])))
        for r in outcome["kept"]:
            occurrences.append(SearchOccurrence(row["search_id"], to_int(r.get("rank"), "rank", required=True),
                                                _paper(row["source"], r)))
    return MiningDataset(configs.values(), searches, occurrences, judgments, known_positives, questions, **options)


def load_planning_mining_study(directory, *, include_labels: bool = True) -> MiningDataset:
    """Load the published 2026-12-01 study. All five arms reuse one fixed plan per question,
    so they are recorded as one shared generation group (paired, not independent)."""
    directory = Path(directory)
    searches, occurrences, arms = [], [], []
    for row in read_jsonl(directory / "searches.jsonl"):
        question, step, arm = row["search"].split(".")
        if arm not in arms:
            arms.append(arm)
        ids = row.get("native_ids") or []
        status = search_status(expression=row.get("expression"), error=row.get("error"), total=row.get("n"),
                               returned=len(ids))
        searches.append(SearchExecution(
            search_id=row["search"], configuration_id=arm, question_id=question, source=row["source"], status=status,
            plan_id=f"{question}:fixture-plan", query_id=f"{question}.{step}", expression=row.get("expression"),
            allocated_slots=row.get("limit"), native_total=row.get("n"), order=int(step), error=row.get("error"),
            cache=row.get("cache"), physical_id=row["search"],
            execution_key=json.dumps([row["source"], row.get("expression"), row.get("limit")])))
        for rank, native in enumerate(ids, 1):
            occurrences.append(SearchOccurrence(row["search"], rank, DiscoveredPaper(row["source"], native_id=native)))
    configs = [ExperimentConfiguration(a, label=f"query formulation: {a}", query_strategy=a,
                                       generation_group=f"{HISTORICAL_STUDY}:fixed-plans") for a in arms]
    judgments = []
    if include_labels and (directory / "labels.jsonl").exists():
        for row in read_jsonl(directory / "labels.jsonl"):
            judgments.append(RelevanceJudgment(
                row["question"], row["identifier"], int(row["overall"]), assessor=row.get("assessor", ""),
                assessor_kind="model", reviewed=False, rationale=row.get("rationale", ""),
                provenance=f"{HISTORICAL_STUDY}/labels.jsonl (question-level 'overall' grade)"))
    return MiningDataset(configs, searches, occurrences, judgments)


def configuration_from_planner_row(row: dict, *, query_strategy: str | None = None, screening: str | None = None,
                                   adaptive_policy: str | None = None) -> ExperimentConfiguration:
    """Describe a Stage 1B arm from a planner/selector row without importing or changing it.

    In shared-projection mode one generation per (question, prompt, repetition) is
    projected to S0/S1/S2 and viewed through several selectors. Arms derived from the same
    campaign, prompt, generation schema and repetition therefore share one
    ``generation_group`` and are paired, not independent. Use ``planner_plan_id`` for the
    per-question plan identifier of a search.
    """
    prompt = row.get("prompt_variant")
    schema = row.get("schema")
    selector = row.get("selector") or row.get("selection_policy") or row.get("actual_selector")
    parts = [p for p in (prompt, schema, selector, query_strategy, screening, adaptive_policy) if p]
    group = ":".join(str(row.get(k, "?")) for k in ("campaign_id", "prompt_variant", "generation_schema"))
    return ExperimentConfiguration(
        "|".join(parts), label=row.get("variant", ""), planner_prompt=prompt, schema=schema, selector=selector,
        query_strategy=query_strategy, screening=screening, adaptive_policy=adaptive_policy,
        generation_group=f"{group}:r{row.get('repetition', '?')}",
        attributes={k: row[k] for k in ("campaign_id", "generation_schema", "schema_mode", "repetition")
                    if k in row})


def planner_generation_id(row: dict) -> str:
    """Question-level generation identity: one planner call within one campaign."""
    return f"{row['campaign_id']}|{row['call_id']}"


def planner_plan_id(row: dict) -> str:
    """Per-question plan provenance: campaign, call, projected schema, requested and actual
    selector. Distinct campaigns never collide. The planner's own content plan IDs
    (``ordered_plan_id``) are separate and unchanged."""
    requested = row.get("selector") or row.get("selection_policy")
    return "|".join(str(v) for v in (row["campaign_id"], row["call_id"], row.get("schema"), requested,
                                      row.get("actual_selector") or requested))
