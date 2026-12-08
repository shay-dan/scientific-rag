"""Paper identifier normalization and conservative identity reconciliation.

Only exact, normalized identifiers are used to merge records. Titles are never used
to merge; they only produce advisory ``possible_duplicates`` rows for human review.

* A component that would join two different PMIDs, arXiv IDs or (non-arXiv) DOIs is an
  identity *conflict*: nothing in it is merged. Each record keeps its native-ID key, or an
  opaque ``ambiguous:`` key when it has no native ID. Shared identifiers of the component
  are *ambiguous* and never resolve to a paper.
* A record whose own identifiers contradict each other (native ID vs. explicit field, or
  an arXiv DataCite DOI naming a different arXiv ID) is *quarantined*: it is kept as its
  own opaque paper and takes no part in merging or reference lookup.
* A record without any valid identifier gets an opaque ``unidentified:`` key.

Opaque keys (``unidentified:``, ``ambiguous:``, ``quarantined:``) are internal handles.
External references are always parsed as identifiers first and never fall back to them.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
import hashlib
import re
import unicodedata
from typing import Iterable
from urllib.parse import unquote, urlsplit

KINDS = ("pmid", "arxiv", "doi")  # canonical-key priority: native source IDs first
OPAQUE_PREFIXES = ("unidentified:", "ambiguous:", "quarantined:")

_ASCII_DIGITS = re.compile(r"[0-9]+")
_PMID_PREFIX = re.compile(r"^(?:pmid|pubmed)\s*[:=]?\s*", re.IGNORECASE)
_PUBMED_HOSTS = {"pubmed.ncbi.nlm.nih.gov": 0, "www.ncbi.nlm.nih.gov": 1, "ncbi.nlm.nih.gov": 1}
_DOI_URL = re.compile(r"^https?://(?:dx\.)?doi\.org/", re.IGNORECASE)
_DOI_PREFIX = re.compile(r"^doi\s*:\s*", re.IGNORECASE)
_DOI = re.compile(r"^10\.[0-9]{4,9}/\S+$")
_ARXIV_DOI = re.compile(r"^10\.48550/arxiv\.(.+)$", re.IGNORECASE)
_ARXIV_PREFIX = re.compile(r"^arxiv\s*:\s*", re.IGNORECASE)
_ARXIV_URL = re.compile(r"^https?://(?:www\.|export\.)?arxiv\.org/(abs|pdf)/", re.IGNORECASE)
_ARXIV_NEW = re.compile(r"^([0-9]{2})([0-9]{2})\.([0-9]{4,5})(?:v([1-9][0-9]*))?$")
_ARXIV_OLD = re.compile(r"^([a-z]+(?:-[a-z]+)*(?:\.[a-z]{2})?)/([0-9]{2})([0-9]{2})([0-9]{3})(?:v([1-9][0-9]*))?$",
                        re.IGNORECASE)


def normalize_pmid(value) -> str | None:
    """Return a canonical PMID (ASCII decimal, no leading zeros) or ``None``.

    Accepts integers, ``PMID:`` prefixes and PubMed URLs on the PubMed hosts only.
    """
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return str(value) if 0 < value < 10**9 else None
    text = str(value).strip()
    if "://" in text:
        try:
            parts = urlsplit(text)
            host = (parts.hostname or "").lower()
            parts.port  # noqa: B018 - raises ValueError for a malformed port
        except ValueError:  # malformed URL (broken IPv6 host, bad port): an invalid identifier
            return None
        if parts.scheme not in ("http", "https") or host not in _PUBMED_HOSTS:
            return None
        segments = [s for s in parts.path.split("/") if s]
        if _PUBMED_HOSTS[host] == 1:  # www.ncbi.nlm.nih.gov/pubmed/<id>
            segments = segments[1:] if segments[:1] == ["pubmed"] else []
        if len(segments) != 1:
            return None
        text = segments[0]
    else:
        text = _PMID_PREFIX.sub("", text).strip()
    if not _ASCII_DIGITS.fullmatch(text) or len(text) > 9 or int(text) == 0:
        return None
    return str(int(text))


def normalize_doi(value, *, free_text: bool = False) -> str | None:
    """Return a lower-cased DOI without ``doi:``/resolver prefix, or ``None``.

    Structured metadata is never trimmed: ``10.5555/x`` and ``10.5555/x;`` stay
    distinct. ``free_text=True`` additionally drops trailing ``.,;`` that typically
    belong to surrounding prose; use it only for DOIs extracted from running text.
    Percent-decoding is applied only to resolver URLs.
    """
    if value is None or isinstance(value, bool):
        return None
    text = str(value).strip()
    if _DOI_URL.match(text):
        text = unquote(_DOI_URL.sub("", text))
    else:
        text = _DOI_PREFIX.sub("", text)
    text = text.strip()
    if free_text:
        text = text.rstrip(".,;")
    text = text.lower()
    return text if _DOI.match(text) else None


def _valid_new(yy: str, mm: str, number: str) -> bool:
    month, yymm = int(mm), int(yy + mm)
    if not 1 <= month <= 12 or yymm < 704 or int(number) == 0:
        return False
    return len(number) == (4 if yymm <= 1412 else 5)


def _valid_old(yy: str, mm: str, number: str) -> bool:
    year = 1900 + int(yy) if int(yy) >= 91 else 2000 + int(yy)
    month = int(mm)
    return 1 <= month <= 12 and (1991, 8) <= (year, month) <= (2007, 3) and int(number) > 0


def _split_arxiv(value) -> tuple[str, str | None] | None:
    if value is None or isinstance(value, bool):
        return None
    text = str(value).strip()
    url = _ARXIV_URL.match(text)
    if url:
        text = text[url.end():]
        if url.group(1).lower() == "pdf" and text.lower().endswith(".pdf"):
            text = text[:-4]
    else:
        text = _ARXIV_PREFIX.sub("", text).strip()
        doi = normalize_doi(text)
        if doi:
            match = _ARXIV_DOI.match(doi)
            if not match:
                return None
            text = match.group(1)
    match = _ARXIV_NEW.match(text)
    if match:
        yy, mm, number, version = match.groups()
        return (f"{yy}{mm}.{number}", f"v{version}" if version else None) if _valid_new(yy, mm, number) else None
    match = _ARXIV_OLD.match(text)
    if match:
        archive, yy, mm, number, version = match.groups()
        if _valid_old(yy, mm, number):
            # The subject class is kept (lower-cased): dropping it could merge records that
            # were written differently, and false merges are worse than missed ones.
            return f"{archive.lower()}/{yy}{mm}{number}", (f"v{version}" if version else None)
    return None


def normalize_arxiv(value) -> str | None:
    """Return the version-less arXiv identifier, validated against the official formats.

    New style (from April 2007): ``YYMM.NNNN`` up to December 2014, ``YYMM.NNNNN`` from
    January 2015; month 01-12; sequence and version start at 1. Old style (August 1991 to
    March 2007): ``archive[.SC]/YYMMNNN``, lower-cased, subject class preserved.
    """
    parts = _split_arxiv(value)
    return parts[0] if parts else None


def arxiv_version(value) -> str | None:
    parts = _split_arxiv(value)
    return parts[1] if parts else None


NORMALIZERS = {"pmid": normalize_pmid, "doi": normalize_doi, "arxiv": normalize_arxiv}


def key(kind: str, value: str) -> str:
    return f"{kind}:{value}"


def is_opaque(paper_key: str) -> bool:
    return isinstance(paper_key, str) and paper_key.startswith(OPAQUE_PREFIXES)


def parse_reference(text) -> str | None:
    """Parse an external identifier reference into a canonical ``kind:value`` key.

    Accepts ``pmid:``/``PMID:``/``doi:``/``arxiv:`` prefixes, PubMed/DOI/arXiv URLs,
    bare DOIs and bare arXiv IDs. A bare integer is a PMID. ``None`` when the reference
    cannot be interpreted unambiguously.
    """
    if text is None or isinstance(text, bool):
        return None
    raw = str(text).strip()
    lowered = raw.lower()
    if lowered.startswith(("pmid:", "pubmed:")) or "ncbi.nlm.nih.gov" in lowered:
        value = normalize_pmid(raw)
        return key("pmid", value) if value else None
    arxiv = normalize_arxiv(raw)
    if arxiv:
        return key("arxiv", arxiv)
    if lowered.startswith("arxiv") or "arxiv.org" in lowered:
        return None
    doi = normalize_doi(raw)
    if doi:
        return key("doi", doi)
    if _ASCII_DIGITS.fullmatch(raw):
        value = normalize_pmid(raw)
        return key("pmid", value) if value else None
    return None


def identifiers_of(pmid=None, doi=None, arxiv_id=None, native_kind=None, native_id=None
                   ) -> tuple[dict[str, str], list[str], list[str]]:
    """Normalize one record's identifier fields.

    Returns ``(valid, invalid_raw_values, contradictions)``. A contradiction means the
    record names two different identifiers of one kind (native vs. explicit field, or a
    DataCite arXiv DOI vs. the arXiv field); such a record must be quarantined.
    """
    found, invalid, contradictions = {}, [], []
    candidates = [("pmid", pmid, "pmid"), ("doi", doi, "doi"), ("arxiv", arxiv_id, "arxiv_id")]
    if native_kind in ("pmid", "arxiv") and native_id not in (None, ""):
        candidates.insert(0, (native_kind, native_id, "native_id"))
    for kind, raw, label in candidates:
        if raw in (None, ""):
            continue
        value = NORMALIZERS[kind](raw)
        if value is None:
            invalid.append(f"{label}={raw!r}")
            continue
        if kind == "doi":
            alias = _ARXIV_DOI.match(value)
            if alias:  # A DataCite arXiv DOI is an alias of the arXiv record itself.
                kind, value, label = "arxiv", normalize_arxiv(alias.group(1)), "doi(arXiv alias)"
                if value is None:
                    invalid.append(f"doi={raw!r}")
                    continue
        if kind in found and found[kind] != value:
            contradictions.append(f"{kind}: {found[kind]} vs {value} ({label})")
            continue
        found[kind] = value
    return found, invalid, contradictions


def normalize_title(title: str | None) -> str:
    text = unicodedata.normalize("NFKD", title or "")
    text = "".join(ch for ch in text if not unicodedata.combining(ch)).casefold()
    return " ".join(re.findall(r"[^\W_]+", text))


@dataclass
class ResolvedPaper:
    paper_key: str
    identifiers: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))
    record_ids: list[str] = field(default_factory=list)
    status: str = "identified"  # identified | conflict | quarantined | unidentified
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
    ambiguous: set[str] = field(default_factory=set)
    quarantined: list[dict] = field(default_factory=list)

    def classify(self, reference) -> tuple[str, str | None]:
        """``(status, key)``: ``resolved`` (paper key), ``ambiguous``, ``not_found``
        (parsed identifier, not retrieved) or ``unparseable``."""
        if isinstance(reference, str) and is_opaque(reference.strip()):
            ref = reference.strip()
            return ("resolved", ref) if ref in self.papers else ("not_found", ref)
        parsed = parse_reference(reference)
        if parsed is None:
            return "unparseable", None
        if parsed in self.ambiguous:
            return "ambiguous", parsed
        if parsed in self.identifier_index:
            return "resolved", self.identifier_index[parsed]
        return "not_found", parsed

    def lookup(self, reference) -> str | None:
        """Map an identifier reference (or an opaque key) to a paper key; never ambiguous."""
        status, value = self.classify(reference)
        return value if status == "resolved" else None


def _opaque(prefix: str, record_id: str) -> str:
    return f"{prefix}{hashlib.sha256(record_id.encode()).hexdigest()[:16]}"


def resolve(records: Iterable[tuple]) -> Resolution:
    """Resolve records ``(record_id, identifiers, native_key, invalid[, contradictions[, physical]])``.

    ``identifiers`` maps kind -> normalized value; ``native_key`` is the record's primary
    source identifier key, used to key records inside a conflicting component.
    ``physical`` (default: the record ID) names the immutable physical record an occurrence
    is a copy of. Opaque keys (unidentified, ambiguous, quarantined) derive from it, so one
    physical record attributed to several logical searches stays one paper, while distinct
    physical records without usable identifiers are never merged.
    """
    records = [(*r, *((), None)[len(r) - 4:]) if len(r) < 6 else tuple(r) for r in records]
    records = [(rid, ids, native, bad, contradictions or (), physical or rid)
               for rid, ids, native, bad, contradictions, physical in records]
    uf = _UnionFind()
    for _, ids, _, _, contradictions, _ in records:
        if contradictions:
            continue
        keys = [key(k, v) for k, v in ids.items()]
        for k in keys:
            uf.find(k)
        for a, b in zip(keys, keys[1:]):
            uf.union(a, b)
    components = defaultdict(lambda: defaultdict(set))
    for _, ids, _, _, contradictions, _ in records:
        if not contradictions:
            for k, v in ids.items():
                components[uf.find(key(k, v))][k].add(v)
    conflicting = {root for root, kinds in components.items() if any(len(vals) > 1 for vals in kinds.values())}

    record_to_paper, papers, index, invalid, quarantined = {}, {}, {}, [], []
    conflicts = [{"component": sorted(key(k, v) for k, vals in components[root].items() for v in vals),
                  "reason": "distinct identifiers of the same kind would be merged",
                  "resolution": "not merged; records keyed by native identifier or an opaque key; "
                                "shared identifiers are ambiguous and never resolve"}
                 for root in sorted(conflicting)]
    conflict_native, conflict_ids = set(), set()
    for record_id, ids, native_key, bad, contradictions, physical in records:
        if bad:
            invalid.append({"record_id": record_id, "invalid": list(bad)})
        if contradictions:
            pkey = _opaque("quarantined:", physical)
            paper = papers.setdefault(pkey, ResolvedPaper(pkey, status="quarantined"))
            quarantined.append({"record_id": record_id, "paper_key": pkey, "contradictions": list(contradictions)})
        elif not ids:
            pkey = _opaque("unidentified:", physical)
            paper = papers.setdefault(pkey, ResolvedPaper(pkey, status="unidentified"))
        else:
            own = {key(k, v) for k, v in ids.items()}
            root = uf.find(next(iter(own)))
            if root in conflicting:
                conflict_ids |= own
                if native_key in own:
                    pkey = native_key
                    conflict_native.add(pkey)
                else:
                    pkey = _opaque("ambiguous:", physical)
                paper = papers.setdefault(pkey, ResolvedPaper(pkey, status="conflict"))
            else:
                kinds = components[root]
                kind = next(k for k in KINDS if kinds.get(k))
                pkey = key(kind, next(iter(kinds[kind])))
                paper = papers.setdefault(pkey, ResolvedPaper(pkey))
                if len(kinds) > 1:
                    paper.merge_basis.update(kinds)
                for k in own:
                    index[k] = pkey
        for k, v in ids.items():
            paper.identifiers[k].add(v)
        paper.record_ids.append(record_id)
        record_to_paper[record_id] = pkey
    for pkey in conflict_native:
        index[pkey] = pkey  # a native ID inside a conflict still names exactly one record
    ambiguous = conflict_ids - conflict_native
    return Resolution(record_to_paper, papers, index, conflicts, invalid, ambiguous, quarantined)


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
