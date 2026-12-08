"""Deterministic tests for scripts/mining_evaluation.

Engineering tests use the SYNTHETIC fixture (scripts/mining_evaluation/synthetic.py).
Historical compatibility tests read the published evaluation/planning-mining-2026-12-01
artifacts; their labels are unreviewed model judgments and are only checked for
arithmetic consistency, never as scientific evidence.
"""
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.mining_evaluation import (AnnotationValidationError, ContractError, DiscoveredPaper,
                                       ExperimentConfiguration, MiningDataset, MiningEvaluation, RelevanceJudgment,
                                       SearchExecution, SearchOccurrence, adapters, exports, identity, metrics)
from scripts.mining_evaluation.blinding import build_blinded_pool, import_annotations
from scripts.mining_evaluation.synthetic import SYNTHETIC_NOTICE, synthetic_tables

STUDY = Path(__file__).resolve().parents[1] / "evaluation" / "planning-mining-2026-12-01"


def synthetic(**options):
    return MiningEvaluation.from_tables(**synthetic_tables(), **options)


def row(rows, **match):
    found = [r for r in rows if all(r.get(k) == v for k, v in match.items())]
    if len(found) != 1:
        raise AssertionError(f"expected one row for {match}, got {len(found)}")
    return found[0]


def tiny(searches, occurrences, judgments=(), configs=("A",)):
    return MiningDataset([ExperimentConfiguration(c) for c in configs], searches, occurrences, judgments)


class IdentifierNormalization(unittest.TestCase):
    def test_pmid(self):
        for raw in ("12345", " PMID: 12345", "pmid:0012345", "https://pubmed.ncbi.nlm.nih.gov/12345/", 12345):
            self.assertEqual(identity.normalize_pmid(raw), "12345", raw)
        for raw in (None, "", "0", "abc", "12a45", "1234567890", True, "PMC12345"):
            self.assertIsNone(identity.normalize_pmid(raw), raw)

    def test_doi(self):
        for raw in ("10.1000/ABC.def", "doi:10.1000/abc.def", "https://doi.org/10.1000/abc.def",
                    "https://doi.org/10.1000%2Fabc.def"):
            self.assertEqual(identity.normalize_doi(raw), "10.1000/abc.def", raw)
        # Audit M1: structured DOIs are not trimmed; prose cleanup is explicit.
        self.assertEqual(identity.normalize_doi("http://dx.doi.org/10.1000/abc.def.", free_text=True),
                         "10.1000/abc.def")
        for raw in (None, "", "11.1000/x", "10.12/x", "doi:", "not a doi"):
            self.assertIsNone(identity.normalize_doi(raw), raw)

    def test_arxiv(self):
        for raw in ("2407.09417", "2407.09417v2", "arXiv:2407.09417v1", "https://arxiv.org/abs/2407.09417v3",
                    "https://arxiv.org/pdf/2407.09417v3.pdf", "10.48550/arXiv.2407.09417"):
            self.assertEqual(identity.normalize_arxiv(raw), "2407.09417", raw)
        self.assertEqual(identity.normalize_arxiv("hep-th/9901001v2"), "hep-th/9901001")
        self.assertEqual(identity.normalize_arxiv("math.GT/0309136"), "math.gt/0309136")
        self.assertEqual(identity.arxiv_version("2407.09417v2"), "v2")
        for raw in (None, "", "2407.941", "10.1000/abc", "12345"):
            self.assertIsNone(identity.normalize_arxiv(raw), raw)

    def test_parse_reference(self):
        cases = {"PMID:1004": "pmid:1004", "1004": "pmid:1004", "doi:10.1/x": None, "10.5555/X": "doi:10.5555/x",
                 "2401.00002v3": "arxiv:2401.00002", "arxiv:hep-th/9901001": "arxiv:hep-th/9901001",
                 "10.48550/arxiv.2401.00003": "arxiv:2401.00003", "garbage": None, None: None}
        for raw, expected in cases.items():
            self.assertEqual(identity.parse_reference(raw), expected, raw)

    def test_arxiv_datacite_doi_is_an_alias(self):
        ids, invalid, _ = identity.identifiers_of(doi="10.48550/arXiv.2401.00003")
        self.assertEqual(ids, {"arxiv": "2401.00003"})
        self.assertEqual(invalid, [])
        ids, invalid, _ = identity.identifiers_of(pmid="x1", doi="bad")
        self.assertEqual(ids, {})
        self.assertEqual(len(invalid), 2)


class IdentityResolution(unittest.TestCase):
    def setUp(self):
        self.ds = synthetic().dataset

    def test_cross_source_merge_and_versions(self):
        papers = self.ds.resolution.papers
        self.assertEqual(papers["pmid:1001"].status, "identified")
        self.assertEqual(set(papers["pmid:1001"].identifiers), {"pmid", "doi", "arxiv"})
        self.assertEqual(papers["pmid:1001"].merge_basis, {"pmid", "doi", "arxiv"})
        self.assertEqual(self.ds.occurrence_paper["SQ1.A.2#1"], "pmid:1001")  # arXiv record, same DOI
        self.assertEqual(self.ds.occurrence_paper["SQ1.A.2#2"], self.ds.occurrence_paper["SQ1.C.2#1"])  # v2 == v1
        self.assertEqual(self.ds.occurrence_paper["SQ1.C.2#2"], "arxiv:2401.00003")

    def test_ambiguous_identity_is_not_merged(self):
        report = self.ds.identity_report()
        self.assertEqual(len(report["conflicts"]), 1)
        self.assertEqual(self.ds.occurrence_paper["SQ2.A.1#2"], "pmid:1006")
        self.assertEqual(self.ds.occurrence_paper["SQ2.B.1#1"], "pmid:1007")
        self.assertEqual(self.ds.resolution.papers["pmid:1006"].status, "conflict")
        self.assertIsNone(self.ds.resolution.lookup("doi:10.5555/syn.conflict"))  # ambiguous bare DOI
        self.assertEqual(self.ds.resolution.lookup("pmid:1007"), "pmid:1007")

    def test_missing_identifiers_are_never_merged(self):
        occ = [SearchOccurrence("s", r, DiscoveredPaper("pubmed", title="Same title for both records here"))
               for r in (1, 2)]
        ds = tiny([SearchExecution("s", "A", "Q", "pubmed", "ok", allocated_slots=2)], occ)
        keys = {ds.occurrence_paper["s#1"], ds.occurrence_paper["s#2"]}
        self.assertEqual(len(keys), 2)
        self.assertTrue(all(k.startswith("unidentified:") for k in keys))
        self.assertEqual(ds.identity_report()["statuses"], {"unidentified": 2})

    def test_title_duplicates_are_advisory_only(self):
        occ = [SearchOccurrence("s", 1, DiscoveredPaper("pubmed", "11", title="A long identical paper title", year=2020)),
               SearchOccurrence("s", 2, DiscoveredPaper("arxiv", "2001.00001", title="A long IDENTICAL paper title!",
                                                        year=2020))]
        ds = tiny([SearchExecution("s", "A", "Q", "pubmed", "ok", allocated_slots=2)], occ)
        self.assertEqual(len(ds.resolution.papers), 2)
        dupes = ds.identity_report()["possible_duplicates"]
        self.assertEqual(dupes[0]["paper_keys"], ["arxiv:2001.00001", "pmid:11"])

    def test_invalid_identifier_is_reported(self):
        occ = [SearchOccurrence("s", 1, DiscoveredPaper("pubmed", "not-a-pmid", doi="10.1000/ok"))]
        ds = tiny([SearchExecution("s", "A", "Q", "pubmed", "ok", allocated_slots=1)], occ)
        self.assertEqual(ds.occurrence_paper["s#1"], "doi:10.1000/ok")
        self.assertEqual(len(ds.identity_report()["invalid_identifiers"]), 1)

    def test_mappings(self):
        p1 = row(self.ds.paper_table(), question_id="SQ1", paper_key="pmid:1001")
        self.assertEqual(p1["configuration_ids"], ["A", "B", "C"])
        self.assertEqual(p1["search_ids"], ["SQ1.A.1", "SQ1.A.2", "SQ1.B.1", "SQ1.C.1"])
        self.assertEqual(p1["query_ids"], ["SQ1.A.1", "SQ1.A.2", "SQ1.B.1", "SQ1.C.1"])
        self.assertEqual(p1["plan_ids"], ["SQ1:A", "SQ1:B", "SQ1:C"])
        self.assertEqual(p1["occurrences"], 4)
        self.assertTrue(p1["known_positive"])
        # The same paper under another question is a separate unit with its own label.
        self.assertEqual(row(self.ds.paper_table(), question_id="SQ2", paper_key="pmid:1001")["label"], 2)


class Contracts(unittest.TestCase):
    def test_labels_and_unjudged(self):
        for bad in (4, -1, "2", 2.0, True):
            with self.assertRaises(ContractError):
                RelevanceJudgment("Q", "pmid:1", bad)
        self.assertIsNone(RelevanceJudgment("Q", "pmid:1", None).label)
        self.assertFalse(RelevanceJudgment("Q", "pmid:1", 3, assessor_kind="model").is_gold)
        self.assertFalse(RelevanceJudgment("Q", "pmid:1", 3, assessor_kind="human").is_gold)
        self.assertTrue(RelevanceJudgment("Q", "pmid:1", 3, assessor_kind="human", reviewed=True).is_gold)

    def test_status_and_occurrence_consistency(self):
        occ = [SearchOccurrence("s", 1, DiscoveredPaper("pubmed", "1"))]
        for status in ("zero_results", "request_failed", "compile_failed", "not_executed"):
            with self.assertRaisesRegex(ContractError, "occurrences"):
                tiny([SearchExecution("s", "A", "Q", "pubmed", status)], occ)
        with self.assertRaisesRegex(ContractError, "zero_results"):
            tiny([SearchExecution("s", "A", "Q", "pubmed", "ok")], [])
        tiny([SearchExecution("s", "A", "Q", "pubmed", "ok", lost_records=2)], [])  # all records lost is valid
        with self.assertRaises(ContractError):
            SearchExecution("s", "A", "Q", "pubmed", "weird")
        with self.assertRaisesRegex(ContractError, "unknown configuration"):
            tiny([SearchExecution("s", "Z", "Q", "pubmed", "zero_results")], [])
        with self.assertRaisesRegex(ContractError, "duplicate search_id"):
            tiny([SearchExecution("s", "A", "Q", "pubmed", "zero_results")] * 2, [])
        with self.assertRaisesRegex(ContractError, "duplicate occurrence"):
            tiny([SearchExecution("s", "A", "Q", "pubmed", "ok")], occ * 2)

    def test_conflicting_judgments(self):
        tables = synthetic_tables()
        tables["judgments"].append(dict(question_id="SQ1", paper_ref="doi:10.5555/syn.a1", label=1,
                                        assessor_kind="synthetic"))
        with self.assertRaisesRegex(ContractError, "conflicting labels"):
            MiningEvaluation.from_tables(**tables)
        ds = MiningEvaluation.from_tables(**tables, judgment_conflicts="unjudged").dataset
        self.assertIsNone(ds.label("SQ1", "pmid:1001"))
        self.assertEqual(ds.judgment_report()["conflicts"][0]["labels"], [1, 3])
        # Identical duplicate labels from another identifier are consistent, not conflicts.
        tables["judgments"][-1]["label"] = 3
        self.assertEqual(MiningEvaluation.from_tables(**tables).dataset.label("SQ1", "pmid:1001"), 3)


class Metrics(unittest.TestCase):
    def setUp(self):
        self.ev = synthetic()
        self.rows = self.ev.summary()

    def test_config_a_question_one(self):
        r = row(self.rows, configuration_id="A", question_id="SQ1")
        self.assertEqual((r["occurrences"], r["unique_papers"]), (5, 4))  # arXiv copy of P1 merged
        self.assertAlmostEqual(r["duplicate_rate"], 1 / 5)
        self.assertEqual((r["unique_relevant_papers"], r["unique_direct_papers"]), (2, 1))
        self.assertEqual(r["precision_among_judged"], 0.5)
        self.assertEqual((r["precision_among_judged__num"], r["precision_among_judged__den"]), (2, 4))
        self.assertEqual(r["judgment_coverage"], 1.0)
        self.assertAlmostEqual(r["zero_result_rate"], 1 / 3)
        self.assertAlmostEqual(r["known_positive_recall"], 1 / 3)
        self.assertAlmostEqual(r["relevant_per_allocated_slot"], 2 / 7)
        self.assertAlmostEqual(r["relevant_per_executed_search"], 2 / 3)

    def test_failed_searches(self):
        r = row(self.rows, configuration_id="B", question_id="SQ1")
        self.assertEqual((r["compilation_failure_rate__num"], r["compilation_failure_rate__den"]), (1, 3))
        self.assertEqual((r["request_failure_rate__num"], r["request_failure_rate__den"]), (1, 2))
        self.assertEqual((r["zero_result_rate__num"], r["zero_result_rate__den"]), (0, 1))
        self.assertEqual(r["searches_attempted"], 2)
        self.assertEqual(r["relevant_per_allocated_slot__den"], 7)  # failed searches consumed allocation
        self.assertEqual(r["relevant_per_executed_search"], 1.0)

    def test_incomplete_labels_and_reserves(self):
        r = row(self.rows, configuration_id="C", question_id="SQ1")
        self.assertEqual((r["unique_papers"], r["judged_papers"], r["unjudged_papers"]), (7, 4, 3))
        self.assertAlmostEqual(r["judgment_coverage"], 4 / 7)
        self.assertEqual(r["precision_among_judged"], 0.75)
        self.assertEqual(r["precision_among_judged__excluded"], 3)
        self.assertEqual(r["unidentified_papers"], 1)
        self.assertEqual((r["searches"], r["searches_not_executed"], r["reserve_searches_executed"]), (4, 1, 1))
        self.assertEqual(r["relevant_per_allocated_slot__den"], 7)  # unactivated reserve excluded
        note = self.ev.results()[4].metric("unique_relevant_papers").note
        self.assertIn("lower bound: 3 unjudged", note)

    def test_zero_denominators_are_undefined_not_zero(self):
        r = row(self.rows, configuration_id="C", question_id="SQ2")
        self.assertEqual((r["unique_papers"], r["zero_result_rate"]), (0, 1.0))
        for name in ("duplicate_rate", "precision_among_judged", "judgment_coverage", "known_positive_recall"):
            self.assertIsNone(r[name], name)
        res = [x for x in self.ev.results() if x.scope == dict(configuration_id="C", question_id="SQ2")][0]
        self.assertIn("zero denominator", res.metric("duplicate_rate").note)
        self.assertEqual(res.metric("known_positive_recall").excluded, 1)
        unjudged = row(self.rows, configuration_id="B", question_id="SQ2")
        self.assertIsNone(unjudged["precision_among_judged"])
        self.assertEqual(unjudged["judgment_coverage"], 0.0)

    def test_empty_scope(self):
        result = metrics.evaluate(self.ev.dataset, [], {"scope": "empty"})
        for m in result.metrics:
            if m.denominator is not None or m.value is None:
                self.assertIsNone(m.value, m.metric)

    def test_missing_allocation_is_reported(self):
        ds = tiny([SearchExecution("s", "A", "Q", "pubmed", "zero_results")], [])
        m = metrics.evaluate(ds, ds.select()).metric("relevant_per_allocated_slot")
        self.assertIsNone(m.value)
        self.assertEqual(m.excluded, 1)

    def test_pooled_counts_question_paper_units(self):
        pooled = self.ev.summary(by=())[0]
        self.assertEqual((pooled["occurrences"], pooled["unique_papers"]), (18, 11))
        by_cfg = row(self.ev.summary(by=("configuration_id",)), configuration_id="A")
        self.assertEqual(by_cfg["unique_papers"], 6)  # P1 under SQ1 and SQ2 counts twice

    def test_filters_and_grouping_by_configuration_fields(self):
        rows = self.ev.summary(by=("schema",))
        self.assertEqual([r["schema"] for r in rows], ["s0", "s2"])
        s2 = self.ev.summary(by=(), schema="s2", question_id="SQ1")[0]
        self.assertEqual(s2["unique_papers"], 7)  # B adds nothing beyond C: P1, P2 and P4 are shared

    def test_marginal_contribution(self):
        rows = self.ev.marginal()
        a1 = row(rows, configuration_id="A", question_id="SQ1", element="SQ1.A.1")
        a2 = row(rows, configuration_id="A", question_id="SQ1", element="SQ1.A.2")
        self.assertEqual((a1["exclusive_papers"], a1["exclusive_relevant"]), (2, 0))
        self.assertEqual((a2["exclusive_papers"], a2["exclusive_relevant"], a2["incremental_new_papers"]), (1, 1, 1))
        self.assertEqual(a2["share_of_group_relevant"], 0.5)
        c1 = row(rows, configuration_id="C", question_id="SQ1", element="SQ1.C.1")
        self.assertAlmostEqual(c1["share_of_group_relevant"], 2 / 3)
        reserve = row(rows, configuration_id="C", question_id="SQ1", element="SQ1.C.3")
        self.assertEqual((reserve["statuses"], reserve["unique_papers"]), ("not_executed", 0))
        none = row(rows, configuration_id="B", question_id="SQ2", element="SQ2.B.1")
        self.assertIsNone(none["share_of_group_relevant"])

    def test_configuration_overlap(self):
        rows = self.ev.overlap()
        ab = row(rows, question_id="SQ1", arm_a="A", arm_b="B")
        self.assertEqual((ab["intersection"], ab["union"], ab["only_a"], ab["only_b"]), (2, 5, 2, 1))
        self.assertAlmostEqual(ab["jaccard"], 0.4)
        self.assertAlmostEqual(ab["overlap_coefficient"], 2 / 3)
        empty = row(rows, question_id="SQ2", arm_a="A", arm_b="C")
        self.assertEqual(empty["jaccard"], 0.0)
        self.assertIsNone(empty["overlap_coefficient"])
        rel = row(self.ev.overlap(relevant_only=True), question_id="SQ1", arm_a="B", arm_b="C")
        self.assertEqual((rel["papers_a"], rel["papers_b"], rel["intersection"]), (2, 3, 2))
        pooled = row(rows, question_id="*", arm_a="A", arm_b="B")
        self.assertEqual(pooled["intersection"], 2)

    def test_concept_coverage_uses_annotations_only(self):
        rows = self.ev.coverage()
        self.assertEqual(row(rows, configuration_id="A", concept="compound A")["status"], "covered")
        self.assertEqual(row(rows, configuration_id="A", concept="serum marker")["status"], "not_observed")
        self.assertEqual(row(rows, configuration_id="B", concept="serum marker")["status"], "covered")
        self.assertEqual(row(rows, configuration_id="A", concept="placebo")["status"], "unassessed")
        summary = row(self.ev.coverage(summary=True), configuration_id="A", question_id="SQ1", kind="comparator")
        self.assertIsNone(summary["coverage_of_assessed"])
        self.assertEqual(summary["unassessed"], 1)

    def test_generation_sharing_is_reported(self):
        report = self.ev.reports()["generations"]
        self.assertEqual(report, [dict(generation_group="g1", configuration_ids=["A", "B", "C"], independent=False,
                                       note="shared generation: arms are paired, not independent")])

    def test_unmatched_and_non_gold_judgments_are_reported(self):
        report = self.ev.reports()["judgments"]
        self.assertEqual(report["gold_judgments"], 0)
        self.assertEqual([j["paper_ref"] for j in report["unmatched"]], ["pmid:424242"])
        self.assertEqual(report["explicit_unjudged_pairs"], 1)

    def test_known_positive_outside_results(self):
        ds = self.ev.dataset
        self.assertIn("pmid:1999", ds.known_positives["SQ1"])
        self.assertIn("pmid:1001", ds.known_positives["SQ1"])  # resolved from its DOI


class Blinding(unittest.TestCase):
    def setUp(self):
        self.ev = synthetic()

    def test_reproducible_and_seed_dependent(self):
        a, b = self.ev.blind("seed-0001-alpha"), self.ev.blind("seed-0001-alpha")
        self.assertEqual(a.items, b.items)
        self.assertEqual(a.key, b.key)
        other = self.ev.blind("seed-0002-bravo")
        self.assertNotEqual([i["blind_id"] for i in a.items], [i["blind_id"] for i in other.items])
        self.assertEqual(sorted(a.key["mapping"].values(), key=str), sorted(other.key["mapping"].values(), key=str))
        with self.assertRaises(ValueError):
            self.ev.blind("short")

    def test_blinded_rows_hide_arms_and_identifiers(self):
        pool = self.ev.blind("seed-0001-alpha")
        self.assertEqual(len(pool.items), 10)  # 11 units minus the unidentified record
        for item in pool.items:
            self.assertEqual(set(item), {"blind_id", "question_id", "question", "title", "abstract", "label",
                                         "rationale", "annotator"})
            text = json.dumps(item)
            for leak in ("SQ1.A", "SQ1.B", "SQ1.C", "pmid:", "arxiv:", "\"A\"", "first_four"):
                self.assertNotIn(leak, text)
        mapping = pool.key["mapping"]
        p1 = [v for v in mapping.values() if v["paper_key"] == "pmid:1001" and v["question_id"] == "SQ1"][0]
        self.assertEqual(p1["configuration_ids"], ["A", "B", "C"])
        self.assertEqual(len(self.ev.blind("seed-0001-alpha", include_unidentified=True).items), 11)
        self.assertEqual(len(self.ev.blind("seed-0001-alpha", include_judged=False).items), 3)
        self.assertEqual(len(self.ev.blind("seed-0001-alpha", configuration_id="B").items), 4)

    def test_round_trip_csv_and_json(self):
        pool = self.ev.blind("seed-0001-alpha")
        with TemporaryDirectory() as tmp:
            paths = pool.write(tmp, "round")
            key = json.loads(Path(paths["private_key"]).read_text(encoding="utf-8"))
            rows = exports.read_csv(paths["annotation_csv"])
            self.assertEqual([r["blind_id"] for r in rows], [i["blind_id"] for i in pool.items])
            for n, r in enumerate(rows):
                r["label"] = "" if n % 3 == 0 else str(n % 4)
                r["annotator"] = "tester"
            done = Path(tmp) / "done.csv"
            with done.open("w", newline="", encoding="utf-8") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            imported = import_annotations(done, key, assessor_kind="human", reviewed=False)
            self.assertEqual(len(imported.unjudged_blind_ids), sum(n % 3 == 0 for n in range(len(rows))))
            self.assertEqual(len(imported.judgments) + len(imported.unjudged_blind_ids), len(rows))
            self.assertEqual(imported.missing_blind_ids, [])
            by_id = {r["blind_id"]: r for r in rows}
            for j in imported.judgments:
                bid = j.provenance.split(":")[-1]
                self.assertEqual(j.label, int(by_id[bid]["label"]))
                self.assertEqual(j.paper_ref, key["mapping"][bid]["paper_key"])
                self.assertFalse(j.is_gold)
            json_rows = json.loads(Path(paths["annotation_json"]).read_text(encoding="utf-8"))
            json_rows[0]["label"] = 2
            partial = import_annotations(json_rows[:1], key, assessor_kind="human", reviewed=True,
                                         dataset=self.ev.dataset)
            self.assertEqual(len(partial.missing_blind_ids), len(rows) - 1)
            updated = self.ev.with_annotations(imported_rows := rows, key, assessor_kind="human", reviewed=True,
                                               replace=True)
            labelled = sum(r["label"] != "" for r in imported_rows)
            # replace=True replaces only the annotated pairs (audit L); other labels remain.
            report = updated.dataset.judgment_report()
            self.assertEqual(report["gold_judgments"], labelled)
            self.assertEqual(report["gold_pairs"], labelled)
            self.assertEqual(report["label_status"], "mixed (provisional)")

    def test_import_validation(self):
        pool = self.ev.blind("seed-0001-alpha")
        first, second = pool.items[0]["blind_id"], pool.items[1]["blind_id"]
        bad_rows = [dict(blind_id="BUNKNOWN", label="1"), dict(blind_id=first, label="5"),
                    dict(blind_id=second, label="1"), dict(blind_id=second, label="2"),
                    dict(blind_id=pool.items[2]["blind_id"], question_id="WRONG", label="0")]
        with self.assertRaises(AnnotationValidationError) as ctx:
            import_annotations(bad_rows, pool.key, assessor_kind="human", reviewed=False, label_only=True)
        self.assertEqual(len(ctx.exception.errors), 4)
        with self.assertRaises(AnnotationValidationError):
            import_annotations([dict(id=first, grade=1)], pool.key, assessor_kind="human", reviewed=False)
        with self.assertRaises(ValueError):
            import_annotations([], pool.key, assessor_kind="oracle", reviewed=False)
        with self.assertRaises(ValueError):
            import_annotations([], dict(pool.key, format="other"), assessor_kind="human", reviewed=False)
        dup = import_annotations([dict(blind_id=first, label="2")] * 2, pool.key, assessor_kind="model",
                                 reviewed=False, label_only=True)
        self.assertEqual(len(dup.judgments), 1)

    def test_csv_formula_cells_are_neutralized(self):
        text = exports.to_csv_text([dict(title="=HYPERLINK(\"x\")", n=-1, empty=None, ids=["b", "a"])])
        self.assertIn("'=HYPERLINK", text)
        self.assertIn(",-1,,b;a", text)


class Adapters(unittest.TestCase):
    def test_raw_results_rows(self):
        rows = [
            dict(question_id="Q", subquery=1, arm="precise", search_id="Q.1.precise", source="pubmed",
                 expression="x", limit=3, total=10, raw_ids=["1", "2", "3"], cache="miss",
                 records=[dict(id="1", rank=1, title="t1", doi="10.1000/a", date="2021 Jan"),
                          dict(id="2", rank=2, loss="missing_or_unsupported_efetch_record"),
                          dict(id="3", rank=3, title="t3", date="")]),
            dict(question_id="Q", subquery=2, arm="precise", search_id="Q.2.precise", source="arxiv",
                 expression="y", limit=2, total=0, raw_ids=[], records=[]),
            dict(question_id="Q", subquery=3, arm="precise", search_id="Q.3.precise", source="pubmed",
                 expression="z", limit=2, total=None, raw_ids=["9"], error="http_503",
                 records=[dict(rank=1, id="9", loss="fetch_failed")]),
            dict(question_id="Q", subquery=4, arm="precise", search_id="Q.4.precise", source="pubmed",
                 expression="", limit=2, total=None, raw_ids=None, records=[]),
        ]
        ev = MiningEvaluation.from_raw_results(rows, generation_group="fixture")
        statuses = {s.search_id: s.status for s in ev.dataset.searches.values()}
        self.assertEqual(statuses, {"Q.1.precise": "ok", "Q.2.precise": "zero_results",
                                    "Q.3.precise": "request_failed", "Q.4.precise": "compile_failed"})
        r = ev.summary()[0]
        # Lost: the unparsed EFetch record of Q.1 and the fetch-failed ID of Q.3 (remediation audit P5).
        self.assertEqual((r["occurrences"], r["lost_records"], r["unique_papers"]), (2, 2, 2))
        self.assertEqual(ev.dataset.paper_meta["pmid:1"]["year"], 2021)
        self.assertEqual(set(ev.dataset.resolution.papers["pmid:1"].identifiers), {"pmid", "doi"})

    def test_planner_row_configuration(self):
        base = dict(call_id="q1.ponytail_v3.s2.r1", campaign_id="c1", prompt_variant="ponytail_v3",
                    generation_schema="s2", repetition=1, selection_policy="first_four", variant="ponytail_v3__s0")
        a = adapters.configuration_from_planner_row(dict(base, schema="s0"))
        b = adapters.configuration_from_planner_row(dict(base, schema="s2", selection_policy="priority"))
        c = adapters.configuration_from_planner_row(dict(base, schema="s2", call_id="q2.ponytail_v3.s2.r1"))
        self.assertEqual(a.configuration_id, "ponytail_v3|s0|first_four")
        self.assertEqual(a.generation_group, b.generation_group)
        self.assertEqual(a.generation_group, c.generation_group)  # same arm across questions
        self.assertNotEqual(adapters.planner_plan_id(dict(base, schema="s0")),
                            adapters.planner_plan_id(dict(base, schema="s2")))

    def test_from_tables_accepts_csv_strings_and_nan(self):
        tables = synthetic_tables()
        for s in tables["searches"]:
            s["allocated_slots"] = str(s["allocated_slots"])
            s["reserve"] = "True" if s["reserve"] else "False"
            s["order"] = str(s["order"])
            s["native_total"] = ""
        tables["judgments"][0]["label"] = "3"
        tables["occurrences"][0]["title"] = float("nan")
        ev = MiningEvaluation.from_tables(**tables)
        self.assertEqual(ev.summary(), synthetic().summary())


@unittest.skipUnless((STUDY / "searches.jsonl").exists(), "historical study artifacts not present")
class HistoricalCompatibility(unittest.TestCase):
    """Re-derive published 2026-12-01 counts. Labels there are unreviewed model judgments."""

    @classmethod
    def setUpClass(cls):
        cls.ev = MiningEvaluation.historical(STUDY)
        with (STUDY / "metrics.csv").open(encoding="utf-8-sig", newline="") as stream:
            cls.published = list(csv.DictReader(stream))
        cls.labels = adapters.read_jsonl(STUDY / "labels.jsonl")

    def test_published_counts_reproduce(self):
        rows = self.ev.summary()
        self.assertEqual(len(rows), len(self.published))
        for pub in self.published:
            r = row(rows, configuration_id=pub["arm"], question_id=pub["question"])
            self.assertEqual(r["searches"], int(pub["searches"]))
            self.assertEqual(r["occurrences"], int(pub["parsed"]))
            self.assertEqual(r["unique_papers"], int(pub["unique"]))
            self.assertEqual(r["relevant_per_allocated_slot__den"], int(pub["budget"]))
            self.assertEqual(r["zero_result_rate__num"], int(pub["zero_results"]))
            expected_dup = float(pub["duplicate_fraction"]) if pub["duplicate_fraction"] else None
            self.assertAlmostEqual(round(r["duplicate_rate"], 3), expected_dup)

    def test_question_level_grades_match_occurrence_distribution(self):
        # Published question_grades count occurrences by 'overall' grade (0|1|2|3).
        occ = self.ev.occurrences()
        for pub in self.published:
            labels = [o["label"] for o in occ if o["configuration_id"] == pub["arm"]
                      and o["question_id"] == pub["question"]]
            self.assertEqual("|".join(str(labels.count(i)) for i in range(4)), pub["question_grades"])

    def test_labels_imported_as_unreviewed_model_judgments(self):
        report = self.ev.reports()
        self.assertEqual(report["judgments"]["judgments"], len(self.labels))
        self.assertEqual(report["judgments"]["gold_judgments"], 0)
        self.assertEqual(report["judgments"]["unmatched"], [])
        self.assertEqual(report["identity"]["statuses"], {"identified": 106})
        self.assertFalse(report["generations"][0]["independent"])
        self.assertTrue(all(r["judgment_coverage"] in (None, 1.0) for r in self.ev.summary()))


class ExamplesCli(unittest.TestCase):
    def test_examples_are_deterministic(self):
        from scripts.mining_evaluation import examples
        with TemporaryDirectory() as one, TemporaryDirectory() as two:
            examples.run(Path(one))
            examples.run(Path(two))
            files = sorted(p.relative_to(one) for p in Path(one).rglob("*") if p.is_file())
            self.assertIn(Path("synthetic/annotation-PRIVATE-key.json"), files)
            for name in files:
                self.assertEqual((Path(one) / name).read_bytes(), (Path(two) / name).read_bytes(), name)
            self.assertIn(SYNTHETIC_NOTICE, (Path(one) / "synthetic" / "NOTICE.txt").read_text(encoding="utf-8"))


class PandasInterface(unittest.TestCase):
    def test_frame(self):
        try:
            import pandas  # noqa: F401
        except ImportError:
            self.skipTest("pandas is not installed in this environment (optional notebook dependency)")
        frame = synthetic().summary(frame=True)
        self.assertEqual(len(frame), 6)
        self.assertIn("precision_among_judged__den", frame.columns)


if __name__ == "__main__":
    unittest.main()
