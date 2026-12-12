"""Focused offline checks for the shared planning contract."""
import unittest

from pydantic import ValidationError

from contract import (
    ActionParameter, BudgetRequirements, BudgetSnapshot, ConceptLink, ConstraintTransfer,
    DependencyRef, ExecutionAction, ModelProvenance, PlannerAssumption, RefinementProposal,
    ResearchMode, Resources, RuntimeEnrichment, ScientificConcept, ScientificPlan, UserConstraint,
)
from fixtures import CASES, plans
from validation import CEILINGS, validate_actions, validate_plan, validate_refinement

FAST, COMPARE, *_ = plans()
HEX = "0" * 64
ARTIFACT = DependencyRef(kind="artifact", id="passage-a", sha256=HEX)


def codes(issues):
    return {issue.code for issue in issues}


def errors(issues):
    return {issue.code for issue in issues if issue.severity == "error"}


def proposed(plan, **patch):
    return plan.model_copy(update={"previous": plan.ref, "revision": plan.revision + 1, **patch})


def template(level, **patch):
    return RefinementProposal(**dict({"id": "p1", "base": FAST.ref, "level": level,
                                     "targets": ("primary",), "rationale": "Test a scoped change."}, **patch))


def action(plan=FAST, **patch):
    values = dict(id="a1", plan=plan.ref, objective_id="primary", kind="external_search",
                  parameters=(ActionParameter(name="query", value="exact frozen fictional search"),),
                  constraint_ids=("user-scope",), fingerprint=HEX,
                  budget=BudgetRequirements(pool="ordinary", resources=Resources(wall_ms=20, source_calls=1)))
    values.update(patch)
    item = ExecutionAction(**values)
    return item.model_copy(update={"fingerprint": item.expected_fingerprint})


def reserves():
    normal = Resources(source_calls=2, wall_ms=80)
    adaptive = Resources(source_calls=1, wall_ms=20)
    synthesis = Resources(model_calls=1, wall_ms=50)
    verification = Resources(model_calls=1, wall_ms=30)
    return BudgetSnapshot(ordinary=normal, adaptive=adaptive, synthesis=synthesis, verification=verification,
                          remaining_global=normal.plus(adaptive).plus(synthesis).plus(verification))


class CoreContractTests(unittest.TestCase):
    def test_all_domains_use_one_wire_schema_and_supported_intents(self):
        all_plans = plans()
        self.assertEqual(len(CASES), 7)
        self.assertEqual({p.intent.kind for p in all_plans},
                         {"theoretical", "descriptive", "comparative", "causal", "quantitative", "exploratory"})
        self.assertEqual([len(p.objectives) for p in all_plans], [1, 3, 1, 1, 1, 1, 1])
        for plan in all_plans:
            with self.subTest(case=plan.plan_id):
                loaded = ScientificPlan.model_validate_json(plan.model_dump_json())
                self.assertEqual(loaded, plan)
                self.assertEqual(loaded.ref, plan.ref)
                self.assertEqual(validate_plan(loaded), ())
        self.assertEqual(COMPARE.objectives[0].depends_on, ("approach-a", "approach-b"))

    def test_wire_rejects_invalid_identifiers_unknown_fields_and_coercion(self):
        for field, value in (("plan_id", "bad identifier"), ("revision", "1"), ("domain", "medicine")):
            with self.subTest(field=field), self.assertRaises(ValidationError):
                ScientificPlan.model_validate_json(self._changed(field, value))
        with self.assertRaises(ValidationError):
            Resources(source_calls=True)
        with self.assertRaises(ValidationError):
            DependencyRef(kind="artifact", id="x")

    @staticmethod
    def _changed(field, value):
        import json
        return json.dumps({**FAST.model_dump(mode="json"), field: value})

    def test_model_plan_requires_versioned_provenance(self):
        values = FAST.model_dump()
        values["origin"] = "model"
        with self.assertRaises(ValidationError):
            ScientificPlan.model_validate(values)
        provenance = ModelProvenance(provider="mock", model_id="fixture-model", route_policy_version="route.v1",
                                    prompt_id="shared-plan", prompt_version="1.0", attempt=1)
        plan = FAST.model_copy(update={"origin": "model", "provenance": provenance})
        self.assertEqual(ScientificPlan.model_validate(plan).provenance, provenance)
        self.assertNotEqual(plan.ref, FAST.ref)

    def test_each_initial_ceiling_and_each_total_ceiling(self):
        for mode, (initial, total) in CEILINGS.items():
            with self.subTest(mode=mode):
                initial_plan = FAST.model_copy(update={"mode": mode})
                objectives = tuple(FAST.objectives[0].model_copy(update={"id": f"o{n}"}) for n in range(total + 1))
                self.assertNotIn("objective_ceiling", codes(validate_plan(initial_plan.model_copy(
                    update={"objectives": objectives[:initial]}))))
                self.assertIn("objective_ceiling", codes(validate_plan(initial_plan.model_copy(
                    update={"objectives": objectives[:initial+1]}))))
                self.assertNotIn("objective_ceiling", codes(validate_plan(proposed(
                    initial_plan, objectives=objectives[:total]))))
                self.assertIn("objective_ceiling", codes(validate_plan(proposed(
                    initial_plan, objectives=objectives))))

    def test_hierarchy_and_dependencies_have_separate_cycle_checks(self):
        primary, left, right = COMPARE.objectives
        broken = COMPARE.model_copy(update={"objectives": (
            primary.model_copy(update={"parent_id":"approach-a"}),
            left.model_copy(update={"depends_on":("primary",)}),
            right.model_copy(update={"optional_concepts":("not-declared",)}))})
        self.assertTrue({"objective_hierarchy_cycle", "objective_dependency_cycle", "missing_concept"}
                        <= codes(validate_plan(broken)))

    def test_duplicate_or_disconnected_references_are_diagnosed(self):
        first, *others = FAST.concepts
        objective = FAST.objectives[0].model_copy(update={"depends_on":("absent",),
                                                         "assumption_ids":("inferred",)})
        broken = FAST.model_copy(update={"objectives":(objective,), "concepts":(first,first,*others)})
        self.assertTrue({"duplicate_concept_id","missing_assumption","missing_objective_dependency"}
                        <= codes(validate_plan(broken)))

    def test_specificity_cycle_and_mirrored_duplicate_links(self):
        links = (ConceptLink(source="c1", target="c2", kind="broader"),
                 ConceptLink(source="c2", target="c3", kind="broader"),
                 ConceptLink(source="c3", target="c1", kind="broader"),
                 ConceptLink(source="c2", target="c1", kind="narrower"))
        result = validate_plan(FAST.model_copy(update={"concept_links":links}))
        self.assertTrue({"concept_specificity_cycle", "duplicate_or_inconsistent_concept_link"} <= codes(result))

    def test_original_verbatim_constraint_and_target_binding(self):
        intent = FAST.intent.model_copy(update={"user_constraints":(UserConstraint(
            id="user-scope", exact_text="assumed by the planner", scope="targeted"),)})
        issues = validate_plan(FAST.model_copy(update={"intent":intent}))
        self.assertTrue({"ungrounded_constraint", "unbound_targeted_constraint"} <= codes(issues))


class ActionTests(unittest.TestCase):
    def test_action_signatures_preserve_effect_and_reject_tampering(self):
        original = action(parameters=(ActionParameter(name="source",value="fictional"),
                                       ActionParameter(name="query",value="unchanged exact expression")))
        reordered = original.model_copy(update={"parameters":tuple(reversed(original.parameters))})
        self.assertEqual(original.expected_fingerprint,reordered.expected_fingerprint)
        self.assertEqual(validate_actions(FAST,(reordered,),budget=reserves()),())
        tampered = original.model_copy(update={"objective_id":"other"})
        self.assertTrue({"action_fingerprint_mismatch", "missing_action_objective"}
                        <= codes(validate_actions(FAST,(tampered,),budget=reserves())))
        altered_budget = action(id="a2", parameters=original.parameters)
        self.assertIn("duplicate_action_fingerprint",
                      codes(validate_actions(FAST,(original,altered_budget),budget=reserves())))

    def test_stale_action_and_exact_user_constraint_scope(self):
        candidate = proposed(FAST)
        self.assertIn("stale_action_plan", codes(validate_actions(candidate,(action(),),budget=reserves())))
        self.assertIn("action_constraint_scope", codes(validate_actions(
            FAST,(action(constraint_ids=()),),budget=reserves())))
        whole_plan = action(plan=COMPARE, kind="synthesize", objective_id=None,
                            budget=BudgetRequirements(pool="synthesis",resources=Resources(model_calls=1,wall_ms=20)))
        self.assertEqual(validate_actions(COMPARE,(whole_plan,),budget=reserves()),())

    def test_artifact_version_binding_and_action_cycle(self):
        original = action(dependencies=(ARTIFACT,))
        self.assertIn("unresolved_dependency", codes(validate_actions(FAST,(original,),budget=reserves())))
        self.assertEqual(validate_actions(FAST,(original,),artifacts=frozenset({ARTIFACT}),budget=reserves()),())
        other_version = ARTIFACT.model_copy(update={"sha256":"1"*64})
        self.assertIn("unresolved_dependency", codes(validate_actions(
            FAST,(original,),artifacts=frozenset({other_version}),budget=reserves())))
        a = action(dependencies=(DependencyRef(kind="action",id="b"),))
        b = action(id="b",dependencies=(DependencyRef(kind="action",id=a.id),))
        self.assertIn("execution_dependency_cycle",codes(validate_actions(FAST,(a,b),budget=reserves())))

    def test_protected_budgets_and_aggregate_admission(self):
        initial = action()
        in_synthesis = action(budget=BudgetRequirements(pool="synthesis",resources=Resources(source_calls=1,wall_ms=20)))
        self.assertIn("wrong_budget_pool", codes(validate_actions(FAST,(in_synthesis,),budget=reserves())))
        adaptive = action(budget=BudgetRequirements(pool="adaptive",resources=Resources(source_calls=1,wall_ms=20)))
        self.assertIn("adaptive_reserve_not_released", codes(validate_actions(FAST,(adaptive,),budget=reserves())))
        self.assertEqual(validate_actions(FAST,(adaptive,),budget=reserves(),adaptive_authorized=True),())
        batch = (initial,) + tuple(action(id=f"b{i}",parameters=(ActionParameter(name="query", value=f"q{i}"),))
                                   for i in range(2))
        self.assertIn("action_budget_exceeded", codes(validate_actions(FAST,batch,budget=reserves())))
        self.assertIn("budget_snapshot_missing", codes(validate_actions(FAST,(initial,))))
        with self.assertRaises(ValidationError):
            BudgetSnapshot.model_validate({**reserves().model_dump(), "remaining_global":Resources()})

    def test_retry_binds_original_scope_and_resources(self):
        prior = action()
        retry = action(id="retry",kind="retry",dependencies=(DependencyRef(kind="action",id=prior.id),))
        self.assertEqual(validate_actions(FAST,(retry,),prior=(prior,),budget=reserves()),())
        cheap = action(id="retry",kind="retry",dependencies=retry.dependencies,
                       budget=BudgetRequirements(pool="ordinary",resources=Resources(wall_ms=1)))
        self.assertIn("retry_budget_understated",codes(validate_actions(FAST,(cheap,),prior=(prior,),budget=reserves())))


class RefinementTests(unittest.TestCase):
    def assess(self, proposal, plan=FAST, **kwargs):
        kwargs.setdefault("activated_ids", frozenset(o.id for o in plan.objectives))
        return validate_refinement(plan,proposal,**kwargs)

    def test_evidence_expansion_and_adjustment_keep_plan_unchanged(self):
        feedback = RuntimeEnrichment(id="feedback", plan=FAST.ref, objective_id="primary",
                    kind="evidence_observation",detail="Candidate passage availability.",evidence=(ARTIFACT,))
        p = template("evidence_expansion",actions=(action(),),enrichment=(feedback,))
        self.assertEqual(self.assess(p,artifacts=frozenset({ARTIFACT}),budget=reserves()),())
        wrong = p.model_copy(update={"level":"execution_adjustment","replacement":proposed(FAST)})
        self.assertTrue({"wrong_refinement_action", "wrong_enrichment_level", "runtime_refinement_mutates_plan"}
                        <= errors(self.assess(wrong,artifacts=frozenset({ARTIFACT}),budget=reserves())))
        retry = action(id="retry",kind="retry",dependencies=(DependencyRef(kind="action",id="a1"),))
        self.assertEqual(self.assess(template("execution_adjustment",actions=(retry,)),
                                     prior_actions=(action(),),budget=reserves()),())

    def test_enrichment_is_scoped_and_cannot_rewrite_required_meaning(self):
        new_concept = ScientificConcept(id="growth", label="capacity expansion", origin="terminology")
        link = ConceptLink(source="growth",target="c1",kind="related")
        new = proposed(FAST, concepts=FAST.concepts+(new_concept,), concept_links=(link,))
        p = template("concept_enrichment",replacement=new)
        self.assertEqual(codes(self.assess(p)),{"conditional_semantic_review"})
        detached = new.model_copy(update={"concept_links":()})
        self.assertIn("unscoped_concept_enrichment",errors(self.assess(p.model_copy(update={"replacement":detached}))))
        primary = FAST.objectives[0]
        rewritten = new.model_copy(update={"objectives":(primary.model_copy(update={"required_concepts":("growth",)}),)})
        self.assertIn("concept_enrichment_changes_objective_intent",
                      errors(self.assess(p.model_copy(update={"replacement":rewritten}))))

    def test_targeted_constraint_transfer_survives_objective_replacement(self):
        root, a, b = COMPARE.objectives
        root = root.model_copy(update={"depends_on":("approach-c",b.id)})
        new_a = a.model_copy(update={"id":"approach-c", "purpose":"Retain the intervention scope after targeted repair"})
        candidate = proposed(COMPARE,objectives=(root,new_a,b))
        p = template("objective_modification",base=COMPARE.ref,
                     targets=(root.id,a.id,new_a.id),replacement=candidate)
        self.assertIn("missing_or_spurious_constraint_transfer",errors(self.assess(p,COMPARE)))
        transfer = ConstraintTransfer(constraint_id="user-scope",old_objective_id=a.id,new_objective_id=new_a.id)
        p = p.model_copy(update={"transfers":(transfer,)})
        self.assertEqual(codes(self.assess(p,COMPARE)),{"conditional_semantic_review"})
        narrowed = p.model_copy(update={"targets":("approach-c",)})
        self.assertIn("objective_change_outside_scope",errors(self.assess(narrowed,COMPARE)))

    def test_objective_change_preserves_assumption_catalogue(self):
        objective = FAST.objectives[0].model_copy(update={"purpose":"Focus the derivation on boundary conditions"})
        updated = proposed(FAST, objectives=(objective,), assumptions=(PlannerAssumption(
            id="assumed",statement="A hypothetical assumption",rationale="A scoped change must not introduce it"),))
        self.assertIn("scoped_refinement_changes_assumptions",
                      errors(self.assess(template("objective_modification",replacement=updated))))

    def test_cumulative_ceiling_and_retired_ids(self):
        active = FAST.objectives[0]
        candidate = proposed(FAST,objectives=(active,active.model_copy(update={"id":"new"})))
        p = template("objective_modification",targets=("new",),replacement=candidate)
        self.assertIn("total_objective_ceiling",errors(self.assess(
            p,activated_ids=frozenset({"primary","retired-a","retired-b"}))))
        self.assertIn("retired_objective_reactivated",errors(self.assess(
            p,activated_ids=frozenset({"primary","new"}))))

    def test_exceptional_reconstruction_preserves_intent_and_exact_lineage(self):
        changed = FAST.objectives[0].model_copy(update={"purpose":"Explore a structurally different derivation"})
        revision = proposed(FAST,objectives=(changed,))
        p = template("plan_reconstruction",replacement=revision,reconstruction_reason="whole_plan_invalid")
        self.assertEqual(codes(self.assess(p)),{"conditional_semantic_review"})
        self.assertIn("invalid_reconstruction_trigger",errors(self.assess(
            p.model_copy(update={"reconstruction_reason":None}))))
        replacement = revision.model_copy(update={"mode":ResearchMode.deep,
                "previous":FAST.ref.model_copy(update={"sha256":"a"*64}),
                "intent":FAST.intent.model_copy(update={"user_constraints":()})})
        stale = p.model_copy(update={"base":FAST.ref.model_copy(update={"sha256":"b"*64}),
                                     "replacement":replacement})
        self.assertTrue({"stale_refinement_base","nonconsecutive_plan_version","immutable_intent_or_mode_changed"}
                        <= errors(self.assess(stale)))


if __name__ == "__main__":
    unittest.main()
