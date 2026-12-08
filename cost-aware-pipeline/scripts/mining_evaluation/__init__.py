"""External paper-mining evaluation framework (offline, deterministic, stdlib-only).

Notebook use::

    from scripts.mining_evaluation import MiningEvaluation
    ev = MiningEvaluation.from_tables(**tables)          # or .from_raw_results / .historical
    ev.summary(by=("configuration_id", "question_id"), frame=True)
    ev.marginal(unit="query_id", frame=True)
    pool = ev.blind(seed="private-seed-2026")             # annotation export + private key
    ev = ev.with_annotations("completed.csv", pool.key, assessor_kind="human", reviewed=True)

See ``docs/mining-evaluation.md``. No network, model or provider access happens here.
"""
from __future__ import annotations

from pathlib import Path
from typing import Sequence

from . import adapters, blinding, exports, identity, metrics
from .blinding import AnnotationImport, AnnotationValidationError, BlindedPool, build_blinded_pool, import_annotations
from .contracts import (ConceptAnnotation, ContractError, DiscoveredPaper, EvaluationResult, ExperimentConfiguration,
                        KnownPositive, MetricValue, Relevance, RelevanceJudgment, ResearchQuestion, SearchExecution,
                        SearchOccurrence)
from .dataset import MiningDataset
from .identity import normalize_arxiv, normalize_doi, normalize_pmid, parse_reference

__all__ = [
    "MiningEvaluation", "MiningDataset", "Relevance", "ExperimentConfiguration", "ResearchQuestion",
    "SearchExecution", "SearchOccurrence", "DiscoveredPaper", "RelevanceJudgment", "KnownPositive",
    "ConceptAnnotation", "MetricValue", "EvaluationResult", "ContractError", "BlindedPool", "AnnotationImport",
    "AnnotationValidationError", "build_blinded_pool", "import_annotations", "normalize_pmid", "normalize_doi",
    "normalize_arxiv", "parse_reference", "adapters", "blinding", "exports", "identity", "metrics",
]


class MiningEvaluation:
    """Thin facade: every method returns plain rows, or a DataFrame when ``frame=True``."""

    def __init__(self, dataset: MiningDataset):
        self.dataset = dataset

    # construction -------------------------------------------------------
    @classmethod
    def from_tables(cls, **tables) -> "MiningEvaluation":
        return cls(adapters.from_tables(**tables))

    @classmethod
    def from_raw_results(cls, rows, **options) -> "MiningEvaluation":
        return cls(adapters.from_raw_results(rows, **options))

    @classmethod
    def historical(cls, directory, **options) -> "MiningEvaluation":
        return cls(adapters.load_planning_mining_study(directory, **options))

    # tables ---------------------------------------------------------------
    @staticmethod
    def _out(rows, frame):
        return exports.to_frame(rows) if frame else rows

    def summary(self, by: Sequence[str] = ("configuration_id", "question_id"), *, frame=False, long=False, **filters):
        results = metrics.summarize(self.dataset, by, **filters)
        rows = [r for res in results for r in res.long()] if long else [res.flat() for res in results]
        return self._out(rows, frame)

    def results(self, by: Sequence[str] = ("configuration_id", "question_id"), **filters):
        return metrics.summarize(self.dataset, by, **filters)

    def papers(self, *, frame=False):
        return self._out(self.dataset.paper_table(), frame)

    def occurrences(self, *, frame=False):
        return self._out(self.dataset.occurrence_table(), frame)

    def searches(self, *, frame=False):
        return self._out(self.dataset.search_table(), frame)

    def marginal(self, within=("configuration_id", "question_id"), unit="search_id", *, frame=False, **filters):
        return self._out(metrics.marginal_contributions(self.dataset, within, unit, **filters), frame)

    def overlap(self, by="configuration_id", *, relevant_only=False, frame=False, **filters):
        return self._out(metrics.configuration_overlap(self.dataset, by, relevant_only, **filters), frame)

    def coverage(self, by=("configuration_id",), *, relevant_only=False, summary=False, frame=False, **filters):
        rows = metrics.concept_coverage(self.dataset, by, relevant_only, **filters)
        if summary:
            rows = metrics.coverage_summary(rows, (*by, "question_id"))
        return self._out(rows, frame)

    def reports(self) -> dict:
        return dict(identity=self.dataset.identity_report(), judgments=self.dataset.judgment_report(),
                    generations=self.dataset.generation_report())

    # blinded annotation ---------------------------------------------------
    def blind(self, seed: str, **options) -> BlindedPool:
        return build_blinded_pool(self.dataset, seed, **options)

    def with_annotations(self, rows_or_path, key, *, assessor_kind: str, reviewed: bool, replace=False,
                         **options) -> "MiningEvaluation":
        """Import a validated annotation file bound to this dataset (see ``import_annotations``).

        ``replace=True`` replaces earlier judgments for the annotated pairs only.
        """
        imported = import_annotations(rows_or_path, key, assessor_kind=assessor_kind, reviewed=reviewed,
                                      dataset=self.dataset, **options)
        return MiningEvaluation(self.dataset.with_judgments(imported.judgments, replace=replace))

    # export ---------------------------------------------------------------
    def export(self, directory, by: Sequence[str] = ("configuration_id", "question_id")) -> dict:
        """Write CSV and JSON outputs. Returns {name: path}."""
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        written = {}
        tables = dict(summary=self.summary(by), summary_long=self.summary(by, long=True), papers=self.papers(),
                      occurrences=self.occurrences(), searches=self.searches(),
                      marginal_by_search=self.marginal(unit="search_id"),
                      marginal_by_query=self.marginal(unit="query_id"),
                      overlap=self.overlap(), overlap_relevant=self.overlap(relevant_only=True),
                      concept_coverage=self.coverage(), concept_coverage_summary=self.coverage(summary=True))
        for name, rows in tables.items():
            written[f"{name}.csv"] = str(exports.write_csv(directory / f"{name}.csv", rows))
        written["summary.json"] = str(exports.write_json(directory / "summary.json", tables["summary"]))
        written["reports.json"] = str(exports.write_json(directory / "reports.json", self.reports()))
        return written
