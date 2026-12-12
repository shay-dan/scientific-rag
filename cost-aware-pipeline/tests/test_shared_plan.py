"""Pure shared-plan contract checks using authored fixtures."""

import json
import unittest
from dataclasses import asdict, replace

from langchain_core.documents import Document

from app.config import Settings
from app.schemas import ResearchMode
from app.services import effective_pipeline_version, uses_shared_plan
from scientific_rag.domain import QueryPlan, QuestionEntity, SubQuery
from scientific_rag.shared_plan import (
    LINEAGE_KEY, Objective, PlanAction, PlanTrace, ScientificPlan, project_scientific_plan,
)


def proposal(query="protein structure prediction", sources=("arxiv",)):
    return SubQuery(query=query, source_type="academic", domains=["technical"],
                    reasoning="fixture", external_sources=list(sources))


class SharedPlanTests(unittest.TestCase):
    def test_projects_surviving_proposals_and_real_constraint_spans(self):
        question = "What is known about protein structure prediction?"
        dropped = proposal("irrelevant query")
        retained = proposal(sources=("arxiv", "pubmed"))
        filtered = QueryPlan(
            plan=[retained],
            entities=[QuestionEntity(text="protein structure", role="subject"),
                      QuestionEntity(text="invented topic", role="subject")],
        )
        plan = project_scientific_plan(
            question, filtered, {id(dropped): 1, id(retained): 2}, max_steps=2,
            papers_per_source=3, max_retrievals=2, retrieval_limit=6, refresh_sources=True,
        )
        self.assertEqual([action.id for action in plan.actions],
                         ["p2-arxiv", "p2-pubmed", "p2-retrieve"])
        self.assertFalse(plan.actions[0].source_cache)
        constraint, = plan.constraints
        self.assertEqual(question[constraint.start:constraint.end], "protein structure")
        self.assertEqual(plan.objectives[0].constraint_ids, (constraint.id,))
        self.assertEqual(plan.ref, plan.ref)
        self.assertNotEqual(plan.ref.digest, replace(plan, producer="fixture").ref.digest)

    def test_rejects_mismatched_proposals_or_action_budget(self):
        filtered = QueryPlan(plan=[proposal()])
        with self.assertRaisesRegex(ValueError, "authoritative proposal"):
            project_scientific_plan(
                "question", filtered, {}, max_steps=2, papers_per_source=3,
                max_retrievals=2, retrieval_limit=6, refresh_sources=False,
            )
        with self.assertRaisesRegex(ValueError, "mode budget"):
            project_scientific_plan(
                "question", filtered, {}, max_steps=0, papers_per_source=3,
                max_retrievals=2, retrieval_limit=6, refresh_sources=False,
            )

    def test_typed_comparison_keeps_distinct_objective_bindings(self):
        left = Objective("left", "left comparison arm", "fixture left")
        right = Objective("right", "right comparison arm", "fixture right")
        a = PlanAction("a", "retrieval", ("left",), "same search text", 6)
        b = PlanAction("b", "retrieval", ("right",), "same search text", 6)
        plan = ScientificPlan("plan-fixture", "fixture comparison", (left, right), (), (a, b))
        trace = PlanTrace(plan)
        doc = Document(page_content="private fixture passage")
        selected = trace.bind(doc, "b")
        self.assertEqual(trace.evidence(selected).objective_ids, ("right",))
        self.assertEqual(trace.evidence(selected).plan.digest, plan.ref.digest)
        self.assertNotIn("same search text", json.dumps(trace.summary()))
        self.assertNotIn("private fixture passage", json.dumps(asdict(trace.evidence(selected))))
        self.assertEqual(doc.metadata, {})
        self.assertFalse(trace.evidence(selected).native_identity)
        self.assertEqual(trace.evidence(selected).representation, "passage")
        shared = trace.bind(selected, "a")
        self.assertEqual(trace.evidence(shared).objective_ids, ("right", "left"))
        stale = selected.model_copy(update={"metadata": {LINEAGE_KEY: {"plan_id": "old", "action_ids": ["a"]}}})
        self.assertEqual(trace.evidence(trace.bind(stale, "b")).objective_ids, ("right",))
        with self.assertRaisesRegex(ValueError, "objective binding"):
            replace(plan, actions=(replace(a, objective_ids=("unknown",)),))
        with self.assertRaisesRegex(ValueError, "identifiers"):
            replace(plan, actions=(a, a))

    def test_retrieval_falls_back_to_original_comparison_with_missing_anchors(self):
        question = ("In adolescents, compare Alder therapy versus Juniper therapy after 2020, "
                    "excluding adults, for endurance outcomes in randomized trials.")
        step = proposal("Alder therapy")
        filtered = QueryPlan(plan=[step], entities=[
            QuestionEntity(text="Alder therapy", role="intervention"),
            QuestionEntity(text="Juniper therapy", role="intervention"),
            QuestionEntity(text="adolescents", role="population"),
        ])
        plan = project_scientific_plan(
            question, filtered, {id(step): 1}, max_steps=2,
            papers_per_source=3, retrieval_limit=6, max_retrievals=2, refresh_sources=False,
        )
        retrieval, = plan.for_kind("retrieval")
        self.assertEqual(retrieval.query, question)
        self.assertEqual(retrieval.query_origin, "original_intent")
        self.assertFalse(PlanTrace(plan).summary()["replayable"])
        self.assertEqual(PlanTrace(plan).summary()["digest_scope"], "in_memory_execution_plan")
        self.assertEqual({question[c.start:c.end] for c in plan.constraints},
                         {"Alder therapy", "Juniper therapy", "adolescents"})
        self.assertEqual(plan.objectives[0].evidence_target, question)
        self.assertEqual(plan.for_kind("discovery")[0].query, "Alder therapy")

    def test_flag_off_and_other_modes_retain_control_cache_scope(self):
        settings = Settings()
        self.assertFalse(uses_shared_plan(settings, ResearchMode.standard))
        enabled = settings.model_copy(update={"shared_plan_standard_enabled": True})
        self.assertTrue(uses_shared_plan(enabled, ResearchMode.standard))
        self.assertFalse(uses_shared_plan(enabled, ResearchMode.fast))
        self.assertFalse(uses_shared_plan(enabled, ResearchMode.deep))
        self.assertEqual(effective_pipeline_version("off", shared_plan=True),
                         f"{effective_pipeline_version('off')}-shared-plan-v1-r2")
