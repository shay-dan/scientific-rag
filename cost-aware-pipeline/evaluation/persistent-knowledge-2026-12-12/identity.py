"""Deterministic identity decisions over typed, article-level source observations."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from hashlib import sha256
import json
import re
from typing import Literal
from urllib.parse import unquote, urlsplit

Kind = Literal["doi", "pmid", "pmcid", "arxiv"]
RELATIONS = {"published_as", "revises", "corrects", "retracts"}
EDITION_KINDS = {"publication", "preprint", "notice"}
PRIMARY = {"pubmed": "pmid", "pmc": "pmcid", "arxiv": "arxiv", "publisher": "doi"}
AUTHORITY = {
    "pubmed": {"pubmed.article_ids": {"doi", "pmcid", "pmid"}},
    "pmc": {"pmc.article_meta": {"doi", "pmid", "pmcid"}},
    "publisher": {"publisher.record": {"doi"}},
    "arxiv": {"arxiv.entry": {"arxiv"}},
}
RELATION_FIELDS = {
    "pubmed": {"pubmed.comments_corrections": {"corrects", "retracts"}},
    "pmc": {"pmc.related_article": {"corrects", "retracts", "published_as"}},
    "publisher": {"publisher.version_relations": RELATIONS},
    "arxiv": {"arxiv.journal_doi": {"published_as"}, "arxiv.version_history": {"revises"}},
}
PRIORITY = {"pmid": 0, "pmcid": 1, "doi": 2, "arxiv": 3}


def digest(*values: object) -> str:
    raw = json.dumps(values, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":"))
    return sha256(raw.encode()).hexdigest()


@dataclass(frozen=True, order=True)
class Identifier:
    kind: Kind
    value: str


def normalize(kind: Kind, raw: str) -> Identifier | None:
    if not isinstance(raw, str) or not raw.strip():
        return None
    value = raw.strip()
    if re.match(r"^https?://", value, re.I):
        try:
            url = urlsplit(value)
        except ValueError:
            return None
        host, path = url.netloc.lower(), url.path.strip("/")
        if kind == "doi" and host in {"doi.org", "dx.doi.org"}:
            value = unquote(url.path.removeprefix("/"))
        elif kind == "pmid" and host == "pubmed.ncbi.nlm.nih.gov":
            value = path
        elif kind == "pmcid" and host in {"pmc.ncbi.nlm.nih.gov", "www.ncbi.nlm.nih.gov"}:
            value = path.removeprefix("pmc/").removeprefix("articles/") if "/articles/" in url.path else ""
        elif kind == "arxiv" and host in {"arxiv.org", "www.arxiv.org", "export.arxiv.org"}:
            value = path[4:] if path.startswith(("abs/", "pdf/")) else ""
            if path.startswith("pdf/"):
                value = value.removesuffix(".pdf")
        else:
            return None
    else:
        value = re.sub(r"^" + kind + r":\s*", "", value, flags=re.I)
    if kind == "doi":
        value = value.lower()
        valid = re.fullmatch(r"10\.[0-9]{4,9}/[^\s\x00-\x1f\x7f]+", value)
    elif kind == "pmid":
        valid = re.fullmatch(r"[0-9]{1,9}", value) and int(value) > 0
        if valid:
            value = str(int(value))
    elif kind == "pmcid":
        value = value.upper()
        valid = re.fullmatch(r"PMC[1-9][0-9]*", value)
    elif kind == "arxiv":
        value = value.lower()
        modern = re.fullmatch(r"([0-9]{2})(0[1-9]|1[0-2])\.([0-9]{4,5})(v[1-9][0-9]*)?", value)
        legacy = re.fullmatch(r"[a-z-]+(?:\.[a-z-]+)?/([0-9]{2})(0[1-9]|1[0-2])([0-9]{3})(v[1-9][0-9]*)?", value)
        valid = False
        if modern:
            yy, mm, sequence, _ = modern.groups()
            when = int(yy + mm)
            valid = when >= 704 and len(sequence) == (4 if when <= 1412 else 5) and int(sequence) > 0
        elif legacy:
            yy, mm, sequence, _ = legacy.groups()
            year = int(yy) + (1900 if int(yy) >= 91 else 2000)
            valid = (1991, 8) <= (year, int(mm)) <= (2007, 3) and int(sequence) > 0
    else:
        return None
    return Identifier(kind, value) if valid else None


@dataclass(frozen=True)
class Claim:
    kind: Kind
    raw: str
    field: str


@dataclass(frozen=True)
class Relation:
    kind: str
    target_kind: Kind
    target_raw: str
    field: str


@dataclass(frozen=True)
class Observation:
    source: str
    event: str                 # Stable observation id from the orchestrator
    locator: str
    snapshot: str              # Source response checksum or immutable fixture digest
    edition_kind: str
    claims: tuple[Claim, ...]
    relations: tuple[Relation, ...] = ()
    title: str = ""            # Review metadata, never a matching key


@dataclass(frozen=True)
class ConflictSupport:
    source: str
    event: str
    locator: str
    snapshot: str
    admitted_claims: tuple[Claim, ...]


@dataclass(frozen=True)
class Decision:
    observation: Observation
    status: Literal["resolved", "unresolved", "conflict"]
    key: Identifier | None
    aliases: tuple[Identifier, ...]
    reason: str
    support: tuple[ConflictSupport, ...] = ()

    @property
    def evidence(self) -> str:
        return digest(self.observation.source, self.observation.event, self.observation.locator,
                      self.observation.snapshot, self.observation.edition_kind,
                      [(c.kind, c.raw, c.field) for c in self.observation.claims],
                      [(r.kind, r.target_kind, r.target_raw, r.field) for r in self.observation.relations],
                      self.observation.title)


def _candidate(observation: Observation) -> tuple[set[Identifier], str | None]:
    if (observation.source not in PRIMARY or observation.edition_kind not in EDITION_KINDS
            or not observation.event or not observation.locator
            or not re.fullmatch(r"[a-f0-9]{64}", observation.snapshot)):
        return set(), "missing_or_invalid_provenance"
    if observation.source == "arxiv" and observation.edition_kind != "preprint":
        return set(), "source_edition_mismatch"
    ids = set()
    for claim in observation.claims:
        if claim.kind not in AUTHORITY[observation.source].get(claim.field, set()):
            continue
        ident = normalize(claim.kind, claim.raw)
        if ident is None:
            return set(), "malformed_primary_claim"
        if ident.kind == "doi" and ident.value.startswith("10.48550/arxiv."):
            return set(), "arxiv_archive_doi_is_family_locator"
        if ident.kind == "arxiv" and not re.search(r"v[1-9][0-9]*$", ident.value):
            return set(), "unversioned_arxiv"
        ids.add(ident)
    if PRIMARY[observation.source] not in {i.kind for i in ids}:
        return set(), "missing_native_identifier"
    for relation in observation.relations:
        target = normalize(relation.target_kind, relation.target_raw)
        if (relation.kind not in RELATION_FIELDS[observation.source].get(relation.field, set())
                or target is None or target in ids
                or (relation.kind in {"corrects", "retracts"} and observation.edition_kind != "notice")
                or (relation.kind == "published_as" and observation.edition_kind != "preprint")):
            return set(), "malformed_relation"
    return ids, None


def resolve(observations: list[Observation]) -> list[Decision]:
    """Form components only from admitted aliases. Reject a conflicting component whole.

    Walk from input order for stable output. Set semantics and sorted canonical selection
    make each component's decisions independent of observation order.
    """
    if len({o.event for o in observations}) != len(observations):
        raise ValueError("duplicate_observation_event")
    candidates = [_candidate(o) for o in observations]
    by_alias = defaultdict(set)
    for i, (ids, _) in enumerate(candidates):
        for ident in ids:
            by_alias[ident].add(i)
    decisions = {}
    for index, (ids, failure) in enumerate(candidates):
        if failure:
            decisions[index] = Decision(observations[index], "unresolved", None, (), failure)
            continue
        if index in decisions:
            continue
        component, seen, todo = set(), set(), [index]
        while todo:
            current = todo.pop()
            if current in component:
                continue
            component.add(current)
            for alias in candidates[current][0] - seen:
                seen.add(alias)
                todo.extend(by_alias[alias] - component)
        aliases = tuple(sorted(seen, key=lambda i: (PRIORITY[i.kind], i.value)))
        kinds = {observations[i].edition_kind for i in component}
        conflict = len(kinds) != 1 or len({a.kind for a in aliases}) != len(aliases)
        support = tuple(
            ConflictSupport(o.source, o.event, o.locator, o.snapshot, tuple(
                c for c in o.claims if c.kind in AUTHORITY[o.source].get(c.field, ())))
            for o in sorted((observations[i] for i in component), key=lambda o: o.event)
        ) if conflict else ()
        for i in component:
            decisions[i] = Decision(observations[i], "conflict" if conflict else "resolved",
                                    None if conflict else aliases[0], aliases,
                                    "contradictory_authoritative_claims" if conflict else "explicit_aliases", support)
    return [decisions[i] for i in range(len(observations))]
