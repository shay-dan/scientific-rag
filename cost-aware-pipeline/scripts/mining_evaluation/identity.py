"""Paper identifier normalization and conservative identity reconciliation.

Only exact, normalized identifiers are used to merge records. Titles are never used
to merge; they only produce advisory ``possible_duplicates`` rows for human review.
A component that would join two different PMIDs, two different arXiv base IDs or two
different (non-arXiv) DOIs is treated as an identity conflict and is *not* merged.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
import hashlib
import re
import unicodedata
from typing import Iterable
from urllib.parse import unquote

KINDS = ("pmid", "arxiv", "doi")  # canonical-key priority: native source IDs first

_PMID_PREFIX = re.compile(r"^(?:pmid|pubmed)\s*[:=]?\s*", re.IGNORECASE)
_PMID_URL = re.compile(r"pubmed\.ncbi\.nlm\.nih\.gov/(\d+)/?$", re.IGNORECASE)
_DOI_PREFIX = re.compile(r"^(?:doi\s*:\s*|https?://(?:dx\.)?doi\.org/|(?:dx\.)?doi\.org/)", re.IGNORECASE)
_DOI = re.compile(r"^10\.\d{4,9}/\S+$")
_ARXIV_DOI = re.compile(r"^10\.48550/arxiv\.(.+)$", re.IGNORECASE)
_ARXIV_PREFIX = re.compile(r"^(?:arxiv\s*:\s*|https?://(?:www\.|export\.)?arxiv\.org/(?:abs|pdf)/)", re.IGNORECASE)
_ARXIV_NEW = re.compile(r"^(\d{4}\.\d{4,5})(v\d+)?$")
_ARXIV_OLD = re.compile(r"^([a-z][a-z\-]*(?:\.[a-z]{2})?/\d{7})(v\d+)?$", re.IGNORECASE)


def normalize_pmid(value) -> str | None:
    """Return a canonical PMID (decimal string, no leading zeros) or ``None``."""
    if value is None or isinstance(value, bool):
        return None
    text = str(value).strip()
    match = _PMID_URL.search(text)
    if match:
        text = match.group(1)
    text = _PMID_PREFIX.sub("", text).strip()
    if not re.fullmatch(r"\d{1,9}", text) or int(text) == 0:
        return None
    return str(int(text))


def normalize_doi(value) -> str | None:
    """Return a lower-cased DOI without resolver prefix or trailing punctuation."""
    if value is None:
        return None
    text = unquote(str(value).strip())
    text = _DOI_PREFIX.sub("", text).strip().rstrip(".,;")
    text = text.lower()
    return text if _DOI.match(text) else None


def _split_arxiv(value) -> tuple[str, str | None] | None:
    if value is None:
        return None
    text = _ARXIV_PREFIX.sub("", str(value).strip()).strip()
    doi = normalize_doi(text)
    if doi:
        match = _ARXIV_DOI.match(doi)
        if not match:
            return None
        text = match.group(1)
    if text.lower().endswith(".pdf"):
        text = text[:-4]
    for pattern in (_ARXIV_NEW, _ARXIV_OLD):
        match = pattern.match(text)
        if match:
            return match.group(1).lower(), (match.group(2) or None)
    return None


def normalize_arxiv(value) -> str | None:
    """Return the version-less arXiv identifier (``2407.09417``, ``hep-th/9901001``)."""
    parts = _split_arxiv(value)
    return parts[0] if parts else None


def arxiv_version(value) -> str | None:
    parts = _split_arxiv(value)
    return parts[1] if parts else None


NORMALIZERS = {"pmid": normalize_pmid, "doi": normalize_doi, "arxiv": normalize_arxiv}


def key(kind: str, value: str) -> str:
    return f"{kind}:{value}"


def parse_reference(text) -> str | None:
    """Parse a free identifier reference into a canonical ``kind:value`` key.

    Accepts ``pmid:``/``PMID:``/``doi:``/``arxiv:`` prefixes, resolver URLs, bare DOIs
    and bare arXiv IDs. A bare integer is interpreted as a PMID. Returns ``None`` when
    the reference cannot be interpreted unambiguously.
    """
    if text is None:
        return None
    raw = str(text).strip()
    lowered = raw.lower()
    if lowered.startswith("pmid:") or lowered.startswith("pubmed:") or "pubmed.ncbi" in lowered:
        value = normalize_pmid(raw)
        return key("pmid", value) if value else None
    arxiv = normalize_arxiv(raw)
    if arxiv and (lowered.startswith("arxiv") or "arxiv.org" in lowered or _ARXIV_DOI.match(normalize_doi(raw) or "")
                  or _ARXIV_NEW.match(raw) or _ARXIV_OLD.match(raw)):
        return key("arxiv", arxiv)
    doi = normalize_doi(raw)
    if doi:
        return key("doi", doi)
    if re.fullmatch(r"\d{1,9}", raw):
        value = normalize_pmid(raw)
        return key("pmid", value) if value else None
    return None


def identifiers_of(pmid=None, doi=None, arxiv_id=None) -> tuple[dict[str, str], list[str]]:
    """Normalize the identifier fields of one record. Returns (valid, invalid_raw_values)."""
    found, invalid = {}, []
    for kind, raw in (("pmid", pmid), ("doi", doi), ("arxiv", arxiv_id)):
        if raw in (None, ""):
            continue
        value = NORMALIZERS[kind](raw)
        if value is None:
            invalid.append(f"{kind}={raw!r}")
            continue
        found[kind] = value
    # A DataCite arXiv DOI is a reliable alias of the arXiv record itself.
    if "doi" in found:
        alias = _ARXIV_DOI.match(found["doi"])
        if alias:
            base = normalize_arxiv(alias.group(1))
            if base and found.get("arxiv", base) == base:
                found["arxiv"] = base
                del found["doi"]
    return found, invalid


def normalize_title(title: str | None) -> str:
    text = unicodedata.normalize("NFKD", title or "")
    text = "".join(ch for ch in text if not unicodedata.combining(ch)).casefold()
    return " ".join(re.findall(r"[^\W_]+", text))


@dataclass
class ResolvedPaper:
    paper_key: str
    identifiers: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))
    record_ids: list[str] = field(default_factory=list)
    status: str = "identified"  # identified | conflict | unidentified
    merge_basis: set[str] = field(default_factory=set)


class _UnionFind:
    def __init__(self):
        self.parent = {}

    def find(self, item):
        self.parent.setdefault(item, item)
        while self.parent[item] != item:
            self.parent[item] = self.parent[self.parent[item]]
            item = self.parent[item]
        return item

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[max(ra, rb)] = min(ra, rb)


@dataclass
class Resolution:
    record_to_paper: dict[str, str]
    papers: dict[str, ResolvedPaper]
    identifier_index: dict[str, str]
    conflicts: list[dict]
    invalid_identifiers: list[dict]

    def lookup(self, reference) -> str | None:
        """Map any identifier reference (or an existing paper key) to a paper key."""
        if reference in self.papers:
            return reference
        parsed = parse_reference(reference)
        return self.identifier_index.get(parsed) if parsed else None


def resolve(records: Iterable[tuple[str, dict[str, str], str | None, list[str]]]) -> Resolution:
    """Resolve records ``(record_id, identifiers, native_key, invalid)`` to paper keys.

    ``identifiers`` maps kind -> normalized value. ``native_key`` is the record's primary
    source identifier key (used when a component is in conflict). Records with no valid
    identifier receive a unique ``unidentified:`` key and are never merged.
    """
    records = list(records)
    uf = _UnionFind()
    for record_id, ids, _, _ in records:
        keys = [key(k, v) for k, v in ids.items()]
        for k in keys:
            uf.find(k)
        for a, b in zip(keys, keys[1:]):
            uf.union(a, b)
    components = defaultdict(lambda: defaultdict(set))
    for record_id, ids, _, _ in records:
        for k, v in ids.items():
            components[uf.find(key(k, v))][k].add(v)
    conflicting = {root for root, kinds in components.items() if any(len(vals) > 1 for vals in kinds.values())}

    record_to_paper, papers, index, invalid = {}, {}, {}, []
    conflicts = []
    for root in sorted(conflicting):
        conflicts.append({"component": sorted(key(k, v) for k, vals in components[root].items() for v in vals),
                          "reason": "distinct identifiers of the same kind would be merged",
                          "resolution": "not merged; records keyed by native identifier"})
    for record_id, ids, native_key, bad in records:
        if bad:
            invalid.append({"record_id": record_id, "invalid": list(bad)})
        if not ids:
            digest = hashlib.sha256(record_id.encode()).hexdigest()[:16]
            pkey = f"unidentified:{digest}"
            paper = papers.setdefault(pkey, ResolvedPaper(pkey, status="unidentified"))
        else:
            root = uf.find(key(*next(iter(ids.items()))))
            if root in conflicting:
                pkey = native_key if native_key in {key(k, v) for k, v in ids.items()} else \
                    min(key(k, v) for k, v in ids.items())
                paper = papers.setdefault(pkey, ResolvedPaper(pkey, status="conflict"))
            else:
                kinds = components[root]
                kind = next(k for k in KINDS if kinds.get(k))
                pkey = key(kind, next(iter(kinds[kind])))
                paper = papers.setdefault(pkey, ResolvedPaper(pkey))
                if len(kinds) > 1:
                    paper.merge_basis.update(kinds)
            for k, v in ids.items():
                paper.identifiers[k].add(v)
                if paper.status != "conflict":
                    index[key(k, v)] = pkey
                else:
                    index.setdefault(key(k, v), None)
        paper.record_ids.append(record_id)
        record_to_paper[record_id] = pkey
    # Identifiers of a conflicting component are ambiguous: a bare lookup must not pick one.
    index = {k: v for k, v in index.items() if v is not None}
    for paper in papers.values():
        if paper.status == "conflict":
            for k, vals in paper.identifiers.items():
                for v in vals:
                    index.pop(key(k, v), None)
            index[paper.paper_key] = paper.paper_key
    return Resolution(record_to_paper, papers, index, conflicts, invalid)


def possible_duplicates(papers: dict[str, dict]) -> list[dict]:
    """Advisory only: identified papers with an identical normalized title and year.

    ``papers`` maps paper_key -> {"title": ..., "year": ...}. Nothing is merged.
    """
    groups = defaultdict(list)
    for pkey, meta in papers.items():
        title = normalize_title(meta.get("title"))
        if len(title) >= 20:
            groups[(title, meta.get("year"))].append(pkey)
    return [{"normalized_title": t, "year": y, "paper_keys": sorted(keys),
             "action": "review manually; not merged"}
            for (t, y), keys in sorted(groups.items(), key=lambda item: (item[0][0], str(item[0][1])))
            if len(keys) > 1]
