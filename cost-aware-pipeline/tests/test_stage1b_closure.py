import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock
from tests import test_stage1b_campaign as base
from scientific_rag.planning.generation import Reply, digest
from scripts.planning_mining.campaign import safe_json
from scripts.planning_mining.checkpoints import CampaignStore, atomic_json, read_json

class ClosureTests(unittest.IsolatedAsyncioTestCase):
    setUp = base.CampaignTests.setUp
    go = base.CampaignTests.go
    events = base.CampaignTests.events

    async def test_typed_blocks(self):
        good = self.reply.content
        for content, expected in (([{'type':'reasoning','text':'thought'}, {'type':'text','text':good}], 'ok'),
                                  ([{'type':'thinking','text':good}, {'type':'text','text':good}], 'ok'),
                                  ([{'type':'reasoning','text':good}], 'parser_error'),
                                  ([{'type':'image','text':good}], 'parser_error'),
                                  ([{'text':good}], 'ok'),
                                  ([{'type':'text','text':None}], 'parser_error')):
            with self.subTest(content=str(content)[:60]), TemporaryDirectory() as td:
                self.store = CampaignStore(Path(td))
                self.provider = AsyncMock(return_value=Reply(content, []))
                result = await self.go()
                self.assertEqual(result.rows[0]['status'], expected)
                self.assertEqual((await self.go()).rows, result.rows)
                self.provider.assert_awaited_once()

    async def test_deadline_after_callback(self):
        now = [0.0]
        def callback(event):
            if event['kind'] == 'started': now[0] = 2.0
        self.provider = AsyncMock(return_value=self.reply)
        result = await self.go(deadline=1.0, clock=lambda:now[0], on_event=callback)
        self.provider.assert_not_awaited()
        self.assertEqual(result.logical_calls, 1)
        self.assertEqual(result.unknown_charge_requests, 0)
        self.assertEqual((await self.go(deadline=1.0, clock=lambda:now[0])).logical_calls, 1)

    def test_bounded_serialization(self):
        shared = ['leaf']
        for _ in range(16): shared = [shared, shared]
        converted = safe_json(shared)
        self.assertLess(len(json.dumps(converted)), 100000)
        cycle = []
        cycle.append(cycle)
        self.assertLess(len(json.dumps(safe_json(cycle))), 1000)

    async def test_fingerprint(self):
        await self.go()
        journal = read_json(self.store.path)
        journal['configuration_fingerprint'] = 'wrong'
        atomic_json(self.store.path, journal)
        with self.assertRaisesRegex(ValueError, 'fingerprint'):
            await self.go()
        self.provider.assert_awaited_once()

    async def test_telemetry_domains(self):
        self.provider.return_value = Reply(self.reply.content, [{'skipped':False,'input_tokens':1.5,'output_tokens':1e200,'status_code':0.5,'latency_ms':float('inf')}], reported_cost=-1)
        result = await self.go()
        attempt = self.events()[-1]['reply']['attempts'][0]
        self.assertEqual({k:attempt[k] for k in ('input_tokens','output_tokens','status_code','latency_ms')}, dict.fromkeys(('input_tokens','output_tokens','status_code','latency_ms')))
        self.assertEqual(result.unknown_charge_requests,1)

