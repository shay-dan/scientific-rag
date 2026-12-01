import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from app.ingestion_research.chunks import chunk, embedding_input, tokens
from app.ingestion_research.parsing import parse_paper
from app.ingestion_research.index import embed_authorized, estimate, items, prepare, seal, validate_vector
from app.ingestion_research.measurement import evaluate
from app.ingestion_research.sources import Transport, acquire, digest, identity, raw_bytes, verify_article


class IngestionStudyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.paper = {"paper_id": "PMID:1", "title": "Measurement", "legacy_sections": [], "sections": [],
                      "discarded": [], "blocks": [{"source": "a"*64, "path": "/p", "kind": "paragraph",
                      "hierarchy": ["Results"], "section": "/sec", "text": "Measured 3.5 mm. " * 320}]}
        m = {"schema": "scientific-rag/acquisition-v1", "papers": [{"paper_id": "PMID:1"}]}
        m["manifest_sha256"] = identity(m)
        with patch("app.ingestion_research.index.parse_paper", return_value=self.paper):
            self.plan = prepare(m, self.root, "F3", "C5", "E3")

    def test_identity_and_source_integrity(self):
        with self.assertRaises(ValueError):
            verify_article(b"<article><front><article-meta/></front></article>", "1", "PMC2")
        with self.assertRaises(ValueError):
            acquire(["arxiv:unversioned"], self.root)
        with self.assertRaises(ValueError):
            raw_bytes(self.root, "../raw")

    def test_chunk_offsets_and_format(self):
        for strategy in ("C0", "C2", "C3", "C5"):
            ps, cs = chunk(self.paper, "F3", strategy)
            parents = {p["id"]: p for p in ps}
            for c in cs:
                self.assertIn(c["text"], parents[c["parent_id"]]["text"])
                for s in c["spans"]:
                    a, b = s["at"], s["end"]
                    self.assertEqual(c["text"][a:b], self.paper["blocks"][0]["text"][s["offset"]:s["offset"]+b-a])
                if strategy == "C5":
                    self.assertLessEqual(tokens(c["text"]), 256)
                self.assertTrue(embedding_input("E1", c, self.paper, parents[c["parent_id"]]).startswith("title: none | text: "))

    def test_failed_request_cannot_replay_or_seal(self):
        budget = estimate(items(self.plan))
        for expected in (TimeoutError, ValueError):
            with self.assertRaises(expected):
                embed_authorized(self.plan, self.root, [], approved_set=budget["request_set"],
                                 max_calls=budget["requests"], max_usd=budget["max_cost_usd"],
                                 call=lambda _: self._fail())
        with self.assertRaises(ValueError):
            seal(self.plan, self.root)

    def _fail(self):
        raise TimeoutError

    def test_seal_and_exact_measurement(self):
        q = {"id": "fixture", "question": "measurement", "judgments": {"PMID:1": 1}, "annotations": [
            {"id": "a", "paper_id": "PMID:1", "path": "/p", "source": "a"*64, "start": 0, "end": 8,
             "quote_sha256": digest(b"Measured")}]}
        budget = estimate(items(self.plan, [q]))
        for decision in ("validated", "cache_hit"):
            events = embed_authorized(self.plan, self.root, [q], approved_set=budget["request_set"],
                                      max_calls=budget["requests"], max_usd=budget["max_cost_usd"],
                                      call=lambda _: ([1.0]+[0.0]*767, None))
            self.assertEqual({e["decision"] for e in events}, {decision})
        matrix = seal(self.plan, self.root)
        report = evaluate(self.plan, matrix, {"questions": [q], "split": "pilot", "label_status": "fixture"},
                          {"PMID:1": self.paper}, self.root, 4, 64, diagnostics=True)
        self.assertEqual(report["results"][0]["known_positive_paper_recall_at_k"], 1)
        self.assertEqual(report["results"][0]["child_budget"]["tokens"], 64)

    def test_bad_vectors(self):
        for values in ([], [0.0]*768, [float("nan")]*768, [1.0]*768):
            with self.assertRaises(ValueError):
                validate_vector(values)

    def test_http_retry_and_explicit_failure(self):
        t = Transport(self.root)
        bad, good = MagicMock(), MagicMock()
        bad.__enter__.return_value = bad
        good.__enter__.return_value = good
        bad.status_code, good.status_code = 503, 200
        bad.headers = {}
        good.iter_content.return_value = [b"record"]
        with patch("app.ingestion_research.sources.requests.get", side_effect=[bad, good]), patch("time.sleep"):
            self.assertEqual(t.get("https://www.ebi.ac.uk/test"), b"record")
        self.assertEqual([x["status"] for x in t.events], [503, 200])
        with patch.object(Transport, "get", side_effect=ValueError("HTTP 404")):
            self.assertEqual(acquire(["PMID:1"], self.root)["papers"][0]["status"], "failed")

    def test_html_and_pdf_baselines(self):
        import pymupdf
        t = Transport(self.root)
        raw = b"<article><section><h2>Results</h2><p>Scale 3 cm</p><figure><figcaption>Axis</figcaption></figure></section></article>"
        record = {"paper_id": "arxiv:2401.00001v1", "format": "html", "full_sha256": t.save(raw)}
        blocks = parse_paper(record, self.root)["blocks"]
        self.assertEqual([(b["kind"], b["hierarchy"]) for b in blocks],
                         [("paragraph", ["Results"]), ("caption", ["Results"])])
        with pymupdf.open() as pdf:
            pdf.new_page().insert_text((40, 60), "Scale 3 cm")
            record.update(format="pdf", full_sha256=t.save(pdf.tobytes()))
        block = parse_paper(record, self.root)["blocks"][0]
        self.assertEqual(block["text"].strip(), "Scale 3 cm")
        self.assertEqual(block["path"], "page/1/block/0")

    def test_jats_table_formula_and_original_location(self):
        raw = b"""<article><front><article-meta><article-id pub-id-type="pmid">1</article-id>
        <article-id pub-id-type="pmc">2</article-id></article-meta></front><body><sec><title>Results</title>
        <sec><title>Calibration</title><p>Measured <italic>3.5</italic> mm.</p><table-wrap>
        <caption>Scale</caption><table><thead><tr><th>Length</th></tr></thead>
        <tbody><tr><td>3.5 mm</td></tr></tbody></table><table-wrap-foot><p>At rest</p></table-wrap-foot>
        </table-wrap><disp-formula><tex-math>x=1</tex-math></disp-formula></sec></sec></body></article>"""
        sha = digest(raw)
        (self.root / "raw").mkdir()
        (self.root / "raw" / sha).write_bytes(raw)
        result = parse_paper({"paper_id": "PMID:1", "pmid": "1", "pmcid": "PMC2", "format": "jats",
                              "full_sha256": sha}, self.root)
        blocks = result["blocks"]
        self.assertEqual([b["kind"] for b in blocks],
                         ["paragraph", "caption", "table_header", "table_cell", "table_footnote", "equation"])
        self.assertEqual(blocks[0]["text"], "Measured 3.5 mm.")
        self.assertEqual(blocks[0]["parts"][1]["path"], "/article/body/sec/sec/p/italic")
        self.assertEqual(blocks[3]["hierarchy"], ["Results", "Calibration"])
        self.assertEqual(blocks[3]["text"], "3.5 mm")
