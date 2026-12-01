"""Opt-in local-subquery formulation. No model calls or scientific term dictionary."""
import re

# Split research prose on relationships; retain adjacent scientific terms as spans.
_LINK = re.compile(r"\b(?:for|of|in|related to|between|versus|vs|compared with|and|on|with|the|a|an)\b|[,;:?]", re.I)
_FRAMING = re.compile(r"\b(?:mechanism of action|comparative analysis|head-to-head comparison|recent academic methods|"
                      r"effectiveness|differences|reducing|mitigating|management)\b", re.I)
_FACET = re.compile(r"\b(?:systematic review|clinical trials?|randomized (?:studies|trials?)|efficacy outcomes|efficacy|safety profile)\b", re.I)


def _words(text):
    return " ".join(re.findall(r"\w+(?:[-+./]\w+)*[+#]*", text, flags=re.UNICODE))


def _spans(text):
    return list(dict.fromkeys(filter(None, (_words(span) for span in _LINK.split(text)))))


def _render(source, spans):
    return " AND ".join(f'all:"{span}"' if source == "arxiv" else f"({span})" for span in spans)


def structurally_valid(expression, source):
    if source == "arxiv":
        return bool(re.fullmatch(r'all:"[^":()]+"(?: AND all:"[^":()]+")*', expression))
    return bool(re.fullmatch(r"\([^()]+\)(?: AND \([^()]+\))*", expression)) if source == "pubmed" else False


def formulate(query, source, question, entities):
    """Return comparable minimal, scoped and scoped-relaxed expressions with provenance."""
    if source not in {"pubmed", "arxiv"}:
        raise ValueError("unsupported academic source")
    if re.search(r"\b(?:or|not|without|excluding|except)\b", query, re.I):
        # The candidate has no Boolean parser. Do not silently invert a constraint.
        raise ValueError("local formulation cannot preserve this alternative or exclusion")
    minimal = _words(query) if source == "pubmed" else _render(source, _spans(query))
    framing = [m.group() for m in _FRAMING.finditer(query)]
    facets = list(dict.fromkeys(m.group() for m in _FACET.finditer(query)))
    local = _spans(_FACET.sub(",", _FRAMING.sub(",", query)))
    if not local:
        raise ValueError("no local scientific search terms")
    terms = local.copy()
    policies = []
    for entity in entities:
        term = _words(entity.text)
        if not term or entity.text.casefold() not in question.casefold():
            decision = "omitted_ungrounded"
        elif any(re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", span, re.I) for span in terms):
            decision = "in_local_text"
        elif entity.role in {"disease", "population"}:
            terms.append(term)
            decision = "retained_original_context"
        else:
            decision = "not_imposed_on_local_search"
        policies.append(dict(text=entity.text, role=entity.role, decision=decision))
    expressions = {"minimal": minimal, "scoped": _render(source, terms + facets), "relaxed": _render(source, terms)}
    if not all(structurally_valid(expressions[k], source) for k in ("scoped", "relaxed")):
        raise ValueError("invalid local source syntax")
    for term in terms:
        if not all(term in expressions[k] for k in ("scoped", "relaxed")):
            raise ValueError("lost local constraint")
    return dict(**expressions, local_spans=local, required=terms, relaxable_facets=facets,
                omitted_framing=framing, entities=policies, synonyms=[], source=source,
                syntax_check=True, local_span_check=True, relaxation="remove design/outcome facets only")
