"""Frozen v1 offline selector diagnostics. The rubric is specific to the historical study."""
from copy import deepcopy
import hashlib
from itertools import combinations
import json
import math
from pathlib import Path
import re

from scientific_rag.domain import QueryPlan
from scientific_rag.planning.contracts import Candidate, Selection
from scientific_rag.planning.schemas import SCHEMAS, project_response
from scientific_rag.planning.selection import BASELINE_SELECTORS, _terms, select_steps

PROFILES = json.loads(Path(__file__).with_name("selector_profiles_v1.json").read_text(encoding="utf-8"))
WEIGHTS = dict(relevance=.25, directness=.20, facets=.15, anchors_balance=.15,
               complementarity=.10, searchability=.10, source=.05)
PRIORITY_WEIGHT = .20
SELECTORS = (*BASELINE_SELECTORS, "coverage_aware", "weighted_priority")


def norm(text):
    return " ".join(re.findall(r"[^\W_]+", str(text).casefold()))


def has_alias(text, aliases):
    normalized = norm(text)
    return any(re.search(r"(?<!\w)" + re.escape(norm(alias)) + r"(?:s|es)?(?!\w)", normalized)
               for alias in aliases if norm(alias))


def profile_for(row):
    key = hashlib.sha256(norm(row["question"]).encode()).hexdigest()
    if key in PROFILES:
        return PROFILES[key], "debug_profile"
    anchors = {e["text"]: [e["text"]] for e in row.get("grounded_entities", [])}
    return dict(anchors=anchors, arms={}, facets={}, facet_weights={}, domain=None), "generic_no_semantic_rubric"


def features(item, row, profile):
    step = item["step"]
    query = step["query"]
    text = " ".join([query, step.get("objective", ""), *step.get("required_concepts", [])])
    question, terms = _terms(row["question"]), _terms(text)
    anchors, arms, facets = [
        {key for key, aliases in profile[group].items() if has_alias(text, aliases)}
        for group in ("anchors", "arms", "facets")
    ]
    lexical_overlap = len(question & terms) / max(1, len(question))
    anchor_fraction = len(anchors) / len(profile["anchors"]) if profile["anchors"] else lexical_overlap
    relevance = (lexical_overlap + anchor_fraction) / 2 if profile["anchors"] else lexical_overlap
    directness = anchor_fraction
    if profile["domain"] == "medical":
        all_anchors = len(anchors) == len(profile["anchors"])
        intent = facets & {"clinical efficacy", "efficacy", "comparison", "safety", "real world"}
        directness = (1.0 if intent else .45) if all_anchors else .15
        if has_alias(text, ["in vitro", "computational screening", "animal model"]) and not has_alias(
                text, ["clinical trial", "patients", "clinical evidence"]):
            directness = min(directness, .25)
    sources = set(step.get("external_sources", []))
    expected = {"medical": {"pubmed"}, "technical": {"arxiv"}}.get(profile["domain"], set())
    source = float(step["source_type"] == "academic" and bool(sources) and (not expected or bool(sources & expected)))
    if source and expected and sources - expected:
        source = .75
    words = len(norm(query).split())
    return dict(anchors=anchors, arms=arms, facets=facets, tokens=terms-question, relevance=relevance,
                directness=directness, searchability=max(0., 1-max(0, words-14)/25), source=source,
                priority=step.get("priority"))


def subset_metrics(features_, profile):
    if not features_:
        raise ValueError("Empty subset")

    def mean(field):
        return sum(f[field] for f in features_) / len(features_)

    anchors, arms, facets = [set().union(*(f[k] for f in features_)) for k in ("anchors", "arms", "facets")]
    anchor_fraction = len(anchors)/len(profile["anchors"]) if profile["anchors"] else mean("relevance")
    arm_fraction = len(arms)/len(profile["arms"]) if profile["arms"] else anchor_fraction
    weights = profile["facet_weights"]
    facet_fraction = sum(weights.get(k, 1) for k in facets)/sum(weights.values()) if weights else mean("relevance")
    similarities = [len(x["tokens"] & y["tokens"]) / max(1, len(x["tokens"] | y["tokens"]))
                    for x, y in combinations(features_, 2)]
    priority = None
    if all(isinstance(f["priority"], int) for f in features_):
        priority = sum(1-(f["priority"]-1)/11 for f in features_) / len(features_)
    return dict(relevance=mean("relevance"), directness=mean("directness"), facets=facet_fraction,
                anchors_balance=(anchor_fraction + arm_fraction)/2,
                complementarity=1-sum(similarities)/len(similarities) if similarities else 1.,
                searchability=mean("searchability"), source=mean("source"), priority=priority,
                covered_anchors=sorted(anchors), covered_arms=sorted(arms), covered_facets=sorted(facets),
                missing_anchors=sorted(set(profile["anchors"])-anchors), missing_arms=sorted(set(profile["arms"])-arms))


def score_metrics(metrics, weights=WEIGHTS):
    if set(weights) != set(WEIGHTS) or min(weights.values()) < 0 or not math.isclose(sum(weights.values()), 1):
        raise ValueError("Weights must be nonnegative and sum to 1")
    return sum(weights[key] * metrics[key] for key in weights)


def coverage_select(pool: list[Candidate], row: dict, limit: int = 4, method: str = "coverage_aware",
                    weights=WEIGHTS, priority_weight: float = PRIORITY_WEIGHT) -> Selection:
    if method not in {"coverage_aware", "weighted_priority"} or not 0 <= priority_weight <= 1:
        raise ValueError("Unknown research selector or invalid priority weight")
    if not 1 <= limit <= 12 or not 1 <= len(pool) <= 12:
        raise ValueError("Invalid pool or limit")
    pool = deepcopy(pool)
    profile, _ = profile_for(row)
    candidates = [features(item, row, profile) for item in pool]
    has_priority = all(isinstance(f["priority"], int) for f in candidates)
    actual = method if method == "coverage_aware" or has_priority else "coverage_aware_priority_unavailable"

    def rank(indices):
        metrics = subset_metrics([candidates[i] for i in indices], profile)
        score = score_metrics(metrics, weights)
        if method == "weighted_priority" and has_priority:
            score = (1-priority_weight)*score + priority_weight*metrics["priority"]
        return (len(metrics["covered_arms"]), len(metrics["covered_anchors"]), score,
                tuple(-pool[i]["index"] for i in indices))

    indices = max(combinations(range(len(pool)), min(limit, len(pool))), key=rank)
    return [pool[i] for i in indices], [item for i, item in enumerate(pool) if i not in indices], actual


def stable_id(obj):
    data = json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
    return hashlib.sha256(data).hexdigest()[:20]


def replay_selectors(rows, configs, limit=4, selectors=SELECTORS, schemas=("s0", "s1", "s2"), campaign_ids=None):
    if not 1 <= limit <= 12:
        raise ValueError("Bad execution cap")
    output, skipped = [], []
    seen = {}
    for row in rows:
        key = (row["campaign_id"], row["id"])
        if key in seen:
            if seen[key] != row:
                raise ValueError("Conflicting campaign row identity")
            continue
        seen[key] = row
        if campaign_ids is not None and row["campaign_id"] not in campaign_ids or row["schema"] not in schemas:
            continue
        pool = row.get("candidate_steps")
        if row["status"] != "ok" or not pool:
            skipped.append(dict(campaign_id=row["campaign_id"], id=row["id"],
                                reason=row.get("error") or "No saved valid candidate pool"))
            continue
        if len(pool) > 12 or len({x["index"] for x in pool}) != len(pool):
            raise ValueError("Bad saved pool")
        profile, profile_kind = profile_for(row)
        question = row["question"]
        for method in selectors:
            if method in BASELINE_SELECTORS:
                chosen, reserve, actual = select_steps(pool, question, method, limit)
            else:
                chosen, reserve, actual = coverage_select(pool, row, limit, method)
            metrics = subset_metrics([features(x, row, profile) for x in chosen], profile)
            rich = SCHEMAS[row["schema"]].model_validate({
                "plan": [x["step"] for x in chosen], "entities": row.get("grounded_entities", []),
            }, strict=True).model_dump()
            response = QueryPlan.model_validate(project_response(rich, "s0"), strict=True).model_dump()
            unordered = sorted(response["plan"], key=lambda x: json.dumps(x, sort_keys=True))
            identity = stable_id([row["campaign_id"], row["id"], method, limit])
            metadata = {key: row.get(key) for key in (
                "base_question_id", "question", "repetition", "campaign_id", "call_id", "prompt_variant",
                "schema", "generation_schema", "schema_mode", "provider", "model", "anchor_warning", "strict_replay_ok")}
            output.append(dict(
                **metadata, id=f'{row["base_question_id"]}.{identity}', original_row_id=row["id"],
                variant=f'{row["variant"]}__{method}', provenance="offline_selector_replay", status="ok",
                response=response, schema_response=rich, reserve_steps=reserve, candidate_steps=deepcopy(pool),
                selected_indices=[x["index"] for x in chosen], steps=len(chosen),
                expansion=normalize_configuration(configs.get(row["campaign_id"], {})).get("allow_candidate_expansion"),
                selector=method, actual_selector=actual, execution_cap=limit, profile_kind=profile_kind,
                metrics=metrics, heuristic_score=score_metrics(metrics), ordered_plan_id=stable_id([question, response]),
                blind_id=stable_id([question, unordered, response["entities"]]),
            ))
    return output, skipped


def normalize_configuration(record):
    """Read flat notebook v2 and settings-nested v3 without inventing missing facts."""
    version = record.get("checkpoint_contract")
    if version == "v3":
        return dict(record["settings"])
    if version in (None, "v2"):
        return dict(record)
    raise ValueError("Unsupported configuration version")
