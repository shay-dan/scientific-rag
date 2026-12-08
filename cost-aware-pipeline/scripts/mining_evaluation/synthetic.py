"""SYNTHETIC engineering fixture. Not scientific evidence.

Every title, identifier and label below is invented to exercise edge cases (cross-source
merges, ambiguous DOIs, missing identifiers, failed/empty searches, reserves, shared
papers across arms). Labels carry ``assessor_kind="synthetic"`` and must never be read
as relevance judgments of real literature. DOIs use the 10.5555 example prefix.
"""
from __future__ import annotations

SYNTHETIC_NOTICE = "SYNTHETIC ENGINEERING FIXTURE - not scientific evidence"


def _paper(source, native=None, doi=None, title=None, year=2024):
    return dict(source=source, native_id=native, doi=doi, title=title or f"Synthetic record {native or 'untitled'}",
                abstract=f"{SYNTHETIC_NOTICE}. Placeholder abstract.", year=year)


P = {  # name -> occurrence paper fields
    "P1": _paper("pubmed", "1001", "10.5555/syn.a1", "Synthetic trial of compound A"),
    "X1": _paper("arxiv", "2401.00001v1", "https://doi.org/10.5555/SYN.A1", "Synthetic trial of compound A (preprint)"),
    "P2": _paper("pubmed", "1002", None, "Synthetic background review"),
    "P3": _paper("pubmed", "1003", None, "Synthetic unrelated cohort"),
    "X2": _paper("arxiv", "2401.00002v2", None, "Synthetic method study"),
    "X2v1": _paper("arxiv", "arXiv:2401.00002v1", None, "Synthetic method study"),
    "P4": _paper("pubmed", "PMID:1004", None, "Synthetic comparator trial"),
    "U": _paper("pubmed", None, None, "Synthetic record without any identifier"),
    "X3": _paper("arxiv", None, "10.48550/arXiv.2401.00003", "Synthetic arXiv-DOI record"),
    "P5": _paper("pubmed", "1005", None, "Synthetic reserve-only record"),
    "P6": _paper("pubmed", "1006", "10.5555/syn.conflict", "Synthetic conflicting DOI one"),
    "P7": _paper("pubmed", "1007", "10.5555/syn.conflict", "Synthetic conflicting DOI two"),
}


def synthetic_tables() -> dict[str, list[dict]]:
    configurations = [
        dict(configuration_id="A", label="prompt p1 / S0 / first_four", planner_prompt="p1", schema="s0",
             selector="first_four", query_strategy="scoped", generation_group="g1"),
        dict(configuration_id="B", label="prompt p1 / S2 / first_four", planner_prompt="p1", schema="s2",
             selector="first_four", query_strategy="scoped", generation_group="g1"),
        dict(configuration_id="C", label="prompt p1 / S2 / priority + reserve", planner_prompt="p1", schema="s2",
             selector="priority", query_strategy="scoped", adaptive_policy="reserve", generation_group="g1"),
    ]
    S = lambda sid, cfg, q, src, status, slots, order, reserve=False, plan=None: dict(
        search_id=sid, configuration_id=cfg, question_id=q, source=src, status=status, allocated_slots=slots,
        order=order, reserve=reserve, plan_id=plan or f"{q}:{cfg}", query_id=f"{q}.{cfg}.{order}",
        expression=None if status == "compile_failed" else f"synthetic expression {sid}",
        error="http_503" if status == "request_failed" else None)
    searches = [
        S("SQ1.A.1", "A", "SQ1", "pubmed", "ok", 3, 1), S("SQ1.A.2", "A", "SQ1", "arxiv", "ok", 2, 2),
        S("SQ1.A.3", "A", "SQ1", "pubmed", "zero_results", 2, 3),
        S("SQ1.B.1", "B", "SQ1", "pubmed", "ok", 3, 1), S("SQ1.B.2", "B", "SQ1", "pubmed", "request_failed", 2, 2),
        S("SQ1.B.3", "B", "SQ1", "pubmed", "compile_failed", 2, 3),
        S("SQ1.C.1", "C", "SQ1", "pubmed", "ok", 3, 1), S("SQ1.C.2", "C", "SQ1", "arxiv", "ok", 2, 2),
        S("SQ1.C.3", "C", "SQ1", "pubmed", "not_executed", 2, 3, reserve=True),
        S("SQ1.C.4", "C", "SQ1", "pubmed", "ok", 2, 4, reserve=True),
        S("SQ2.A.1", "A", "SQ2", "pubmed", "ok", 2, 1), S("SQ2.B.1", "B", "SQ2", "pubmed", "ok", 2, 1),
        S("SQ2.C.1", "C", "SQ2", "arxiv", "zero_results", 2, 1),
    ]
    hits = {"SQ1.A.1": ["P1", "P2", "P3"], "SQ1.A.2": ["X1", "X2"], "SQ1.B.1": ["P1", "P2", "P4"],
            "SQ1.C.1": ["P1", "P4", "U"], "SQ1.C.2": ["X2v1", "X3"], "SQ1.C.4": ["P5", "P2"],
            "SQ2.A.1": ["P1", "P6"], "SQ2.B.1": ["P7"]}
    occurrences = [dict(search_id=sid, rank=rank, **P[name])
                   for sid, names in hits.items() for rank, name in enumerate(names, 1)]
    J = lambda q, ref, label: dict(question_id=q, paper_ref=ref, label=label, assessor="synthetic-fixture",
                                   assessor_kind="synthetic", reviewed=False, rationale=SYNTHETIC_NOTICE)
    judgments = [J("SQ1", "pmid:1001", 3), J("SQ1", "1002", 1), J("SQ1", "PMID:1003", 0),
                 J("SQ1", "arxiv:2401.00002", 2), J("SQ1", "https://pubmed.ncbi.nlm.nih.gov/1004/", 2),
                 J("SQ1", "pmid:1005", None), J("SQ2", "pmid:1001", 2), J("SQ2", "pmid:1006", 0),
                 J("SQ1", "pmid:424242", 3)]  # last one: judged paper never retrieved -> unmatched
    known_positives = [dict(question_id="SQ1", paper_ref="doi:10.5555/syn.a1", reference_source="synthetic"),
                       dict(question_id="SQ1", paper_ref="pmid:1004", reference_source="synthetic"),
                       dict(question_id="SQ1", paper_ref="pmid:1999", reference_source="synthetic")]
    questions = [dict(question_id="SQ1", text="Synthetic question one?", concepts=("compound A", "serum marker"),
                      comparators=("placebo",)),
                 dict(question_id="SQ2", text="Synthetic question two?")]
    concept_annotations = [
        dict(question_id="SQ1", paper_ref="pmid:1001", concept="compound A", present=True, annotator="synthetic"),
        dict(question_id="SQ1", paper_ref="pmid:1001", concept="serum marker", present=False, annotator="synthetic"),
        dict(question_id="SQ1", paper_ref="pmid:1004", concept="serum marker", present=True, annotator="synthetic"),
    ]
    return dict(configurations=configurations, searches=searches, occurrences=occurrences, judgments=judgments,
                known_positives=known_positives, questions=questions, concept_annotations=concept_annotations)
