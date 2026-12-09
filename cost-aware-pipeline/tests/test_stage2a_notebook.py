"""Offline acceptance for the permanent Stage 2A notebook interface."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts.planning_mining import stage2a_notebook as lab
from scripts.planning_mining import raw
from scripts.mining_evaluation.selector_retrieval import read_snapshot


class FrozenNotebook(unittest.TestCase):
    def setUp(self):
        handoff = os.environ.get("STAGE1B_HANDOFF")
        if not handoff or not Path(handoff).exists():
            self.skipTest("STAGE1B_HANDOFF unavailable")
        self.handoff = Path(handoff)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.prepared = lab.prepare(self.handoff, Path(self.tmp.name))

    def test_offline_manifest_and_adapter(self):
        self.assertEqual(lab.preflight(self.prepared)["pending"], 66)
        ev = lab.evaluation(self.prepared, self.handoff)
        self.assertEqual(len(ev.searches()), 70)
        self.assertTrue(all(row["status"] in {"pending", "compile_failed", "not_executed"}
                            for row in ev.searches()))
        self.assertEqual(self.prepared["inventory"]["nominal_slots_distinct_plans"], 340)
        self.assertEqual(self.prepared["inventory"]["logical_slots"], 360)
        self.assertEqual(ev.dataset.label_policy, "gold_only")
        self.assertEqual(len(lab.inspection_frames(self.prepared, ev)["compiled"]), 66)
        provenance = self.prepared["provenance"]
        self.assertEqual(len(provenance["source_revision"]), 40)
        self.assertIsInstance(provenance["source_dirty"], bool)
        self.assertIn("requests", {k.lower() for k in provenance["dependencies"]})
        self.assertEqual(len(provenance["manifest_sha256"]), 64)

    def test_human_gold_requires_confirmation(self):
        ev = lab.evaluation(self.prepared, self.handoff)
        with self.assertRaises(PermissionError):
            lab.import_human_annotations(ev, Path("missing.csv"), Path("missing-key.json"))

    def test_all_notebook_cells_execute_offline(self):
        notebook = Path(__file__).parents[1] / "scripts/planning_mining/stage2a_research.ipynb"
        cells = json.loads(notebook.read_text(encoding="utf-8"))["cells"]
        namespace = {"__name__": "__stage2a_notebook_test__"}
        env = {"STAGE1B_HANDOFF": str(self.handoff), "STAGE2A_OUTPUT": self.tmp.name}
        with patch.dict(os.environ, env, clear=False), redirect_stdout(io.StringIO()):
            for number, cell in enumerate(cells, 1):
                if cell["cell_type"] == "code":
                    exec(compile("".join(cell["source"]), f"notebook cell {number}", "exec"), namespace)
        self.assertFalse(namespace["LIVE_MINING"])
        self.assertIn("provenance.json", namespace["exported"])

    def test_live_gate_and_interrupted_resume(self):
        with self.assertRaises(PermissionError):
            lab.mine(self.prepared, max_new_searches=1)
        with self.assertRaises(ValueError):
            lab.mine(self.prepared, owner_authorized=True)

        called = []

        class Session:
            def get(self, *args, **kwargs):
                raise AssertionError("HTTP must be mocked")

            def close(self):
                pass

        class FakeRun:
            def __init__(self, directory):
                self.session = Session()
                self.run_id = "offline-test"

            def retrieve(self, task):
                called.append(task["search_id"])
                return dict(records=[], total=0, warnings=None, translation=None,
                            raw_ids=[], cache="miss")

        with patch.object(raw, "RawRun", FakeRun):
            lab.mine(self.prepared, owner_authorized=True, max_new_searches=1,
                     contact="test@example.invalid")
            manifest, first, source = read_snapshot(self.prepared["folder"], snapshot="checkpoints")
            self.assertEqual(source, "checkpoints")
            self.assertEqual(len(called), 1)
            self.assertTrue(first[0]["task_sha256"])
            first_id = called[0]
            # Simulate interruption: no finished export is required for resume.
            (self.prepared["folder"] / "results.json").unlink(missing_ok=True)
            lab.mine(self.prepared, owner_authorized=True, max_new_searches=1,
                     contact="test@example.invalid")
        self.assertEqual(len(called), 2)
        self.assertEqual(called.count(first_id), 1)
        manifest, records, _ = read_snapshot(self.prepared["folder"], snapshot="checkpoints")
        self.assertGreaterEqual(len(records), 2)
        self.assertEqual(manifest, self.prepared["manifest"])
        ev = lab.evaluation(self.prepared, self.handoff)
        self.assertTrue(any(row["status"] == "zero_results" for row in ev.searches()))
        self.assertTrue(any(row["status"] == "pending" for row in ev.searches()))

    def test_selected_pilot_preserves_manifest_and_allowlist(self):
        tasks = self.prepared["manifest"]["tasks"]
        pubmed = next(t for t in tasks if t["status"] == "ready" and t["source"] == "pubmed")
        arxiv = next(t for t in tasks if t["status"] == "ready" and t["source"] == "arxiv")
        selected = [pubmed["search_id"], arxiv["search_id"]]
        called = []

        class FakeRun:
            def __init__(self, directory):
                self.run_id = "mock-pilot"
                self.session = type("Session", (), {"get": lambda *a, **kw: None,
                                                     "close": lambda *a: None})()

            def retrieve(self, task):
                called.append(task["search_id"])
                return dict(records=[], total=0, warnings=None, translation=None,
                            raw_ids=[], cache="miss")

        with patch.object(raw, "RawRun", FakeRun):
            first = lab.mine_selected(self.prepared, selected, owner_authorized=True,
                                      run_ids=[arxiv["search_id"]])
            partial = lab.preflight(self.prepared)
            self.assertEqual(partial["pending"], 65)
            lab.mine_selected(self.prepared, selected, owner_authorized=True,
                              run_ids=[pubmed["search_id"]], contact="test@example.invalid")
            second = lab.mine_selected(self.prepared, selected, owner_authorized=True,
                                       contact="test@example.invalid")
        self.assertEqual(first["new_retrieve_invocations"], 1)
        self.assertEqual(second["new_retrieve_invocations"], 0)
        self.assertEqual(called, selected[::-1])
        self.assertEqual(lab.preflight(self.prepared)["pending"], 64)
        with self.assertRaises(ValueError):
            lab.mine_selected(self.prepared, selected[::-1], owner_authorized=True,
                              contact="test@example.invalid")
        self.assertEqual(len(lab.evaluation(self.prepared, self.handoff).searches()), 70)
