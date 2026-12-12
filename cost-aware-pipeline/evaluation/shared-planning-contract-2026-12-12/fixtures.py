"""Researcher-authored cross-domain contract inputs. No provider or labels."""
from contract import (
    ResearchMode, ScientificConcept, ScientificFacet, ScientificIntent,
    ScientificObjective, ScientificPlan, UserConstraint,
)

CASES = (
    ("computer-science", "theoretical",
     "What is the amortized cost of append in a dynamic array assuming geometric capacity growth?",
     "assuming geometric capacity growth", ("dynamic array", "append", "amortized cost"),
     "Derive the amortized cost from a capacity schedule", "A derivation with stated assumptions"),
    ("medicine", "comparative",
     "How does supervised exercise compare with usual care for walking endurance in adults with chronic heart failure?",
     "in adults with chronic heart failure", ("supervised exercise", "usual care", "walking endurance"),
     "Compare outcomes under the two care approaches", "Comparable walking-endurance measurements"),
    ("physics", "quantitative",
     "How does pendulum period depend on amplitude for an ideal pendulum without damping?",
     "without damping", ("pendulum period", "amplitude", "ideal pendulum"),
     "Quantify the relation across amplitude regimes", "A formula or measured curve with units and uncertainty"),
    ("chemistry", "descriptive",
     "What trends are reported for electrical conductivity across concentrations in aqueous sodium chloride at 25 °C?",
     "at 25 °C", ("electrical conductivity", "aqueous sodium chloride", "concentration"),
     "Describe the reported conductivity range and concentration trend", "A comparable concentration and conductivity table"),
    ("materials-science", "exploratory",
     "Which reported measurements could connect grain morphology to microhardness in recycled aluminum sheet, using non-destructive specimen imaging?",
     "using non-destructive specimen imaging", ("grain morphology", "microhardness", "recycled aluminum sheet"),
     "Identify useful morphology measurements and open gaps", "Candidate measurements with comparability limitations"),
    ("biology", "causal",
     "Does unilateral light change the direction of seedling stem growth when temperature is held constant?",
     "when temperature is held constant", ("unilateral light", "seedling stem growth", "direction"),
     "Distinguish directional response from background changes", "Controlled comparisons that vary light direction"),
    ("environmental-science", "exploratory",
     "Which observations help explain associations between urban tree canopy and surface temperature, during summer daytime?",
     "during summer daytime", ("urban tree canopy", "surface temperature", "observational association"),
     "Identify observations and competing explanations", "Comparable observations with exposure and weather context"),
)


def make_fixture(case):
    discipline, kind, text, exact, labels, purpose, target = case
    intent = ScientificIntent(question_id=discipline, original_question=text, kind=kind,
        user_constraints=(UserConstraint(id="user-scope", exact_text=exact,
                                         scope="targeted" if kind == "comparative" else "global"),))
    concepts = tuple(ScientificConcept(id=f"c{n}", label=value, origin="user" if value in text else "planner")
                     for n, value in enumerate(labels, 1))
    primary = ScientificObjective(id="primary", purpose=purpose, evidence_target=target,
                                  required_concepts=tuple(c.id for c in concepts))
    if kind == "comparative":
        objectives = (primary.model_copy(update={"depends_on": ("approach-a", "approach-b")}),
                      ScientificObjective(id="approach-a", parent_id="primary",
                          purpose="Describe the supervised exercise arm", evidence_target="Walking endurance by arm",
                          required_concepts=("c1", "c3"), constraint_ids=("user-scope",)),
                      ScientificObjective(id="approach-b", parent_id="primary",
                          purpose="Describe the usual care arm", evidence_target="Walking endurance by arm",
                          required_concepts=("c2", "c3"), constraint_ids=("user-scope",)))
    elif discipline == "physics":
        objectives = (primary.model_copy(update={"facets": (ScientificFacet(
            name="units", description="Specify angle convention and time units if available."),)}),)
    else:
        objectives = (primary,)
    return ScientificPlan(plan_id=discipline, revision=1, intent=intent, concepts=concepts, objectives=objectives,
                          mode=ResearchMode.standard if kind == "comparative" else ResearchMode.fast, origin="fixture")


def plans():
    return tuple(make_fixture(case) for case in CASES)
