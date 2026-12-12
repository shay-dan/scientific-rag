"""Deterministic eligibility checks. No review, reservation, or plan is committed."""
from collections import defaultdict
from collections.abc import Iterable

from contract import (
    BudgetSnapshot, DependencyRef, ExecutionAction, RefinementProposal, ResearchMode, Resources,
    ScientificPlan, ValidationIssue,
)

CEILINGS = {ResearchMode.fast: (2, 3), ResearchMode.standard: (4, 6), ResearchMode.deep: (6, 10)}
RUNTIME = {
    "execution_adjustment": {"retry", "reprioritize"},
    "evidence_expansion": {"database_lookup", "external_search", "fetch", "refresh", "recompute"},
}


class Checks(list[ValidationIssue]):
    def require(self, valid: bool, code: str, detail: str, subject=None):
        if not valid:
            self.append(ValidationIssue(code=code, detail=detail, subject=subject))

    def unique(self, values: Iterable, code: str, subject=None):
        values = tuple(values)
        self.require(len(values) == len(set(values)), code, "Each value must occur once.", subject)


def cyclic(graph):
    """Kahn's algorithm. Unknown nodes are handled by reference validation."""
    waiting = {k: set(v) & graph.keys() for k, v in graph.items()}
    ready = [k for k, v in waiting.items() if not v]
    dependents = defaultdict(set)
    for k, refs in waiting.items():
        for ref in refs:
            dependents[ref].add(k)
    count = 0
    while ready:
        node = ready.pop()
        count += 1
        for other in dependents[node]:
            waiting[other].remove(node)
            if not waiting[other]:
                ready.append(other)
    return count != len(waiting)


def validate_plan(plan: ScientificPlan) -> tuple[ValidationIssue, ...]:
    out = Checks()
    objectives = {o.id: o for o in plan.objectives}
    concepts = {c.id for c in plan.concepts}
    assumptions = {a.id for a in plan.assumptions}
    constraints = {c.id: c for c in plan.intent.user_constraints}
    targeted = {c.id for c in constraints.values() if c.scope == "targeted"}
    for nodes, code in ((plan.objectives, "objective"), (plan.concepts, "concept"),
                        (plan.assumptions, "assumption"), (plan.intent.user_constraints, "constraint")):
        out.unique((n.id for n in nodes), "duplicate_" + code + "_id")

    initial, maximum = CEILINGS[plan.mode]
    cap = initial if plan.revision == 1 else maximum
    out.require(len(plan.objectives) <= cap, "objective_ceiling", f"This mode and revision permit {cap} objectives.")
    predecessor = plan.previous
    out.require((plan.revision == 1 and predecessor is None) or
                (plan.revision > 1 and predecessor is not None and predecessor.plan_id == plan.plan_id
                 and predecessor.revision == plan.revision - 1),
                "invalid_plan_lineage", "Initial plans have no predecessor and revisions name the preceding version.")
    for constraint in constraints.values():
        out.require(constraint.exact_text in plan.intent.original_question,
                    "ungrounded_constraint", "The constraint text must occur verbatim in the original question.", constraint.id)

    bindings, parents, prerequisites = set(), {}, {}
    for oid, objective in objectives.items():
        required, optional = set(objective.required_concepts), set(objective.optional_concepts)
        out.unique(objective.required_concepts + objective.optional_concepts, "duplicate_objective_concept", oid)
        out.require((required | optional) <= concepts, "missing_concept", "Every concept must resolve in the plan.", oid)
        out.require(set(objective.assumption_ids) <= assumptions, "missing_assumption", "Assumptions must resolve.", oid)
        out.require(set(objective.constraint_ids) <= targeted, "invalid_constraint_binding",
                    "Local bindings refer to targeted user constraints. Global constraints apply implicitly.", oid)
        bindings.update(objective.constraint_ids)
        out.unique(objective.assumption_ids, "duplicate_assumption_ref", oid)
        out.unique(objective.constraint_ids, "duplicate_constraint_ref", oid)
        out.unique(objective.depends_on, "duplicate_objective_dependency", oid)
        out.unique((f.name for f in objective.facets), "duplicate_objective_facet", oid)
        parents[oid] = {objective.parent_id} if objective.parent_id else set()
        prerequisites[oid] = set(objective.depends_on)
        out.require(parents[oid] <= objectives.keys() and prerequisites[oid] <= objectives.keys(),
                    "missing_objective_dependency", "Every parent and prerequisite must resolve.", oid)
    out.require(targeted <= bindings, "unbound_targeted_constraint", "Every targeted constraint needs a live objective.")
    out.require(not cyclic(parents), "objective_hierarchy_cycle", "Objective hierarchy must be acyclic.")
    out.require(not cyclic(prerequisites), "objective_dependency_cycle", "Objective prerequisites must be acyclic.")

    relations, narrower = [], {c: set() for c in concepts}
    for link in plan.concept_links:
        a, b = link.source, link.target
        out.require(a != b and {a, b} <= concepts, "invalid_concept_link",
                    "Links connect two distinct declared concepts.", a)
        relations.append(tuple(sorted((a, b))))
        if a in concepts and b in concepts and a != b:
            if link.kind == "broader":
                narrower[a].add(b)
            elif link.kind == "narrower":
                narrower[b].add(a)
    out.unique(relations, "duplicate_or_inconsistent_concept_link")
    out.require(not cyclic(narrower), "concept_specificity_cycle", "The broader/narrower graph must be acyclic.")
    return tuple(out)


def _dependencies(out, references, objectives, concepts, actions, artifacts, subject):
    out.unique(((d.kind, d.id) for d in references), "duplicate_dependency", subject)
    for d in references:
        catalog = {"objective": objectives, "concept": concepts, "action": actions}
        exists = d in artifacts if d.kind == "artifact" else d.id in catalog[d.kind]
        out.require(exists, "unresolved_dependency", "The reference must resolve in the current scope and version.", subject)


def validate_actions(plan: ScientificPlan, actions: tuple[ExecutionAction, ...], *,
                     artifacts: frozenset[DependencyRef] = frozenset(),
                     prior: tuple[ExecutionAction, ...] = (),
                     budget: BudgetSnapshot | None = None,
                     adaptive_authorized: bool = False) -> tuple[ValidationIssue, ...]:
    """Validate a batch against caller-supplied authorized inventories and remaining budgets."""
    out = Checks()
    current_ref = plan.ref
    objectives = {n.id: n for n in plan.objectives}
    concepts = {c.id for c in plan.concepts}
    global_constraints = {c.id for c in plan.intent.user_constraints if c.scope == "global"}
    prior = tuple(a for a in prior if a.plan == current_ref)
    preceding = {a.id: a for a in prior}
    inventory = {a.id for a in actions + prior}
    out.unique((a.id for a in actions + prior), "duplicate_action_id")
    out.unique((a.fingerprint for a in actions + prior), "duplicate_action_fingerprint")
    out.require(not actions or budget is not None, "budget_snapshot_missing", "Actions need an admission budget.")
    used = defaultdict(Resources)
    graph = {}
    for a in actions:
        out.require(a.plan == current_ref, "stale_action_plan", "Action must reference the current exact plan snapshot.", a.id)
        out.require(a.fingerprint == a.expected_fingerprint, "action_fingerprint_mismatch",
                    "The fingerprint must bind the submitted effect.", a.id)
        whole_plan = a.kind in {"synthesize", "verify"} and a.objective_id is None
        objective = objectives.get(a.objective_id)
        out.require(whole_plan or objective is not None, "missing_action_objective",
                    "The action must target a live objective or be whole-plan synthesis/verification.", a.id)
        required = global_constraints | (
            {cid for n in objectives.values() for cid in n.constraint_ids} if whole_plan
            else set(objective.constraint_ids) if objective else set())
        out.unique(a.constraint_ids, "duplicate_action_constraint", a.id)
        out.require(set(a.constraint_ids) == required, "action_constraint_scope",
                    "Bind exactly the user constraints applicable to this objective or whole plan.", a.id)
        out.unique((p.name for p in a.parameters), "duplicate_action_parameter", a.id)
        _dependencies(out, a.dependencies, objectives, concepts, inventory, artifacts, a.id)
        graph[a.id] = {d.id for d in a.dependencies if d.kind == "action"}
        if a.kind in RUNTIME["execution_adjustment"]:
            ids = graph[a.id]
            previous = preceding.get(next(iter(ids))) if len(ids) == 1 else None
            out.require(previous is not None and previous.objective_id == a.objective_id
                        and previous.kind in RUNTIME["evidence_expansion"] | {"screen"},
                        "missing_adjustment_subject", "An adjustment must name one prior acquisition or screening action for the same objective.", a.id)
            if a.kind == "retry" and previous:
                out.require(previous.budget.resources.fits(a.budget.resources), "retry_budget_understated",
                            "A retry reserves at least the resources of the original action.", a.id)
        pool, resources = a.budget.pool, a.budget.resources
        protected = {"synthesize": "synthesis", "verify": "verification"}.get(a.kind)
        out.require(pool == protected if protected else pool in {"ordinary", "adaptive"},
                    "wrong_budget_pool", "Protected resources belong to their named phase.", a.id)
        out.require(pool != "adaptive" or adaptive_authorized, "adaptive_reserve_not_released",
                    "The orchestrator must explicitly release an adaptive reserve.", a.id)
        out.require(resources.wall_ms > 0, "unbounded_action_duration", "A bounded action needs a positive time limit.", a.id)
        out.require(a.kind != "external_search" or resources.source_calls > 0, "unbudgeted_external_search",
                    "External discovery requires a source-call reservation.", a.id)
        used[pool] = used[pool].plus(resources)
    out.require(not cyclic(graph), "execution_dependency_cycle", "Scheduled actions cannot depend on one another in a cycle.")
    if budget:
        for pool, requirements in used.items():
            out.require(requirements.fits(getattr(budget, pool)), "action_budget_exceeded",
                        "Aggregate requested resources exceed the remaining pool.", pool)
    return tuple(out)


def _preserve_bindings(out, proposal, old, new):
    before = {(o.id, c) for o in old.values() for c in o.constraint_ids}
    after = {(o.id, c) for o in new.values() for c in o.constraint_ids}
    removed = before - after
    transfers = proposal.transfers
    out.unique(((t.old_objective_id, t.constraint_id) for t in transfers), "duplicate_constraint_transfer")
    out.require(removed == {(t.old_objective_id, t.constraint_id) for t in transfers},
                "missing_or_spurious_constraint_transfer", "Every removed targeted binding needs an explicit transfer.")
    for t in transfers:
        out.require(t.old_objective_id != t.new_objective_id and
                    (t.new_objective_id, t.constraint_id) in after - before,
                    "invalid_constraint_transfer", "Transfer to a distinct objective with a newly added binding.", t.constraint_id)


def _enrichment_changes(out, current, replacement, old, new, targets):
    original_concepts = {c.id: c for c in current.concepts}
    candidate_concepts = {c.id: c for c in replacement.concepts}
    out.require(all(candidate_concepts.get(k) == c for k, c in original_concepts.items()) and
                set(current.concept_links) <= set(replacement.concept_links),
                "concept_enrichment_rewrites_existing", "Enrichment only adds concepts or links.")
    out.require(old.keys() == new.keys(), "concept_enrichment_changes_objectives", "This level keeps the objective set.")
    for oid in old.keys() & new.keys():
        previous = old[oid]
        candidate = new[oid]
        out.require(candidate.model_dump(exclude={"optional_concepts"}) ==
                    previous.model_dump(exclude={"optional_concepts"}) and
                    set(previous.optional_concepts) <= set(candidate.optional_concepts) and
                    (candidate == previous or oid in targets),
                    "concept_enrichment_changes_objective_intent", "Only scoped optional concept additions are allowed.", oid)
    extra_links = set(replacement.concept_links) - set(current.concept_links)
    added = (candidate_concepts.keys() - original_concepts.keys()) | {
        endpoint for link in extra_links for endpoint in (link.source, link.target)}
    reachable = {c for oid in (targets & new.keys()) for c in new[oid].required_concepts + new[oid].optional_concepts}
    for _ in range(len(added)):
        for link in extra_links:
            if reachable.intersection((link.source, link.target)):
                reachable.update((link.source, link.target))
    out.require(added <= reachable, "unscoped_concept_enrichment", "New vocabulary must attach to a target objective.")
    out.require(bool(added or old != new), "refinement_has_no_effect", "The replacement must change scientific content.")


def validate_refinement(current: ScientificPlan, proposal: RefinementProposal, *,
                        activated_ids: frozenset[str],
                        artifacts: frozenset[DependencyRef] = frozenset(),
                        prior_actions: tuple[ExecutionAction, ...] = (),
                        budget: BudgetSnapshot | None = None,
                        adaptive_authorized: bool = False) -> tuple[ValidationIssue, ...]:
    """Return errors and review signals. A clean result is not authorization to commit."""
    out = Checks(validate_plan(current))
    old = {o.id: o for o in current.objectives}
    targets = set(proposal.targets)
    level = proposal.level
    out.unique(proposal.targets, "duplicate_refinement_target")
    out.require(bool(targets), "missing_refinement_scope", "Declare the affected scientific objectives.")
    out.require(old.keys() <= activated_ids and len(activated_ids) <= CEILINGS[current.mode][1],
                "invalid_activation_ledger", "Pass the orchestrator's full set of activated objective IDs.")
    out.require(proposal.base == current.ref, "stale_refinement_base", "The proposal must name the current plan and digest.")
    out.require((level == "plan_reconstruction") == (proposal.reconstruction_reason is not None),
                "invalid_reconstruction_trigger", "Only exceptional reconstruction requires a reconstruction trigger.")

    if level in RUNTIME:
        out.require(targets <= old.keys(), "unknown_runtime_target", "Runtime changes can only target live objectives.")
        out.require(proposal.replacement is None and not proposal.transfers, "runtime_refinement_mutates_plan",
                    "Runtime work cannot change the scientific plan or its constraints.")
        out.require(bool(proposal.actions or proposal.enrichment), "refinement_has_no_effect",
                    "Supply executable work or recorded runtime enrichment.")
        for a in proposal.actions:
            out.require(a.kind in RUNTIME[level] and a.objective_id in targets, "wrong_refinement_action",
                        "The operation and objective must fit the declared refinement scope.", a.id)
        out.extend(validate_actions(current, proposal.actions, artifacts=artifacts, prior=prior_actions,
                                    budget=budget, adaptive_authorized=adaptive_authorized))
        out.unique((e.id for e in proposal.enrichment), "duplicate_enrichment_id")
        actions = {a.id for a in prior_actions + proposal.actions if a.plan == current.ref}
        for enrichment in proposal.enrichment:
            out.require(enrichment.plan == current.ref and enrichment.objective_id in targets,
                        "stale_or_unscoped_enrichment", "Enrichment must reference the current scoped objective.", enrichment.id)
            out.require(level == "evidence_expansion" or enrichment.kind == "execution_feedback",
                        "wrong_enrichment_level", "Evidence and terminology candidates require evidence expansion.", enrichment.id)
            _dependencies(out, enrichment.evidence, old, {c.id for c in current.concepts}, actions, artifacts, enrichment.id)
        return tuple(out)

    replacement = proposal.replacement
    out.require(not proposal.actions and not proposal.enrichment and replacement is not None,
                "invalid_plan_change_payload", "Plan-changing proposals contain one replacement and no runtime work.")
    if replacement is None:
        return tuple(out)
    out.extend(validate_plan(replacement))
    new = {o.id: o for o in replacement.objectives}
    out.require(replacement.previous == current.ref and replacement.revision == current.revision + 1,
                "nonconsecutive_plan_version", "A replacement must point to exactly the current snapshot.")
    out.require(replacement.intent == current.intent and replacement.mode == current.mode,
                "immutable_intent_or_mode_changed", "The original intent, constraints, and research mode remain immutable.")
    out.require(not (new.keys() & (activated_ids - old.keys())), "retired_objective_reactivated",
                "Once removed, an objective ID cannot be reused for new work.")
    out.require(len(activated_ids | new.keys()) <= CEILINGS[current.mode][1], "total_objective_ceiling",
                "The mode limits total distinct activated objective IDs over the run.")
    _preserve_bindings(out, proposal, old, new)

    changed = {k for k in old.keys() | new.keys() if old.get(k) != new.get(k)}
    out.require(current.assumptions == replacement.assumptions or level == "plan_reconstruction",
                "scoped_refinement_changes_assumptions", "Scoped changes preserve the assumption catalogue.")
    if level == "concept_enrichment":
        out.require(targets <= old.keys(), "unknown_enrichment_target", "Enrichment requires live objectives.")
        _enrichment_changes(out, current, replacement, old, new, targets)
    elif level == "objective_modification":
        out.require(changed == targets, "objective_change_outside_scope",
                    "Name exactly the objectives added, removed or changed.")
        out.require(set(current.concepts) == set(replacement.concepts) and
                    set(current.concept_links) == set(replacement.concept_links),
                    "objective_modification_changes_vocabulary", "Use concept enrichment for vocabulary changes.")
    else:
        out.require(targets == old.keys() | new.keys(), "reconstruction_scope_incomplete",
                    "Whole-plan reconstruction explicitly names all old and new objectives.")
        out.require(bool(changed or current.concepts != replacement.concepts or
                         current.assumptions != replacement.assumptions or
                         current.concept_links != replacement.concept_links),
                    "refinement_has_no_effect", "A reconstruction must change scientific content.")

    out.append(ValidationIssue(code="conditional_semantic_review", severity="review", subject=proposal.id,
                               detail="A change to scientific planning needs review of meaning and evidence coverage."))
    return tuple(out)
