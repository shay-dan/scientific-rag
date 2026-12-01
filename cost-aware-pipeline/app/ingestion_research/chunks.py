"""Coverage arms, frozen research tokenizer and source-preserving chunk projections."""
from __future__ import annotations

from itertools import groupby
import re

from langchain_text_splitters import RecursiveCharacterTextSplitter
from app.pgvector_retrieval import CHILD_CHUNK_SIZE, CHILD_CHUNK_OVERLAP, PARENT_CHUNK_SIZE, PARENT_CHUNK_OVERLAP
from .sources import identity

TOKEN = re.compile(r"\w+|[^\w\s]", re.UNICODE)
TOKENIZER = "unicode-word-or-punctuation/v1"
CHUNK_VERSION = "source-spans/v1"


def tokens(value):
    return len(TOKEN.findall(value))


def fragment(text, spans):
    return {"text": text, "spans": spans}


def block_fragment(b):
    return fragment(b["text"], [{"at": 0, "end": len(b["text"]), "offset": 0,
                                 "source": b["source"], "path": b["path"], "hierarchy": b["hierarchy"]}])


def join(parts, sep="\n\n"):
    values, spans = [], []
    at = 0
    for part in parts:
        if values:
            at += len(sep)
        values.append(part["text"])
        spans.extend({**s, "at": s["at"] + at, "end": s["end"] + at} for s in part["spans"])
        at += len(part["text"])
    return fragment(sep.join(values), spans)


def cut(part, a, b):
    if not 0 <= a <= b <= len(part["text"]):
        raise ValueError("invalid fragment offsets")
    spans = []
    for s in part["spans"]:
        lo, hi = max(a, s["at"]), min(b, s["end"])
        if hi > lo:
            spans.append({**s, "at": lo-a, "end": hi-a, "offset": s["offset"]+lo-s["at"]})
    return fragment(part["text"][a:b], spans)


def legacy_parts(paper):
    lookup = {b["path"]: b for b in paper["blocks"] if b["kind"] != "abstract"}
    for section in paper["legacy_sections"]:
        words = []
        for path in section["paragraph_paths"]:
            if path not in lookup:
                continue
            part = block_fragment(lookup[path])
            for match in re.finditer(r"\S+", part["text"]):
                words.append(cut(part, *match.span()))
        grouped = join(words, " ")
        text = section["text"]
        if grouped["text"].startswith(text):
            yield cut(grouped, 0, len(text))
        else:
            # Production flattening can include nested captions and markup. Keep exact
            # control text and withhold unverified coordinate mappings on mismatched spans.
            yield fragment(text, [])


def coverage(paper, arm):
    if arm not in {"F0", "F1", "F2", "F3"}:
        raise ValueError("unknown coverage")
    blocks = paper["blocks"]
    result = [block_fragment(b) for b in blocks if b["kind"] == "abstract"]
    if arm == "F0":
        return result + list(legacy_parts(paper))
    if arm == "F1":
        return result
    for _, group in groupby((b for b in blocks if b["kind"] not in {"abstract", "body_abstract"}
                            and (arm == "F3" or (b["kind"] != "caption" and not b["kind"].startswith("table_")))),
                            key=lambda b: b["section"]):
        result.append(join(block_fragment(b) for b in group))
    return result


def split(part, size, overlap=0, *, character=False):
    splitter = RecursiveCharacterTextSplitter(chunk_size=size, chunk_overlap=overlap, add_start_index=True,
                                             length_function=len if character else tokens)
    for document in splitter.create_documents([part["text"]]):
        start = document.metadata["start_index"]
        end = start + len(document.page_content)
        if start < 0 or part["text"][start:end] != document.page_content:
            raise ValueError("cannot establish splitter offsets")
        yield cut(part, start, end)


def windows(part, size):
    offsets = [m.start() for m in TOKEN.finditer(part["text"])]
    for i in range(0, len(offsets), size):
        stop = offsets[i+size] if i + size < len(offsets) else len(part["text"])
        yield cut(part, 0 if i == 0 else offsets[i], stop)


def chunk(paper, fulltext, strategy):
    segments = coverage(paper, fulltext)
    parents, children = [], []
    if strategy == "C0":
        groups = (p for seg in segments for p in split(seg, PARENT_CHUNK_SIZE, PARENT_CHUNK_OVERLAP, character=True))
        def children_of(p):
            return split(p, CHILD_CHUNK_SIZE, CHILD_CHUNK_OVERLAP, character=True)
    elif strategy in {"C1", "C2"}:
        groups = windows(join(segments), 256 if strategy == "C1" else 512)
        def children_of(p):
            return [p]
    elif strategy in {"C3", "C4", "C5", "C6"}:
        size = 256 if strategy in {"C3", "C5"} else 512
        streams = segments if strategy in {"C5", "C6"} else [join(segments)]
        groups = (p for seg in streams for p in split(seg, size * 4))
        def children_of(p):
            return split(p, size)
    elif strategy == "C7":
        units = []
        for seg in segments:
            for match in re.finditer(r".+?(?:[.!?](?=\s)|\n\n|\Z)", seg["text"], re.S):
                if match.group().strip():
                    units.append(cut(seg, *match.span()))
        for i, unit in enumerate(units):
            parent = join(units[max(0, i-1):i+2])
            pid = identity([paper["paper_id"], fulltext, strategy, i, parent])
            parents.append({**parent, "id": pid, "paper_id": paper["paper_id"]})
            children.append({**unit, "id": identity([pid, i, unit]), "parent_id": pid, "paper_id": paper["paper_id"]})
        return parents, children
    else:
        raise ValueError("unknown chunk strategy")
    for ordinal, parent in enumerate(groups):
        pid = identity([paper["paper_id"], fulltext, strategy, ordinal, parent])
        parents.append({**parent, "id": pid, "paper_id": paper["paper_id"]})
        for i, child in enumerate(children_of(parent)):
            children.append({**child, "id": identity([pid, i, child]), "parent_id": pid, "paper_id": paper["paper_id"]})
    return parents, children


def embedding_input(arm, child, paper, parent):
    if arm == "E0":
        return child["text"]
    if arm not in {"E1", "E2", "E3", "E4", "E5"}:
        raise ValueError("unknown embedding representation")
    title = (paper["title"] if arm != "E1" else "") or "none"
    context = []
    if arm in {"E3", "E4", "E5"}:
        paths = dict.fromkeys(" > ".join(s["hierarchy"]) for s in child["spans"] if s["hierarchy"])
        if paths:
            context.append("Sections: " + " / ".join(paths))
    if arm in {"E4", "E5"}:
        context.extend(f"{key}: {paper[key]}" for key in ("doi", "year", "version") if paper.get(key))
    if arm == "E5":
        prefix = next(windows(parent, 128), None)
        if prefix:
            context.append("Parent excerpt: " + prefix["text"].strip())
    context.append(child["text"])
    return f"title: {title} | text: " + "\n".join(context)
