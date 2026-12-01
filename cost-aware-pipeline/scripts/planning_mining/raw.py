"""Bounded metadata-only experiment. Never import a model client for network I/O."""
import argparse
import hashlib
import json
import time
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from xml.etree import ElementTree as ET

import requests
from scientific_rag.domain import QueryPlan
from scientific_rag.legacy_pipeline import MinerService
from scientific_rag.query_quality import build_arxiv_query, build_pubmed_query, extract_anchors, query_is_valid

EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
ARXIV = "https://export.arxiv.org/api/query"
ATOM = "{http://www.w3.org/2005/Atom}"
OPEN = "{http://a9.com/-/spec/opensearch/1.1/}"
CLINICAL = '("Clinical Trial"[pt] OR "Randomized Controlled Trial"[pt] OR "Observational Study"[pt] OR "Clinical Study"[pt] OR "Systematic Review"[pt] OR "Meta-Analysis"[pt])'


def digest(value):
    return hashlib.sha256(value).hexdigest()


def append(path, data):
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(data, ensure_ascii=False) + "\n")


def value(node, path):
    child = node.find(path)
    return "" if child is None else "".join(child.itertext()).strip()


def pubmed_records(body, ids):
    root = ET.fromstring(body)
    if root.tag != "PubmedArticleSet":
        raise ValueError("unexpected PubMed fetch response")
    records = {}
    for item in root:
        pmid = value(item, ".//PMID")
        if not pmid:
            raise ValueError("unidentified PubMed record")
        article = item.find(".//Article")
        book = article is None
        if book:
            article = item.find("BookDocument")
        if article is None:
            continue
        authors = [" ".join(filter(None, (value(a, "ForeName"), value(a, "LastName"))))
                   or value(a, "CollectiveName") for a in article.findall("AuthorList/Author")]
        abstract = " ".join("".join(p.itertext()) for p in article.findall("Abstract/AbstractText"))
        date = article.find("Book/PubDate" if book else "Journal/JournalIssue/PubDate")
        records[pmid] = dict(id=pmid, title=value(article, "ArticleTitle"), authors=authors, abstract=abstract,
                             date=" ".join(date.itertext()).strip() if date is not None else None,
                             doi=value(item, ".//ArticleId[@IdType='doi']"), url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
                             types=["Book chapter"] if book else [p.text for p in article.findall("PublicationTypeList/PublicationType")])
    return [dict(records[i], rank=n) if i in records else dict(id=i, rank=n, loss="missing_or_unsupported_efetch_record")
            for n, i in enumerate(ids, 1)]


def arxiv_records(body):
    root = ET.fromstring(body)
    total = root.findtext(OPEN + "totalResults")
    entries = root.findall(ATOM + "entry")
    if any(value(e, ATOM + "title").lower() == "error" for e in entries):
        raise ValueError("arXiv returned an error entry")
    if root.tag != ATOM + "feed" or total is None:
        raise ValueError("unexpected arXiv feed")
    records = []
    for rank, e in enumerate(entries, 1):
        url = value(e, ATOM + "id")
        if "/abs/" not in url:
            records.append(dict(rank=rank, id=None, loss="missing_arxiv_id"))
            continue
        records.append(dict(id=url.split("/abs/", 1)[1], rank=rank, title=value(e, ATOM + "title"), url=url,
                            authors=[value(a, ATOM + "name") for a in e.findall(ATOM + "author")],
                            abstract=value(e, ATOM + "summary"), date=value(e, ATOM + "published"),
                            doi=value(e, "{http://arxiv.org/schemas/atom}doi"),
                            types=[c.get("term") for c in e.findall(ATOM + "category")]))
    return int(total), records


class RawRun:
    def __init__(self, directory):
        self.directory = directory
        directory.mkdir(parents=True, exist_ok=False)
        self.run_id = str(uuid.uuid4())
        self.last = defaultdict(float)
        self.cache = {}
        self.failures = defaultdict(int)
        self.cooldown = set()
        self.session = requests.Session()
        self.session.headers["User-Agent"] = "Scientific-RAG-mining-study/1 (+https://github.com/shay-dan/scientific-rag)"

    def request(self, row, endpoint, params):
        source = row["source"]
        wait = 3.2 if source == "arxiv" else 0.5
        for attempt in (1, 2):
            time.sleep(max(0, self.last[source] + wait - time.monotonic()))
            start = self.last[source] = time.monotonic()
            log = dict(run_id=self.run_id, search_id=row["search_id"], source=source, endpoint=endpoint, params=params,
                       timestamp=datetime.now(timezone.utc).isoformat(), attempt=attempt, status=None)
            try:
                resp = self.session.get(endpoint, params=params, timeout=(5, 20), allow_redirects=False)
                filename = digest(resp.content) + ".body"
                (self.directory / filename).write_bytes(resp.content)
                log.update(status=resp.status_code, body=filename, headers={k: v for k, v in resp.headers.items()
                           if k.lower() in {"retry-after", "content-type", "date", "x-ratelimit-remaining"}})
                if resp.status_code in {429, 502, 503, 504}:
                    header = resp.headers.get("Retry-After", "4")
                    try:
                        delay = int(header) if header.isdigit() else (
                            parsedate_to_datetime(header) - datetime.now(timezone.utc)).total_seconds()
                    except (ValueError, TypeError, OverflowError):
                        delay = 4
                    if delay > 20:
                        self.cooldown.add(source)
                    else:
                        self.last[source] = time.monotonic() + max(0, delay)
                    if attempt == 1 and source not in self.cooldown:
                        continue
                if resp.status_code != 200:
                    raise ValueError(f"http_{resp.status_code}")
                return resp.content
            except requests.RequestException as exc:
                log["error"] = type(exc).__name__
                raise
            finally:
                log["seconds"] = round(time.monotonic() - start, 4)
                append(self.directory / "requests.jsonl", log)

    def retrieve(self, row):
        source, term, k = row["source"], row["expression"], row["limit"]
        key = (source, term, k)
        if key in self.cache:
            return dict(self.cache[key], cache="hit")
        result = dict(cache="miss", total=None, records=[], warnings=None, translation=None, raw_ids=None)
        if self.failures[source] >= 3 or source in self.cooldown:
            return dict(result, error="source_circuit_open", cache="not_submitted")
        try:
            if source == "pubmed":
                body = self.request(row, EUTILS + "esearch.fcgi", dict(db="pubmed", term=term, retmax=k,
                                    sort="relevance", retmode="json", tool="scientific_rag"))
                data = json.loads(body)["esearchresult"]
                if data.get("ERROR") or "idlist" not in data:
                    raise ValueError("invalid_esearch")
                ids = data["idlist"]
                result.update(total=int(data["count"]), raw_ids=ids, translation=data.get("querytranslation"),
                              warnings={key: data[key] for key in ("warninglist", "errorlist") if key in data})
                if ids:
                    data = self.request(row, EUTILS + "efetch.fcgi", dict(db="pubmed", id=",".join(ids), retmode="xml"))
                    result["records"] = pubmed_records(data, ids)
            else:
                body = self.request(row, ARXIV, dict(search_query=term, start=0, max_results=k,
                                    sortBy="relevance", sortOrder="descending"))
                result["total"], result["records"] = arxiv_records(body)
                result["raw_ids"] = [d["id"] for d in result["records"]]
        except (requests.RequestException, ET.ParseError, ValueError, KeyError) as exc:
            result["error"] = str(exc) if type(exc) is ValueError and str(exc).startswith("http_") else type(exc).__name__
            if result["raw_ids"]:
                result["records"] = [dict(rank=n, id=i, loss="fetch_failed") for n, i in enumerate(result["raw_ids"], 1)]
            self.failures[source] += 1
        else:
            self.failures[source] = 0
            self.cache[key] = dict(result, original_search_id=row["search_id"])
        return result


def compile_arm(arm, question, step, entities):
    source = step.external_sources[0]
    anchors = extract_anchors(question, step.query, entity_hints=entities)
    if arm in {"precise", "broad", "relaxed"}:
        builder = build_pubmed_query if source == "pubmed" else build_arxiv_query
        term = builder(anchors, broad=arm != "precise", relaxed=arm == "relaxed")
        clinical = source == "pubmed" and arm == "precise" and MinerService._requires_direct_clinical_evidence(question)
        if clinical:
            term += " AND " + CLINICAL
        return term, dict(anchors=anchors.as_dict(), clinical_filter=clinical, anchor_check=query_is_valid(term, anchors))
    from scientific_rag.local_search import formulate
    result = formulate(step.query, source, question, entities)
    return result[arm], result


def run(args):
    experiment = RawRun(args.output)
    for arm in args.arms:
        for fixture in json.loads(args.fixtures.read_text(encoding="utf-8-sig")):
            plan = QueryPlan.model_validate(fixture["response"])
            for index, step in enumerate(plan.plan):
                term, constraints = compile_arm(arm, fixture["question"], step, plan.entities)
                k, extra = divmod(20, len(plan.plan))
                row = dict(run_id=experiment.run_id, question_id=fixture["id"], subquery=index + 1, arm=arm,
                           search_id=f"{fixture['id']}.{index+1}.{arm}", source=step.external_sources[0], expression=term,
                           limit=k + int(index < extra), constraints=constraints)
                start = time.monotonic()
                result = experiment.retrieve(row)
                append(args.output / "results.jsonl", dict(**row, **result, seconds=round(time.monotonic()-start, 3)))
    experiment.session.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("fixtures", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("arms", nargs="+", choices=("precise", "broad", "relaxed", "minimal", "scoped"))
    run(parser.parse_args())
