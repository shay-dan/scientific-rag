"""Validated in-memory evaluation dataset with resolved paper identities and mappings."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import asdict
from typing import Iterable, Sequence

from .contracts import (ConceptAnnotation, ContractError, ExperimentConfiguration, KnownPositive,
                        RelevanceJudgment, ResearchQuestion, SearchExecution, SearchOccurrence)
from .identity import identifiers_of, key, parse_reference, possible_duplicates, resolve

SEARCH_FIELDS = set(SearchExecution.__dataclass_fields__)


class MiningDataset:
    """Immutable-by-convention container. All validation happens at construction.

    ``judgment_conflicts``: ``"error"`` (default) rejects two different labels for one
    (question, paper); ``"unjudged"`` keeps the pair unjudged and reports the conflict.
    """

    def __init__(self, configurations: Iterable[ExperimentConfiguration], searches: Iterable[SearchExecution],
                 occurrences: Iterable[SearchOccurrence], judgments: Iterable[RelevanceJudgment] = (),
                 known_positives: Iterable[KnownPositive] = (), questions: Iterable[ResearchQuestion] = (),
                 concept_annotations: Iterable[ConceptAnnotation] = (), *, judgment_conflicts: str = "error"):
        if judgment_conflicts not in ("error", "unjudged"):
            raise ValueError("judgment_conflicts must be 'error' or 'unjudged'")
        configurations, searches = list(configurations), list(searches)
        known_positives, questions = list(known_positives), list(questions)
        concept_annotations = list(concept_annotations)
        self._inputs = dict(configurations=configurations, searches=searches, known_positives=known_positives,
                            questions=questions, concept_annotations=concept_annotations,
                            judgment_conflicts=judgment_conflicts)
        self.configurations = _unique({c.configuration_id: c for c in configurations}, configurations,
                                      "configuration_id")
        self.searches = _unique({s.search_id: s for s in searches}, searches, "search_id")
        self.occurrences = list(occurrences)
        self.questions = {q.question_id: q for q in questions}
        errors = []
        for s in self.searches.values():
            if s.configuration_id not in self.configurations:
                errors.append(f"search {s.search_id} references unknown configuration {s.configuration_id}")
        per_search = Counter()
        seen = set()
        for o in self.occurrences:
            if o.search_id not in self.searches:
                errors.append(f"occurrence {o.record_id} references unknown search")
                continue
            if o.record_id in seen:
                errors.append(f"duplicate occurrence rank {o.record_id}")
            seen.add(o.record_id)
            per_search[o.search_id] += 1
        for s in self.searches.values():
            n = per_search[s.search_id]
            if s.status != "ok" and n:
                errors.append(f"search {s.search_id} has status {s.status} but {n} occurrences")
            if s.status == "ok" and n == 0 and s.lost_records == 0:
                errors.append(f"search {s.search_id} has status ok but returned no records; use zero_results")
        if errors:
            raise ContractError("; ".join(errors))

        records = []
        for o in self.occurrences:
            ids, invalid = identifiers_of(**o.paper.identifier_fields())
            kind = o.paper.native_kind()
            native = key(kind, ids[kind]) if kind and kind in ids else None
            records.append((o.record_id, ids, native, invalid))
        self.resolution = resolve(records)
        self.occurrence_paper = self.resolution.record_to_paper
        self.paper_meta = {}
        for o in self.occurrences:
            pkey = self.occurrence_paper[o.record_id]
            meta = self.paper_meta.setdefault(pkey, dict(title=o.paper.title, year=o.paper.year,
                                                         abstract=o.paper.abstract, sources=set()))
            meta["sources"].add(o.paper.source)
            for name in ("title", "year", "abstract"):
                if not meta[name] and getattr(o.paper, name):
                    meta[name] = getattr(o.paper, name)

        # Judgments: per (question, paper). None = explicitly unjudged.
        self.judgments = list(judgments)
        self.labels: dict[tuple[str, str], int | None] = {}
        self.judgment_records: dict[tuple[str, str], list[RelevanceJudgment]] = defaultdict(list)
        self.unmatched_judgments: list[RelevanceJudgment] = []
        self.judgment_conflicts: list[dict] = []
        for j in self.judgments:
            pkey = self.resolution.lookup(j.paper_ref)
            if pkey is None:
                self.unmatched_judgments.append(j)
                continue
            self.judgment_records[j.question_id, pkey].append(j)
        for pair, items in self.judgment_records.items():
            labels = {j.label for j in items if j.label is not None}
            if len(labels) > 1:
                if judgment_conflicts == "error":
                    raise ContractError(f"conflicting labels {sorted(labels)} for {pair}")
                self.judgment_conflicts.append({"question_id": pair[0], "paper_key": pair[1],
                                                "labels": sorted(labels)})
                self.labels[pair] = None
            else:
                self.labels[pair] = labels.pop() if labels else None

        self.known_positives: dict[str, set[str]] = defaultdict(set)
        self.unparseable_known_positives: list[KnownPositive] = []
        for kp in known_positives:
            pkey = self.resolution.lookup(kp.paper_ref) or parse_reference(kp.paper_ref)
            if pkey is None:
                self.unparseable_known_positives.append(kp)
                pkey = f"unresolved:{kp.paper_ref.strip()}"
            self.known_positives[kp.question_id].add(pkey)

        self.concepts: dict[tuple[str, str, str, str], bool] = {}
        self.unmatched_concept_annotations: list[ConceptAnnotation] = []
        for a in concept_annotations:
            pkey = self.resolution.lookup(a.paper_ref)
            if pkey is None:
                self.unmatched_concept_annotations.append(a)
                continue
            k = (a.question_id, pkey, a.kind, a.concept)
            if k in self.concepts and self.concepts[k] != a.present:
                raise ContractError(f"conflicting concept annotations for {k}")
            self.concepts[k] = a.present

    def with_judgments(self, judgments: Iterable[RelevanceJudgment], *, replace: bool = False) -> "MiningDataset":
        """Return a new dataset with added (or replacing) judgments; this one is unchanged."""
        i = self._inputs
        merged = list(judgments) if replace else [*self.judgments, *judgments]
        return MiningDataset(i["configurations"], i["searches"], self.occurrences, merged, i["known_positives"],
                             i["questions"], i["concept_annotations"], judgment_conflicts=i["judgment_conflicts"])

    # ------------------------------------------------------------------ lookups
    def attribute(self, search: SearchExecution, name: str):
        if name in SEARCH_FIELDS:
            return getattr(search, name)
        return self.configurations[search.configuration_id].get(name)

    def select(self, **filters) -> list[SearchExecution]:
        """Searches whose search/configuration attribute equals each filter value.

        A filter value may be a collection (list/tuple/set) meaning "any of".
        """
        out = []
        for s in self.searches.values():
            ok = True
            for name, wanted in filters.items():
                value = self.attribute(s, name)
                ok = value in wanted if isinstance(wanted, (list, tuple, set, frozenset)) else value == wanted
                if not ok:
                    break
            if ok:
                out.append(s)
        return sorted(out, key=_search_order)

    def group(self, by: Sequence[str], searches: Iterable[SearchExecution] | None = None):
        groups = defaultdict(list)
        for s in (self.searches.values() if searches is None else searches):
            groups[tuple(self.attribute(s, name) for name in by)].append(s)
        return {k: sorted(v, key=_search_order) for k, v in sorted(groups.items(), key=lambda kv: tuple(map(str, kv[0])))}

    def occurrences_of(self, searches: Iterable[SearchExecution]) -> list[SearchOccurrence]:
        ids = {s.search_id for s in searches}
        return sorted((o for o in self.occurrences if o.search_id in ids), key=lambda o: (o.search_id, o.rank))

    def units(self, searches: Iterable[SearchExecution]) -> set[tuple[str, str]]:
        """Unique (question_id, paper_key) units discovered by the given searches."""
        return {(self.searches[o.search_id].question_id, self.occurrence_paper[o.record_id])
                for o in self.occurrences_of(searches)}

    def label(self, question_id: str, paper_key: str) -> int | None:
        return self.labels.get((question_id, paper_key))

    # ------------------------------------------------------------------ tables
    def search_table(self) -> list[dict]:
        counts = Counter(o.search_id for o in self.occurrences)
        rows = []
        for s in sorted(self.searches.values(), key=_search_order):
            row = asdict(s)
            row.update(_config_columns(self.configurations[s.configuration_id]), occurrences=counts[s.search_id])
            rows.append(row)
        return rows

    def occurrence_table(self) -> list[dict]:
        rows = []
        for o in sorted(self.occurrences, key=lambda o: (o.search_id, o.rank)):
            s = self.searches[o.search_id]
            pkey = self.occurrence_paper[o.record_id]
            rows.append(dict(record_id=o.record_id, search_id=s.search_id, configuration_id=s.configuration_id,
                             question_id=s.question_id, plan_id=s.plan_id, query_id=s.query_id, source=o.paper.source,
                             rank=o.rank, native_id=o.paper.native_id, paper_key=pkey,
                             identity_status=self.resolution.papers[pkey].status,
                             label=self.label(s.question_id, pkey)))
        return rows

    def paper_table(self) -> list[dict]:
        """One row per unique (question, paper) with its query/plan/experiment mappings."""
        acc = {}
        for o in self.occurrences:
            s = self.searches[o.search_id]
            pkey = self.occurrence_paper[o.record_id]
            row = acc.setdefault((s.question_id, pkey), dict(
                configuration_ids=set(), plan_ids=set(), query_ids=set(), search_ids=set(), occurrences=0, best_rank=None))
            row["configuration_ids"].add(s.configuration_id)
            for name, value in (("plan_ids", s.plan_id), ("query_ids", s.query_id), ("search_ids", s.search_id)):
                if value is not None:
                    row[name].add(value)
            row["occurrences"] += 1
            row["best_rank"] = o.rank if row["best_rank"] is None else min(row["best_rank"], o.rank)
        rows = []
        for (q, pkey), row in sorted(acc.items()):
            paper = self.resolution.papers[pkey]
            meta = self.paper_meta[pkey]
            label = self.label(q, pkey)
            rows.append(dict(question_id=q, paper_key=pkey, identity_status=paper.status,
                             identifiers=";".join(sorted(key(k, v) for k, vals in paper.identifiers.items() for v in vals)),
                             merged_by=";".join(sorted(paper.merge_basis)), sources=";".join(sorted(meta["sources"])),
                             title=meta["title"], year=meta["year"], label=label,
                             judged=label is not None, known_positive=pkey in self.known_positives.get(q, ()),
                             **{k: (sorted(v) if isinstance(v, set) else v) for k, v in row.items()}))
        return rows

    def identity_report(self) -> dict:
        identified = {k: dict(title=m["title"], year=m["year"]) for k, m in self.paper_meta.items()
                      if self.resolution.papers[k].status != "unidentified"}
        statuses = Counter(p.status for p in self.resolution.papers.values())
        return dict(papers=len(self.resolution.papers), statuses=dict(statuses),
                    cross_identifier_merges=sum(bool(p.merge_basis) for p in self.resolution.papers.values()),
                    conflicts=self.resolution.conflicts, invalid_identifiers=self.resolution.invalid_identifiers,
                    possible_duplicates=possible_duplicates(identified))

    def judgment_report(self) -> dict:
        kinds = Counter((j.assessor_kind, j.reviewed) for j in self.judgments)
        return dict(judgments=len(self.judgments), judged_pairs=sum(v is not None for v in self.labels.values()),
                    explicit_unjudged_pairs=sum(v is None for v in self.labels.values()),
                    gold_judgments=sum(j.is_gold for j in self.judgments),
                    non_gold_judgments=sum(not j.is_gold for j in self.judgments),
                    by_assessor_kind={f"{k}{'' if r else ' (unreviewed)'}": n for (k, r), n in sorted(kinds.items())},
                    unmatched=[asdict(j) for j in self.unmatched_judgments], conflicts=self.judgment_conflicts,
                    known_positives={q: len(v) for q, v in sorted(self.known_positives.items())},
                    unparseable_known_positives=[asdict(k) for k in self.unparseable_known_positives],
                    unmatched_concept_annotations=[asdict(a) for a in self.unmatched_concept_annotations])

    def generation_report(self) -> list[dict]:
        """Configurations that share an upstream generation are not independent samples."""
        groups = defaultdict(list)
        for c in self.configurations.values():
            groups[c.generation_group].append(c.configuration_id)
        return [dict(generation_group=g, configuration_ids=sorted(ids), independent=len(ids) == 1 and g is not None,
                     note="shared generation: arms are paired, not independent" if len(ids) > 1 else
                     ("generation group not recorded" if g is None else ""))
                for g, ids in sorted(groups.items(), key=lambda kv: str(kv[0]))]


def _unique(mapping, items, name):
    if len(mapping) != len(items):
        dupes = [k for k, n in Counter(getattr(i, name) for i in items).items() if n > 1]
        raise ContractError(f"duplicate {name}: {sorted(dupes)}")
    return mapping


def _search_order(s: SearchExecution):
    return (s.question_id, s.configuration_id, s.order if s.order is not None else 10**9, s.search_id)


def _config_columns(c: ExperimentConfiguration) -> dict:
    row = {f"config_{k}": v for k, v in asdict(c).items() if k not in ("configuration_id", "attributes")}
    row.update({f"config_attr_{k}": v for k, v in c.attributes.items()})
    return row
