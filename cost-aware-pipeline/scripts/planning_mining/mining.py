"""Private diagnostic runner for frozen inputs. No live model transport."""
import argparse
import asyncio
from collections import Counter, defaultdict, deque
from contextlib import ExitStack, redirect_stdout
from contextvars import ContextVar
from datetime import datetime, timezone
from email.message import Message
from importlib.metadata import distributions
from io import BytesIO
import json
import os
from pathlib import Path
import platform
import time
from urllib.error import HTTPError
from urllib.parse import parse_qsl, urlsplit
from urllib.response import addinfourl
import uuid
from unittest.mock import patch

from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda
import requests

from scientific_rag import legacy_pipeline as p
from scientific_rag.llm_gateway import model_for, provider_order
from .raw import append, digest

scope = ContextVar("mining_search", default=None)
SAFE_PARAMS = {"db", "dbfrom", "id", "id_list", "term", "search_query", "retmax", "retstart", "retmode",
               "rettype", "sort", "sortBy", "sortOrder", "start", "max_results", "linkname", "tool"}


def public_request(url, body=None):
    parts = urlsplit(url)
    if parts.hostname not in {"eutils.ncbi.nlm.nih.gov", "export.arxiv.org"}:
        raise ValueError("unexpected study endpoint")
    params = parse_qsl(parts.query, keep_blank_values=True)
    if body:
        params.extend(parse_qsl(body.decode() if isinstance(body, bytes) else body, keep_blank_values=True))
    return parts.hostname + parts.path, [(k, v) for k, v in params if k in SAFE_PARAMS]


def snapshot(docs):
    return [dict(metadata=d.metadata, content=d.page_content, sha256=digest(d.page_content.encode())) for d in docs]


class Study:
    def __init__(self, output, replay=None):
        self.output = output
        output.mkdir(parents=True, exist_ok=False)
        self.run_id = str(uuid.uuid4())
        self.fixture = None
        self.replay = replay
        self.pages = defaultdict(deque)
        self.screen_inputs = {}
        if replay:
            for line in (replay / "events.jsonl").read_text().splitlines():
                event = json.loads(line)
                if event["event"] == "http":
                    self.pages[event["key"]].append(event)

    def event(self, kind, **fields):
        row = dict(run_id=self.run_id, question_id=self.fixture["id"], search=scope.get(),
                   utc=datetime.now(timezone.utc).isoformat(), event=kind, **fields)
        # The inspectors include the original question. Suppress every occurrence,
        # including embedded copies in nested structures, at the serialization boundary.
        def clean(value):
            if isinstance(value, dict):
                return {k: clean(v) for k, v in value.items() if k not in {"anchor_query", "original_query"}}
            if isinstance(value, list):
                return [clean(v) for v in value]
            if isinstance(value, str):
                return value.replace(self.fixture["question"], "[question withheld]")
            return value
        append(self.output / "events.jsonl", clean(row))

    def exchange(self, url, data, live):
        endpoint, params = public_request(url, data)
        key = json.dumps([self.fixture["id"], scope.get(), endpoint, sorted(params)])
        start = time.monotonic()
        header_map = {}
        status = None
        bodyfile = None
        error = None
        try:
            if self.replay:
                if not self.pages[key]:
                    raise LookupError("uncaptured request")
                recorded = self.pages[key].popleft()
                if not recorded["bodyfile"]:
                    raise OSError(recorded["error"])
                status, header_map = recorded["status"], recorded["headers"]
                body = (self.replay / recorded["bodyfile"]).read_bytes()
            else:
                status, headers, body = live()
                header_map = {k: v for k, v in headers.items() if k.lower() in {"date", "content-type", "retry-after"}}
            bodyfile = digest(body) + ".body"
            (self.output / bodyfile).write_bytes(body)
            return status, header_map, body
        except Exception as exc:
            error = type(exc).__name__
            raise
        finally:
            self.event("http", key=key, endpoint=endpoint, params=params, status=status, headers=header_map,
                       bodyfile=bodyfile, error=error, seconds=time.monotonic()-start,
                       transport="replay" if self.replay else "live")

    def instrument(self, stack):
        entrez_open = p._entrez_urlopen
        session_send = requests.adapters.HTTPAdapter.send

        def entrez(request, **kwargs):
            def live():
                try:
                    response = entrez_open(request, **kwargs)
                except HTTPError as exc:
                    response = exc
                with response:
                    return response.code, response.headers, response.read()
            status, headers, body = self.exchange(request.full_url, request.data, live)
            message = Message()
            for k, v in headers.items():
                message[k] = v
            if status >= 400:
                raise HTTPError(request.full_url, status, "source error", message, BytesIO(body))
            return addinfourl(BytesIO(body), message, request.full_url, status)

        def send(adapter, request, **kwargs):
            def live():
                with session_send(adapter, request, **kwargs) as response:
                    return response.status_code, response.headers, response.content
            status, headers, body = self.exchange(request.url, request.body, live)
            response = requests.Response()
            response.status_code, response.url, response.request = status, request.url, request
            response.headers.update(headers)
            response._content = body
            return response

        stack.enter_context(patch.object(p, "_entrez_urlopen", entrez))
        stack.enter_context(patch.object(requests.adapters.HTTPAdapter, "send", send))
        stack.enter_context(patch.object(p, "ainvoke_structured", self.screen_response))
        stack.enter_context(patch.object(p, "ainvoke_with_fallback", self.chat))
        mine = p.MinerService.mine

        async def mine_step(query, source, *args, **kwargs):
            index = next(i for i, s in enumerate(self.fixture["response"]["plan"], 1) if s["query"] == query)
            token = scope.set(f"{self.fixture['id']}.{index}.{source}")
            try:
                docs = await mine(query, source, *args, **kwargs)
                self.event("mine_return", documents=snapshot(docs), inspector=kwargs["diagnostics"])
                return docs
            finally:
                scope.reset(token)
        stack.enter_context(patch.object(p.MinerService, "mine", mine_step))
        for name in ("mine_pubmed", "mine_arxiv"):
            def fetch(*args, _fn=getattr(p.MinerService, name), **kwargs):
                docs = _fn(*args, **kwargs)
                by_paper = defaultdict(list)
                for doc in docs:
                    by_paper[doc.metadata["doc_id"]].append(doc)
                blocks = {}
                for identifier, chunks in by_paper.items():
                    chosen = next((d for d in chunks if d.metadata["type"] == "abstract"), chunks[0])
                    content = chosen.page_content.strip() if chosen.metadata["source"] == "arxiv" else chosen.page_content
                    limit = 5000 if chosen.metadata["type"] == "abstract" else 2500
                    blocks[identifier] = p.render_untrusted("PAPER", content[:limit], attributes={
                        "source": chosen.metadata["source"], "title": str(chosen.metadata["title"])[:600]})
                self.screen_inputs[scope.get()] = blocks
                self.event("before_screen", documents=snapshot(docs), inspector=kwargs["diagnostics"])
                return docs
            stack.enter_context(patch.object(p.MinerService, name, staticmethod(fetch)))

    async def chat(self, role, temperature, build, payload):
        start = time.monotonic()
        mock = (self.fixture["response"] if role == "orchestrator" else
                dict(relevance_score=1.0, should_skip=False, critique="Fixture keeps all frozen search directions."))
        def reply(prompt):
            self.event("model_input", role=role, input_fields=sorted(payload),
                       sub_query=payload.get("sub_query"), siblings=payload.get("siblings"),
                       prompt_sha256=digest(prompt.to_string().encode()), raw_response=json.dumps(mock),
                       origin="fixture", provider_used=None, provider_metadata=None, tokens=None, finish_reason=None)
            return AIMessage(content=json.dumps(mock))
        result = await build(RunnableLambda(reply)).ainvoke(payload)
        self.event("model_parsed", role=role, input_query=payload.get("sub_query"), parsed=result,
                   seconds=time.monotonic()-start)
        return result

    async def screen_response(self, role, temperature, prompt, schema):
        start = time.monotonic()
        fields = dict(decision="uncertain", confidence=0.5, reason="Simulated screening for mining-path accounting.")
        if schema is p.PubMedRelevanceAssessment:
            fields.update(intervention_match="unclear", population_match="unclear", evidence_role="background")
        result = schema.model_validate(fields)
        identifiers = [identifier for identifier, block in self.screen_inputs[scope.get()].items() if block in prompt]
        self.event("screen_response", matching_document_ids=identifiers, prompt_sha256=digest(prompt.encode()),
                   schema=schema.__name__, response=fields,
                   origin="mock", provider_used=None, seconds=time.monotonic()-start)
        return result

    async def run_question(self, fixture):
        self.fixture = fixture
        start = time.monotonic()
        orchestrator = p.Orchestrator(None, None, planner_variant="ponytail_v3", query_strategy="scoped",
                                      max_plan_steps=4, papers_per_source=2)
        question = fixture["question"]
        plan = await orchestrator.generate_plan(question)
        self.event("plan", schema=p.QueryPlan.model_json_schema(),
                   before_truncation=p.QueryPlan.model_validate(fixture["response"]).model_dump(),
                   after_truncation=plan.model_dump(), empty=not plan.plan)
        filtered, reviews = await orchestrator.filter_plan(question, plan)
        self.event("gate", before=plan.model_dump(), after=filtered.model_dump(), reviews=reviews)
        before = filtered.model_dump()
        routed = orchestrator.enforce_source_policy(filtered, question)
        self.event("source_policy", before=before, after=routed.model_dump())
        docs, chunks, sources, pubmed, arxiv = await orchestrator.run_mining_operation(
            routed, anchor_query=question, allow_source_cache=False)
        attempts = [a for t in pubmed + arxiv for a in t["attempts"]]
        candidates = [c for a in attempts for c in a.get("candidates", [])]
        ids = [d.metadata["doc_id"] for d in docs]
        returned = sum(a.get("returned_count", 0) for a in attempts)
        counts = dict(returned_paper_occurrences=returned, candidate_rows=len(candidates),
                      screened=sum(a.get("screened_count", 0) for a in attempts),
                      decisions=dict(Counter(c["decision"] for c in candidates)), final_chunks=chunks,
                      unique_final_papers=len(set(ids)), chunks_per_paper=dict(Counter(ids)))
        self.event("finished_mining", inventory=snapshot(docs), sources=sources, counts=counts,
                   seconds=time.monotonic()-start, actual_provider_calls=0, provider_cost_usd=0,
                   recorded_candidates_reconcile=returned == len(candidates))
        if returned != len(candidates) or chunks != len(docs):
            raise ValueError("mining count reconciliation failed")


async def main(args):
    study = Study(args.output, args.replay)
    config = dict(planner="ponytail_v3", strategy="scoped", max_plan_steps=4, papers_per_source=2,
                  configured_provider=provider_order("orchestrator"), configured_model=model_for("groq", "orchestrator"),
                  provider_transport="mock", retrieval="replay" if args.replay else "live", source_cache_read=False)
    if config["configured_provider"] != ("groq",) or config["configured_model"] != "openai/gpt-oss-120b":
        raise ValueError("incorrect controlled planner route")
    env = dict(config=config, config_hash=digest(json.dumps(config, sort_keys=True).encode()),
               run_id=study.run_id, prompt_hash=digest(p.PONYTAIL_V3.encode()),
               fixture_hash=digest(args.fixtures.read_bytes()), python=platform.python_version(),
               dependencies={d.metadata["Name"]:d.version for d in distributions()},
               experiment_id="planning-mining-2026-12-01", baseline=os.environ["STUDY_BASE"],
               branch="research/planning-mining-v3", random_seed=None)
    (args.output / "environment.json").write_text(json.dumps(env, indent=2))
    with ExitStack() as stack:
        study.instrument(stack)
        stack.enter_context(redirect_stdout(stack.enter_context(open(os.devnull, "w"))))
        for item in json.loads(args.fixtures.read_text(encoding="utf-8-sig")):
            await study.run_question(item)
    if any(study.pages.values()):
        raise ValueError("replay did not consume all captured requests")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("fixtures", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--replay", type=Path)
    with patch.dict(os.environ, LLM_PROVIDER_ORDER_ORCHESTRATOR="groq", GROQ_MODEL_ORCHESTRATOR="openai/gpt-oss-120b",
                    ARXIV_DISTRIBUTED_COORDINATION_ENABLED="false"):
        asyncio.run(main(parser.parse_args()))
