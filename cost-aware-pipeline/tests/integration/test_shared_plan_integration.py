"""Offline queued HTTP/ARQ/PostgreSQL shared-plan integration."""

import asyncio
from contextlib import ExitStack
from types import SimpleNamespace
import json
import os
import unittest
from unittest.mock import AsyncMock, patch
from uuid import UUID, uuid4

from arq import create_pool
from arq.connections import RedisSettings
from arq.jobs import Job
from arq.worker import Worker
from httpx import ASGITransport, AsyncClient
from langchain_core.documents import Document
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app import main as api
from app.auth import Principal
from app.config import Settings
from app.job_lifecycle import cancel_run
from app.models import AuditEvent, ResearchEvidence, ResearchRun
from app.pgvector_retrieval import PostgresVectorService
from app.schemas import ResearchCacheMode, ResearchMode, ResearchResponse
from app.services import ResearchService, effective_pipeline_version
from app.weak_model_synthesis import EvidenceClaim, StructuredEvidenceAnswerV2
from app.worker import run_research_job
from scientific_rag import legacy_pipeline as pipeline
from scientific_rag.domain import ArxivRelevanceAssessment, PubMedRelevanceAssessment
from scientific_rag.execution_budget import current_budget

QUESTION = "What recent studies use machine learning for protein structure prediction?"
QUERY = "machine learning protein structure prediction"
PASSAGE = "Machine learning for protein structure prediction was evaluated in a synthetic benchmark."
PAYLOAD = {"topic_key": "a" * 64, "question": QUESTION, "mode": "standard"}


@unittest.skipUnless(
    os.getenv("RUN_INTEGRATION_TESTS") == "1" and os.getenv("DATABASE_URL_TEST") and os.getenv("REDIS_URL_TEST"),
    "Requires PostgreSQL 16/pgvector and Redis fixtures",
)
class SharedPlanIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        url = os.environ["DATABASE_URL_TEST"].replace("postgresql://", "postgresql+asyncpg://", 1)
        self.engine = create_async_engine(url)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        self.redis_settings = RedisSettings.from_dsn(os.environ["REDIS_URL_TEST"])
        self.redis = await create_pool(self.redis_settings)
        self.actor = f"offline-shared-plan-{uuid4().hex}"
        self.settings = Settings(google_api_key="offline-fixture", entrez_email="fixture@example.invalid",
                                 cost_tracking_enabled=False)
        self.service = ResearchService(self.settings, self.redis)
        self.calls = []
        self.unavailable_sources = set()
        self.proposals = [QUERY]
        self.entities = [{"text": "protein structure prediction", "role": "subject"}]
        self.passage = PASSAGE
        self.question_anchors = []
        self.retrieval_queries = []
        self.synthesis_prompts = []
        self.duplicate_papers = False
        self.expire_after_gate = False
        self.synthesis_started = asyncio.Event()
        self.release_synthesis = asyncio.Event()
        self.release_synthesis.set()
        self.patches = ExitStack()
        self.addCleanup(self.patches.close)
        self.patches.enter_context(patch("app.services.session_factory", self.sessions))
        self.patches.enter_context(patch("app.pgvector_retrieval.genai.Client"))
        self.patches.enter_context(patch.object(pipeline.config, "validate", return_value=True))
        self.patches.enter_context(patch.object(PostgresVectorService, "_embed", self.embed))
        self.patches.enter_context(patch.object(pipeline, "ainvoke_with_fallback", side_effect=self.plan_call))
        self.patches.enter_context(patch.object(pipeline, "ainvoke_structured", side_effect=self.structured_call))
        self.decompose = self.patches.enter_context(patch.object(
            pipeline.ResearchAgent, "decompose_query_async", new=AsyncMock(return_value=[QUERY]),
        ))
        self.patches.enter_context(patch.object(pipeline.MinerService, "mine_pubmed", side_effect=self.fetch("pubmed")))
        self.patches.enter_context(patch.object(pipeline.MinerService, "mine_arxiv", side_effect=self.fetch("arxiv")))
        self.patches.enter_context(patch.object(api, "get_settings", return_value=self.settings))
        self.principal = self.patches.enter_context(patch.object(
            api, "require_api_key", return_value=Principal(self.actor, "admin"),
        ))
        self.patches.enter_context(patch.object(api.app, "state", SimpleNamespace(
            research_service=self.service,
            limiter=SimpleNamespace(check_request=AsyncMock(), consume_research_run=AsyncMock()),
        )))
        self.patches.enter_context(patch.dict(api.app.dependency_overrides, {api.get_session: self.http_session}))
        self.client = AsyncClient(transport=ASGITransport(app=api.app), base_url="http://testserver")

    async def asyncTearDown(self):
        await self.client.aclose()
        async with self.sessions() as session:
            ids = list((await session.scalars(
                select(ResearchRun.id).where(ResearchRun.requested_by == self.actor)
            )).all())
            await session.execute(delete(AuditEvent).where(AuditEvent.target_id.in_([str(run_id) for run_id in ids])))
            await session.execute(delete(ResearchRun).where(ResearchRun.id.in_(ids)))
            await session.commit()
        for run_id in ids:
            await self.redis.zrem("arq:queue", str(run_id))
            await self.redis.delete(f"arq:job:{run_id}", f"arq:result:{run_id}")
        await self.redis.aclose()
        await self.engine.dispose()

    async def http_session(self):
        async with self.sessions() as session:
            yield session

    async def embed(self, texts, task_type):
        self.calls.append(task_type)
        if task_type == "RETRIEVAL_QUERY":
            self.retrieval_queries.extend(texts)
        return [[1.0, *([0.0] * 767)] for _ in texts]

    async def plan_call(self, role, *_args, **_kwargs):
        self.calls.append(role)
        if role == "orchestrator":
            return {"plan": [{"query": query, "source_type": "academic", "domains": ["medical", "technical"],
                              "reasoning": "fixture", "external_sources": ["arxiv"]} for query in self.proposals],
                    "entities": self.entities}
        if role == "gatekeeper":
            if self.expire_after_gate:
                budget = current_budget()
                budget.deadline = budget.clock()
            return {"relevance_score": 1, "should_skip": False, "critique": "fixture"}
        raise AssertionError(f"Unexpected planner role {role}")

    async def structured_call(self, role, temperature, prompt, schema):
        self.calls.append(schema.__name__)
        if schema is PubMedRelevanceAssessment:
            return schema(
                decision="relevant", confidence=1, reason="Fixture aligns with topic.",
                intervention_match="not_applicable", population_match="not_applicable", evidence_role="direct",
            )
        if schema is ArxivRelevanceAssessment:
            return schema(decision="relevant", confidence=1, reason="Fixture aligns with topic.")
        if schema is StructuredEvidenceAnswerV2:
            self.synthesis_prompts.append(prompt)
            self.synthesis_started.set()
            await self.release_synthesis.wait()
            return schema(claims=[EvidenceClaim(
                text="The fixture evaluated protein structure prediction.",
                source_id="S1", evidence_quote=self.passage,
            )])
        raise AssertionError(f"Unexpected structured fixture {schema}")

    def fetch(self, source):
        def fixture(*_args, diagnostics, anchor_query=None, **_kwargs):
            self.calls.append(source)
            self.question_anchors.append(anchor_query)
            if source in self.unavailable_sources:
                diagnostics["external_unavailable"] = True
                return []
            paper_ids = (1, 2) if self.duplicate_papers and source == "pubmed" else (1,)
            diagnostics["returned_count"] = len(paper_ids)
            return [Document(page_content=f"{self.passage} {self.passage}", metadata={
                "doc_id": f"{source}:offline-{paper_id}", "source": source, "type": "abstract",
                "title": f"Machine learning for protein structure prediction ({source} fixture {paper_id})",
            }) for paper_id in paper_ids]
        return fixture

    async def submit(self):
        response = await self.client.post("/v1/evidence/jobs", json=PAYLOAD)
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(set(body), set(ResearchResponse.model_fields))
        return body

    async def update_metadata(self, run_id, **overrides):
        async with self.sessions() as session:
            record = await session.get(ResearchRun, UUID(run_id))
            metadata = dict(record.model_metadata)
            for key, value in overrides.items():
                if value is None:
                    metadata.pop(key, None)
                else:
                    metadata[key] = value
            record.model_metadata = metadata
            await session.commit()

    async def work(self, run_id):
        definition = await Job(run_id, self.redis).info()
        self.assertEqual(definition.function, "run_research_job")
        self.assertEqual(len(definition.args), 5)
        worker_service = ResearchService(self.settings.model_copy(update={"shared_plan_standard_enabled": False}),
                                         self.redis)
        worker = Worker(functions=[run_research_job], redis_settings=self.redis_settings,
                        ctx={"service": worker_service}, burst=True, handle_signals=False, poll_delay=0.01)
        try:
            await worker.async_run()
        finally:
            await worker.close()

    async def records(self, run_id):
        async with self.sessions() as session:
            record = await session.get(ResearchRun, UUID(run_id))
            evidence = list((await session.scalars(
                select(ResearchEvidence).where(ResearchEvidence.research_run_id == record.id)
            )).all())
            return record, evidence

    async def test_control_and_candidate_run_through_http_queue_and_worker(self):
        control = await self.submit()
        await self.work(control["id"])
        control_record, control_evidence = await self.records(control["id"])
        self.assertEqual(control_record.status, "completed", control_record.error)
        self.assertTrue(control_evidence)
        self.assertEqual(self.decompose.await_count, 1)
        self.assertNotIn("scientific_plan", control_record.model_metadata)
        control_roles = {role for role in self.calls if not role.startswith("RETRIEVAL_")}
        self.calls.clear()

        self.settings.shared_plan_standard_enabled = True
        candidate = await self.submit()
        self.assertNotEqual(candidate["id"], control["id"])
        self.assertTrue(candidate["retrieval_version"].endswith("-shared-plan-v1-r2"))
        self.assertEqual((await self.submit())["id"], candidate["id"])
        await self.work(candidate["id"])
        record, evidence = await self.records(candidate["id"])
        self.assertEqual(record.status, "completed", record.error)
        self.assertEqual(self.decompose.await_count, 1)
        self.assertEqual(control_roles, {role for role in self.calls if not role.startswith("RETRIEVAL_")})
        self.assertEqual(self.calls.count("orchestrator"), 1)
        self.assertEqual(self.calls.count("StructuredEvidenceAnswerV2"), 1)
        self.assertTrue(all(QUESTION in prompt for prompt in self.synthesis_prompts))
        provenance = record.model_metadata["scientific_plan"]
        outcomes = {item["id"]: item["outcome"] for item in provenance["actions"]}
        self.assertEqual(outcomes, {"reuse": "reused", "p1-pubmed": "accepted_sources",
                                    "p1-arxiv": "accepted_sources", "p1-retrieve": "retrieved"})
        arxiv = next(item for item in provenance["actions"] if item["id"] == "p1-arxiv")
        self.assertEqual(arxiv["search_observations"], ["deterministic_precise"])
        self.assertTrue(evidence)
        self.assertIn("The fixture evaluated protein structure prediction.", record.answer)
        self.assertTrue(any(row.metadata_json["citation_id"] == "S1" and PASSAGE in row.content for row in evidence))
        self.assertNotIn(QUESTION, json.dumps(provenance))
        for row in evidence:
            link = row.metadata_json["scientific_plan"]
            self.assertEqual(link["plan"], provenance["plan"])
            self.assertEqual(link["objective_ids"], ["o1"])
            self.assertEqual(link["representation"], "abstract")
            self.assertTrue(link["source_document_id"])
            self.assertEqual(len(link["content_digest"]), 64)
            self.assertIn("p1-retrieve", link["action_ids"])
            self.assertIn(f"p1-{row.metadata_json['source']}", link["action_ids"])
        self.assertTrue(any("reuse" in row.metadata_json["scientific_plan"]["action_ids"] for row in evidence))
        status = await self.client.get(f"/v1/research/{candidate['id']}")
        self.assertEqual(status.status_code, 200)
        self.assertEqual(set(status.json()), set(ResearchResponse.model_fields))
        self.assertNotIn("scientific_plan", status.text)
        self.assertEqual((await self.submit())["id"], candidate["id"])

        self.principal.return_value = Principal("different-actor", "service")
        self.assertEqual((await self.client.get(f"/v1/research/{candidate['id']}")).status_code, 404)
        self.principal.return_value = Principal(self.actor, "admin")
        direct = await self.client.post("/v1/research", json={"question": QUESTION, "mode": "standard"})
        self.assertEqual(direct.status_code, 200, direct.text)
        self.assertEqual(set(direct.json()), set(ResearchResponse.model_fields))
        self.assertEqual(direct.json()["id"], control["id"])
        self.settings.shared_plan_standard_enabled = False
        self.assertEqual((await self.submit())["id"], control["id"])

    async def test_refresh_preserves_source_failure_and_existing_insufficient_evidence_path(self):
        self.settings.shared_plan_standard_enabled = True
        self.unavailable_sources = {"pubmed", "arxiv"}
        async with self.sessions() as session:
            queued = await self.service.queue(session, QUESTION, ResearchMode.standard, actor=self.actor,
                                              cache_mode=ResearchCacheMode.refresh_sources)
        await self.work(str(queued.id))
        record, evidence = await self.records(str(queued.id))
        self.assertEqual(record.status, "insufficient_evidence", record.error)
        self.assertEqual(evidence, [])
        outcomes = {item["id"]: item for item in record.model_metadata["scientific_plan"]["actions"]}
        self.assertNotIn("reuse", outcomes)
        self.assertFalse(outcomes["p1-arxiv"]["source_cache"])
        self.assertEqual(outcomes["p1-pubmed"]["outcome"], "external_source_unavailable")
        self.assertEqual(outcomes["p1-retrieve"]["outcome"], "not_started")
        self.assertNotIn("StructuredEvidenceAnswerV2", self.calls)
        self.assertEqual(self.decompose.await_count, 0)
        self.assertEqual(self.calls.count("pubmed"), 1)
        self.assertEqual(self.calls.count("arxiv"), 1)

    async def test_unknown_worker_variant_fails_closed_and_cannot_reuse_control(self):
        self.settings.shared_plan_standard_enabled = True
        queued = await self.submit()
        async with self.sessions() as session:
            record = await session.get(ResearchRun, UUID(queued["id"]))
            record.model_metadata = {**record.model_metadata, "research_execution_variant": "future-plan"}
            await session.commit()
        await self.work(queued["id"])
        record, evidence = await self.records(queued["id"])
        self.assertEqual(record.status, "failed")
        self.assertIn("Unsupported research execution variant", record.error)
        self.assertEqual(evidence, [])
        self.assertEqual(self.calls, [])

    async def test_cancellation_fences_candidate_answer_and_lineage(self):
        self.settings.shared_plan_standard_enabled = True
        self.release_synthesis.clear()
        queued = await self.submit()
        run_id = UUID(queued["id"])
        worker = asyncio.create_task(self.work(queued["id"]))
        try:
            await asyncio.wait_for(self.synthesis_started.wait(), 10)
            async with self.sessions() as session:
                termination = await cancel_run(session, run_id, actor=self.actor, cost_guard=None)
            self.assertEqual(termination.previous_status, "running")
        finally:
            self.release_synthesis.set()
            await asyncio.wait_for(worker, 10)
        record, evidence = await self.records(queued["id"])
        self.assertEqual((record.status, record.attempt), ("cancelled", 2))
        self.assertIsNone(record.answer)
        self.assertEqual(evidence, [])
        self.assertNotIn("scientific_plan", record.model_metadata)

    async def test_missing_and_contradictory_candidate_metadata_fail_closed(self):
        self.settings.shared_plan_standard_enabled = True
        for overrides in (
            {"research_execution_variant": None},
            {"research_execution_variant": "legacy"},
            {"retrieval_version": None},
            {"retrieval_version": effective_pipeline_version("off")},
            {"research_execution_variant": None, "retrieval_version": None},
            {"research_execution_contract": None},
            {"semantic_claim_verification_mode": "unrecognized"},
        ):
            with self.subTest(overrides=overrides):
                self.calls.clear()
                queued = await self.submit()
                await self.update_metadata(queued["id"], **overrides)
                await self.work(queued["id"])
                record, evidence = await self.records(queued["id"])
                self.assertEqual(record.status, "failed", record.error)
                self.assertIsNone(record.answer)
                self.assertEqual(evidence, [])
                self.assertEqual(self.calls, [])

    async def test_inconsistent_completed_candidate_cannot_be_reused(self):
        self.settings.shared_plan_standard_enabled = True
        queued = await self.submit()
        await self.work(queued["id"])
        await self.update_metadata(queued["id"], research_execution_variant="legacy")
        replacement = await self.submit()
        self.assertNotEqual(replacement["id"], queued["id"])
        self.assertEqual(replacement["status"], "queued")

    async def test_concurrent_routes_and_historical_legacy_job_remain_isolated(self):
        candidate_settings = self.settings.model_copy(update={"shared_plan_standard_enabled": True})
        candidate_service = ResearchService(candidate_settings, self.redis)

        async def submit_with(service):
            async with self.sessions() as session:
                return await service.queue(session, QUESTION, ResearchMode.standard, actor=self.actor)

        legacy, candidate, duplicate = await asyncio.gather(
            submit_with(self.service), submit_with(candidate_service), submit_with(candidate_service),
        )
        self.assertNotEqual(legacy.id, candidate.id)
        self.assertEqual(candidate.id, duplicate.id)
        await self.update_metadata(str(legacy.id), research_execution_variant=None, research_execution_contract=None)
        await self.work(str(legacy.id))
        control_record, _ = await self.records(str(legacy.id))
        candidate_record, _ = await self.records(str(candidate.id))
        self.assertEqual((control_record.status, candidate_record.status), ("completed", "completed"))
        self.assertEqual(self.decompose.await_count, 1)
        self.assertNotIn("scientific_plan", control_record.model_metadata)
        self.assertIn("scientific_plan", candidate_record.model_metadata)

    async def test_identical_text_keeps_distinct_papers_and_duplicate_action_lineage(self):
        self.settings.shared_plan_standard_enabled = True
        self.duplicate_papers = True
        self.proposals = [QUERY, QUERY]
        self.unavailable_sources = {"arxiv"}
        queued = await self.submit()
        await self.work(queued["id"])
        record, evidence = await self.records(queued["id"])
        self.assertEqual(record.status, "completed", record.error)
        papers = {row.metadata_json["external_id"]: row.metadata_json for row in evidence}
        self.assertEqual(set(papers), {"pubmed:offline-1", "pubmed:offline-2"})
        self.assertEqual(len({item["citation_id"] for item in papers.values()}), 2)
        self.assertEqual(len({item["scientific_plan"]["source_document_id"] for item in papers.values()}), 2)
        self.assertEqual(len({item["scientific_plan"]["content_digest"] for item in papers.values()}), 1)
        for item in papers.values():
            self.assertEqual(set(item["scientific_plan"]["action_ids"]),
                             {"p1-pubmed", "p2-pubmed", "p1-retrieve", "p2-retrieve"})
        outcomes = {item["id"]: item["outcome"] for item in record.model_metadata["scientific_plan"]["actions"]}
        self.assertEqual(outcomes["p1-arxiv"], "external_source_unavailable")
        self.assertEqual(outcomes["p2-arxiv"], "external_source_unavailable")
        self.assertEqual(self.decompose.await_count, 0)

    async def test_expired_budget_blocks_candidate_discovery(self):
        self.settings.shared_plan_standard_enabled = True
        self.expire_after_gate = True
        async with self.sessions() as session:
            queued = await self.service.queue(session, QUESTION, ResearchMode.standard, actor=self.actor,
                                              cache_mode=ResearchCacheMode.refresh_sources)
        await self.work(str(queued.id))
        record, evidence = await self.records(str(queued.id))
        self.assertEqual(record.status, "failed")
        self.assertEqual(record.model_metadata["failure_kind"], "research_deadline_expired")
        self.assertEqual(evidence, [])
        self.assertEqual(self.calls, ["orchestrator", "gatekeeper"])

    async def test_complex_constraints_preserve_intent_at_the_existing_preflight(self):
        self.settings.shared_plan_standard_enabled = True
        question = (
            "In adolescents after 2020, compare Alder versus Juniper machine learning for protein structure "
            "prediction. Exclude adults and report accuracy from randomized studies."
        )
        self.proposals = ["Alder machine learning protein structure prediction"]
        self.entities += [
            {"text": "Alder", "role": "intervention"},
            {"text": "Juniper", "role": "intervention"},
            {"text": "adolescents", "role": "population"},
        ]
        self.passage = (
            "A synthetic randomized study after 2020 compares accuracy for Alder and Juniper machine learning "
            "for protein structure prediction in adolescents. Adults were excluded."
        )
        concepts = []
        for enabled in (False, True):
            self.settings.shared_plan_standard_enabled = enabled
            async with self.sessions() as session:
                queued = await self.service.queue(session, question, ResearchMode.standard, actor=self.actor,
                                                  cache_mode=ResearchCacheMode.refresh_sources)
            await self.work(str(queued.id))
            record, evidence = await self.records(str(queued.id))
            self.assertEqual(record.status, "insufficient_evidence", record.error)
            self.assertEqual(evidence, [])
            concepts.append(record.model_metadata["source_sufficiency"]["required_concepts"])
        self.assertEqual(concepts[0], concepts[1])
        self.assertIn("adults", concepts[1])  # The inherited lexical gate treats the exclusion as an anchor.
        self.assertEqual(set(self.question_anchors), {question})
        self.assertEqual(self.synthesis_prompts, [])
        self.assertEqual(self.retrieval_queries, [])
        plan = record.model_metadata["scientific_plan"]
        retrieval = next(action for action in plan["actions"] if action["kind"] == "retrieval")
        self.assertEqual(retrieval["query_origin"], "original_intent")
        self.assertEqual({question[c["start"]:c["end"]] for c in plan["constraints"]},
                         {"Alder", "Juniper", "adolescents", "protein structure prediction"})
