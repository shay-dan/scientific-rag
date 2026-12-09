"""Regression tests for the 2026-12-08 independent audit findings (H1-H4, M1-M4, L).

Engineering fixtures are SYNTHETIC. The frozen Stage 2A test needs the checksum-verified
handoff mounted at STAGE1B_HANDOFF and uses synthetic checkpoint outcomes, never real
search results.
"""
import copy
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.mining_evaluation import (AnnotationValidationError, ContractError, DiscoveredPaper,
                                       ExperimentConfiguration, KnownPositive, MiningDataset, MiningEvaluation,
                                       RelevanceJudgment, ResearchQuestion, SearchExecution, SearchOccurrence,
                                       adapters, exports, identity, import_annotations, normalize_arxiv,
                                       normalize_doi, normalize_pmid)
from scripts.mining_evaluation.adapters import classify_outcome
from scripts.mining_evaluation.selector_retrieval import (from_selector_retrieval, inventory,
                                                         load_selector_retrieval, read_snapshot, task_sha256)
from scripts.mining_evaluation.synthetic import synthetic_tables

EXAMPLES = Path(__file__).resolve().parents[1] / "evaluation" / "mining-evaluation-framework-2026-12-08" / "synthetic"


def one_search(papers, configs=("A",), status="ok", **kwargs):
    """Probe helper from the audit: one search per configuration, occurrences on search A."""
    return MiningDataset([ExperimentConfiguration(c) for c in configs],
                         [SearchExecution(c, c, "Q", "pubmed", status, allocated_slots=2) for c in configs],
                         [SearchOccurrence("A", i + 1, p) for i, p in enumerate(papers)],
                         questions=[ResearchQuestion("Q", "Question?")], **kwargs)


def row(rows, **match):
    found = [r for r in rows if all(r.get(k) == v for k, v in match.items())]
    assert len(found) == 1, (match, len(found))
    return found[0]


class ArxivDoiPmidNormalization(unittest.TestCase):  # M1
    def test_arxiv_official_formats(self):
        valid = {"0704.0001": "0704.0001", "1412.9999v3": "1412.9999", "1501.00001": "1501.00001",
                 "2407.09417v2": "2407.09417", "hep-th/9108001": "hep-th/9108001",
                 "math.GT/0309136": "math.gt/0309136", "cond-mat/0703999v1": "cond-mat/0703999"}
        for raw, expected in valid.items():
            self.assertEqual(normalize_arxiv(raw), expected, raw)
        invalid = ("2407.9417", "2413.12345", "2400.12345", "1412.12345", "1501.0001", "2407.00000",
                   "2407.09417v0", "2407.09417v01", "0703.0001", "hep-th/9107001", "hep-th/0704001",
                   "hep-th/9901000", "math/9913001")
        for raw in invalid:
            self.assertIsNone(normalize_arxiv(raw), raw)

    def test_doi_is_not_trimmed(self):
        self.assertEqual([normalize_doi("10.5555/test"), normalize_doi("10.5555/test;")],
                         ["10.5555/test", "10.5555/test;"])
        self.assertEqual(normalize_doi("10.5555/test;", free_text=True), "10.5555/test")
        self.assertEqual(normalize_doi("10.5555/a%2Fb"), "10.5555/a%2fb")  # bare DOIs are not URL-decoded

    def test_pmid_host_and_ascii_digits(self):
        self.assertEqual(normalize_pmid("https://pubmed.ncbi.nlm.nih.gov/123/"), "123")
        self.assertEqual(normalize_pmid("https://www.ncbi.nlm.nih.gov/pubmed/123"), "123")
        for raw in ("https://evil.example/pubmed.ncbi.nlm.nih.gov/123", "https://pubmed.ncbi.nlm.nih.gov.evil/123",
                    "١٢٣", "12٣", "ftp://pubmed.ncbi.nlm.nih.gov/123"):
            self.assertIsNone(normalize_pmid(raw), raw)


class AmbiguousIdentity(unittest.TestCase):  # H2
    def test_ambiguous_doi_cannot_resolve_label_or_recall(self):
        ds = one_search([DiscoveredPaper("pubmed", "1001", doi="10.5555/conflict"),
                         DiscoveredPaper("pubmed", "1002", doi="10.5555/conflict"),
                         DiscoveredPaper("other", doi="10.5555/conflict")],
                        judgments=[RelevanceJudgment("Q", "doi:10.5555/conflict", 3)],
                        known_positives=[KnownPositive("Q", "doi:10.5555/conflict")])
        self.assertIsNone(ds.resolution.lookup("doi:10.5555/conflict"))
        self.assertEqual(ds.resolution.classify("doi:10.5555/conflict")[0], "ambiguous")
        self.assertEqual(ds.labels, {})
        self.assertEqual(ds.judgment_report()["unmatched"][0]["reason"], "ambiguous")
        third = ds.occurrence_paper["A#3"]
        self.assertTrue(third.startswith("ambiguous:"))
        self.assertEqual(ds.resolution.lookup(third), third)  # opaque handle is internal only
        summary = MiningEvaluation(ds).summary()[0]
        self.assertEqual((summary["known_positive_recall"], summary["known_positive_recall__den"]), (0.0, 1))
        self.assertEqual(summary["known_positive_unresolved"], 1)
        self.assertEqual(ds.resolution.lookup("pmid:1001"), "pmid:1001")  # native IDs stay unambiguous

    def test_contradictory_record_is_quarantined(self):
        ds = one_search([DiscoveredPaper("pubmed", "1001", pmid="1002"), DiscoveredPaper("pubmed", "1002")])
        report = ds.identity_report()
        self.assertEqual(report["statuses"], {"identified": 1, "quarantined": 1})
        self.assertTrue(ds.occurrence_paper["A#1"].startswith("quarantined:"))
        self.assertEqual(ds.occurrence_paper["A#2"], "pmid:1002")
        self.assertIn("pmid: 1001 vs 1002", report["quarantined"][0]["contradictions"][0])
        alias = one_search([DiscoveredPaper("arxiv", "2401.00001", doi="10.48550/arXiv.2401.00002")])
        self.assertEqual(alias.identity_report()["statuses"], {"quarantined": 1})
        self.assertEqual(len(MiningEvaluation(alias).blind("seed-12345678").items), 0)

    def test_transitive_conflict_component(self):
        ds = one_search([DiscoveredPaper("pubmed", "1", doi="10.5555/x"),
                         DiscoveredPaper("arxiv", "2401.00005", doi="10.5555/x"),
                         DiscoveredPaper("arxiv", "2401.00005v2", pmid="2")])
        self.assertEqual(len(ds.resolution.conflicts), 1)
        self.assertEqual(ds.occurrence_paper["A#1"], "pmid:1")
        self.assertEqual(ds.occurrence_paper["A#2"], ds.occurrence_paper["A#3"])  # same native arXiv ID
        self.assertEqual(ds.resolution.lookup("arxiv:2401.00005"), "arxiv:2401.00005")
        for ref in ("doi:10.5555/x", "pmid:2"):
            self.assertIsNone(ds.resolution.lookup(ref), ref)

    def test_unambiguous_cross_source_merge_is_unchanged(self):
        ds = one_search([DiscoveredPaper("pubmed", "1001", doi="10.5555/a"),
                         DiscoveredPaper("arxiv", "2401.00001", doi="10.5555/a")])
        self.assertEqual(set(ds.occurrence_paper.values()), {"pmid:1001"})
        self.assertEqual(ds.resolution.lookup("doi:10.5555/a"), "pmid:1001")


class StrictImport(unittest.TestCase):  # H3
    def judgment(self, **fields):
        t = synthetic_tables()
        t["judgments"] = [dict(question_id="SQ1", paper_ref="1001", assessor_kind="human", **fields)]
        return adapters.from_tables(**t)

    def test_labels_and_review_flags(self):
        for bad in (dict(label=2.9, reviewed=False), dict(label="2.9", reviewed=False), dict(label=True, reviewed=False),
                    dict(label="3.0", reviewed=False), dict(label=2, reviewed="yes"), dict(label=2, reviewed=1),
                    dict(label=2)):
            with self.assertRaises(ContractError, msg=bad):
                self.judgment(**bad)
        j = self.judgment(label="2", reviewed="False").judgments[0]
        self.assertEqual((j.label, j.reviewed, j.is_gold), (2, False, False))
        self.assertTrue(self.judgment(label=2.0, reviewed="TRUE").judgments[0].is_gold)
        self.assertIsNone(self.judgment(label=float("nan"), reviewed=True).judgments[0].label)
        with self.assertRaises(ContractError):
            RelevanceJudgment("Q", "pmid:1", 2, assessor_kind="human", reviewed="False")

    def test_counts_and_ranks_are_not_truncated(self):
        for table, field, value in (("occurrences", "rank", 1.5), ("searches", "allocated_slots", "3.0"),
                                    ("searches", "order", True), ("searches", "lost_records", -1),
                                    ("searches", "reserve", "yes")):
            t = synthetic_tables()
            t[table][0][field] = value
            with self.assertRaises(ContractError, msg=(field, value)):
                adapters.from_tables(**t)

    def test_concept_lists(self):
        with self.assertRaises(ContractError):
            ResearchQuestion("q", concepts="compound A;marker")
        t = synthetic_tables()
        t["questions"][0]["concepts"] = "compound A; serum marker"
        self.assertEqual(adapters.from_tables(**t).questions["SQ1"].concepts, ("compound A", "serum marker"))

    def test_exported_input_tables_round_trip(self):
        tables = synthetic_tables()
        original = MiningEvaluation.from_tables(**tables)
        with TemporaryDirectory() as tmp:
            for name, rows in tables.items():
                exports.write_csv(Path(tmp) / f"input-{name}.csv", rows)
            loaded = {p.stem.removeprefix("input-"): exports.read_csv(p) for p in Path(tmp).glob("input-*.csv")}
        again = MiningEvaluation.from_tables(**loaded)
        self.assertEqual(again.dataset.fingerprint(), original.dataset.fingerprint())
        self.assertEqual(again.summary(), original.summary())
        self.assertEqual(again.coverage(), original.coverage())
        self.assertEqual(again.dataset.labels, original.dataset.labels)

    @unittest.skipUnless(EXAMPLES.exists(), "example outputs not present")
    def test_committed_example_inputs_round_trip(self):
        loaded = {p.stem.removeprefix("input-"): exports.read_csv(p) for p in EXAMPLES.glob("input-*.csv")}
        self.assertEqual(MiningEvaluation.from_tables(**loaded).summary(),
                         MiningEvaluation.from_tables(**synthetic_tables()).summary())

    def test_label_provenance(self):
        ev = MiningEvaluation.from_tables(**synthetic_tables())
        self.assertEqual({r["label_status"] for r in ev.summary() if r["judged_papers"]}, {"provisional"})
        papers = ev.papers()
        self.assertEqual(row(papers, question_id="SQ1", paper_key="pmid:1001")["label_provenance"], "provisional")
        gold_only = MiningEvaluation.from_tables(**synthetic_tables(), label_policy="gold_only")
        self.assertEqual(gold_only.dataset.labels, {("SQ1", "pmid:1005"): None})
        self.assertEqual(gold_only.reports()["judgments"]["ignored_by_label_policy"], 8)
        human = ev.dataset.with_judgments([RelevanceJudgment("SQ1", "pmid:1001", 3, assessor_kind="human",
                                                             reviewed=True)])
        self.assertEqual(human.label_provenance[("SQ1", "pmid:1001")], "gold")


class AnnotationIntegrity(unittest.TestCase):  # H4
    def setUp(self):
        self.ev = MiningEvaluation.from_tables(**synthetic_tables())
        self.pool = self.ev.blind("private-seed-123")

    def edited(self, **changes):
        r = copy.deepcopy(self.pool.items[0])
        r.update(label="3", **changes)
        return r

    def test_modified_evidence_is_rejected(self):
        for change in (dict(title="unrelated substituted title"), dict(abstract="changed text"),
                       dict(question="different question")):
            with self.assertRaises(AnnotationValidationError, msg=change):
                self.ev.with_annotations([self.edited(**change)], self.pool.key, assessor_kind="human",
                                         reviewed=True)

    def test_editable_fields_and_partial_files(self):
        r = self.edited(rationale="clear match", annotator="reviewer-1")
        out = self.ev.with_annotations([r], self.pool.key, assessor_kind="human", reviewed=True)
        imported = import_annotations([r], self.pool.key, assessor_kind="human", reviewed=True,
                                      dataset=self.ev.dataset)
        self.assertEqual(len(imported.missing_blind_ids), len(self.pool.items) - 1)
        j = imported.judgments[0]
        self.assertEqual((j.label, j.rationale, j.assessor), (3, "clear match", "reviewer-1"))
        self.assertEqual(out.dataset.label_provenance[(j.question_id, j.paper_ref)], "gold")

    def test_formula_escaped_evidence_is_accepted(self):
        tables = synthetic_tables()
        tables["occurrences"][0]["title"] = "=HYPERLINK(\"x\") synthetic"
        ev = MiningEvaluation.from_tables(**tables)
        pool = ev.blind("private-seed-123")
        with TemporaryDirectory() as tmp:
            paths = pool.write(tmp)
            rows = exports.read_csv(paths["annotation_csv"])
        self.assertTrue(any(r["title"].startswith("'=") for r in rows))
        for r in rows:
            r["label"] = "1"
        with self.assertRaisesRegex(ContractError, "conflicting labels"):  # provisional labels already exist
            ev.with_annotations(rows, pool.key, assessor_kind="human", reviewed=False)
        out = ev.with_annotations(rows, pool.key, assessor_kind="human", reviewed=False, replace=True)
        pooled = {(r["question_id"], r["paper_key"]) for r in pool.key["mapping"].values()}
        self.assertTrue(all(out.dataset.label(q, p) == 1 for q, p in pooled))

    def test_wrong_dataset_and_changed_evidence(self):
        ev1 = MiningEvaluation(one_search([DiscoveredPaper("pubmed", "1001", title="first article")]))
        pool = ev1.blind("private-seed-123")
        r = dict(pool.items[0], label="3")
        ev2 = MiningEvaluation(one_search([DiscoveredPaper("pubmed", "1001", title="changed article")]))
        with self.assertRaisesRegex(AnnotationValidationError, "different dataset"):
            ev2.with_annotations([r], pool.key, assessor_kind="human", reviewed=True)
        with self.assertRaisesRegex(AnnotationValidationError, "differs"):
            ev2.with_annotations([r], pool.key, assessor_kind="human", reviewed=True, allow_dataset_change=True)
        grown = MiningEvaluation(MiningDataset(
            [ExperimentConfiguration("A"), ExperimentConfiguration("B")],
            [SearchExecution("A", "A", "Q", "pubmed", "ok", allocated_slots=2),
             SearchExecution("B", "B", "Q", "pubmed", "zero_results", allocated_slots=2)],
            [SearchOccurrence("A", 1, DiscoveredPaper("pubmed", "1001", title="first article"))],
            questions=[ResearchQuestion("Q", "Question?")]))
        out = grown.with_annotations([r], pool.key, assessor_kind="human", reviewed=True, allow_dataset_change=True)
        self.assertEqual(out.dataset.label("Q", "pmid:1001"), 3)
        self.assertNotEqual(ev2.blind("private-seed-123").items[0]["blind_id"], r["blind_id"])

    def test_key_and_id_validation(self):
        key = copy.deepcopy(self.pool.key)
        next(iter(key["mapping"].values()))["paper_key"] = "pmid:9"
        with self.assertRaisesRegex(ValueError, "modified or corrupted"):
            import_annotations([self.edited()], key, assessor_kind="human", reviewed=True)
        for bad in (dict(self.edited(), blind_id=""), dict(self.edited(), question_id="")):
            with self.assertRaises(AnnotationValidationError):
                import_annotations([bad], self.pool.key, assessor_kind="human", reviewed=True)
        label_only = [dict(blind_id=self.pool.items[0]["blind_id"], label="2")]
        with self.assertRaisesRegex(AnnotationValidationError, "label_only"):
            import_annotations(label_only, self.pool.key, assessor_kind="human", reviewed=True)
        self.assertEqual(len(import_annotations(label_only, self.pool.key, assessor_kind="human", reviewed=True,
                                                label_only=True).judgments), 1)
        with self.assertRaises(ValueError):
            import_annotations(label_only, self.pool.key, assessor_kind="human", reviewed="True", label_only=True)


class SearchAccounting(unittest.TestCase):  # M2
    def raw(self, **fields):
        return dict(dict(arm="A", question_id="Q", source="pubmed", search_id="s", expression="test", limit=20),
                    **fields)

    def test_outcome_classification(self):
        cases = [(dict(total=200, records=[]), "request_failed", "empty_page_despite_positive_total"),
                 (dict(total=10, raw_ids=["1001", "1002"], records=[]), "ok", None),
                 (dict(total=None, records=[], error="source_circuit_open", cache="not_submitted"), "blocked",
                  "source_circuit_open"),
                 (dict(total=0, records=[], cache="miss"), "zero_results", None)]
        for fields, status, error in cases:
            search = MiningEvaluation.from_raw_results([self.raw(**fields)]).searches()[0]
            self.assertEqual((search["status"], search["error"]), (status, error), fields)
        lost = MiningEvaluation.from_raw_results([self.raw(total=10, raw_ids=["1001", "1002"], records=[])])
        self.assertEqual(lost.summary()[0]["lost_records"], 2)

    def test_blocked_is_not_a_request(self):
        r = MiningEvaluation.from_raw_results([self.raw(total=None, records=[], error="source_circuit_open",
                                                        cache="not_submitted")]).summary()[0]
        self.assertEqual((r["searches_attempted"], r["searches_blocked"], r["request_failure_rate"]), (0, 1, None))
        self.assertFalse(r["complete"])
        self.assertEqual(r["relevant_per_nominal_slot__den"], 20)

    def test_cache_hits_are_logical_not_physical(self):
        rows = [self.raw(search_id=str(i), limit=2, total=1, records=[dict(id="1001", rank=1)], cache=c,
                         **({"original_search_id": "0"} if c == "hit" else {}))
                for i, c in enumerate(["miss", "hit"])]
        r = MiningEvaluation.from_raw_results(rows).summary()[0]
        self.assertEqual((r["searches_attempted"], r["logical_cache_hits"], r["physical_retrieve_invocations"]),
                         (2, 1, 1))
        unknown = MiningEvaluation.from_raw_results([dict(rows[0], cache=None)]).summary()[0]
        self.assertIsNone(unknown["physical_retrieve_invocations"])
        self.assertEqual(unknown["physical_retrieve_invocations__excluded"], 1)

    def test_pending_keeps_nominal_budget(self):
        ds = MiningDataset([ExperimentConfiguration("A")],
                           [SearchExecution("s1", "A", "Q", "pubmed", "pending", allocated_slots=20),
                            SearchExecution("s2", "A", "Q", "pubmed", "not_executed", allocated_slots=5),
                            SearchExecution("s3", "A", "Q", "pubmed", "zero_results", allocated_slots=10)], [])
        r = MiningEvaluation(ds).summary()[0]
        self.assertEqual((r["relevant_per_nominal_slot__den"], r["relevant_per_allocated_slot__den"],
                          r["relevant_per_attempted_slot__den"]), (35, 30, 10))
        self.assertEqual((r["incomplete_searches"], r["outcome_coverage"], r["complete"]), (1, 0.5, False))
        with self.assertRaises(ContractError):
            SearchExecution("s", "A", "Q", "pubmed", "ok", cache="not_submitted")

    def test_historical_cache_accounting(self):
        study = Path(__file__).resolve().parents[1] / "evaluation" / "planning-mining-2026-12-01"
        if not (study / "searches.jsonl").exists():
            self.skipTest("historical study not present")
        pooled = MiningEvaluation.historical(study).summary(by=())[0]
        self.assertEqual((pooled["searches_attempted"], pooled["logical_cache_hits"],
                          pooled["physical_retrieve_invocations"]), (50, 10, 40))


class OverlapAndFields(unittest.TestCase):  # M3
    def test_empty_arms_are_reported(self):
        rows = MiningEvaluation(one_search([], ("A", "B"), status="zero_results")).overlap()
        q = row(rows, question_id="Q")
        self.assertEqual((q["union"], q["jaccard"], q["comparable"], q["searches_a"]), (0, None, True, 1))
        self.assertEqual(row(rows, question_id="*")["aggregation"], "micro over (question, paper) units")

    def test_relevant_only_reports_unjudged(self):
        ds = MiningDataset([ExperimentConfiguration("A"), ExperimentConfiguration("B")],
                           [SearchExecution(c, c, "Q", "pubmed", "ok") for c in "AB"],
                           [SearchOccurrence(c, 1, DiscoveredPaper("pubmed", "1001")) for c in "AB"])
        q = row(MiningEvaluation(ds).overlap(relevant_only=True), question_id="Q")
        self.assertEqual((q["papers_a"], q["unjudged_a"], q["jaccard"]), (0, 1, None))

    def test_absent_and_incomplete_arms(self):
        ds = MiningDataset([ExperimentConfiguration(c) for c in "ABC"],
                           [SearchExecution("a", "A", "Q1", "pubmed", "zero_results"),
                            SearchExecution("b", "B", "Q2", "pubmed", "zero_results"),
                            SearchExecution("c", "C", "Q1", "pubmed", "pending")], [])
        rows = MiningEvaluation(ds).overlap()
        self.assertEqual(row(rows, question_id="Q1", arm_a="A", arm_b="B")["searches_b"], 0)
        self.assertFalse(row(rows, question_id="Q1", arm_a="A", arm_b="B")["comparable"])
        self.assertFalse(row(rows, question_id="Q1", arm_a="A", arm_b="C")["comparable"])
        self.assertEqual(len(rows), 9)  # 3 pairs x (Q1, Q2, pooled)

    def test_unknown_fields_are_rejected(self):
        ev = MiningEvaluation.from_tables(**synthetic_tables())
        for call in (lambda: ev.summary(by=("schemaa",)), lambda: ev.summary(selecter="x"),
                     lambda: ev.overlap(by="arm"), lambda: ev.marginal(unit="query")):
            with self.assertRaises(ValueError):
                call()


class PlannerProvenance(unittest.TestCase):  # M4
    def test_campaigns_do_not_collide(self):
        base = dict(call_id="Q1.ponytail_v3.s2.r1", campaign_id="c1", prompt_variant="ponytail_v3", schema="s0",
                    generation_schema="s2", repetition=1, selector="first_four", actual_selector="first_four")
        other = dict(base, campaign_id="independent_campaign")
        self.assertNotEqual(adapters.planner_plan_id(base), adapters.planner_plan_id(other))
        self.assertNotEqual(adapters.planner_generation_id(base), adapters.planner_generation_id(other))
        fallback = dict(base, selector="priority", actual_selector="first_four_priority_unavailable")
        self.assertTrue(adapters.planner_plan_id(fallback).endswith("|priority|first_four_priority_unavailable"))
        self.assertEqual(adapters.configuration_from_planner_row(base).configuration_id, "ponytail_v3|s0|first_four")


def small_manifest():
    """SYNTHETIC two-arm manifest in the reference runner's format."""
    plans = [dict(id="Q1.p1", base_question_id="Q1", question="Synthetic?", response={}),
             dict(id="Q1.p2", base_question_id="Q1", question="Synthetic?", response={})]
    mapping = [dict(arm=a, base_question_id="Q1", plan_id=p, selector_row_id=f"row-{a}", prompt="p", schema="s2",
                    selector=s, routing_changes=[]) for a, p, s in (("A", "Q1.p1", "x"), ("B", "Q1.p2", "y"))]
    T = lambda plan, i, status, limit, expr="e": dict(question_id=plan, base_question_id="Q1", question="Synthetic?",
                                                     subquery=i, subquery_text="t", source="pubmed", arm="scoped",
                                                     search_id=f"{plan}.{i}.pubmed.scoped", limit=limit,
                                                     expression=expr, status=status)
    tasks = [T("Q1.p1", 1, "ready", 10), T("Q1.p1", 2, "no_budget", 0), T("Q1.p2", 1, "ready", 10),
             T("Q1.p2", 2, "formulation_error", 10, None)]
    return dict(version=1, campaign_id="c", arms=["A", "B"], question_ids=["Q1"], budget=20, compiler="scoped",
                screening="none", plans=plans, mapping=mapping, tasks=tasks)


class SelectorRetrievalAdapter(unittest.TestCase):  # H1 without the handoff
    def test_statuses_and_validation(self):
        m = small_manifest()
        result = {**m["tasks"][0], "task_sha256": task_sha256(m["tasks"][0]), "records": [dict(id="1001", rank=1)],
                  "raw_ids": ["1001"], "total": 5, "cache": "miss"}
        ds = from_selector_retrieval(m, [result])
        statuses = {s.search_id: s.status for s in ds.searches.values()}
        self.assertEqual(statuses, {"A|Q1.p1.1.pubmed.scoped": "ok", "A|Q1.p1.2.pubmed.scoped": "not_executed",
                                    "B|Q1.p2.1.pubmed.scoped": "pending", "B|Q1.p2.2.pubmed.scoped": "compile_failed"})
        self.assertEqual(inventory(m)["logical_slots"], 30)
        with self.assertRaisesRegex(ContractError, "different task"):
            from_selector_retrieval(m, [dict(result, task_sha256="0" * 64)])
        with self.assertRaisesRegex(ContractError, "not a task"):
            from_selector_retrieval(m, [dict(result, search_id="other")])
        broken = small_manifest()
        broken["mapping"].pop()
        with self.assertRaisesRegex(ContractError, "mappings missing"):
            from_selector_retrieval(broken)
        with self.assertRaisesRegex(ContractError, "selector row"):
            from_selector_retrieval(m, selector_rows=[])


def checkpoint(task, **fields):
    """SYNTHETIC checkpoint in the reference runner's format: {**task, **result, task_sha256}."""
    return {**task, "task_sha256": task_sha256(task), "records": [dict(id="1001", rank=1, title="synthetic")],
            "raw_ids": ["1001"], "total": 1, "cache": "miss", **fields}


def selector_rows(manifest, **changes):
    return [{**dict(id=m["selector_row_id"], campaign_id=manifest["campaign_id"],
                    base_question_id=m["base_question_id"], question="Synthetic?", prompt_variant=m["prompt"],
                    schema=m["schema"], selector=m["selector"], call_id=f"{m['base_question_id']}.{m['prompt']}.s2.r1",
                    generation_schema="s2", repetition=1), **changes} for m in manifest["mapping"]]


class RemediationAuditProbes(unittest.TestCase):  # second independent audit, P1-P8 (synthetic probes)
    def test_p1_evidence_is_required_per_row(self):
        ev = MiningEvaluation.from_tables(**synthetic_tables())
        pool = ev.blind("private-seed-123")
        full, sparse = copy.deepcopy(pool.items[:2])
        full["label"] = "3"
        sparse = dict(blind_id=sparse["blind_id"], label="2")
        with self.assertRaisesRegex(AnnotationValidationError, r"row 3: missing required fields"):
            ev.with_annotations([full, sparse], pool.key, assessor_kind="human", reviewed=True, replace=True)
        no_label = {k: v for k, v in pool.items[1].items() if k != "label"}
        for rows, options in (([full, no_label], {}), ([dict(blind_id=full["blind_id"])], dict(label_only=True))):
            with self.assertRaisesRegex(AnnotationValidationError, "'label'"):
                import_annotations(rows, pool.key, assessor_kind="human", reviewed=True, **options)
        both = import_annotations([full, dict(pool.items[1], label="2")], pool.key, assessor_kind="human",
                                  reviewed=True)
        self.assertEqual(len(both.judgments), 2)
        self.assertEqual(len(both.missing_blind_ids), len(pool.items) - 2)  # partial files still accepted
        explicit = import_annotations([full, sparse], pool.key, assessor_kind="human", reviewed=True, label_only=True)
        self.assertEqual(len(explicit.judgments), 2)  # sparse rows only with explicit label_only

    def test_p2_p3_checkpoint_hash_and_task_fields(self):
        m = small_manifest()
        task = m["tasks"][0]
        unhashed = checkpoint(task, source="arxiv", expression="different expression")
        del unhashed["task_sha256"]
        with self.assertRaisesRegex(ContractError, "no task_sha256"):
            from_selector_retrieval(m, [unhashed])
        with self.assertRaisesRegex(ContractError, r"disagrees with its manifest task on \['expression', 'source'\]"):
            from_selector_retrieval(m, [unhashed], require_task_hash=False)
        with self.assertRaisesRegex(ContractError, "disagrees with its manifest task"):
            from_selector_retrieval(m, [checkpoint(task, source="arxiv", expression="different expression")])
        with self.assertRaisesRegex(ContractError, "disagrees with its manifest task on \\['limit'\\]"):
            from_selector_retrieval(m, [checkpoint(task, limit=50)])
        legacy = checkpoint(task)
        del legacy["task_sha256"]
        self.assertEqual(len(from_selector_retrieval(m, [legacy], require_task_hash=False).occurrences), 1)
        with self.assertRaisesRegex(ContractError, "cache origin"):
            from_selector_retrieval(m, [checkpoint(task, cache="persistent_hit", original_search_id="unknown")])

    def test_p4_stale_export_never_shadows_checkpoints(self):
        m = small_manifest()
        task = m["tasks"][0]
        old, new = checkpoint(task), checkpoint(task, records=[dict(id="1002", rank=1)], raw_ids=["1002"])

        def folder(tmp, export=None, checkpoints=(), name=None):
            root = Path(tmp)
            (root / "manifest.json").write_text(json.dumps(m), encoding="utf-8")
            if export is not None:
                (root / "results.json").write_text(json.dumps(export), encoding="utf-8")
            if checkpoints:
                (root / "checkpoints").mkdir()
            for r in checkpoints:
                (root / "checkpoints" / f"{name or task_sha256(r['search_id'])}.json").write_text(json.dumps(r),
                                                                                         encoding="utf-8")
            return root

        native = lambda ds: sorted({o.paper.native_id for o in ds.occurrences})
        with TemporaryDirectory() as tmp:
            root = folder(tmp, [old], [new])
            with self.assertRaisesRegex(ContractError, "stale or edited export"):
                load_selector_retrieval(root)
            self.assertEqual(native(load_selector_retrieval(root, snapshot="checkpoints")), ["1002"])
            self.assertEqual(read_snapshot(root, snapshot="checkpoints")[2], "checkpoints")
        for export, expected in (([new], "checkpoints"), ([], "checkpoints"), (None, "checkpoints")):
            with TemporaryDirectory() as tmp:
                root = folder(tmp, export, [new])
                self.assertEqual(read_snapshot(root)[2], expected)
                self.assertEqual(native(load_selector_retrieval(root)), ["1002"])
        with TemporaryDirectory() as tmp:  # export-only copy without checkpoints
            self.assertEqual(native(load_selector_retrieval(folder(tmp, [old]))), ["1001"])
        with TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ContractError, "does not belong to task"):
                read_snapshot(folder(tmp, None, [new], name="0" * 64))
        with TemporaryDirectory() as tmp:
            self.assertEqual(read_snapshot(folder(tmp))[1:], ([], "none"))

    def test_p5_failed_fetch_keeps_lost_ids(self):
        result = dict(error="http_503", cache="miss", total=10, raw_ids=["1001", "1002"],
                      records=[dict(id="1001", rank=1, loss="fetch_failed"), dict(id="1002", rank=2, loss="fetch_failed")])
        out = classify_outcome(result, expression="term")
        self.assertEqual((out["status"], out["lost"], out["kept"], out["error"]), ("request_failed", 2, [], "http_503"))
        blocked = classify_outcome(dict(error="source_circuit_open", cache="not_submitted", records=[]),
                                   expression="term")
        self.assertEqual((blocked["status"], blocked["lost"]), ("blocked", 0))
        ev = MiningEvaluation.from_raw_results([dict(arm="A", question_id="Q", source="pubmed", search_id="s",
                                                     expression="term", limit=20, **result)])
        r = ev.summary()[0]
        self.assertEqual((r["lost_records"], r["occurrences"], r["request_failure_rate"]), (2, 0, 1.0))

    def test_p6_shared_physical_record_is_one_paper(self):
        m = small_manifest()
        m["plans"] = m["plans"][:1]
        m["mapping"][1]["plan_id"] = m["plans"][0]["id"]
        m["tasks"] = m["tasks"][:2]
        bad = checkpoint(m["tasks"][0], records=[dict(id="bad-id", rank=1)], raw_ids=["bad-id"])
        ds = from_selector_retrieval(m, [bad])
        keys = set(ds.occurrence_paper.values())
        self.assertEqual(len(keys), 1)
        self.assertTrue(next(iter(keys)).startswith("unidentified:"))
        q = row(MiningEvaluation(ds).overlap(), question_id="Q1")
        self.assertEqual((q["intersection"], q["union"], q["jaccard"]), (1, 1, 1.0))

        # A persistent cache hit is a copy of its origin's physical record.
        m2 = small_manifest()
        first, second = m2["tasks"][0], m2["tasks"][2]
        self.assertEqual((first["expression"], first["limit"]), (second["expression"], second["limit"]))
        hit = checkpoint(second, records=[dict(id="bad-id", rank=1)], raw_ids=["bad-id"], cache="persistent_hit",
                         original_search_id=first["search_id"])
        ds2 = from_selector_retrieval(m2, [checkpoint(first, records=[dict(id="bad-id", rank=1)], raw_ids=["bad-id"]),
                                           hit])
        self.assertEqual(len(set(ds2.occurrence_paper.values())), 1)
        pooled = MiningEvaluation(ds2).summary(by=())[0]
        self.assertEqual((pooled["physical_retrieve_invocations"], pooled["logical_cache_hits"]), (1, 1))

        # Distinct physical records without usable identifiers are never merged.
        two = MiningDataset([ExperimentConfiguration("A")],
                            [SearchExecution(s, "A", "Q", "pubmed", "ok", physical_id=s) for s in ("p1", "p2")],
                            [SearchOccurrence(s, 1, DiscoveredPaper("pubmed", "bad-id")) for s in ("p1", "p2")])
        self.assertEqual(len(set(two.occurrence_paper.values())), 2)
        with self.assertRaisesRegex(ContractError, "differs from another copy of physical record"):
            MiningDataset([ExperimentConfiguration("A")],
                          [SearchExecution(s, "A", "Q", "pubmed", "ok", physical_id="p") for s in ("a", "b")],
                          [SearchOccurrence("a", 1, DiscoveredPaper("pubmed", "1001")),
                           SearchOccurrence("b", 1, DiscoveredPaper("pubmed", "1002"))])

    def test_p7_malformed_pmid_url_is_invalid(self):
        for raw in ("https://[broken/123", "http://[::1/123", "https://pubmed.ncbi.nlm.nih.gov:bad/123"):
            self.assertIsNone(normalize_pmid(raw), raw)
        ds = one_search([DiscoveredPaper("other", pmid="https://[broken/123", doi="10.5555/ok")])
        report = ds.identity_report()
        self.assertEqual(report["statuses"], {"identified": 1})
        self.assertEqual(len(report["invalid_identifiers"]), 1)

    def test_p8_selector_rows_bound_to_manifest(self):
        m = small_manifest()
        ds = from_selector_retrieval(m, selector_rows=selector_rows(m))
        self.assertEqual({s.generation_id for s in ds.searches.values()}, {"c|Q1.p.s2.r1"})
        for changes, field in ((dict(campaign_id="unrelated"), "campaign_id"), (dict(prompt_variant="wrong"),
                               "prompt_variant"), (dict(schema="s0"), "schema"), (dict(selector="z"), "selector"),
                               (dict(base_question_id="Q2"), "base_question_id"), (dict(question="Other?"), "question")):
            with self.assertRaisesRegex(ContractError, f"does not match the manifest: .*{field}="):
                from_selector_retrieval(m, selector_rows=selector_rows(m, **changes))
        with self.assertRaisesRegex(ContractError, "duplicate selector row ID"):
            from_selector_retrieval(m, selector_rows=selector_rows(m) + selector_rows(m)[:1])
        with self.assertRaisesRegex(ContractError, "no call_id"):
            from_selector_retrieval(m, selector_rows=selector_rows(m, call_id=""))


@unittest.skipUnless(os.getenv("STAGE1B_HANDOFF"), "Mount the frozen handoff and set STAGE1B_HANDOFF")
class FrozenSixArmManifest(unittest.TestCase):  # H1 acceptance
    @classmethod
    def setUpClass(cls):
        from scripts.planning_mining.stage2a_reference import build_frozen_manifest, synthetic_checkpoints
        cls.root = Path(os.environ["STAGE1B_HANDOFF"])
        with TemporaryDirectory() as tmp:
            cls.manifest, cls.ns, cls.printed = build_frozen_manifest(cls.root, Path(tmp))
        cls.rows = json.loads((cls.root / "evidence" / "selector_rows.json").read_text(encoding="utf-8"))
        cls.checkpoints = synthetic_checkpoints(cls.manifest, cls.ns["_retr_hash"])
        cls.ds = from_selector_retrieval(cls.manifest, cls.checkpoints, selector_rows=cls.rows)
        cls.ev = MiningEvaluation(cls.ds)

    def test_inventory_matches_frozen_design(self):
        inv = inventory(self.manifest)
        expected = dict(configurations=6, questions=3, mappings=18, distinct_plans=17, tasks=66, executable_tasks=65,
                        compilation_failures=1, distinct_executable_search_keys=40, nominal_slots_distinct_plans=340,
                        logical_searches=70, logical_slots=360, routing_changes=9)
        self.assertEqual({k: inv[k] for k in expected}, expected)
        self.assertEqual(inv["task_statuses"], {"formulation_error": 1, "ready": 65})
        self.assertIn("66 compiled tasks; 65 ready; 340 allocated slots", self.printed)
        self.assertEqual(list(inv["shared_plans"].values()), [["D/Q2", "E/Q2"]])
        self.assertTrue(all(task_sha256(t) == self.ns["_retr_hash"](t) for t in self.manifest["tasks"]))

    def test_logical_attribution(self):
        summary = self.ev.summary()
        self.assertEqual(len(summary), 18)
        self.assertEqual(sorted(self.ds.configurations), list("ABCDEF"))
        self.assertEqual(sorted(self.ds.questions), ["Q1", "Q2", "Q3"])
        self.assertEqual({r["relevant_per_nominal_slot__den"] for r in summary}, {20})
        self.assertEqual(len(self.ds.searches), 70)
        configs = {c: (x.planner_prompt, x.schema, x.selector) for c, x in self.ds.configurations.items()}
        self.assertEqual(configs["A"], ("ponytail_v3", "s0", "first_four"))
        self.assertEqual(configs["F"], ("ponytail_v3_custom", "s2", "coverage_aware"))
        for m in self.manifest["mapping"]:
            plan_ids = {s.plan_id for s in self.ds.select(configuration_id=m["arm"], question_id=m["base_question_id"])}
            self.assertEqual(plan_ids, {m["plan_id"]})
        d = {s.physical_id for s in self.ds.select(configuration_id="D", question_id="Q2")}
        e = {s.physical_id for s in self.ds.select(configuration_id="E", question_id="Q2")}
        self.assertEqual(d, e)

    def test_outcomes_and_physical_accounting(self):
        by_task = {c["search_id"]: c for c in self.checkpoints}
        for s in self.ds.searches.values():
            task = next(t for t in self.manifest["tasks"] if t["search_id"] == s.physical_id)
            record = by_task.get(s.physical_id)
            if task["status"] == "formulation_error":
                self.assertEqual(s.status, "compile_failed")
            elif record is None:
                self.assertEqual(s.status, "pending")
            elif record.get("cache") == "not_submitted":
                self.assertEqual(s.status, "blocked")
            elif record.get("error"):
                self.assertEqual(s.status, "request_failed")
            else:
                self.assertIn(s.status, ("ok", "zero_results"))
        pooled = self.ev.summary(by=())[0]
        misses = {c["search_id"] for c in self.checkpoints if c.get("cache") == "miss"}
        self.assertEqual(pooled["physical_retrieve_invocations"], len(misses))
        self.assertEqual(pooled["searches"], 70)
        self.assertEqual(pooled["incomplete_searches"],
                         sum(s.status in ("pending", "blocked") for s in self.ds.searches.values()))
        self.assertFalse(pooled["complete"])
        self.assertGreater(pooled["logical_cache_hits"], 0)

    def test_generation_pairing(self):
        groups = {g["generation_group"].split(":")[1]: g for g in self.ds.generation_report()}
        self.assertEqual(groups["ponytail_v3_hybrid"]["configuration_ids"], ["B", "C", "D", "E"])
        self.assertTrue(all(g["paired"] == (len(g["configuration_ids"]) > 1)
                            for g in self.ds.question_generation_report()))
        self.assertEqual(len(self.ds.question_generation_report()), 9)  # 3 questions x 3 prompts


if __name__ == "__main__":
    unittest.main()
