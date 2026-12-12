"""Offline, research-only Stage 2B query compilers. No network or model client.

The caller supplies scientific concept groups from a frozen plan. This module never
infers that a returned record is relevant or that a MeSH heading is a synonym.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json
import re


VERSION = "stage2b-compiler-v1"
ARMS = ("O", "S", "P-field", "P-MeSH", "A-cat", "Syn", "Bool", "LLM", "Hybrid")
ELIGIBILITY = {"O": {"pubmed", "arxiv"}, "S": {"pubmed", "arxiv"},
               "P-field": {"pubmed"}, "P-MeSH": {"pubmed"},
               "A-cat": {"arxiv"}, "Syn": {"pubmed", "arxiv"},
               "Bool": {"pubmed", "arxiv"}, "LLM": {"pubmed", "arxiv"},
               "Hybrid": {"pubmed", "arxiv"}}
FIELD_TAGS = {"pubmed": {"tiab", "pt", "mh"}, "arxiv": {"all", "ti", "abs", "cat"}}
MAX_EXPRESSION = 1200
MAX_GROUPS = 8
MAX_ALTERNATIVES = 4
# Heading strings were verified in the NLM MeSH Browser (2026 edition). Only
# exact group matches are eligible; a phrase containing a heading is not split.
MESH = {
    "gout": "Gout",
    "diffuse large b-cell lymphoma": "Lymphoma, Large B-Cell, Diffuse",
}
SYNONYMS = {
    "large language models": ("large language model", "LLM", "LLMs"),
    "retrieval-augmented generation": ("retrieval augmented generation", "RAG"),
    "diffuse large b-cell lymphoma": ("DLBCL",),
    "car-t": ("CAR T-cell",),
}
PUBLICATION_TYPES = {
    "clinical trial": "Clinical Trial", "clinical trials": "Clinical Trial",
    "randomized trial": "Randomized Controlled Trial",
    "randomized controlled trial": "Randomized Controlled Trial",
    "meta-analysis": "Meta-Analysis",
}
ARXIV_CATEGORIES = {"Q3": "cs.CL"}  # proposal only; cross-category loss requires live measurement


def configuration() -> dict:
    """The complete, versioned research rule snapshot for audit and replay."""
    return dict(version=VERSION, arms=list(ARMS), eligibility={k: sorted(v) for k, v in ELIGIBILITY.items()},
                field_tags={k: sorted(v) for k, v in FIELD_TAGS.items()},
                max_expression=MAX_EXPRESSION, max_groups=MAX_GROUPS,
                max_alternatives=MAX_ALTERNATIVES, mesh=MESH,
                mesh_status="verified NLM MeSH heading strings; only exact group matches",
                synonyms={k: list(v) for k, v in SYNONYMS.items()},
                synonym_status="provisional curated query alternatives; not accepted scientific equivalences",
                publication_types=PUBLICATION_TYPES, arxiv_categories=ARXIV_CATEGORIES,
                arxiv_category_status="predeclared candidate restriction, not evidence of topic completeness")


def digest(value) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                   separators=(",", ":")).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class CompilerInput:
    source: str
    subquery: str
    required: tuple[str, ...]
    optional: tuple[str, ...] = ()
    excluded: tuple[str, ...] = ()
    question_id: str = ""
    # Original and scoped bytes are controls from the actual frozen compilers.
    original: str | None = None
    scoped: str | None = None
    model_output: dict | None = None


@dataclass(frozen=True)
class Compiled:
    arm: str
    source: str
    status: str
    expression: str | None
    reason: str | None
    required: tuple[str, ...]
    meaning_changes: tuple[str, ...] = ()
    expression_sha256: str | None = None


def _term(term: str) -> str:
    if not isinstance(term, str) or not term or len(term) > 120:
        raise ValueError("empty_or_long_concept")
    if not re.fullmatch(r"[\w+./, -]+", term, re.UNICODE) or not re.search(r"\w", term):
        raise ValueError("malformed_concept")
    if re.search(r"\b(?:AND|OR|NOT|ANDNOT)\b", term):
        raise ValueError("boolean_in_concept")
    return term.strip()


def _atom(source: str, term: str, field: str | None = None) -> str:
    term = _term(term)
    if source == "pubmed":
        if field and field not in FIELD_TAGS[source]:
            raise ValueError("unsupported_field")
        return f'"{term}"[{field}]' if field else f"({term})"
    if field not in FIELD_TAGS["arxiv"]:
        raise ValueError("unsupported_field")
    return f'{field}:"{term}"'


def _group(source: str, terms: tuple[str, ...], field: str | None) -> str:
    if not 1 <= len(terms) <= MAX_ALTERNATIVES:
        raise ValueError("synonym_bound")
    return "(" + " OR ".join(_atom(source, term, field) for term in terms) + ")"


def _syntax(expression: str, source: str) -> None:
    if not expression or len(expression) > MAX_EXPRESSION:
        raise ValueError("expression_complexity")
    if expression.count('"') % 2:
        raise ValueError("unbalanced_quotes")
    depth, quoted = 0, False
    for char in expression:
        if char == '"':
            quoted = not quoted
        elif not quoted and char == "(":
            depth += 1
        elif not quoted and char == ")":
            depth -= 1
            if depth < 0:
                raise ValueError("unbalanced_parentheses")
    if depth:
        raise ValueError("unbalanced_parentheses")
    tags = set(re.findall(r"\[([^]]+)\]", expression)) if source == "pubmed" else set(re.findall(r"\b([a-z]+):", expression))
    if not tags <= FIELD_TAGS[source]:
        raise ValueError("unsupported_field")
    if source == "arxiv" and ("[" in expression or "]" in expression):
        raise ValueError("unsupported_syntax")
    if source == "pubmed" and re.search(r"\b(?:all|abs|cat):", expression):
        raise ValueError("unsupported_syntax")
    if re.search(r"\b(?:NOT|ANDNOT)\b", expression):
        raise ValueError("unsupported_exclusion")


def _model_terms(output: dict | None, item: CompilerInput, *, expression_required: bool) -> tuple[str, ...]:
    fields = {"source", "required", "optional", "expression"} if expression_required else {"source", "required", "optional"}
    if not isinstance(output, dict) or set(output) != fields:
        raise ValueError("model_contract")
    if output["source"] != item.source or output["required"] != list(item.required):
        raise ValueError("model_anchor_change")
    terms = output["optional"]
    if not isinstance(terms, list) or len(terms) > MAX_ALTERNATIVES or len(set(terms)) != len(terms):
        raise ValueError("model_optional_bound")
    if any(t not in (*item.optional, *(v for k in item.required for v in SYNONYMS.get(k.casefold(), ()))) for t in terms):
        raise ValueError("unsupported_broadening")
    return tuple(_term(t) for t in terms)


def compile_query(arm: str, item: CompilerInput) -> Compiled:
    """Compile one fixed input; failures are values so denominators stay intact."""
    try:
        if arm not in ARMS or item.source not in {"pubmed", "arxiv"}:
            raise ValueError("unknown_arm_or_source")
        if item.source not in ELIGIBILITY[arm]:
            raise ValueError("source_ineligible")
        if not isinstance(item.subquery, str) or not item.subquery.strip():
            raise ValueError("empty_subquery")
        if item.excluded:
            raise ValueError("unsupported_exclusion")
        if not 1 <= len(item.required) <= MAX_GROUPS or len(item.optional) > MAX_GROUPS:
            raise ValueError("concept_complexity")
        required = tuple(_term(x) for x in item.required)
        optional = tuple(_term(x) for x in item.optional)
        if len(set(x.casefold() for x in required)) != len(required):
            raise ValueError("duplicate_required_concept")
        if set(x.casefold() for x in required) & set(x.casefold() for x in optional):
            raise ValueError("contradictory_constraints")
        changes = []
        if arm in {"O", "S"}:
            expression = item.original if arm == "O" else item.scoped
            if not expression:
                raise ValueError("missing_frozen_control")
        else:
            field = ("tiab" if arm in {"P-field", "P-MeSH"} else None) if item.source == "pubmed" else "all"
            clauses = []
            suggestions = (_model_terms(item.model_output, item, expression_required=arm == "LLM")
                           if arm in {"LLM", "Hybrid"} else ())
            used_suggestions = set()
            for concept in required:
                alternatives = (concept,)
                if arm == "Syn":
                    alternatives += SYNONYMS.get(concept.casefold(), ())
                if arm == "Hybrid":
                    matched = tuple(t for t in suggestions if t in SYNONYMS.get(concept.casefold(), ()))
                    alternatives += matched
                    used_suggestions.update(matched)
                alternatives = tuple(dict.fromkeys(alternatives))
                if arm == "A-cat":
                    clauses.append("(" + _atom("arxiv", concept, "ti") + " OR "
                                   + _atom("arxiv", concept, "abs") + ")")
                    changes.append("title_or_abstract_field:" + concept)
                elif arm == "P-MeSH" and concept.casefold() in MESH:
                    clauses.append("(" + _atom("pubmed", MESH[concept.casefold()], "mh") + " OR "
                                   + _atom("pubmed", concept, "tiab") + ")")
                    changes.append("verified_mesh_or_text:" + concept)
                    changes.append("title_abstract_field:" + concept)
                else:
                    clauses.append(_group(item.source, alternatives, field))
                    if arm in {"P-field", "P-MeSH"}:
                        changes.append("title_abstract_field:" + concept)
                if len(alternatives) > 1:
                    changes.append("synonym_or:" + concept)
            if arm == "A-cat":
                category = ARXIV_CATEGORIES.get(item.question_id)
                if not category:
                    raise ValueError("category_not_predeclared")
                clauses.append(f"cat:{category}")
                changes.append("category_restriction:" + category)
            if arm != "Bool":
                for facet in optional:
                    publication_type = PUBLICATION_TYPES.get(facet.casefold()) if arm in {"P-field", "P-MeSH"} else None
                    if publication_type:
                        clauses.append(_group("pubmed", (publication_type,), "pt"))
                        changes.append("publication_type_field:" + facet)
                    else:
                        clauses.append(_group(item.source, (facet,), field))
            elif optional:
                clauses.append(_group(item.source, optional, field))
                changes.append("optional_facets_required_as_or_group")
            if arm == "LLM":
                if suggestions:
                    clauses.append(_group(item.source, suggestions, field))
                    changes.append("model_optional_group")
            if arm == "Hybrid":
                remaining = tuple(t for t in suggestions if t not in used_suggestions)
                if remaining:
                    clauses.append(_group(item.source, remaining, field))
                    changes.append("model_optional_group")
            expression = " AND ".join(clauses)
            if arm == "LLM" and item.model_output["expression"] != expression:
                raise ValueError("model_expression_mismatch")
        _syntax(expression, item.source)
        # For candidate arms, every required literal survives in its own AND group.
        # The historical controls retain their exact bytes and are audited separately.
        if arm not in {"O", "S", "A-cat"} and any(_atom(item.source, x, ("tiab" if arm in {"P-field", "P-MeSH"} else None) if item.source == "pubmed" else "all") not in expression
                                                  for x in required):
            raise ValueError("required_anchor_lost")
        if arm == "A-cat" and any(_atom("arxiv", x, "ti") not in expression or
                                  _atom("arxiv", x, "abs") not in expression for x in required):
            raise ValueError("required_anchor_lost")
        return Compiled(arm, item.source, "ready", expression, None, required,
                        tuple(changes), digest(expression))
    except (ValueError, TypeError, KeyError) as exc:
        return Compiled(arm, item.source, "compile_failed", None, str(exc), item.required)
