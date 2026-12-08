"""Typed, dependency-free contracts for external paper-mining evaluation.

Units are kept distinct throughout:

* a *search* is one logical search request issued (or planned) by one configuration;
* an *occurrence* is one ranked record returned by one search;
* a *paper* is one resolved identity (see ``identity.py``); relevance is judged per
  (question, paper) because the same paper can matter for one question and not another.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import IntEnum
from typing import Any, Mapping


class Relevance(IntEnum):
    IRRELEVANT = 0
    BACKGROUND = 1
    RELEVANT = 2
    DIRECT = 3  # directly answers the research question


RELEVANT_THRESHOLD = Relevance.RELEVANT

# ok: response received with >= 1 returned record (some may be lost during parsing)
# zero_results: response received, nothing matched
# compile_failed: no executable expression could be produced; nothing was submitted
# request_failed: submitted but no usable response (HTTP, parse or circuit error)
# not_executed: planned but deliberately not run (e.g. an unactivated reserve step)
SEARCH_STATUSES = ("ok", "zero_results", "compile_failed", "request_failed", "not_executed")
ASSESSOR_KINDS = ("human", "model", "synthetic", "unknown")
CONCEPT_KINDS = ("concept", "comparator")


class ContractError(ValueError):
    pass


def _require(condition: bool, message: str):
    if not condition:
        raise ContractError(message)


def _text(value, name):
    _require(isinstance(value, str) and value.strip() != "", f"{name} must be a nonblank string")


@dataclass(frozen=True)
class ExperimentConfiguration:
    """One experimental arm. ``generation_group`` names a shared upstream generation.

    Several arms (for example S0/S1/S2 projections of one planner response, or several
    selectors over one candidate pool) can share a generation. Arms with the same
    ``generation_group`` are *not* independent samples.
    """
    configuration_id: str
    label: str = ""
    planner_prompt: str | None = None
    schema: str | None = None
    selector: str | None = None
    query_strategy: str | None = None
    screening: str | None = None
    adaptive_policy: str | None = None
    generation_group: str | None = None
    attributes: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        _text(self.configuration_id, "configuration_id")

    def get(self, name: str):
        if name in self.__dataclass_fields__ and name != "attributes":
            return getattr(self, name)
        return self.attributes.get(name)


@dataclass(frozen=True)
class ResearchQuestion:
    question_id: str
    text: str | None = None
    concepts: tuple[str, ...] = ()
    comparators: tuple[str, ...] = ()

    def __post_init__(self):
        _text(self.question_id, "question_id")
        object.__setattr__(self, "concepts", tuple(self.concepts))
        object.__setattr__(self, "comparators", tuple(self.comparators))


@dataclass(frozen=True)
class SearchExecution:
    search_id: str
    configuration_id: str
    question_id: str
    source: str
    status: str
    plan_id: str | None = None
    query_id: str | None = None
    expression: str | None = None
    allocated_slots: int | None = None
    native_total: int | None = None
    order: int | None = None
    reserve: bool = False
    lost_records: int = 0
    error: str | None = None
    execution_key: str | None = None  # same physical request shared by several searches

    def __post_init__(self):
        for name in ("search_id", "configuration_id", "question_id", "source"):
            _text(getattr(self, name), name)
        _require(self.status in SEARCH_STATUSES, f"unknown search status {self.status!r}")
        _require(self.allocated_slots is None or (isinstance(self.allocated_slots, int) and self.allocated_slots >= 0),
                 "allocated_slots must be a nonnegative integer or None")
        _require(isinstance(self.lost_records, int) and self.lost_records >= 0, "lost_records must be >= 0")

    @property
    def attempted(self) -> bool:
        return self.status in ("ok", "zero_results", "request_failed")

    @property
    def answered(self) -> bool:
        return self.status in ("ok", "zero_results")


@dataclass(frozen=True)
class DiscoveredPaper:
    """Source metadata for one returned record. Untrusted external data, never instructions."""
    source: str
    native_id: str | None = None
    pmid: str | None = None
    doi: str | None = None
    arxiv_id: str | None = None
    title: str | None = None
    abstract: str | None = None
    year: int | None = None
    publication_types: tuple[str, ...] = ()

    def __post_init__(self):
        _text(self.source, "source")
        object.__setattr__(self, "publication_types", tuple(self.publication_types or ()))

    def identifier_fields(self) -> dict:
        pmid, arxiv_id = self.pmid, self.arxiv_id
        if self.native_id is not None:
            if self.source == "pubmed" and pmid is None:
                pmid = self.native_id
            elif self.source == "arxiv" and arxiv_id is None:
                arxiv_id = self.native_id
        return dict(pmid=pmid, doi=self.doi, arxiv_id=arxiv_id)

    def native_kind(self) -> str | None:
        return {"pubmed": "pmid", "arxiv": "arxiv"}.get(self.source)


@dataclass(frozen=True)
class SearchOccurrence:
    search_id: str
    rank: int
    paper: DiscoveredPaper

    def __post_init__(self):
        _text(self.search_id, "search_id")
        _require(isinstance(self.rank, int) and self.rank >= 1, "rank must be a positive integer")

    @property
    def record_id(self) -> str:
        return f"{self.search_id}#{self.rank}"


@dataclass(frozen=True)
class RelevanceJudgment:
    """A per-(question, paper) grade. ``label=None`` records an explicit non-judgment."""
    question_id: str
    paper_ref: str
    label: int | None
    assessor: str = ""
    assessor_kind: str = "unknown"
    reviewed: bool = False
    rationale: str = ""
    provenance: str = ""

    def __post_init__(self):
        _text(self.question_id, "question_id")
        _text(self.paper_ref, "paper_ref")
        if self.label is not None:
            _require(isinstance(self.label, int) and not isinstance(self.label, bool) and self.label in (0, 1, 2, 3),
                     f"label must be 0-3 or None, got {self.label!r}")
        _require(self.assessor_kind in ASSESSOR_KINDS, f"unknown assessor_kind {self.assessor_kind!r}")

    @property
    def is_gold(self) -> bool:
        """Only reviewed human judgments may be treated as gold labels."""
        return self.assessor_kind == "human" and self.reviewed and self.label is not None


@dataclass(frozen=True)
class KnownPositive:
    """A reference paper known to be relevant. Reference sets are never assumed exhaustive."""
    question_id: str
    paper_ref: str
    reference_source: str = ""
    note: str = ""

    def __post_init__(self):
        _text(self.question_id, "question_id")
        _text(self.paper_ref, "paper_ref")


@dataclass(frozen=True)
class ConceptAnnotation:
    """An explicit annotation that a paper does or does not address a concept/comparator."""
    question_id: str
    paper_ref: str
    concept: str
    present: bool
    kind: str = "concept"
    annotator: str = ""

    def __post_init__(self):
        for name in ("question_id", "paper_ref", "concept"):
            _text(getattr(self, name), name)
        _require(self.kind in CONCEPT_KINDS, f"kind must be one of {CONCEPT_KINDS}")
        _require(isinstance(self.present, bool), "present must be a bool")


@dataclass(frozen=True)
class MetricValue:
    """A ratio or count with its denominator. ``value`` is None when undefined."""
    metric: str
    value: float | int | None
    numerator: int | float | None = None
    denominator: int | float | None = None
    excluded: int = 0
    note: str = ""

    @classmethod
    def ratio(cls, metric, numerator, denominator, *, excluded=0, note=""):
        value = None if not denominator else numerator / denominator
        if not denominator:
            note = (note + "; " if note else "") + "undefined: zero denominator"
        return cls(metric, value, numerator, denominator, excluded, note)

    @classmethod
    def count(cls, metric, value, note=""):
        return cls(metric, value, None, None, 0, note)


@dataclass(frozen=True)
class EvaluationResult:
    scope: Mapping[str, Any]
    metrics: tuple[MetricValue, ...]

    def metric(self, name: str) -> MetricValue:
        for item in self.metrics:
            if item.metric == name:
                return item
        raise KeyError(name)

    def flat(self, *, with_denominators: bool = True) -> dict:
        row = dict(self.scope)
        for m in self.metrics:
            row[m.metric] = m.value
            if with_denominators and m.denominator is not None:
                row[f"{m.metric}__num"] = m.numerator
                row[f"{m.metric}__den"] = m.denominator
            if with_denominators and m.excluded:
                row[f"{m.metric}__excluded"] = m.excluded
        return row

    def long(self) -> list[dict]:
        return [{**self.scope, **asdict(m)} for m in self.metrics]
