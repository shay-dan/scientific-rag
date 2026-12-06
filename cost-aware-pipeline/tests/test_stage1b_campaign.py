"""Offline failure injection at the request, raw-save, projection and export boundaries."""
import asyncio
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock, patch

import httpx

from scientific_rag import llm_gateway
from scientific_rag.planning.configuration import PlannerConfig, Question
from scientific_rag.planning.generation import GatewayProvider, Reply, schedule
from scripts.planning_mining import campaign
from scripts.planning_mining.checkpoints import CampaignStore, atomic_json, read_json, single_writer
from scripts.planning_mining.selection_v1 import replay_selectors
from tests.test_stage1b_planning import step


class CampaignTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)
        self.store = CampaignStore(self.path)
        self.questions = [Question(id="q", question="forest survey")]
        self.config = PlannerConfig(max_logical_calls=3, max_attempts_per_call=2, schema_arms=("s0", "s1", "s2"))
        self.job_id = schedule(self.questions, self.config)[0].id
        self.reply = Reply(json.dumps({"plan": [step()]}), [{"success": True, "skipped": False}], reported_cost=None)
        self.provider = AsyncMock(return_value=self.reply)

    async def go(self, **kwargs):
        return await campaign.run_campaign(self.store, kwargs.pop("questions", self.questions),
                                           kwargs.pop("config", self.config), kwargs.pop("code_version", "test-v1"),
                                           provider=self.provider, live=kwargs.pop("live", True), **kwargs)

    def events(self):
        return read_json(self.store.path)["events"]

    async def test_disabled_and_duplicate_resume_with_raw_before_projection(self):
        self.assertEqual((await self.go(live=False)).status, "pending")
        self.provider.assert_not_awaited()
        observed = []
        with patch.object(campaign, "projection", side_effect=RuntimeError("interruption")):
            with self.assertRaises(RuntimeError):
                await self.go(on_event=observed.append)
        self.assertEqual([e["kind"] for e in observed], ["started", "finished"])
        self.assertNotIn(self.questions[0].question, json.dumps(observed))
        self.assertNotIn(self.reply.content, json.dumps(observed))
        self.assertEqual(self.events()[-1]["reply"]["content"], self.reply.content)
        saved = self.store.path.read_bytes()
        result = await self.go()
        self.assertEqual((result.status, result.logical_calls, result.recorded_gateway_attempts), ("complete", 1, 1))
        self.assertEqual([r["schema"] for r in result.rows], ["s0", "s1", "s2"])
        self.assertTrue(all(r["generation_schema"] == "s2" for r in result.rows))
        exported = (self.path / "results.json").read_bytes()
        await self.go(retry_ids={self.job_id})
        self.assertEqual(saved, self.store.path.read_bytes())
        self.assertEqual(exported, (self.path / "results.json").read_bytes())
        self.provider.assert_awaited_once()
        self.assertEqual(self.events()[-1]["charge_status"], "unknown")
        views, skipped = replay_selectors(result.rows, {result.rows[0]["campaign_id"]: self.config.model_dump()})
        self.assertEqual((len(views), skipped), (15, []))

    async def test_independent_jobs_and_cap_survive_restart(self):
        cfg = self.config.model_copy(update={"schema_mode": "independent", "max_logical_calls": 2})
        for _ in range(2):
            result = await self.go(config=cfg)
            self.assertEqual((result.status, result.logical_calls), ("budget_exhausted", 2))
            self.assertEqual([(r["generation_schema"], r["schema"]) for r in result.rows], [("s0", "s0"), ("s1", "s1")])
        self.assertEqual(self.provider.await_count, 2)

    async def test_mismatched_resume_fails_before_call(self):
        await self.go()
        for change in (dict(code_version="v2"), dict(questions=[Question(id="q", question="changed")]),
                       dict(config=self.config.model_copy(update={"max_output_tokens": 32}))):
            with self.assertRaisesRegex(ValueError, "manifest mismatch"):
                await self.go(**change)
        self.provider.assert_awaited_once()

    async def test_nested_rate_limit_stops_and_stays_pending(self):
        class Rate(Exception):
            status_code = 429
        wrapped = RuntimeError("wrapper")
        wrapped.__cause__ = Rate("unlogged details")
        self.provider.side_effect = wrapped
        questions = self.questions + [Question(id="q2", question="river")]
        for _ in range(2):
            result = await self.go(questions=questions)
            self.assertEqual((result.status, result.logical_calls), ("quota_pending", 1))
        self.assertEqual(self.events()[-1]["reply"]["failure"]["http_status"], 429)
        self.assertNotIn("unlogged details", self.store.path.read_text())
        self.provider.assert_awaited_once()

    async def test_nested_timeout_retry_with_deadline_and_charge_history(self):
        wrapped = RuntimeError("provider error")
        wrapped.__cause__ = TimeoutError()
        self.provider.side_effect = [wrapped, wrapped]
        self.assertEqual((await self.go()).status, "transient_pending")
        self.assertEqual((await self.go()).logical_calls, 1)
        retry = {"retry_ids": {self.job_id}}
        self.assertEqual((await self.go(clock=lambda: 50, deadline=49, **retry)).status, "deadline")
        self.assertEqual((await self.go(clock=lambda: 50, deadline=60, **retry)).logical_calls, 2)
        self.assertEqual((await self.go(**retry)).status, "attempt_limit")
        self.assertEqual([e["kind"] for e in self.events()], ["started", "finished"] * 2)
        self.assertTrue(all(e["charge_status"] == "unknown" for e in self.events()))

    async def test_ambiguous_inflight_requires_explicit_retry(self):
        self.provider.side_effect = asyncio.CancelledError()
        with self.assertRaises(asyncio.CancelledError):
            await self.go()
        first = self.events()
        self.assertEqual([e["kind"] for e in first], ["started"])
        self.assertEqual((await self.go()).status, "in_flight")
        self.provider.side_effect = None
        self.assertEqual((await self.go(retry_ids={self.job_id})).status, "complete")
        self.assertEqual(self.events()[:1], first)
        self.assertEqual(self.provider.await_count, 2)
        self.assertEqual((await self.go()).requests_without_complete_trace, 1)

    async def test_parser_and_validation_failures_terminal_until_explicit_retry(self):
        self.provider.side_effect = [Reply("not json", []), Reply('{"plan":[]}', [])]
        first = await self.go()
        self.assertEqual((first.status, first.rows[0]["status"]), ("completed_with_errors", "parser_error"))
        self.assertEqual((await self.go()).logical_calls, 1)
        second = await self.go(retry_ids={self.job_id})
        self.assertEqual(second.rows[0]["status"], "validation_error")
        self.assertIsNone(second.rows[0]["response"])
        self.assertEqual((await self.go()).logical_calls, 2)
        self.assertEqual([e["reply"]["content"] for e in self.events() if "reply" in e],
                         ["not json", '{"plan":[]}'])

    async def test_atomic_replace_and_corruption_fail_closed(self):
        await self.go()
        initial = self.store.path.read_bytes()
        with self.assertRaises(ValueError):
            atomic_json(self.store.path, {"unserializable": float("nan")})
        self.assertEqual(self.store.path.read_bytes(), initial)
        self.assertFalse(list(self.path.glob(".writing-*")))
        atomic_json(self.store.path, {"events": [], "checksum": "invalid", "version": 3})
        with self.assertRaisesRegex(ValueError, "checksum mismatch"):
            await self.go()
        self.provider.assert_awaited_once()
        atomic_json(self.store.path, {"version": 2})
        with self.assertRaisesRegex(ValueError, "version"):
            await self.go()

    async def test_single_writer_and_credential_quarantine(self):
        with single_writer(self.path), self.assertRaises(OSError):
            await self.go()
        self.provider.assert_not_awaited()
        with patch.dict(os.environ, {"TEST_API_KEY": "private-test-value"}):
            self.provider.return_value = Reply("private-test-value", [])
            result = await self.go()
        self.assertEqual(result.rows[0]["failure"]["failure_class"], "credential_quarantine")
        self.assertNotIn("private-test-value", self.store.path.read_text())

    async def test_gateway_integration_bounded_single_route_and_legacy_consumer(self):
        from scientific_rag import legacy_pipeline
        from scientific_rag.domain import QueryPlan
        requests = []

        def handler(request):
            requests.append(json.loads(request.content))
            return httpx.Response(200, json={
                "id": "mock", "object": "chat.completion", "created": 0, "model": self.config.model,
                "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant",
                             "content": self.reply.content}}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}})

        env = {"LLM_PROVIDER_ORDER_ORCHESTRATOR": "openrouter", "LLM_ROUTING_POLICY": "legacy",
               "OPENROUTER_MODEL_ORCHESTRATOR": self.config.model, "OPENROUTER_API_KEY": "offline-test-only",
               "LLM_OPENROUTER_TIMEOUT_SECONDS": "90", "LLM_REQUEST_TIMEOUT_SECONDS": "120"}
        with self.assertRaises(ValueError):
            GatewayProvider()
        self.provider = GatewayProvider(live=True)
        with patch.dict(os.environ, env), patch.object(llm_gateway, "_outbound_transport",
                                                      lambda: httpx.MockTransport(handler)):
            result = await self.go()
            self.assertEqual(result.status, "complete")
            self.assertEqual(result.recorded_gateway_attempts, 1)
            self.assertEqual(len(requests), 1)
            self.assertEqual(requests[0]["model"], self.config.model)
            self.assertEqual(requests[0].get("max_completion_tokens", requests[0].get("max_tokens")), 4096)
            self.assertEqual(self.events()[-1]["reply"]["attempts"][0]["input_tokens"], 10)
            with patch.dict(os.environ, {"LLM_PROVIDER_ORDER_ORCHESTRATOR": "groq,openrouter"}):
                with self.assertRaisesRegex(ValueError, "route"):
                    self.provider.preflight(self.config)
        plan = QueryPlan.model_validate(result.rows[-1]["response"], strict=True)
        with patch.object(legacy_pipeline.MinerService, "mine", AsyncMock(return_value=[])) as search:
            await legacy_pipeline.Orchestrator(None, None).run_mining_operation(plan)
        search.assert_awaited_once()
