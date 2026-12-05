import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock, patch

from tests import test_stage1b_campaign as baseline
from scientific_rag.planning.generation import Reply
from scripts.planning_mining.checkpoints import CampaignStore, read_json
from scripts.planning_mining.selection_v1 import replay_selectors
from scientific_rag.domain import QueryPlan
from scientific_rag.local_search import formulate


class AuditRegressions(unittest.IsolatedAsyncioTestCase):
    setUp = baseline.CampaignTests.setUp
    go = baseline.CampaignTests.go
    events = baseline.CampaignTests.events

    async def test_independent_identity(self):
        first = await self.go()
        with TemporaryDirectory() as folder:
            self.store = CampaignStore(Path(folder))
            self.provider.return_value = Reply(self.reply.content.replace("forest", "river"), [])
            second = await self.go()
            self.assertNotEqual(first.rows[0]["campaign_id"], second.rows[0]["campaign_id"])
            self.assertEqual(second.rows, (await self.go()).rows)
            a, _ = replay_selectors(first.rows, {})
            b, _ = replay_selectors(second.rows, {})
            self.assertTrue({r["id"] for r in a}.isdisjoint({r["id"] for r in b}))
            with self.assertRaisesRegex(ValueError, "Conflicting"):
                replay_selectors([first.rows[0], dict(first.rows[0], response={})], {})

    async def test_malformed_resume(self):
        self.provider.return_value = Reply([{"text": None}], [])
        self.assertEqual((await self.go()).rows[0]["status"], "parser_error")
        await self.go()
        self.provider.assert_awaited_once()

    async def test_nonfinite_response(self):
        self.provider.return_value = Reply('{"plan": [], "extra": NaN}', [], reported_cost=float("nan"))
        self.assertEqual((await self.go()).rows[0]["status"], "parser_error")
        await self.go()
        self.provider.assert_awaited_once()

    async def test_skipped_trace(self):
        self.provider.return_value = Reply(self.reply.content, [{"skipped": True}])
        self.assertEqual((await self.go()).recorded_gateway_attempts, 0)

    async def test_preflight_refusal_no_debit(self):
        class Refused:
            def preflight(self, config):
                raise ValueError("refused")
            async def __call__(self, *args):
                raise AssertionError("provider must not run")
        self.provider = Refused()
        with self.assertRaisesRegex(ValueError, "refused"):
            await self.go()
        self.assertEqual(self.events(), [])

    async def test_metadata_credentials(self):
        secret = "synthetic-private-credential"
        for field in ("attempts", "failure"):
            with self.subTest(field=field), TemporaryDirectory() as folder:
                self.store = CampaignStore(Path(folder))
                reply = Reply(self.reply.content, [])
                setattr(reply, field, [{"model": secret}] if field == "attempts" else {"failure_class": secret})
                self.provider = AsyncMock(return_value=reply)
                with patch.dict(os.environ, {"TEST_API_KEY": secret}):
                    result = await self.go()
                self.assertNotIn(secret, self.store.path.read_text())
                self.assertEqual(result.unknown_charge_requests, 1)

    async def test_malformed_matrix_following_job_and_resume(self):
        from scientific_rag.planning.configuration import Question
        for content in ([{"text": 123}], [{"text": None}], {"text": "invalid"},
                        '{"plan":[], "extra":Infinity}', '{"plan":[], "extra":1e999}'):
            with self.subTest(content=content), TemporaryDirectory() as folder:
                self.store = CampaignStore(Path(folder))
                self.provider = AsyncMock(side_effect=[Reply(content, [], reported_cost=float("inf")), self.reply])
                questions = self.questions + [Question(id="other", question="river study")]
                result = await self.go(questions=questions)
                self.assertEqual(result.rows[0]["status"], "parser_error")
                self.assertEqual(result.rows[-1]["status"], "ok")
                self.assertEqual(result.rows, (await self.go(questions=questions)).rows)
                self.assertEqual(self.provider.await_count, 2)
                json.loads(self.store.path.read_text(), parse_constant=lambda s: self.fail(s))

    async def test_v3_expansion_selection_and_compilation(self):
        config = self.config.model_copy(update={"allow_candidate_expansion": True})
        result = await self.go(config=config)
        manifest = read_json(self.path / "manifest.json")
        views, skipped = replay_selectors(result.rows, {result.rows[0]["campaign_id"]: manifest})
        self.assertFalse(skipped)
        self.assertTrue(all(v["expansion"] is True for v in views))
        for view in views:
            plan = QueryPlan.model_validate(view["response"])
            for step in plan.plan:
                self.assertTrue(formulate(step.query, "pubmed", view["question"], plan.entities)["scoped"])
        self.assertIn("raw_parsed_plan", result.rows[0])
        self.assertIsNotNone(result.rows[0]["seconds"])

    async def test_budget_is_fixed_and_mixed_traces(self):
        self.provider.return_value = Reply(self.reply.content, [{"skipped": True}, {"skipped": False}])
        result = await self.go()
        self.assertEqual((result.trace_records, result.skipped_gateway_attempts,
                          result.recorded_gateway_attempts, result.logical_calls), (2, 1, 1, 1))
        with self.assertRaisesRegex(ValueError, "manifest mismatch"):
            await self.go(config=self.config.model_copy(update={"max_logical_calls": 4}))

    async def test_legacy_journal_and_cached_malformed_evidence(self):
        from scientific_rag.planning.generation import digest
        from scripts.planning_mining.checkpoints import atomic_json
        await self.go()
        manifest = read_json(self.path / "manifest.json")
        events = self.events()
        events[-1]["reply"]["content"] = [{"text": None}]
        atomic_json(self.store.path, {"version": 3, "events": events,
                                    "checksum": digest([manifest, events])})
        before = self.store.path.read_bytes()
        result = await self.go()
        self.assertEqual(result.rows[0]["campaign_id"], digest(manifest)[:32])
        self.assertEqual(result.rows[0]["status"], "parser_error")
        self.assertEqual(self.store.path.read_bytes(), before)
        self.assertEqual(result.rows, (await self.go()).rows)
        self.provider.assert_awaited_once()

    async def test_archive_revision_and_schedule_summary(self):
        from scripts.planning_mining.notebook_support import source_revision, schedule_summary
        with TemporaryDirectory() as root, patch.dict(os.environ, {"STAGE1B_SOURCE_REVISION": "a" * 40}):
            self.assertEqual(source_revision(Path(root)), "a" * 40)
        summary = schedule_summary(self.questions, self.config)
        self.assertEqual(summary["projection_rows"], 3)
        self.assertEqual(summary["unique_generations"], 1)
        self.assertTrue(summary["initial_schedule_fits"])
