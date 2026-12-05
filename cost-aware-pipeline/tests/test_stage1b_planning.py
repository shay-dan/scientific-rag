"""Offline contract, recovery, selector and production-consumer acceptance."""
import asyncio
from copy import deepcopy
import csv
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock, patch

from scientific_rag import legacy_pipeline as pipeline
from scientific_rag.domain import QueryPlan
from scientific_rag.local_search import formulate
from scientific_rag.planning.configuration import PlannerConfig, Question
from scientific_rag.planning.generation import manifest, schedule
from scientific_rag.planning.planner import plan_from_raw
from scientific_rag.planning.prompts import PROMPTS, validate_prompt
from scientific_rag.planning.schemas import SCHEMAS, project_response
from scripts.planning_mining.checkpoints import read_json, read_v2_checkpoint, read_v2_config
from scripts.planning_mining.replay import FULL, run
from scripts.planning_mining.selection_v1 import SELECTORS, coverage_select


def step(index=0):
    return {"query": f"forest study {index}", "source_type": "academic", "domains": ["general"],
            "reasoning": "Study design", "external_sources": ["pubmed"], "priority": 1 + index % 12,
            "objective": "compare groups", "required_concepts": [], "optional_concepts": [],
            "exploratory_entities": []}


def evaluate(raw, schema="s2", **settings):
    return plan_from_raw(raw, "forest survey", schema, PlannerConfig(**settings), coverage_select)


class ContractTests(unittest.TestCase):
    def test_schema_identity_round_trip_and_immutable_payload(self):
        self.assertIs(SCHEMAS["s0"], QueryPlan)
        raw = {"plan": [step()], "entities": [{"text": "forest", "role": "subject"}]}
        original = deepcopy(raw)
        s0 = project_response(raw, "s0")
        for schema in SCHEMAS:
            r = evaluate(raw, schema)
            self.assertEqual(r.production_plan.model_dump(), s0)
            self.assertEqual(r.rich_plan.model_dump(), project_response(raw, schema))
            self.assertEqual(r.raw, original)
            r.selected[0]["step"]["query"] = "edited"
        self.assertEqual(raw, original)
        self.assertEqual(PROMPTS["ponytail_v3"], pipeline.PONYTAIL_V3)

    def test_caps_policy_and_prompt_preflight(self):
        for invalid in (dict(max_candidates=16), dict(max_execution=0), dict(max_execution=6, max_candidates=5),
                        dict(max_execution=True), dict(repetitions=0), dict(schema_arms=["s1", "s1"]),
                        dict(schema_arms=[]), dict(planner_variants=["v4"]), dict(selection_policy="automatic"),
                        dict(validation_policy="invent"), dict(gateway_timeout=20), dict(max_attempts_per_call=0)):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                PlannerConfig(**invalid)
        for text in ("", "{question}", "{question} {unlisted}", PROMPTS["ponytail_v3"] + "\n"):
            with self.assertRaises(ValueError):
                validate_prompt("ponytail_v3", text)

    def test_generation_order_projection_mode_and_expansion(self):
        qs = [Question(id="q1", question="forest"), Question(id="q2", question="lake")]
        arm = dict(schema_arms=tuple(SCHEMAS), planner_variants=tuple(PROMPTS), repetitions=2)
        shared = schedule(qs, PlannerConfig(**arm))
        independent = schedule(qs, PlannerConfig(**arm, schema_mode="independent"))
        self.assertEqual((len(shared), len(independent)), (12, 36))
        self.assertEqual(len({j.id for j in independent}), 36)
        self.assertTrue(all(j.targets == (j.schema,) for j in independent))
        self.assertTrue(all(j.schema == "s2" and j.targets == tuple(SCHEMAS) for j in shared))
        self.assertEqual([j.prompt for j in shared[:3]], list(PROMPTS))
        self.assertEqual([j.prompt for j in shared[3:6]], list(reversed(PROMPTS)))
        self.assertNotIn("override any earlier", shared[0].rendered)
        expanded = schedule(qs, PlannerConfig(**arm, allow_candidate_expansion=True))
        self.assertIn("return 1-12 COMPLETE", expanded[0].rendered)
        self.assertNotEqual(manifest(shared, PlannerConfig(**arm), "rev"),
                            manifest(expanded, PlannerConfig(**arm, allow_candidate_expansion=True), "rev"))


class RecoveryTests(unittest.TestCase):
    def test_same_generation_strict_step_component_matrix(self):
        bad_local = {"text": "hypothesis", "role": "unsupported"}
        raw = {"plan": [step(0), dict(step(1), exploratory_entities=[bad_local]), {}, dict(step(3), query="   ")]}
        self.assertIsNone(evaluate(raw, validation_policy="strict").production_plan)
        steps = evaluate(raw, validation_policy="salvage_valid_steps")
        self.assertEqual([s["index"] for s in steps.selected], [0])
        recovered = evaluate(raw)
        self.assertEqual([s["index"] for s in recovered.selected], [0, 1])
        self.assertEqual(recovered.selected[1]["step"]["exploratory_entities"], [])
        self.assertEqual(recovered.audit["invalid_local_entities"][0]["step_index"], 1)
        self.assertEqual(recovered.audit["invalid_local_entities"][0]["index"], 0)
        self.assertEqual([e["index"] for e in recovered.audit["invalid_steps"]], [2, 3])
        self.assertTrue(recovered.audit["schema_recovered"])

    def test_global_quarantine_warning_and_literal_grounding(self):
        entities = [{"text": "forest", "role": "broken"}, {"text": "Forest", "role": "subject"},
                    {"text": "survey", "role": "subject"}]
        raw = {"plan": [step()], "entities": entities}
        for policy in ("strict", "salvage_valid_steps"):
            self.assertIsNone(evaluate(raw, validation_policy=policy).production_plan)
        result = evaluate(raw)
        self.assertEqual([e.text for e in result.grounded_entities], ["survey"])
        self.assertEqual([e.text for e in result.exploratory_globals], ["Forest"])
        self.assertEqual(result.production_plan.entities, result.grounded_entities)
        self.assertIn("anchor_warning", result.audit)
        self.assertEqual(result.audit["invalid_grounded_entities"][0]["index"], 0)
        self.assertIsNone(evaluate(raw, entity_policy="strict").production_plan)
        excess = {"plan": [step()], "entities": [{"text": "survey", "role": "subject"}] * 13}
        self.assertIn("12", evaluate(excess).error)
        result = evaluate({"plan": [step()], "entities": {}})
        self.assertIsNone(result.audit["invalid_entities"][0]["index"])

    def test_invalid_shape_empty_pool_and_malformed_nested_field(self):
        for raw in (None, [], {}, {"plan": {}}, {"plan": []}, {"plan": [{"query": "x"}]}):
            self.assertTrue(evaluate(raw).error)
        for malformed in (None, "concept", {}, 7):
            result = evaluate({"plan": [dict(step(), exploratory_entities=malformed), step(1)]})
            self.assertEqual([x["index"] for x in result.selected], [1])
            self.assertEqual(result.audit["invalid_steps"][0]["errors"][0]["loc"], ("exploratory_entities",))
        self.assertTrue(evaluate({"plan": [dict(step(), query=" ")]}, validation_policy="strict").error)


class SelectionTests(unittest.TestCase):
    def test_partition_overflow_order_fallback_ties_and_repeatability(self):
        raw = {"plan": [dict(step(i), priority=2 if i < 4 else 1) for i in range(15)]}
        original = deepcopy(raw)
        for method in SELECTORS:
            result = evaluate(raw, selection_policy=method)
            self.assertEqual(result.selected, evaluate(raw, selection_policy=method).selected)
            ids = [x["index"] for x in result.selected + result.reserves]
            self.assertEqual(sorted(ids), list(range(12)))
            self.assertEqual([x["index"] for x in result.overflow], [12, 13, 14])
            self.assertEqual(len(result.selected), 4)
            self.assertEqual(result.actual_selector, method)
        self.assertEqual(raw, original)
        self.assertEqual([x["index"] for x in evaluate(raw).selected], [0, 1, 2, 3])
        self.assertEqual([x["index"] for x in evaluate(raw, selection_policy="priority").selected], [4, 5, 6, 7])
        for method, label in (("priority", "first_four_priority_unavailable"),
                              ("weighted_priority", "coverage_aware_priority_unavailable")):
            self.assertEqual(evaluate(raw, "s1", selection_policy=method).actual_selector, label)
        for sid in ("s1", "s2"):
            self.assertEqual([x["index"] for x in evaluate(raw, sid, selection_policy="diversity").selected],
                             [0, 1, 2, 3])
        self.assertEqual(len(evaluate({"plan": [step()]}).selected), 1)

    def test_default_consumer_only_mines_selected_steps(self):
        plan = evaluate({"plan": [step(i) for i in range(7)]}).production_plan
        miner = pipeline.Orchestrator(None, None)
        self.assertEqual(miner.planner_variant, "original")
        with patch.object(pipeline.MinerService, "mine", AsyncMock(return_value=[])) as search:
            asyncio.run(miner.run_mining_operation(plan, anchor_query="forest survey"))
        self.assertEqual([c.args[0] for c in search.await_args_list], [s.query for s in plan.plan])


@unittest.skipUnless(os.getenv("STAGE1B_HANDOFF"), "Mount frozen handoff and set STAGE1B_HANDOFF")
class FrozenCampaignTests(unittest.TestCase):
    def test_all_views_smoke_strict_replay_and_shortlist_compilation(self):
        root = Path(os.environ["STAGE1B_HANDOFF"])
        evidence = root / "evidence"
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "replay"
            report = run(root, out)
            self.assertEqual((report["selector_views"], report["unique_unordered"], report["unique_ordered"],
                              report["skipped"]), (135, 27, 34, 0))
            full = report["full"]
            self.assertEqual((full["generations"], full["rows"], full["strict_passed"]), (9, 27, 27))
            self.assertEqual(full["candidates"], dict(zip(PROMPTS, (10, 20, 25))))
            self.assertEqual((sum(full["selected"].values()), sum(full["reserves"].values())), (34, 21))
            self.assertEqual((report["smoke"]["generations"], report["smoke"]["rows"]), (3, 9))
            with self.assertRaises(ValueError):
                run(root, evidence)
            with (evidence / "selector_retrieval_shortlist.csv").open(encoding="utf-8") as f:
                shortlist = list(csv.DictReader(f))
            self.assertEqual(len(shortlist), 18)

            def compile_plans(rows):
                by_id = {r["ordered_plan_id"]: r for r in rows}
                plans = []
                for arm in shortlist:
                    row = by_id[arm["ordered_plan_id"]]
                    plan = pipeline.Orchestrator.enforce_source_policy(QueryPlan.model_validate(row["response"]), row["question"])
                    expressions = []
                    for s in plan.plan:
                        for source in s.external_sources:
                            try:
                                expr = formulate(s.query, source, row["question"], plan.entities)["scoped"]
                            except ValueError as exc:
                                expr = type(exc).__name__ + ": " + str(exc)
                            expressions.append(expr)
                    plans.append(json.dumps([row["base_question_id"], plan.model_dump(), expressions], sort_keys=True))
                return plans

            after = compile_plans(read_json(out / "selector_rows.json"))
            self.assertEqual(after, compile_plans(read_json(evidence / "selector_rows.json")))
            self.assertEqual(len(set(after)), 17)
            # Independently compiled with source policy + scoped compiler at 680e84b.
            self.assertEqual(hashlib.sha256(json.dumps(after).encode()).hexdigest(),
                             "3f1da328f13078d24c7b7f66818e78a46ec5aa42fdbf168bf417eb921c2fc2f2")

    def test_v2_version_and_checkpoint_identity(self):
        source = Path(os.environ["STAGE1B_HANDOFF"]) / "evidence" / f"planner_configuration_{FULL}.json"
        cfg, _ = read_v2_config(source)
        with TemporaryDirectory() as tmp:
            p = Path(tmp) / "copy.json"
            p.write_text(json.dumps(dict(cfg, checkpoint_contract="v9")), encoding="utf-8")
            with self.assertRaises(ValueError):
                read_v2_config(p)
            record = dict(campaign_id=FULL, call_id="test", schema="s2", response={"plan": [step()]}, error=None, seconds=1)
            p.write_text(json.dumps(record), encoding="utf-8")
            self.assertEqual(read_v2_checkpoint(p, FULL, "test"), record)
            with self.assertRaises(ValueError):
                read_v2_checkpoint(p, FULL, "different")
