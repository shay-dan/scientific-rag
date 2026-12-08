"""Validated in-memory evaluation dataset with resolved paper identities and mappings."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import asdict
import hashlib
import json
from typing import Iterable, Sequence

from .contracts import (ConceptAnnotation, ContractError, ExperimentConfiguration, KnownPositive,
                        RelevanceJudgment, ResearchQuestion, SearchExecution, SearchOccurrence)
from .identity import identifiers_of, key, possible_duplicates, resolve

SEARCH_FIELDS = set(SearchExecution.__dataclass_fields__)
CONFIG_FIELDS = set(ExperimentConfiguration.__dataclass_fields__) - {"attributes"}
LABEL_POLICIES = ("all", "gold_only")


class MiningDataset:
    """Immutable-by-convention container. All validation happens at construction.

    ``judgment_conflicts``: ``"error"`` (default) rejects two different labels for one
    (question, paper); ``"unjudged"`` keeps the pair unjudged and reports the conflict.
    ``label_policy``: ``"all"`` (default) uses every judgment and marks results that rely on
    non-gold labels as provisional; ``"gold_only"`` ignores everything except reviewed
    human judgments (ignored judgments stay visible in ``judgment_report``).
    """

    def __init__(self, configurations: Iterable[ExperimentConfiguration], searches: Iterable[SearchExecution],
                 occurrences: Iterable[SearchOccurrence], judgments: Iterable[RelevanceJudgment] = (),
                 known_positives: Iterable[KnownPositive] = (), questions: Iterable[ResearchQuestion] = (),
                 concept_annotations: Iterable[ConceptAnnotation] = (), *, judgment_conflicts: str = "error",
                 label_policy: str = "all"):
        if judgment_conflicts not in ("error", "unjudged"):
            raise ValueError("judgment_conflicts must be 'error' or 'unjudged'")
        if label_policy not in LABEL_POLICIES:
            raise ValueError(f"label_policy must be one of {LABEL_POLICIES}")
        self.label_policy = label_policy
        configurations, searches = list(configurations), list(searches)
        known_positives, questions = list(known_positives), list(questions)
        concept_annotations = list(concept_annotations)
        self._inputs = dict(configurations=configurations, searches=searches, known_positives=known_positives,
                            questions=questions, concept_annotations=concept_annotations,
                            judgment_conflicts=judgment_conflicts, label_policy=label_policy)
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

        # One physical record (same physical search, same rank) attributed to several logical
        # searches is one record: its copies must agree, and they share one opaque key.
        records, physical_paper = [], {}
        for o in self.occurrences:
            pid = self.searches[o.search_id].physical_id
            physical = f"{pid}#{o.rank}" if pid else o.record_id
            if physical_paper.setdefault(physical, o.paper) != o.paper:
                errors.append(f"occurrence {o.record_id} differs from another copy of physical record {physical}")
            ids, invalid, contradictions = identifiers_of(**o.paper.identifier_fields())
            kind = o.paper.native_kind()
            native = key(kind, ids[kind]) if kind and kind in ids else None
            records.append((o.record_id, ids, native, invalid, contradictions, physical))
        if errors:
            raise ContractError("; ".join(errors))
        self.resolution = resolve(records)
        self.occurrence_paper = self.resolution.record_to_paper
        # Deterministic metadata: the record with the most complete metadata, ties broken by
        # record ID. The chosen record and source are recorded; merged versions are not
        # claimed to be identical evidence.
        by_paper = defaultdict(list)
        for o in self.occurrences:
            by_paper[self.occurrence_paper[o.record_id]].append(o)
        self.paper_meta = {}
        for pkey, occs in by_paper.items():
            chosen = min(occs, key=lambda o: (not o.paper.title, not o.paper.abstract, o.record_id))
            self.paper_meta[pkey] = dict(title=chosen.paper.title, year=chosen.paper.year,
                                         abstract=chosen.paper.abstract, metadata_record=chosen.record_id,
                                         metadata_source=chosen.paper.source,
                                         metadata_native_id=chosen.paper.native_id,
                                         sources={o.paper.source for o in occs})

        # Judgments: per (question, paper). None = explicitly unjudged. A judgment whose
        # reference is ambiguous, unparseable or not retrieved never acquires a paper.
        self.judgments = list(judgments)
        self.labels: dict[tuple[str, str], int | None] = {}
        self.label_provenance: dict[tuple[str, str], str] = {}
        self.judgment_records: dict[tuple[str, str], list[RelevanceJudgment]] = defaultdict(list)
        self.unmatched_judgments: list[tuple[RelevanceJudgment, str]] = []
        self.ignored_judgments: list[RelevanceJudgment] = []
        self.judgment_conflicts: list[dict] = []
        for j in self.judgments:
            if label_policy == "gold_only" and j.label is not None and not j.is_gold:
                self.ignored_judgments.append(j)
                continue
            status, pkey = self.resolution.classify(j.paper_ref)
            if status != "resolved":
                self.unmatched_judgments.append((j, status))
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
            if self.labels[pair] is not None:
                self.label_provenance[pair] = "gold" if any(j.is_gold for j in items if j.label is not None) \
                    else "provisional"

        # Known positives keep every reference in the denominator. Only references resolved to a
        # retrieved paper can be hits; ambiguous and unparseable references are counted apart.
        self.known_positives: dict[str, set[str]] = defaultdict(set)
        self.known_positive_status: dict[str, Counter] = defaultdict(Counter)
        self.unparseable_known_positives: list[KnownPositive] = []
        self.ambiguous_known_positives: list[KnownPositive] = []
        for kp in known_positives:
            status, pkey = self.resolution.classify(kp.paper_ref)
            if status == "unparseable":
                self.unparseable_known_positives.append(kp)
                pkey = f"unresolved-ref:{kp.paper_ref.strip()}"
            elif status == "ambiguous":
                self.ambiguous_known_positives.append(kp)
                pkey = f"ambiguous-ref:{pkey}"
            if pkey not in self.known_positives[kp.question_id]:
                self.known_positive_status[kp.question_id][status] += 1
            self.known_positives[kp.question_id].add(pkey)

        self.concepts: dict[tuple[str, str, str, str], bool] = {}
        self.unmatched_concept_annotations: list[ConceptAnnotation] = []
        self._fingerprint = None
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
        """Return a new dataset with added judgments; this one is unchanged.

        ``replace=True`` replaces only existing judgments for the same resolved
        (question, paper) pairs as the new ones; judgments for other pairs are kept.
        """
        i = self._inputs
        judgments = list(judgments)
        if replace:
            pairs = {(j.question_id, self.resolution.lookup(j.paper_ref)) for j in judgments}
            kept = [j for j in self.judgments if (j.question_id, self.resolution.lookup(j.paper_ref)) not in pairs
                    or self.resolution.lookup(j.paper_ref) is None]
        else:
            kept = list(self.judgments)
        return MiningDataset(i["configurations"], i["searches"], self.occurrences, [*kept, *judgments],
                             i["known_positives"], i["questions"], i["concept_annotations"],
                             judgment_conflicts=i["judgment_conflicts"], label_policy=i["label_policy"])

    def fingerprint(self) -> str:
        """SHA-256 of the evidence content (configurations, questions, searches, occurrences).

        Judgments, references and annotations are excluded, so adding labels keeps it stable.
        """
        if self._fingerprint is None:
            content = dict(
                configurations=sorted((asdict(c) for c in self.configurations.values()),
                                      key=lambda c: c["configuration_id"]),
                questions=sorted((asdict(q) for q in self.questions.values()), key=lambda q: q["question_id"]),
                searches=sorted((asdict(s) for s in self.searches.values()), key=lambda s: s["search_id"]),
                occurrences=sorted((dict(search_id=o.search_id, rank=o.rank, paper=asdict(o.paper))
                                    for o in self.occurrences), key=lambda o: (o["search_id"], o["rank"])))
            text = json.dumps(content, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=list)
            self._fingerprint = hashlib.sha256(text.encode()).hexdigest()
        return self._fingerprint

    # ------------------------------------------------------------------ lookups
    def check_fields(self, names: Iterable[str]) -> None:
        """Reject grouping/filter names that are neither search nor configuration fields."""
        attrs = {k for c in self.configurations.values() for k in c.attributes}
        unknown = [n for n in names if n not in SEARCH_FIELDS and n not in CONFIG_FIELDS and n not in attrs]
        if unknown:
            raise ValueError(f"unknown field(s) {unknown}; use SearchExecution or ExperimentConfiguration "
                             f"fields or configuration attributes")

    def attribute(self, search: SearchExecution, name: str):
        if name in SEARCH_FIELDS:
            return getattr(search, name)
        return self.configurations[search.configuration_id].get(name)

    def select(self, **filters) -> list[SearchExecution]:
        """Searches whose search/configuration attribute equals each filter value.

        A filter value may be a collection (list/tuple/set) meaning "any of".
        """
        self.check_fields(filters)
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
        self.check_fields(by)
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
                             label=self.label(s.question_id, pkey),
                             label_provenance=self.label_provenance.get((s.question_id, pkey))))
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
            items = [j for j in self.judgment_records.get((q, pkey), ()) if j.label is not None]
            rows.append(dict(question_id=q, paper_key=pkey, identity_status=paper.status,
                             identifiers=";".join(sorted(key(k, v) for k, vals in paper.identifiers.items() for v in vals)),
                             merged_by=";".join(sorted(paper.merge_basis)), sources=";".join(sorted(meta["sources"])),
                             title=meta["title"], year=meta["year"], metadata_record=meta["metadata_record"],
                             metadata_source=meta["metadata_source"], label=label,
                             judged=label is not None, label_provenance=self.label_provenance.get((q, pkey)),
                             label_assessors=";".join(sorted({f"{j.assessor_kind}{'' if j.reviewed else '(unreviewed)'}"
                                                              for j in items})),
                             known_positive=pkey in self.known_positives.get(q, ()),
                             **{k: (sorted(v) if isinstance(v, set) else v) for k, v in row.items()}))
        return rows

    def identity_report(self) -> dict:
        identified = {k: dict(title=m["title"], year=m["year"]) for k, m in self.paper_meta.items()
                      if self.resolution.papers[k].status in ("identified", "conflict")}
        statuses = Counter(p.status for p in self.resolution.papers.values())
        return dict(papers=len(self.resolution.papers), statuses=dict(sorted(statuses.items())),
                    cross_identifier_merges=sum(bool(p.merge_basis) for p in self.resolution.papers.values()),
                    conflicts=self.resolution.conflicts, ambiguous_identifiers=sorted(self.resolution.ambiguous),
                    quarantined=self.resolution.quarantined, invalid_identifiers=self.resolution.invalid_identifiers,
                    possible_duplicates=possible_duplicates(identified))

    def judgment_report(self) -> dict:
        kinds = Counter((j.assessor_kind, j.reviewed) for j in self.judgments)
        provenance = Counter(self.label_provenance.values())
        return dict(label_policy=self.label_policy,
                    label_status=label_status(provenance["gold"], provenance["provisional"]),
                    judgments=len(self.judgments), judged_pairs=sum(v is not None for v in self.labels.values()),
                    gold_pairs=provenance["gold"], provisional_pairs=provenance["provisional"],
                    explicit_unjudged_pairs=sum(v is None for v in self.labels.values()),
                    gold_judgments=sum(j.is_gold for j in self.judgments),
                    non_gold_judgments=sum(not j.is_gold for j in self.judgments),
                    ignored_by_label_policy=len(self.ignored_judgments),
                    by_assessor_kind={f"{k}{'' if r else ' (unreviewed)'}": n for (k, r), n in sorted(kinds.items())},
                    unmatched=[dict(asdict(j), reason=reason) for j, reason in self.unmatched_judgments],
                    conflicts=self.judgment_conflicts,
                    known_positives={q: len(v) for q, v in sorted(self.known_positives.items())},
                    known_positive_resolution={q: dict(sorted(c.items()))
                                               for q, c in sorted(self.known_positive_status.items())},
                    unparseable_known_positives=[asdict(k) for k in self.unparseable_known_positives],
                    ambiguous_known_positives=[asdict(k) for k in self.ambiguous_known_positives],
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

    def question_generation_report(self) -> list[dict]:
        """Question-level pairing: arms whose searches for one question come from one generation."""
        groups = defaultdict(lambda: dict(configurations=set(), plans=set()))
        for s in self.searches.values():
            if s.generation_id is not None:
                g = groups[s.question_id, s.generation_id]
                g["configurations"].add(s.configuration_id)
                if s.plan_id is not None:
                    g["plans"].add(s.plan_id)
        return [dict(question_id=q, generation_id=gid, configuration_ids=sorted(g["configurations"]),
                     plan_ids=sorted(g["plans"]), paired=len(g["configurations"]) > 1)
                for (q, gid), g in sorted(groups.items())]


def label_status(gold: int, provisional: int) -> str:
    """``gold`` only when every label used is a reviewed human label."""
    if provisional:
        return "provisional" if not gold else "mixed (provisional)"
    return "gold" if gold else "no labels"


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
