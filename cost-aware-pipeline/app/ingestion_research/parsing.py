"""Parse immutable source bytes in reading order. Offsets are Unicode code points."""
from __future__ import annotations

from collections import defaultdict
import json
import re

from lxml import etree, html
from .sources import as_text, raw_bytes, verify_article

PARSER_VERSION = "structure-v1"


def local(node):
    return etree.QName(node).localname if isinstance(node.tag, str) else "comment"


class Reader:
    def __init__(self, record):
        self.record = record
        self.blocks = []
        self.discarded = []
        self.sections = []
        self.sha = None

    def locator(self, node):
        return node.getroottree().getpath(node)

    def skip(self, node, reason):
        self.discarded.append({"source": self.sha, "path": self.locator(node), "reason": reason})

    def block(self, node, kind, hierarchy, *, section="", details=None):
        pieces = []
        offset = 0
        parts = []
        def append(value, child, field):
            nonlocal offset
            if value:
                pieces.append(value)
                parts.append({"start": offset, "end": offset + len(value),
                              "path": self.locator(child), "field": field})
                offset += len(value)

        def visit(el):
            if local(el) in {"script", "style", "comment", "graphic", "inline-graphic"}:
                self.skip(el, "non-text")
                return
            if local(el) in {"math", "inline-formula", "disp-formula"}:
                alternatives = el.xpath('.//*[local-name()="annotation" and @encoding="application/x-tex"]|.//tex-math')
                if alternatives:
                    chosen = alternatives[0]
                    append(chosen.text, chosen, "text")
                    self.skip(el, "alternate formula encodings in raw source")
                    return
                if el.get("alttext"):
                    append(el.get("alttext"), el, "@alttext")
                    return
            append(el.text, el, "text")
            for child in el:
                visit(child)
                append(child.tail, child, "tail")
        visit(node)
        value = "".join(pieces)
        if not value.strip():
            self.skip(node, "no readable text")
            return
        row = {"source": self.sha, "path": self.locator(node), "kind": kind, "hierarchy": list(hierarchy),
               "section": section, "text": value, "parts": parts}
        if details:
            row["details"] = details
        self.blocks.append(row)

    def walk(self, node, hierarchy=(), section="", mode=None):
        tag = local(node)
        classes = (node.get("class") or "").split()
        if tag in {"back", "ref-list", "references", "bibliography", "script", "style", "nav",
                   "footer", "graphic", "inline-graphic", "media", "supplementary-material",
                   "object-id", "label", "comment"} or "ltx_bibliography" in classes:
            self.skip(node, "outside main textual content")
            return
        if tag == "sec" or tag == "section":
            headers = node.xpath('./title|./h1|./h2|./h3|./h4|./h5|./h6')
            hierarchy = (*hierarchy, as_text(headers[0]) if headers else "Untitled")
            section = self.locator(node)
            self.sections.append({"path": section, "hierarchy": list(hierarchy)})
            if "ltx_abstract" in classes:
                mode = "body_abstract"
        if "ltx_abstract" in classes:
            mode = "body_abstract"
        if tag in {"title", "h1", "h2", "h3", "h4", "h5", "h6"}:
            self.skip(node, "heading retained in hierarchy or paper title")
            return
        if tag in {"caption", "figcaption"}:
            self.block(node, "caption", hierarchy, section=section)
            return
        if tag in {"table-wrap-foot", "tfoot"}:
            mode = "table_footnote"
        if tag in {"td", "th"}:
            row = node.getparent()
            self.block(node, mode or ("table_header" if tag == "th" or row.xpath("ancestor::thead") else "table_cell"),
                       hierarchy, section=section, details={
                           "row": self.locator(row), "column": row.index(node),
                           "rowspan": node.get("rowspan", "1"), "colspan": node.get("colspan", "1"),
                           "headers": node.get("headers"), "scope": node.get("scope")})
            return
        if tag in {"p", "disp-formula", "pre", "blockquote", "li"} and not node.xpath(
                ".//table|.//table-wrap|.//fig|.//figure|.//disp-formula|.//p|.//ul|.//ol"):
            self.block(node, mode or ("equation" if tag == "disp-formula" else "paragraph"),
                       hierarchy, section=section)
            return
        if "ltx_equation" in classes or "ltx_equationgroup" in classes:
            self.block(node, "equation", hierarchy, section=section)
            return
        if not len(node):
            if (node.text or "").strip() and tag not in {"img", "svg"}:
                self.block(node, mode or "text", hierarchy, section=section)
            else:
                self.skip(node, "no supported text")
            return
        # Mixed-content containers may have prose before, between or after nested blocks.
        def fragment(child, field):
            value = getattr(child, field)
            if value and value.strip():
                path = self.locator(child)
                self.blocks.append({"source": self.sha, "path": path + "/" + field, "kind": mode or "text",
                                    "section": section, "hierarchy": list(hierarchy), "text": value,
                                    "parts": [{"path": path, "field": field, "start": 0, "end": len(value)}]})
        fragment(node, "text")
        for child in node:
            self.walk(child, hierarchy, section, mode)
            fragment(child, "tail")


def parse_paper(record, directory):
    reader = Reader(record)
    metadata = record.get("metadata_sha256")
    legacy = []
    if metadata:
        reader.sha = metadata
        raw = raw_bytes(directory, metadata)
        if record["paper_id"].startswith("arxiv:"):
            doc = html.fromstring(raw)
            for node in doc.xpath('//blockquote[contains(@class,"abstract")]'):
                for name in node.xpath('./span[contains(@class,"descriptor")]'):
                    name.drop_tree()
                reader.block(node, "abstract", ("Abstract",))
        else:
            abstract = json.loads(raw)["resultList"]["result"][0].get("abstractText")
            if abstract:
                node = html.fragment_fromstring(abstract, create_parent="div")
                reader.block(node, "abstract", ("Abstract",), details={"json_field": "resultList.result[0].abstractText"})
    reader.sha = record.get("full_sha256")
    if reader.sha:
        raw = raw_bytes(directory, reader.sha)
        if record["format"] == "jats":
            article = verify_article(raw, record["pmid"], record["pmcid"])
            for child in article:
                if child.tag != "body":
                    reader.skip(child, "outside body; primary metadata preserved in acquisition")
            body = article.find("body")
            reader.walk(body)
            # Execute the unmodified production parser and selector on the same verified bytes.
            from scientific_rag.legacy_pipeline import MinerService
            selected = MinerService.select_pmc_sections(MinerService.parse_pmc_xml(raw))
            paths = defaultdict(list)
            for sec in body.iter("sec"):
                hierarchy = []
                for parent in [sec, *sec.iterancestors("sec")][::-1]:
                    title = parent.find("title")
                    hierarchy.append((title.text or "").strip() if title is not None and title.text else "Untitled")
                paragraphs = [as_text(p) for p in sec.findall("p") if as_text(p)]
                paths[" > ".join(hierarchy), " ".join(paragraphs)[:4000]].append(
                    [reader.locator(p) for p in sec.findall("p") if as_text(p)])
            for s in selected:
                candidates = paths[s["section_path"], s["text"]]
                locators = candidates.pop(0) if candidates else []
                if not locators and not body.findall("sec"):
                    locators = [reader.locator(p) for p in body.findall("p")]
                legacy.append({"text": s["text"], "hierarchy": s["section_path"].split(" > "),
                               "paragraph_paths": locators})
        elif record["format"] == "html":
            doc = html.fromstring(raw)
            articles = doc.xpath("//article")
            if len(articles) != 1:
                raise ValueError("ambiguous HTML article")
            reader.walk(articles[0])
        elif record["format"] == "pdf":
            import pymupdf
            with pymupdf.open(stream=raw, filetype="pdf") as pdf:
                for page in pdf:
                    for x0, y0, x1, y1, value, number, typ in page.get_text("blocks", sort=True):
                        path = f"page/{page.number + 1}/block/{number}"
                        if typ or not value.strip():
                            reader.discarded.append({"source": reader.sha, "path": path, "reason": "non-text PDF block"})
                            continue
                        reader.blocks.append({"source": reader.sha, "path": path, "kind": "pdf_text",
                                              "hierarchy": [], "section": "", "bbox": [x0, y0, x1, y1],
                                              "text": value, "parts": [{"path": path, "field": "pdf_text",
                                                                       "start": 0, "end": len(value)}]})
                    if not page.get_text().strip():
                        reader.discarded.append({"source": reader.sha, "path": f"page/{page.number+1}",
                                                 "reason": "no text layer; OCR unavailable"})
        else:
            raise ValueError("unsupported source format")
    return {"paper_id": record["paper_id"], "title": record.get("title", ""), "version": record.get("version"),
            "doi": record.get("doi"), "year": record.get("year"), "blocks": reader.blocks,
            "discarded": reader.discarded, "sections": reader.sections, "legacy_sections": legacy}
