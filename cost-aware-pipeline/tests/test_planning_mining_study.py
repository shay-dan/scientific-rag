import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from scientific_rag import legacy_pipeline as pipeline
from scientific_rag.domain import QueryPlan, QuestionEntity, SubQuery
from scripts.planning_mining import mining, raw


def step(query):
    return SubQuery(query=query, domains=["medical"], external_sources=["pubmed"],
                    source_type="academic", reasoning="test")


class MiningDefects(unittest.TestCase):
    def test_planner_selection_limit_and_empty_plan(self):
        for variant in ("original", "ponytail_v3"):
            orchestrator = pipeline.Orchestrator(None, None, planner_variant=variant, max_plan_steps=2)
            response = dict(plan=[step(f"academic study {i}").model_dump() for i in range(4)], entities=[])
            client = AsyncMock(return_value=response)
            with patch.object(pipeline, "ainvoke_with_fallback", client):
                result = asyncio.run(orchestrator.generate_plan("Example topic"))
            self.assertEqual(len(result.plan), 2)
            role, _, build, payload = client.await_args.args
            self.assertEqual(role, "orchestrator")
            message = build(lambda x: x).first.invoke(payload).to_string()
            self.assertIn("Example topic", message)
            if variant == "ponytail_v3":
                self.assertIn("Extract entities verbatim from the original question only.", message)
                self.assertIn("Scientific claims require academic evidence.", message)
            else:
                self.assertIn("Senior Research Architect", message)
            with patch.object(pipeline, "ainvoke_with_fallback", AsyncMock(return_value={"plan": []})):
                empty = asyncio.run(orchestrator.generate_plan("Example topic"))
            self.assertEqual(empty.plan, [])
            with self.assertRaisesRegex(RuntimeError, "no safe query"):
                asyncio.run(orchestrator.filter_plan("Example topic", empty))

    def test_unrepresentable_local_constraint_stays_visible_without_network(self):
        trace = {}
        with patch.object(pipeline.MinerService, "mine_pubmed") as source:
            result = asyncio.run(pipeline.MinerService.mine("treatment without surgery", "pubmed",
                                 diagnostics=trace, query_strategy="scoped"))
        source.assert_not_called()
        self.assertFalse(result)
        self.assertEqual(pipeline.Orchestrator._trace_outcome(trace), "query_formulation_failed")

    def test_verbatim_contract_applies_to_entities_only(self):
        orchestrator = pipeline.Orchestrator(None, None, planner_variant="ponytail_v3")
        plan = dict(plan=[step("exploratory intervention for gout").model_dump()],
                    entities=[{"text":"gout", "role":"disease"}])
        with patch.object(pipeline, "ainvoke_with_fallback", AsyncMock(return_value=plan)):
            self.assertEqual(asyncio.run(orchestrator.generate_plan("A gout question")).plan[0].query,
                             "exploratory intervention for gout")
            plan["entities"][0]["text"] = "invented disease"
            with self.assertRaisesRegex(RuntimeError, "non-verbatim"):
                asyncio.run(orchestrator.generate_plan("A gout question"))

    def test_cross_step_search_reuse_is_scoped_to_a_run(self):
        cache, first, second = {}, {}, {}
        with patch.object(pipeline.MinerService, "mine_arxiv", return_value=[]) as source:
            for query, trace in (("models in forests", first), ("models for forests", second)):
                asyncio.run(pipeline.MinerService.mine(query, "arxiv", anchor_query="forest models",
                            diagnostics=trace, query_strategy="scoped", completed_searches=cache))
        self.assertEqual(source.call_count, 1)
        self.assertEqual(second["attempts"][0]["reused_from_subquery"], "models in forests")

    def test_source_failure_categories_exclude_exception_text(self):
        from urllib.error import HTTPError
        for exc, kind in ((HTTPError("secret", 429, "secret", {}, None), "rate_limit"),
                          (HTTPError("secret", 400, "secret", {}, None), "invalid_request"),
                          (TimeoutError("secret"), "timeout"), (ValueError("secret"), "parse_failure")):
            detail = pipeline.MinerService._source_error(exc)
            self.assertEqual(kind, detail["failure_category"])
            self.assertNotIn("secret", str(detail))

    def test_repeated_relaxation_expression_is_submitted_once(self):
        trace = {}
        with patch.object(pipeline.MinerService, "mine_arxiv", return_value=[]) as source:
            asyncio.run(pipeline.MinerService.mine("instruction tuning in language models", "arxiv",
                        diagnostics=trace, query_strategy="scoped"))
        self.assertEqual(source.call_count, 1)
        self.assertEqual(trace["attempts"][0]["retrieval_result"], "zero_results")

    def test_raw_search_reconciles_book_missing_abstract_and_missing_pmid_in_rank_order(self):
        body = b"<PubmedArticleSet><PubmedBookArticle><BookDocument><PMID>2</PMID><ArticleTitle>Book</ArticleTitle></BookDocument></PubmedBookArticle></PubmedArticleSet>"
        result = raw.pubmed_records(body, ["3", "2"])
        self.assertIn("loss", result[0])
        self.assertEqual(2, result[1]["rank"])
        self.assertEqual("", result[1]["abstract"])
        self.assertEqual(["Book chapter"], result[1]["types"])

    def test_atom_error_is_distinct_from_empty_feed(self):
        with self.assertRaises(ValueError):
            raw.arxiv_records(b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Error</title></entry></feed>')
        self.assertEqual((0, []), raw.arxiv_records(
            b'<feed xmlns="http://www.w3.org/2005/Atom" xmlns:o="http://a9.com/-/spec/opensearch/1.1/"><o:totalResults>0</o:totalResults></feed>'))

    def test_mining_parses_pubmed_book_document_as_secondary_evidence(self):
        trace = {}
        book = {"BookDocument": {"ArticleTitle": "Scientific chapter", "Abstract": {"AbstractText": ["Chapter abstract"]}}}
        handle = SimpleNamespace(close=lambda: None)
        with patch.object(pipeline.Entrez, "esearch", return_value=handle), patch.object(
                pipeline.Entrez, "efetch", return_value=handle), patch.object(pipeline.Entrez, "read",
                side_effect=[{"IdList":["12"]}, {"PubmedArticle":[], "PubmedBookArticle":[book]}]), patch.object(
                pipeline.MinerService, "get_pmcid_from_pmid", return_value=None):
            docs = pipeline.MinerService.mine_pubmed("scientific chapter", diagnostics=trace)
        self.assertEqual([d.page_content for d in docs], ["Chapter abstract"])
        self.assertEqual(trace["candidates"][0]["publication_types"], ["Book chapter"])
        self.assertEqual(trace["candidates"][0]["rank"], 1)

    def test_diagnostic_excludes_questions_and_credentials_and_joins_events(self):
        endpoint, params = mining.public_request("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?api_key=private&term=plants&email=private")
        self.assertEqual(params, [("term", "plants")])
        with self.assertRaises(ValueError):
            mining.public_request("https://example.org/?term=plants")
        with TemporaryDirectory() as tmp:
            directory = Path(tmp) / "study"
            recorder = mining.Study(directory)
            recorder.fixture = {"id": "Q0", "question": "Private original input"}
            for n in range(2):
                recorder.event("test", nested=[dict(copy="Private original input", anchor_query="sensitive")], step=n)
            body = (directory / "events.jsonl").read_text()
            self.assertNotIn("Private original input", body)
            self.assertNotIn("sensitive", body)
            lines = [json.loads(line) for line in body.splitlines()]
            self.assertEqual(lines[0]["run_id"], lines[1]["run_id"])
            self.assertEqual([0, 1], [line["step"] for line in lines])

    def test_gate_has_actual_siblings(self):
        plan = QueryPlan(plan=[step("first intervention"), step("second intervention")])
        client = AsyncMock(return_value=dict(relevance_score=1, should_skip=False, critique="aligned"))
        with patch.object(pipeline, "ainvoke_with_fallback", client):
            asyncio.run(pipeline.Orchestrator(None, None).filter_plan("Compare interventions", plan))
        for i, call in enumerate(client.await_args_list):
            prompt = call.args[2](lambda x: x).first.invoke(call.args[3]).to_string()
            self.assertIn(plan.plan[1-i].query, prompt)

    def test_arxiv_accounts_for_tail_and_legacy_category_id(self):
        records = [dict(title="Scientific retrieval", summary="scientific retrieval methods",
                        entry_id=f"https://arxiv.org/abs/cs/{i}") for i in ("0101001", "0101002")]
        trace = {}
        with patch.object(pipeline._ArxivSharedState, "cache_get", return_value=records):
            docs = pipeline.MinerService.mine_arxiv("scientific retrieval", 1, diagnostics=trace)
        self.assertEqual(2, trace["returned_count"])
        self.assertEqual("not_screened_candidate_limit", trace["candidates"][1]["decision"])
        self.assertEqual("arxiv:cs/0101001", docs[0].metadata["doc_id"])

    def test_malformed_feed_does_not_trigger_broader_query(self):
        client = SimpleNamespace(results=lambda _: (_ for _ in ()).throw(ValueError("malformed feed")))
        with patch.object(pipeline.arxiv, "Client", return_value=client):
            trace = {}
            asyncio.run(pipeline.MinerService.mine("recent materials", "arxiv", anchor_query="batteries for storage",
                                                  diagnostics=trace, allow_source_cache=False))
        self.assertEqual(1, len(trace["attempts"]))
        self.assertTrue(trace["external_unavailable"])

    def test_local_search_retains_target_and_inferred_phrase(self):
        from scientific_rag.local_search import formulate
        entities = [QuestionEntity(text="gout", role="disease")]
        result = formulate("systematic review of herbal supplements reducing serum uric acid levels",
                           "pubmed", "Which interventions help gout?", entities)
        for key in ("scoped", "relaxed"):
            for phrase in ("herbal supplements", "serum uric acid levels", "gout"):
                self.assertIn(phrase, result[key])
        self.assertNotEqual(result["scoped"], result["relaxed"])

    def test_arm_scope_and_technical_phrases(self):
        from scientific_rag.local_search import formulate
        entities = [QuestionEntity(text="lymphoma", role="disease"), QuestionEntity(text="bispecific antibodies", role="intervention")]
        arm = formulate("CAR-T cell therapy efficacy", "pubmed", "CAR-T or bispecific antibodies for lymphoma?", entities)
        self.assertNotIn("bispecific", arm["scoped"])
        self.assertIn("lymphoma", arm["scoped"])
        direct = formulate("CAR-T versus bispecific antibodies in lymphoma", "pubmed", "Compare treatments", [])
        self.assertIn("CAR-T", direct["scoped"])
        self.assertIn("bispecific antibodies", direct["scoped"])
        for phrase in ("RLHF", "instruction tuning", "retrieval-augmented generation"):
            result = formulate(f"Effectiveness of {phrase} for hallucinations in large language models", "arxiv", "", [])
            self.assertIn(f'all:"{phrase}"', result["scoped"])
            self.assertIn(f'all:"{phrase}"', result["relaxed"])
