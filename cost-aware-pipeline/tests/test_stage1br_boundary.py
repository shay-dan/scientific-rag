"""Independent audit probes, executed with the real application dependencies."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock, patch
from tests import test_stage1b_campaign as baseline
from scientific_rag.planning.configuration import Question
from scientific_rag.planning.generation import Reply
from scripts.planning_mining.checkpoints import CampaignStore

class BoundaryTests(unittest.IsolatedAsyncioTestCase):
    setUp = baseline.CampaignTests.setUp
    go = baseline.CampaignTests.go
    events = baseline.CampaignTests.events

    async def test_malformed_content_resume_and_later_job(self):
        good = self.reply.content
        for content in (good[:-1]+',"extra":"\\ud800"}', good.replace('forest study 0', '\\ud800'),
                        good[:-1]+',"extra":'+'['*1500+'0'+']'*1500+'}', '\ud800'):
            with self.subTest(case=repr(content)[:65]), TemporaryDirectory() as folder:
                self.store = CampaignStore(Path(folder))
                self.provider = AsyncMock(side_effect=[Reply(content, []), self.reply])
                qs = self.questions + [Question(id='next', question='river study')]
                result = await self.go(questions=qs)
                self.assertEqual(result.rows[0]['status'], 'parser_error')
                self.assertEqual(result.rows[-1]['status'], 'ok')
                self.assertEqual(result.rows, (await self.go(questions=qs)).rows)
                self.assertEqual(self.provider.await_count, 2)

    async def test_mixed_content(self):
        self.provider.return_value = Reply([{'type':'reasoning','reasoning':'metadata'},
                                           {'type':'text','text':self.reply.content}], [])
        self.assertEqual((await self.go()).status, 'complete')

    async def test_escaped_credentials(self):
        for secret in ('synthetic-test-token', 'synthetic-quote"token', 'synthetic-line\ntoken'):
            with self.subTest(case=len(secret)), TemporaryDirectory() as folder, patch.dict(os.environ, {'TEST_API_KEY':secret}):
                self.store = CampaignStore(Path(folder))
                content = self.reply.content[:-1]+',"extra":'+json.dumps(secret).replace('s', '\\u0073')+'}'
                self.provider = AsyncMock(return_value=Reply(content, []))
                result = await self.go()
                self.assertEqual(result.rows[0]['failure']['failure_class'], 'credential_quarantine')
                self.assertIsNone(self.events()[-1]['reply']['content'])
                self.assertEqual(result.rows, (await self.go()).rows)
                self.provider.assert_awaited_once()
                for path in Path(folder).glob('*.json'):
                    self.assertNotIn(secret, json.dumps(json.loads(path.read_text()), ensure_ascii=False))

    async def test_invalid_envelopes_and_telemetry(self):
        for reply in (None, Reply(self.reply.content, [{'input_tokens':10**400,'skipped':False}], reported_cost=10**400)):
            with self.subTest(case=type(reply).__name__), TemporaryDirectory() as folder:
                self.store = CampaignStore(Path(folder))
                self.provider = AsyncMock(return_value=reply)
                result = await self.go()
                self.assertEqual(result.unknown_charge_requests, 1)
                self.assertEqual(self.events()[-1]['kind'], 'finished')
                self.assertEqual(result.rows, (await self.go()).rows)
                self.provider.assert_awaited_once()

    async def test_unknown_traces(self):
        for attempts in ([], [{'success':True}], [{'skipped':'true'}]):
            with self.subTest(attempts=attempts), TemporaryDirectory() as folder:
                self.store = CampaignStore(Path(folder))
                self.provider = AsyncMock(return_value=Reply(self.reply.content, attempts))
                result = await self.go()
                self.assertEqual(result.recorded_gateway_attempts, 0)
                self.assertEqual(result.requests_without_complete_trace, 1)

    async def test_deadline_after_preflight(self):
        now = [0.0]
        class Slow:
            async def preflight(self, config): now[0] += 10
            async def __call__(self, *args): raise AssertionError('deadline exhausted')
        self.provider = Slow()
        result = await self.go(deadline=1.0, clock=lambda:now[0])
        self.assertEqual(result.status, 'deadline')
        self.assertEqual(result.logical_calls, 0)
    async def test_cached_poisoned_response_and_success_never_repeated(self):
        from scientific_rag.planning.generation import digest
        from scripts.planning_mining.checkpoints import atomic_json, read_json
        await self.go()
        for content in (self.reply.content[:-1]+',"extra":"\\ud800"}',
                        self.reply.content[:-1]+',"extra":'+'['*1500+'0'+']'*1500+'}'):
            journal = read_json(self.store.path)
            journal['events'][-1]['reply']['content'] = content
            manifest = read_json(self.path/'manifest.json')
            journal['checksum'] = digest([manifest, journal['campaign_id'], journal['events']])
            atomic_json(self.store.path, journal)
            first = await self.go()
            self.assertEqual(first.rows[0]['status'], 'parser_error')
            self.assertEqual(first.rows, (await self.go()).rows)
        self.provider.assert_awaited_once()
        # Explicit retry is allowed for failures, but never repeats a successful generation.
        await self.go(retry_ids=frozenset([self.job_id]))
        await self.go(retry_ids=frozenset([self.job_id]))
        self.assertEqual(self.provider.await_count, 2)

    async def test_mixed_malformed_blocks_and_arbitrary_objects(self):
        cycle = []
        cycle.append(cycle)
        for content in ([{'type':'text'}], [{'type':'text','text':None}],
                        [{'type':'reasoning'}, {'type':'text','text':123}], cycle, object()):
            with self.subTest(case=type(content).__name__), TemporaryDirectory() as folder:
                self.store = CampaignStore(Path(folder))
                self.provider = AsyncMock(return_value=Reply(content, []))
                result = await self.go()
                self.assertEqual(result.rows[0]['status'], 'parser_error')
                self.assertEqual(result.rows, (await self.go()).rows)
                self.provider.assert_awaited_once()

    async def test_split_blocks_and_escaped_metadata_credentials(self):
        secret = 'synthetic-private-token'
        for reply in (Reply(['{"extra":"synthetic-', 'private-token"}'], []),
                      Reply(['{"extra":"synthetic-', 'private-token","bad":"\\ud800"}'], []),
                      Reply(self.reply.content, [], failure={'failure_class':json.dumps(secret).replace('s','\\u0073')})):
            with TemporaryDirectory() as folder, patch.dict(os.environ, {'TEST_API_KEY':secret}):
                self.store = CampaignStore(Path(folder))
                self.provider = AsyncMock(return_value=reply)
                result = await self.go()
                self.assertEqual(result.rows[0]['failure']['failure_class'], 'credential_quarantine')
                self.assertIsNone(self.events()[-1]['reply']['content'])

    async def test_async_preflight_timeout_no_debit(self):
        import asyncio
        class Slow:
            async def preflight(self, config): await asyncio.sleep(10)
            async def __call__(self, *args): raise AssertionError('must not run')
        self.provider = Slow()
        result = await self.go(deadline=0.01, clock=lambda:0)
        self.assertEqual((result.status, result.logical_calls), ('deadline', 0))
        self.assertEqual(self.events(), [])
