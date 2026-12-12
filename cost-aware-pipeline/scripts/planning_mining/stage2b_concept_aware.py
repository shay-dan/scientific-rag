"""Offline concept-aware research compiler; no transport or model client.

Inputs are reviewed concept assignments, not inferred from arbitrary question text.
The original compiler remains a separate frozen experimental control.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import re

from .stage2b_compiler import ARXIV_CATEGORIES, MAX_ALTERNATIVES, MESH, _atom, _syntax, digest


VERSION = "stage2b-concept-aware-v1"
MAX_REQUIRED = 5
MAX_OPTIONAL = 3
PUBLICATION_TYPES = frozenset({"Systematic Review", "Clinical Trial",
                               "Randomized Controlled Trial", "Meta-Analysis"})
BENIGN_ZERO_NOTICE = {"outputmessages": ["No items found."],
                      "phrasesignored": [], "quotedphrasesnotfound": []}


@dataclass(frozen=True)
class Concept:
    id: str
    pubmed: tuple[str, ...] = ()
    arxiv: tuple[str, ...] = ()
    mesh: str | None = None
    ambiguous: tuple[str, ...] = ()
    reviewed: bool = False  # Explicit lexical review; not scientific equivalence.


@dataclass(frozen=True)
class Constraint:
    id: str
    kind: str  # text, publication_type, or category
    terms: tuple[str, ...]
    relax_order: int


@dataclass(frozen=True)
class Step:
    key: str
    source: str
    required: tuple[Concept, ...]
    optional: tuple[Constraint, ...] = ()


@dataclass(frozen=True)
class Plan:
    question_id: str
    question_required: tuple[str, ...]
    steps: tuple[Step, ...]


@dataclass(frozen=True)
class Tier:
    key: str
    source: str
    number: int
    expression: str
    required_ids: tuple[str, ...]
    required_terms: tuple[tuple[str, ...], ...]
    retained_optional: tuple[str, ...]
    removed_optional: tuple[str, ...]
    expression_sha256: str


@dataclass(frozen=True)
class NativeDecision:
    status: str  # accepted, relax_optional, review_required, stop
    reason: str


def _identifier(value: str) -> None:
    if not isinstance(value, str) or not re.fullmatch(r"[a-z][a-z0-9_]*", value):
        raise ValueError("invalid_concept_or_constraint_id")


def _terms(values: tuple[str, ...]) -> None:
    if not 1 <= len(values) <= MAX_ALTERNATIVES:
        raise ValueError("term_group_bound")
    if len({term.casefold() for term in values}) != len(values):
        raise ValueError("duplicate_variant")
    for term in values:
        if (not isinstance(term, str) or term != term.strip() or len(term) > 120
                or not re.fullmatch(r"[\w+./, -]+", term, re.UNICODE)
                or re.search(r"\b(?:AND|OR|NOT|ANDNOT)\b", term, re.I)
                or not re.search(r"\w", term)):
            raise ValueError("unsafe_or_ambiguous_term_syntax")


def _concept_terms(concept: Concept, source: str) -> tuple[str, ...]:
    _identifier(concept.id)
    if not concept.reviewed:
        raise ValueError("unreviewed_vocabulary")
    values = concept.pubmed if source == "pubmed" else concept.arxiv
    _terms(values)
    if set(t.casefold() for t in values) & set(t.casefold() for t in concept.ambiguous):
        raise ValueError("ambiguous_variant_requires_disambiguation")
    if concept.mesh is not None:
        if source != "pubmed" or concept.mesh not in MESH.values() or not any(
                MESH.get(t.casefold()) == concept.mesh for t in values):
            raise ValueError("unverified_mesh_mapping")
    return values


def _validate(plan: Plan) -> None:
    if not plan.steps or not plan.question_required or len(set(plan.question_required)) != len(plan.question_required):
        raise ValueError("invalid_plan_coverage")
    for concept_id in plan.question_required:
        _identifier(concept_id)
    if len({step.key for step in plan.steps}) != len(plan.steps):
        raise ValueError("duplicate_step_key")
    covered, definitions = set(), {}
    for step in plan.steps:
        if step.source not in {"pubmed", "arxiv"} or not step.key or not 1 <= len(step.required) <= MAX_REQUIRED:
            raise ValueError("invalid_step")
        if len(step.optional) > MAX_OPTIONAL:
            raise ValueError("optional_constraint_bound")
        ids = [item.id for item in step.required]
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate_local_required_concept")
        local_terms = set()
        for concept in step.required:
            terms = _concept_terms(concept, step.source)
            if concept.id in definitions and definitions[concept.id] != concept:
                raise ValueError("inconsistent_concept_definition")
            definitions[concept.id] = concept
            if local_terms & {term.casefold() for term in terms}:
                raise ValueError("overlapping_required_groups")
            local_terms.update(term.casefold() for term in terms)
        covered.update(ids)
        optional_ids = [item.id for item in step.optional]
        if len(set(optional_ids)) != len(optional_ids) or set(optional_ids) & set(ids):
            raise ValueError("contradictory_or_duplicate_constraint")
        orders = [item.relax_order for item in step.optional]
        if len(set(orders)) != len(orders) or any(type(n) is not int or n < 1 for n in orders):
            raise ValueError("invalid_relaxation_order")
        for item in step.optional:
            _identifier(item.id)
            if item.kind == "text":
                _terms(item.terms)
                if local_terms & {term.casefold() for term in item.terms}:
                    raise ValueError("optional_duplicates_required")
            elif item.kind == "publication_type":
                if step.source != "pubmed" or len(item.terms) != 1 or item.terms[0] not in PUBLICATION_TYPES:
                    raise ValueError("unsupported_publication_type")
            elif item.kind == "category":
                if step.source != "arxiv" or len(item.terms) != 1 or item.terms[0] not in ARXIV_CATEGORIES.values():
                    raise ValueError("unsupported_category")
            else:
                raise ValueError("unsupported_constraint_kind")
    if not set(plan.question_required) <= covered:
        raise ValueError("question_required_not_covered_by_plan")


def _group(source: str, terms: tuple[str, ...], *, mesh: str | None = None) -> str:
    field = "tiab" if source == "pubmed" else "all"
    atoms = [_atom(source, term, field) for term in terms]
    if mesh:
        atoms.insert(0, _atom("pubmed", mesh, "mh"))
    return "(" + " OR ".join(atoms) + ")"


def _constraint(source: str, item: Constraint) -> str:
    if item.kind == "text":
        return _group(source, item.terms)
    if item.kind == "publication_type":
        return "(" + _atom("pubmed", item.terms[0], "pt") + ")"
    return "(cat:" + item.terms[0] + ")"


def compile_plan(plan: Plan) -> dict[str, tuple[Tier, ...]]:
    """Freeze tier zero and one-at-a-time optional removal for every local step."""
    _validate(plan)
    output = {}
    for step in plan.steps:
        required_ids = tuple(concept.id for concept in step.required)
        required_terms = tuple(_concept_terms(concept, step.source) for concept in step.required)
        required_clauses = [_group(step.source, terms, mesh=concept.mesh)
                            for concept, terms in zip(step.required, required_terms)]
        removal = tuple(sorted(step.optional, key=lambda item: item.relax_order))
        tiers = []
        for number in range(len(removal) + 1):
            removed = {item.id for item in removal[:number]}
            retained = tuple(item for item in step.optional if item.id not in removed)
            expression = " AND ".join((*required_clauses,
                                       *(_constraint(step.source, item) for item in retained)))
            _syntax(expression, step.source)
            tiers.append(Tier(step.key, step.source, number, expression, required_ids,
                              required_terms, tuple(item.id for item in retained),
                              tuple(item.id for item in removal[:number]), digest(expression)))
        output[step.key] = tuple(tiers)
    return output


def inspect_native(tier: Tier, native: dict, following: Tier | None = None) -> NativeDecision:
    """Inspect the existing pilot checkpoint outcome shape; never send requests."""
    if not isinstance(native, dict) or native.get("error"):
        return NativeDecision("stop", "native_error_or_malformed_response")
    if following is not None and (following.key != tier.key or following.source != tier.source
                                  or following.number != tier.number + 1
                                  or following.required_ids != tier.required_ids
                                  or following.required_terms != tier.required_terms
                                  or len(following.retained_optional) != len(tier.retained_optional) - 1
                                  or not set(following.retained_optional) < set(tier.retained_optional)
                                  or len(following.removed_optional) != len(tier.removed_optional) + 1
                                  or not set(following.removed_optional) > set(tier.removed_optional)):
        return NativeDecision("stop", "invalid_relaxation_transition")
    count = native.get("total")
    if type(count) is not int or count < 0:
        return NativeDecision("stop", "invalid_native_count")
    ids = native.get("returned_ids")
    if (not isinstance(ids, list) or len(ids) > count or
            any(not isinstance(value, str) or not value for value in ids) or len(set(ids)) != len(ids)):
        return NativeDecision("stop", "invalid_native_id_list")
    records = native.get("records")
    if records is not None and (not isinstance(records, list) or
                                any(not isinstance(record, dict) for record in records) or
                                [record.get("id") for record in records] != ids or
                                any(record.get("loss") for record in records)):
        return NativeDecision("review_required", "returned_record_identity_or_parse_loss")
    if tier.source == "pubmed":
        translation = native.get("translation")
        if not isinstance(translation, str) or not translation.strip():
            return NativeDecision("review_required", "missing_native_translation")
        for terms in tier.required_terms:
            if not any(re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", translation, re.I)
                       for term in terms):
                return NativeDecision("review_required", "required_concept_not_visible_in_translation")
        warnings = native.get("warnings") or {}
        if not isinstance(warnings, dict) or warnings.get("errorlist"):
            return NativeDecision("stop", "native_error_or_malformed_response")
        benign_zero_notice = (count == 0 and warnings.get("warninglist") == BENIGN_ZERO_NOTICE
                              and not any(value for key, value in warnings.items() if key != "warninglist"))
        if any(warnings.values()) and not benign_zero_notice:
            return NativeDecision("review_required", "native_warning_requires_inspection")
    elif tier.source == "arxiv":
        if native.get("error_entries"):
            return NativeDecision("stop", "arxiv_error_entry")
    else:
        return NativeDecision("stop", "unknown_source")
    if count == 0 and following is not None:
        return NativeDecision("relax_optional", "zero_results_predeclared_next_tier")
    return NativeDecision("accepted", "native_result_structurally_accepted" if count else
                          "zero_results_no_optional_tier")


def plan_digest(plan: Plan) -> str:
    _validate(plan)
    return digest(dict(version=VERSION, plan=asdict(plan)))
