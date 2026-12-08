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

from .contracts import (ConceptAnnotation, DiscoveredPaper, ExperimentConfiguration, KnownPositive,
                        RelevanceJudgment, ResearchQuestion, SearchExecution, SearchOccurrence)
from .dataset import MiningDataset

HISTORICAL_STUDY = "planning-mining-2026-12-01"


def read_jsonl(path) -> list[dict]:
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def _pick(cls, row: dict) -> dict:
    return {k: v for k, v in row.items() if k in cls.__dataclass_fields__ and v is not None and v == v}


def from_tables(configurations: Iterable[dict], searches: Iterable[dict], occurrences: Iterable[dict],
                judgments: Iterable[dict] = (), known_positives: Iterable[dict] = (), questions: Iterable[dict] = (),
                concept_annotations: Iterable[dict] = (), **options) -> MiningDataset:
    """Build a dataset from flat rows. Occurrence rows carry DiscoveredPaper fields inline."""
    def occurrence(row):
        paper = _pick(DiscoveredPaper, row)
        if "publication_types" in paper and isinstance(paper["publication_types"], str):
            paper["publication_types"] = tuple(t for t in paper["publication_types"].split(";") if t)
        return SearchOccurrence(row["search_id"], int(row["rank"]), DiscoveredPaper(**paper))

    def search(row):
        data = _pick(SearchExecution, row)
        for name in ("allocated_slots", "native_total", "order", "lost_records"):
            if name in data and data[name] != "":
                data[name] = int(data[name])
            elif name in data:
                del data[name]
        if "reserve" in data and isinstance(data["reserve"], str):
            data["reserve"] = data["reserve"].strip().lower() in ("1", "true", "yes")
        return SearchExecution(**data)

    def judgment(row):
        data = _pick(RelevanceJudgment, row)
        label = data.get("label")
        data["label"] = None if label in (None, "") else int(label)
        return RelevanceJudgment(**data)

    return MiningDataset([ExperimentConfiguration(**_pick(ExperimentConfiguration, r)) for r in configurations],
                         [search(r) for r in searches], [occurrence(r) for r in occurrences],
                         [judgment(r) for r in judgments],
                         [KnownPositive(**_pick(KnownPositive, r)) for r in known_positives],
                         [ResearchQuestion(**_pick(ResearchQuestion, r)) for r in questions],
                         [ConceptAnnotation(**_pick(ConceptAnnotation, r)) for r in concept_annotations], **options)


def _year(date) -> int | None:
    match = re.search(r"\b(1[89]\d\d|20\d\d)\b", str(date or ""))
    return int(match.group(1)) if match else None


def search_status(*, expression, error, total, returned) -> str:
    if not expression:
        return "compile_failed"
    if error:
        return "request_failed"
    if not returned:
        return "zero_results"
    return "ok"


def from_raw_results(rows: Iterable[dict], configurations: Iterable[ExperimentConfiguration] | None = None, *,
                     configuration_of: Callable[[dict], str] = lambda r: r["arm"],
                     generation_group: str | None = None, judgments=(), known_positives=(), questions=(),
                     **options) -> MiningDataset:
    """Convert ``raw.py`` result rows. Records with a ``loss`` marker count as lost, not occurrences."""
    rows = list(rows)
    configs = {c.configuration_id: c for c in (configurations or [])}
    searches, occurrences = [], []
    for row in rows:
        cid = configuration_of(row)
        configs.setdefault(cid, ExperimentConfiguration(cid, query_strategy=row.get("arm"),
                                                        generation_group=generation_group))
        records = row.get("records") or []
        kept = [r for r in records if not r.get("loss") and r.get("id")]
        lost = len(records) - len(kept)
        status = search_status(expression=row.get("expression"), error=row.get("error"), total=row.get("total"),
                               returned=len(records) or len(row.get("raw_ids") or []))
        if status != "ok":  # failed fetches leave placeholder rows; they are not returned records
            kept, lost = [], 0
        searches.append(SearchExecution(
            search_id=row["search_id"], configuration_id=cid, question_id=row["question_id"], source=row["source"],
            status=status, plan_id=row.get("plan_id") or f"{row['question_id']}:plan",
            query_id=f"{row['question_id']}.{row['subquery']}" if row.get("subquery") is not None else None,
            expression=row.get("expression"), allocated_slots=row.get("limit"), native_total=row.get("total"),
            order=row.get("subquery"), lost_records=lost, error=row.get("error"),
            execution_key=json.dumps([row["source"], row.get("expression"), row.get("limit")])))
        for r in kept:
            native = str(r["id"])
            occurrences.append(SearchOccurrence(row["search_id"], int(r["rank"]), DiscoveredPaper(
                source=row["source"], native_id=native, doi=r.get("doi") or None, title=r.get("title"),
                abstract=r.get("abstract"), year=_year(r.get("date")), publication_types=tuple(r.get("types") or ()))))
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
    selector = row.get("selection_policy") or row.get("actual_selector")
    parts = [p for p in (prompt, schema, selector, query_strategy, screening, adaptive_policy) if p]
    group = ":".join(str(row.get(k, "?")) for k in ("campaign_id", "prompt_variant", "generation_schema"))
    return ExperimentConfiguration(
        "|".join(parts), label=row.get("variant", ""), planner_prompt=prompt, schema=schema, selector=selector,
        query_strategy=query_strategy, screening=screening, adaptive_policy=adaptive_policy,
        generation_group=f"{group}:r{row.get('repetition', '?')}",
        attributes={k: row[k] for k in ("campaign_id", "generation_schema", "schema_mode", "repetition")
                    if k in row})


def planner_plan_id(row: dict) -> str:
    """Per-question plan identity: the upstream call plus the projected schema and selector."""
    selector = row.get("selection_policy") or row.get("actual_selector")
    return f"{row['call_id']}|{row.get('schema')}|{selector}"
