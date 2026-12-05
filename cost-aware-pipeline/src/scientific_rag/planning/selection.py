"""Deterministic baseline selectors for an indexed, validated candidate pool."""
import copy
import re
from .contracts import Candidate, Selection

_STOP = set("a an the of for in on to and or with by as is are how what which does do from at that these those studies study research effect effects clinical efficacy evaluating evaluation methods approaches".split())

def _terms(text):
    return set(re.findall(r"[^\W_]+", text.casefold(), flags=re.UNICODE)) - _STOP

def select_steps(pool: list[Candidate], question: str, method: str, limit: int) -> Selection:
    """Deterministic selector. Diversity is a lexical heuristic, not semantic relevance."""
    if not 1 <= limit <= 12:
        raise ValueError("Invalid selection limit")
    pool = sorted(copy.deepcopy(pool), key=lambda item: item["index"])
    if method == "first_four":
        ordered = list(pool)
        actual = method
    elif method == "priority":
        if all("priority" in x["step"] for x in pool):
            ordered = sorted(pool, key=lambda x: (x["step"]["priority"], x["index"]))
            actual = method
        else:
            ordered = list(pool)
            actual = "first_four_priority_unavailable"
    elif method == "diversity":
        q = _terms(question)
        tokens = {x["index"]: _terms(x["step"]["query"] + " " + x["step"].get("objective", "") + " " + " ".join(x["step"].get("required_concepts", []))) for x in pool}
        ordered, remaining = [], list(pool)
        covered = set()
        while remaining:
            def score(x):
                t = tokens[x["index"]]
                relevance = len(t & q) / max(1, len(q))
                new_anchors = len((t & q) - covered) / max(1, len(q))
                # Remove shared question vocabulary when comparing local directions.
                local = t - q
                redundancy = max((len(local & (tokens[y["index"]] - q)) / max(1, len(local | (tokens[y["index"]] - q))) for y in ordered), default=0.0)
                return (0.40 * relevance + 0.20 * new_anchors + 0.40 * (1 - redundancy), -x["index"])
            chosen = max(remaining, key=score)
            ordered.append(chosen)
            covered |= tokens[chosen["index"]]
            remaining.remove(chosen)
        actual = method
    else:
        raise ValueError(f"Unknown selection policy: {method}")
    return ordered[:limit], ordered[limit:], actual

BASELINE_SELECTORS = ("first_four", "priority", "diversity")
