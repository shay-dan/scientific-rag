"""Deterministic mining metrics with explicit denominators.

Conventions (also in docs/mining-evaluation.md):

* The unit of yield is a unique (question_id, paper_key) pair within the scope. Repeated
  occurrences of the same paper across searches, queries or configurations in the scope
  count once for yield and once per occurrence for ``duplicate_rate``.
* Unjudged papers are never counted as irrelevant. Relevant/direct yields are lower
  bounds when ``judgment_coverage`` < 1; precision uses judged papers only.
* A ratio with a zero denominator is ``None`` and carries a note, never 0.
* Known-positive recall is reference-set recall: references are not exhaustive ground truth.
* Concept/comparator coverage uses explicit annotations only. A concept with no annotation
  on any retrieved paper is ``unassessed``, not ``not_covered``.
* Search counts are *logical* (per configuration). A physical result shared by several
  arms or served from a cache counts once per logical search; ``physical_retrieve_invocations``
  counts distinct physical tasks actually submitted, only where the runner recorded it.
* ``pending``/``blocked`` searches make a scope *incomplete*: its results are provisional
  and must not be used to rank arms (``incomplete_searches`` > 0).
* Every result carries ``label_status``: ``gold`` only when all labels used are reviewed
  human judgments; otherwise ``provisional``/``mixed (provisional)``.
"""
from __future__ import annotations

from collections import defaultdict
from itertools import combinations
from typing import Iterable, Sequence

from .contracts import EvaluationResult, MetricValue, RELEVANT_THRESHOLD, SearchExecution
from .dataset import MiningDataset, _search_order, label_status


def evaluate(ds: MiningDataset, searches: Iterable[SearchExecution], scope: dict | None = None) -> EvaluationResult:
    searches = sorted(searches, key=_search_order)
    m = []
    total = len(searches)
    not_executed = sum(s.status == "not_executed" for s in searches)
    eligible = total - not_executed  # searches the configuration was meant to run
    pending = sum(s.status == "pending" for s in searches)
    blocked = sum(s.status == "blocked" for s in searches)
    with_outcome = sum(s.has_outcome for s in searches)
    compile_failed = sum(s.status == "compile_failed" for s in searches)
    attempted = [s for s in searches if s.attempted]
    answered = [s for s in searches if s.answered]
    zero = sum(s.status == "zero_results" for s in searches)
    request_failed = sum(s.status == "request_failed" for s in searches)
    occurrences = ds.occurrences_of(searches)
    units = ds.units(searches)
    labels = {u: ds.labels.get(u) for u in units}
    judged = [u for u, v in labels.items() if v is not None]
    relevant = [u for u in judged if labels[u] >= RELEVANT_THRESHOLD]
    direct = [u for u in judged if labels[u] == 3]
    background = [u for u in judged if labels[u] == 1]
    unjudged = len(units) - len(judged)
    lower_bound = f"lower bound: {unjudged} unjudged papers" if unjudged else ""
    provenance = [ds.label_provenance.get(u) for u in judged]
    gold, provisional = provenance.count("gold"), provenance.count("provisional")
    flags = dict(label_status=label_status(gold, provisional), complete=pending + blocked == 0)

    physical = {}
    for s in attempted:
        physical.setdefault(s.physical_id or s.search_id, set()).add(s.cache)
    submitted = sum("miss" in caches for caches in physical.values())
    unknown = sum(caches == {None} for caches in physical.values())

    m += [MetricValue.count("searches", total, "logical searches (one per configuration)"),
          MetricValue.count("searches_not_executed", not_executed, "planned but not run by design (e.g. reserves)"),
          MetricValue.count("searches_pending", pending, "eligible, no outcome recorded yet"),
          MetricValue.count("searches_blocked", blocked, "eligible, not submitted at run time"),
          MetricValue.count("incomplete_searches", pending + blocked,
                            "provisional scope: do not rank arms" if pending + blocked else ""),
          MetricValue.ratio("outcome_coverage", with_outcome, eligible,
                            note="searches with a recorded outcome / searches excluding not_executed"),
          MetricValue.count("searches_attempted", len(attempted), "logical; includes cache-served outcomes"),
          MetricValue.count("logical_cache_hits", sum(s.cache in ("hit", "persistent_hit") for s in attempted)),
          MetricValue("physical_retrieve_invocations", submitted if not unknown else None, submitted, None, unknown,
                      "distinct physical tasks with a recorded retrieve call (cache=miss); HTTP requests may be "
                      "higher" + (f"; undefined: cache not recorded for {unknown} physical tasks" if unknown else "")),
          MetricValue.count("reserve_searches_executed", sum(s.reserve and s.attempted for s in searches)),
          MetricValue.ratio("compilation_failure_rate", compile_failed, eligible,
                            note="compile_failed / searches excluding not_executed"),
          MetricValue.ratio("request_failure_rate", request_failed, len(attempted),
                            note="request_failed / attempted logical searches"),
          MetricValue.ratio("zero_result_rate", zero, len(answered), note="zero_results / answered searches"),
          MetricValue.count("occurrences", len(occurrences)),
          MetricValue.count("lost_records", sum(s.lost_records for s in searches),
                            "returned identifiers without parseable records; excluded from occurrences"),
          MetricValue.count("unique_papers", len(units)),
          MetricValue.count("unidentified_papers", sum(p.startswith("unidentified:") for _, p in units),
                            "no valid identifier; each counted as a distinct paper"),
          MetricValue.ratio("duplicate_rate", len(occurrences) - len(units), len(occurrences),
                            note="(occurrences - unique papers) / occurrences"),
          MetricValue.count("judged_papers", len(judged)),
          MetricValue.count("judged_gold_papers", gold, "reviewed human labels"),
          MetricValue.count("judged_provisional_papers", provisional, "model/synthetic/unreviewed labels"),
          MetricValue.count("unjudged_papers", unjudged),
          MetricValue.ratio("judgment_coverage", len(judged), len(units), note="judged / unique papers"),
          MetricValue.count("unique_relevant_papers", len(relevant), lower_bound or "label >= 2"),
          MetricValue.count("unique_direct_papers", len(direct), lower_bound or "label == 3"),
          MetricValue.count("unique_background_papers", len(background)),
          MetricValue.ratio("precision_among_judged", len(relevant), len(judged),
                            excluded=unjudged, note="label>=2 / judged; unjudged excluded"),
          MetricValue.ratio("direct_precision_among_judged", len(direct), len(judged),
                            excluded=unjudged, note="label==3 / judged; unjudged excluded")]

    questions = sorted({s.question_id for s in searches})
    with_refs = [q for q in questions if ds.known_positives.get(q)]
    kp_total = sum(len(ds.known_positives[q]) for q in with_refs)
    kp_found = sum(len({p for qq, p in units if qq == q} & ds.known_positives[q]) for q in with_refs)
    unresolved = sum(ds.known_positive_status[q][k] for q in with_refs for k in ("ambiguous", "unparseable"))
    m.append(MetricValue.ratio("known_positive_recall", kp_found, kp_total, excluded=len(questions) - len(with_refs),
                               note="reference-set recall; references are not exhaustive; "
                                    "excluded = questions without references"
                                    + (f"; {unresolved} ambiguous/unparseable references can never count as hits"
                                       if unresolved else "")))
    m.append(MetricValue.count("known_positive_unresolved", unresolved,
                               "ambiguous or unparseable references kept in the recall denominator"))

    consuming = [s for s in searches if s.status != "not_executed"]
    missing = sum(s.allocated_slots is None for s in consuming)
    if missing:
        m.append(MetricValue("relevant_per_allocated_slot", None, len(relevant), None, missing,
                             f"undefined: allocated_slots missing for {missing} searches"))
    else:
        m.append(MetricValue.ratio("relevant_per_allocated_slot", len(relevant),
                                   sum(s.allocated_slots for s in consuming),
                                   note="unique relevant / record slots of executed or failed searches"
                                        + ("; " + lower_bound if lower_bound else "")))
    nominal_missing = sum(s.allocated_slots is None for s in searches)
    if nominal_missing:
        m.append(MetricValue("relevant_per_nominal_slot", None, len(relevant), None, nominal_missing,
                             f"undefined: allocated_slots missing for {nominal_missing} searches"))
    else:
        m.append(MetricValue.ratio("relevant_per_nominal_slot", len(relevant),
                                   sum(s.allocated_slots for s in searches),
                                   note="unique relevant / nominal plan budget (every logical search, "
                                        "including not_executed, pending and blocked)"))
    attempted_missing = sum(s.allocated_slots is None for s in attempted)
    if attempted_missing:
        m.append(MetricValue("relevant_per_attempted_slot", None, len(relevant), None, attempted_missing,
                             f"undefined: allocated_slots missing for {attempted_missing} searches"))
    else:
        m.append(MetricValue.ratio("relevant_per_attempted_slot", len(relevant),
                                   sum(s.allocated_slots for s in attempted),
                                   note="unique relevant / slots of attempted logical searches"))
    m.append(MetricValue.ratio("relevant_per_executed_search", len(relevant), len(attempted),
                               note="unique relevant / submitted searches" + ("; " + lower_bound if lower_bound else "")))
    m.append(MetricValue.ratio("unique_papers_per_executed_search", len(units), len(attempted)))
    return EvaluationResult(dict(scope or {}), tuple(m), flags)


def summarize(ds: MiningDataset, by: Sequence[str] = ("configuration_id", "question_id"), **filters) -> list[EvaluationResult]:
    """One EvaluationResult per group. ``by=()`` gives a single pooled result."""
    ds.check_fields(by)
    searches = ds.select(**filters)
    if not by:
        return [evaluate(ds, searches, {"scope": "pooled"})]
    return [evaluate(ds, group, dict(zip(by, keys))) for keys, group in ds.group(by, searches).items()]


def marginal_contributions(ds: MiningDataset, within: Sequence[str] = ("configuration_id", "question_id"),
                           unit: str = "search_id", **filters) -> list[dict]:
    """Leave-one-out and in-order contribution of each query/search/plan inside a group.

    ``exclusive_*``: papers found only by this element within the group.
    ``incremental_*``: papers new at this element when elements are visited in execution order.
    """
    ds.check_fields([*within, unit])
    rows = []
    for keys, group in ds.group(within, ds.select(**filters)).items():
        elements = defaultdict(list)
        for s in group:
            elements[ds.attribute(s, unit)].append(s)
        ordered = sorted(elements.items(), key=lambda kv: (min(_search_order(s)[2] for s in kv[1]), str(kv[0])))
        found = {e: ds.units(ss) for e, ss in ordered}
        group_relevant = {u for units in found.values() for u in units
                          if (ds.labels.get(u) or 0) >= RELEVANT_THRESHOLD}
        seen = set()
        for element, ss in ordered:
            others = set().union(*(found[e] for e, _ in ordered if e != element))
            exclusive = found[element] - others
            new = found[element] - seen
            seen |= found[element]
            rel = lambda us: sum((ds.labels.get(u) or 0) >= RELEVANT_THRESHOLD for u in us)
            unj = lambda us: sum(ds.labels.get(u) is None for u in us)
            exclusive_relevant = rel(exclusive)
            rows.append({**dict(zip(within, keys)), "unit": unit, "element": element,
                         "searches": len(ss), "statuses": ";".join(sorted({s.status for s in ss})),
                         "unique_papers": len(found[element]), "relevant_papers": rel(found[element]),
                         "exclusive_papers": len(exclusive), "exclusive_relevant": exclusive_relevant,
                         "exclusive_unjudged": unj(exclusive),
                         "incremental_new_papers": len(new), "incremental_new_relevant": rel(new),
                         "share_of_group_relevant": (exclusive_relevant / len(group_relevant)) if group_relevant else None,
                         "group_relevant": len(group_relevant)})
    return rows


def configuration_overlap(ds: MiningDataset, by: str = "configuration_id", relevant_only: bool = False,
                          **filters) -> list[dict]:
    """Pairwise overlap of unique papers between arms, per question and pooled ("*").

    Rows exist for every arm pair and every question with selected searches, including
    empty arms. ``searches_a``/``searches_b`` = 0 means the arm has no search for that
    question (absent), which is distinct from an arm whose searches returned nothing.
    ``comparable`` is False when an arm is absent or has pending/blocked searches. Jaccard
    is undefined (None) when both sets are empty. ``relevant_only`` keeps judged label >= 2
    papers and reports the unjudged papers left out. The pooled row is a micro-aggregate
    over (question, paper) units; per-question rows are the primary paired comparison.
    """
    ds.check_fields([by])
    selected = ds.select(**filters)
    arms = sorted({ds.attribute(s, by) for s in selected}, key=str)
    questions = sorted({s.question_id for s in selected})
    searches = defaultdict(list)
    for s in selected:
        searches[s.question_id, ds.attribute(s, by)].append(s)
        searches["*", ds.attribute(s, by)].append(s)

    def arm_state(question, arm):
        ss = searches.get((question, arm), [])
        units = ds.units(ss)
        unjudged = sum(ds.labels.get(u) is None for u in units)
        if relevant_only:
            units = {u for u in units if (ds.labels.get(u) or 0) >= RELEVANT_THRESHOLD}
        return units, len(ss), sum(s.incomplete for s in ss), unjudged

    rows = []
    for question in [*questions, "*"]:
        for a, b in combinations(arms, 2):
            (x, na, ia, ua), (y, nb, ib, ub) = arm_state(question, a), arm_state(question, b)
            inter, union, small = len(x & y), len(x | y), min(len(x), len(y))
            row = dict(question_id=question, arm_a=a, arm_b=b, searches_a=na, searches_b=nb,
                       incomplete_a=ia, incomplete_b=ib, comparable=bool(na and nb and not ia and not ib),
                       papers_a=len(x), papers_b=len(y), intersection=inter, only_a=len(x - y), only_b=len(y - x),
                       union=union, jaccard=inter / union if union else None,
                       overlap_coefficient=inter / small if small else None, relevant_only=relevant_only,
                       aggregation="per question" if question != "*" else "micro over (question, paper) units")
            if relevant_only:
                row.update(unjudged_a=ua, unjudged_b=ub)
            rows.append(row)
    return rows


def concept_coverage(ds: MiningDataset, by: Sequence[str] = ("configuration_id",), relevant_only: bool = False,
                     **filters) -> list[dict]:
    """Coverage of declared (or annotated) concepts/comparators by retrieved papers.

    Status per concept: ``covered`` (>= 1 retrieved paper annotated present),
    ``not_observed`` (annotated papers exist, none present) or ``unassessed``.
    """
    ds.check_fields(by)
    declared = defaultdict(set)
    for q in ds.questions.values():
        declared[q.question_id] |= {("concept", c) for c in q.concepts} | {("comparator", c) for c in q.comparators}
    for (q, _, kind, concept) in ds.concepts:
        declared[q].add((kind, concept))
    rows = []
    for keys, group in ds.group((*by, "question_id"), ds.select(**filters)).items():
        question = keys[-1]
        units = {u for u in ds.units(group)
                 if not relevant_only or (ds.labels.get(u) or 0) >= RELEVANT_THRESHOLD}
        for kind, concept in sorted(declared.get(question, ())):
            values = [ds.concepts[(question, p, kind, concept)] for q, p in units
                      if (question, p, kind, concept) in ds.concepts]
            present = sum(values)
            rows.append({**dict(zip((*by, "question_id"), keys)), "kind": kind, "concept": concept,
                         "papers_in_scope": len(units), "papers_annotated": len(values), "papers_present": present,
                         "status": "covered" if present else ("not_observed" if values else "unassessed"),
                         "relevant_only": relevant_only})
    return rows


def coverage_summary(rows: list[dict], by: Sequence[str] = ("configuration_id", "question_id")) -> list[dict]:
    """Aggregate concept_coverage rows: covered / assessed and covered / declared, per kind."""
    acc = defaultdict(lambda: dict(declared=0, assessed=0, covered=0, unassessed=0))
    for r in rows:
        k = (*(r[name] for name in by), r["kind"])
        acc[k]["declared"] += 1
        acc[k]["covered"] += r["status"] == "covered"
        acc[k]["assessed"] += r["status"] != "unassessed"
        acc[k]["unassessed"] += r["status"] == "unassessed"
    out = []
    for k, v in sorted(acc.items(), key=lambda kv: tuple(map(str, kv[0]))):
        out.append({**dict(zip((*by, "kind"), k)), **v,
                    "coverage_of_assessed": v["covered"] / v["assessed"] if v["assessed"] else None,
                    "coverage_of_declared_lower_bound": v["covered"] / v["declared"] if v["declared"] else None})
    return out
