"""Identifier-only corpus acquisition. Raw response bytes live in a private content-addressed spool."""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
import re
import tempfile
import time
from urllib.parse import urlencode, urlsplit

from lxml import etree, html
import requests

EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest"
ARXIV_ID = r"(?:\d{4}\.\d{4,5}|[a-z][a-z.-]+/\d{7})v[1-9]\d*"
PUBLIC_LICENSE = re.compile(r"^https?://creativecommons\.org/(?:licenses/by(?:-sa)?/(?:[1-4]\.0|2\.5)|publicdomain/zero/1\.0)/?$", re.I)
MAX_BYTES = 32 * 1024 * 1024


def digest(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def identity(value) -> str:
    return digest(json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                             separators=(",", ":")).encode())


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, mode="w", encoding="utf8") as tmp:
        try:
            json.dump(value, tmp, ensure_ascii=False, sort_keys=True, allow_nan=False)
            tmp.write("\n")
        except BaseException:
            tmp.close()
            Path(tmp.name).unlink(missing_ok=True)
            raise
    os.replace(tmp.name, path)


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def xml_tree(raw: bytes):
    parser = etree.XMLParser(resolve_entities=False, load_dtd=False, no_network=True)
    root = etree.fromstring(raw, parser)
    if any(isinstance(n, etree._Entity) for n in root.iter()):
        raise ValueError("unresolved entity")
    return root


def as_text(node) -> str:
    return " ".join("".join(node.itertext()).split()) if node is not None else ""


def verify_article(raw: bytes, pmid: str, pmcid: str):
    root = xml_tree(raw)
    articles = [root] if root.tag == "article" else root.findall("article")
    if len(articles) != 1:
        raise ValueError("expected one primary JATS article")
    article = articles[0]
    meta = article.find("front/article-meta")
    if meta is None:
        raise ValueError("missing primary article metadata")
    ids = {n.get("pub-id-type"): as_text(n) for n in meta.findall("article-id")}
    if ids.get("pmid") != pmid or (ids.get("pmcid") or ids.get("pmc") or "").removeprefix("PMC") != pmcid[3:]:
        raise ValueError("JATS primary identity mismatch")
    return article


def raw_bytes(directory: Path, sha: str) -> bytes:
    if not re.fullmatch("[a-f0-9]{64}", sha):
        raise ValueError("invalid raw hash")
    raw = (directory / "raw" / sha).read_bytes()
    if digest(raw) != sha:
        raise ValueError("raw response hash mismatch")
    return raw


class Transport:
    """Bounded, sequential requests. No redirect follows or cookie/credential logging."""
    def __init__(self, directory: Path):
        self.directory = directory
        self.last = 0.0
        self.events = []

    def get(self, url: str, *, persist: bool = True) -> bytes:
        delay = 3.1 if "arxiv.org" in urlsplit(url).hostname else 0.4
        for attempt in (1, 2):
            time.sleep(max(0, self.last + delay - time.monotonic()))
            self.last = time.monotonic()
            event = {"method": "GET", "url": url, "attempt": attempt,
                     "at": datetime.now(timezone.utc).isoformat()}
            self.events.append(event)
            started = time.monotonic()
            try:
                with requests.get(url, stream=True, timeout=(6, 30), allow_redirects=False,
                                  headers={"User-Agent": "Scientific-RAG/1.0 (identifier-based research)"}) as res:
                    event["status"] = res.status_code
                    if res.status_code != 200:
                        # Respect upstream backoff. A later acquisition run can resume.
                        if res.status_code in (502, 503, 504) and not res.headers.get("Retry-After") and attempt == 1:
                            continue
                        raise ValueError(f"HTTP {res.status_code}")
                    buf = bytearray()
                    for part in res.iter_content(65536):
                        if len(buf) + len(part) > MAX_BYTES or time.monotonic() - started > 60:
                            raise ValueError("acquisition limit")
                        buf.extend(part)
                    raw = bytes(buf)
                    event.update(bytes=len(raw), sha256=digest(raw), media_type=res.headers.get("Content-Type"))
                    if persist:
                        self.save(raw)
                    return raw
            except (requests.ConnectionError, requests.Timeout) as exc:
                event["error"] = type(exc).__name__
                if attempt == 2:
                    raise ValueError("transport unavailable") from exc
            finally:
                event["elapsed_s"] = round(time.monotonic() - started, 4)

    def save(self, raw: bytes):
        directory = self.directory / "raw"
        directory.mkdir(parents=True, exist_ok=True)
        sha = digest(raw)
        with tempfile.NamedTemporaryFile(dir=directory, delete=False) as tmp:
            tmp.write(raw)
        os.replace(tmp.name, directory / sha)
        return sha


def pubmed(identifier, transport, row):
    field = "EXT_ID" if identifier.startswith("PMID:") else "PMCID"
    key = identifier.split(":", 1)[1]
    query = urlencode({"query": f"{field}:{key} AND SRC:MED", "resultType": "core", "format": "json"})
    raw = transport.get(f"{EPMC}/search?{query}")
    results = json.loads(raw)["resultList"]["result"]
    if len(results) != 1:
        raise ValueError("unknown or ambiguous publication")
    paper = results[0]
    pmid, pmcid = paper.get("id"), paper.get("pmcid")
    if paper.get("source") != "MED" or key != (pmid if field == "EXT_ID" else pmcid):
        raise ValueError("metadata identity mismatch")
    row.update(pmid=pmid, pmcid=pmcid, title=paper["title"], doi=paper.get("doi"),
               year=paper.get("pubYear"), license=paper.get("license"), metadata_sha256=digest(raw),
               version=paper.get("versionNumber"), status="metadata_only")
    if paper.get("abstractText"):
        row["status"] = "abstract_only"
    if not pmcid or paper.get("isOpenAccess") != "Y" or (paper.get("license") or "").lower() not in {
        "cc by", "cc by-sa", "cc0"
    }:
        raise ValueError("no verified reusable full text in metadata")
    full = transport.get(f"{EPMC}/{pmcid}/fullTextXML", persist=False)
    article = verify_article(full, pmid, pmcid)
    licenses = article.xpath('front/article-meta/permissions/license/@*[local-name()="href"]'
                             '|front/article-meta/permissions/license//ext-link/@*[local-name()="href"]'
                             '|front/article-meta/permissions/license//license_ref/text()'
                             '|front/article-meta/permissions/license//*[local-name()="license_ref"]/text()')
    license_url = next((x for x in licenses if PUBLIC_LICENSE.fullmatch(x.strip())), None)
    statement = as_text(article.find("front/article-meta/permissions/license"))
    explicit_by = (paper["license"].lower() == "cc by" and
                   "terms of the Creative Commons Attribution License, which permits unrestricted use" in statement)
    if not license_url and not explicit_by:
        raise ValueError("unconfirmed article license")
    if not as_text(article.find("body")):
        raise ValueError("JATS body unavailable")
    row.update(full_sha256=transport.save(full), format="jats", status="full_text",
               license_url=license_url, license_statement=statement,
               version=as_text(article.find("front/article-meta/article-version")) or row["version"])


def arxiv(identifier, transport, row):
    key = identifier[6:]
    landing = transport.get(f"https://arxiv.org/abs/{key}")
    tree = html.fromstring(landing)
    version_ids = tree.xpath('//meta[@name="citation_arxiv_id"]/@content')
    history = tree.xpath('//*[contains(concat(" ",normalize-space(@class)," ")," submission-history ")]')
    version = key.rsplit("v", 1)[1]
    # A base ID alone does not authenticate the requested revision.
    citation_pdf = tree.xpath('//meta[@name="citation_pdf_url"]/@content')
    actual_base = key.rsplit("v", 1)[0]
    if (not version_ids or version_ids[0] not in {key, actual_base}
            or not (version_ids[0] == key or any(urlsplit(u).path == "/pdf/" + key for u in citation_pdf)
                    or (history and f"[v{version}]" in as_text(history[0])
                        and any(key in as_text(n) for n in tree.xpath('//h1|//div[@class="subheader"]|//title'))))):
        raise ValueError("arXiv version identity mismatch")
    title = tree.xpath('//meta[@name="citation_title"]/@content')
    summary = tree.xpath('//blockquote[contains(@class,"abstract")]')
    rights = tree.xpath('//*[contains(@class,"abs-license")]//a/@href')
    row.update(title=title[0] if title else "", version=key, metadata_sha256=digest(landing),
               license=rights[0] if rights else None, status="abstract_only" if summary else "metadata_only")
    if not any(PUBLIC_LICENSE.fullmatch(u) for u in rights):
        raise ValueError("no verified reusable arXiv full-text license")
    for fmt in ("html", "pdf"):
        try:
            data = transport.get(f"https://arxiv.org/{fmt}/{key}", persist=False)
            if fmt == "html":
                parsed = html.fromstring(data)
                if not parsed.xpath("//article") or not parsed.xpath('//article//*[contains(@class,"ltx_para") or self::p]'):
                    raise ValueError("missing structured article")
                # arXiv HTML title or content can include mathematical markup.
                check_title(as_text(parsed.find(".//title")), row["title"])
            else:
                import pymupdf
                with pymupdf.open(stream=data, filetype="pdf") as pdf:
                    if not len(pdf) or key not in re.sub(r"\s+", "", pdf[0].get_text()):
                        raise ValueError("PDF version stamp unavailable")
            row.update(format=fmt, full_sha256=transport.save(data), status="full_text")
            return
        except (ValueError, RuntimeError, etree.ParserError) as exc:
            row.setdefault("fallbacks", []).append({"format": fmt, "reason": str(exc)[:140]})
    raise ValueError("no verified HTML or PDF")


def check_title(actual, expected):
    def words(s):
        return re.findall(r"[^\W_]+", s.casefold())
    if not words(expected) or words(actual) != words(expected):
        raise ValueError("document title mismatch")


def acquire(ids: list[str], directory: Path):
    if not ids or len(set(ids)) != len(ids):
        raise ValueError("empty or duplicate corpus identifiers")
    for key in ids:
        if not re.fullmatch(r"PMID:[1-9]\d*|PMCID:PMC[1-9]\d*|arxiv:" + ARXIV_ID, key):
            raise ValueError("expected PMID, PMCID or versioned arXiv identifier")
    transport = Transport(directory)
    papers = []
    for key in sorted(ids):
        row = {"paper_id": key, "status": "failed"}
        start = len(transport.events)
        try:
            (arxiv if key.startswith("arxiv:") else pubmed)(key, transport, row)
        except (ValueError, KeyError, etree.LxmlError) as exc:
            row["failure"] = str(exc)[:160]
        row["requests"] = transport.events[start:]
        papers.append(row)
    aliases = [r["pmid"] for r in papers if r.get("pmid")]
    if len(aliases) != len(set(aliases)):
        raise ValueError("multiple input identifiers resolve to one publication")
    corpus = {"schema": "scientific-rag/acquisition-v1", "papers": papers}
    corpus["manifest_sha256"] = identity(corpus)
    write_json(directory / "manifests" / (corpus["manifest_sha256"] + ".json"), corpus)
    return corpus
