"""Blinded pooled annotation: reproducible ordering, private key, validated import.

The annotator file contains only the question, title, abstract and an opaque blind ID.
It never contains configuration, query, plan, rank, source identifiers or occurrence
counts. The private key maps blind IDs back to papers and arms; keep it away from
annotators. This module never produces relevance labels.

Integrity (checks against accidental mix-ups and stale files; not authentication):

* Blind IDs and order are an HMAC of the seed, the dataset fingerprint, the question and
  the paper, so rows from another pool or dataset never match a key.
* The key records the dataset fingerprint, per-item digests of the exact question, title
  and abstract shown, the metadata record they came from, and a digest of the mapping.
* Import verifies the mapping digest, the dataset (unless ``allow_dataset_change``, in
  which case each item's evidence is re-verified against the new dataset), and the
  immutable columns of every row. Only ``label``, ``rationale`` and ``annotator`` are
  editable. A file without the evidence columns is accepted only with ``label_only=True``.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import hmac
import json
from pathlib import Path
from typing import Iterable

from .contracts import ASSESSOR_KINDS, RelevanceJudgment
from .dataset import MiningDataset
from .exports import read_csv, write_csv, write_json

KEY_FORMAT = "mining-evaluation-blinding-key/v2"
ANNOTATION_COLUMNS = ("blind_id", "question_id", "question", "title", "abstract", "label", "rationale", "annotator")
EVIDENCE_COLUMNS = ("question", "title", "abstract")
EDITABLE_COLUMNS = ("label", "rationale", "annotator")
_FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


class AnnotationValidationError(ValueError):
    def __init__(self, errors: list[str]):
        super().__init__(f"{len(errors)} annotation error(s): " + "; ".join(errors[:10]))
        self.errors = errors


def _mac(seed: str, *parts: str) -> str:
    return hmac.new(seed.encode(), "\x1f".join(parts).encode(), hashlib.sha256).hexdigest()


def _sha(value) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


def _evidence(question: str, title: str, abstract: str) -> dict:
    return dict(question_sha256=_sha(question), title_sha256=_sha(title), abstract_sha256=_sha(abstract))


def _dataset_evidence(ds: MiningDataset, question_id: str, paper_key: str) -> dict | None:
    meta = ds.paper_meta.get(paper_key)
    if meta is None:
        return None
    question = ds.questions.get(question_id)
    return dict(question=question.text if question and question.text else "", title=meta["title"] or "",
                abstract=meta["abstract"] or "")


@dataclass
class BlindedPool:
    seed: str
    items: list[dict]          # annotator-visible rows, in blinded order
    key: dict                  # private mapping

    def write(self, directory, stem: str = "annotation") -> dict:
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        paths = dict(annotation_csv=write_csv(directory / f"{stem}-blinded.csv", self.items),
                     annotation_json=write_json(directory / f"{stem}-blinded.json", self.items),
                     private_key=write_json(directory / f"{stem}-PRIVATE-key.json", self.key))
        return {k: str(v) for k, v in paths.items()}


def build_blinded_pool(ds: MiningDataset, seed: str, *, question_ids: Iterable[str] | None = None,
                       include_judged: bool = True, include_unidentified: bool = False, **filters) -> BlindedPool:
    """Pool unique (question, paper) units from all selected arms into one blinded list.

    The order is a keyed pseudo-random permutation: identical inputs and seed give an
    identical file on every platform and Python version. Unidentified and quarantined
    records are excluded unless ``include_unidentified``.
    """
    if not isinstance(seed, str) or len(seed) < 8:
        raise ValueError("seed must be a string of at least 8 characters")
    fingerprint = ds.fingerprint()
    wanted = set(question_ids) if question_ids is not None else None
    selected = {s.search_id for s in ds.select(**filters)}
    pool = {}
    for row in ds.paper_table():
        q, pkey = row["question_id"], row["paper_key"]
        if wanted is not None and q not in wanted:
            continue
        if not include_unidentified and row["identity_status"] in ("unidentified", "quarantined"):
            continue
        if not include_judged and row["judged"]:
            continue
        if not selected & set(row["search_ids"]):
            continue
        pool[q, pkey] = row
    ordered = sorted(pool, key=lambda k: (_mac(seed, "order", fingerprint, *k), k))
    items, mapping = [], {}
    for q, pkey in ordered:
        blind_id = "B" + _mac(seed, "id", fingerprint, q, pkey)[:12].upper()
        if blind_id in mapping:  # pragma: no cover - 48-bit collision
            raise ValueError("blind ID collision; choose another seed")
        shown = _dataset_evidence(ds, q, pkey)
        items.append(dict(blind_id=blind_id, question_id=q, **shown, label="", rationale="", annotator=""))
        row = pool[q, pkey]
        meta = ds.paper_meta[pkey]
        mapping[blind_id] = dict(question_id=q, paper_key=pkey, identifiers=row["identifiers"],
                                 configuration_ids=row["configuration_ids"], plan_ids=row["plan_ids"],
                                 query_ids=row["query_ids"], search_ids=row["search_ids"],
                                 occurrences=row["occurrences"], metadata_record=meta["metadata_record"],
                                 metadata_source=meta["metadata_source"], **_evidence(**shown))
    key = dict(format=KEY_FORMAT, seed=seed, dataset_sha256=fingerprint, items=len(items),
               annotation_sha256=_sha(items), mapping=mapping, mapping_sha256=_sha(mapping),
               warning="PRIVATE: do not share with annotators")
    return BlindedPool(seed, items, key)


@dataclass
class AnnotationImport:
    judgments: list[RelevanceJudgment]
    unjudged_blind_ids: list[str] = field(default_factory=list)
    missing_blind_ids: list[str] = field(default_factory=list)

    @property
    def coverage(self) -> float | None:
        total = len(self.judgments) + len(self.unjudged_blind_ids) + len(self.missing_blind_ids)
        labelled = sum(j.label is not None for j in self.judgments)
        return labelled / total if total else None


def check_key(key: dict) -> None:
    if not isinstance(key, dict) or key.get("format") != KEY_FORMAT:
        raise ValueError(f"unrecognized blinding key format (expected {KEY_FORMAT})")
    if _sha(key.get("mapping")) != key.get("mapping_sha256"):
        raise ValueError("blinding key mapping does not match its digest; the key was modified or corrupted")


def load_key(path) -> dict:
    key = json.loads(Path(path).read_text(encoding="utf-8"))
    check_key(key)
    return key


def _matches(value, digest) -> bool:
    """Compare a cell with a stored digest, allowing the export's spreadsheet-formula escape."""
    text = "" if value is None else str(value)
    if _sha(text) == digest:
        return True
    return text.startswith("'") and text[1:].startswith(_FORMULA_START) and _sha(text[1:]) == digest


def import_annotations(rows_or_path, key: dict, *, assessor_kind: str, reviewed: bool,
                       dataset: MiningDataset | None = None, allow_dataset_change: bool = False,
                       label_only: bool = False, default_annotator: str = "",
                       provenance: str = "blinded_annotation") -> AnnotationImport:
    """Validate a completed annotation file and map it back to paper-level judgments.

    Blank labels stay unjudged; rows may be omitted (``missing_blind_ids``). Errors reject
    the whole file: unknown or missing blind IDs, a missing or mismatched question ID,
    modified question/title/abstract, labels outside 0-3, conflicting duplicate rows,
    a modified key, or a different dataset. ``assessor_kind``/``reviewed`` must be stated.
    """
    if assessor_kind not in ASSESSOR_KINDS:
        raise ValueError(f"assessor_kind must be one of {ASSESSOR_KINDS}")
    if not isinstance(reviewed, bool):
        raise ValueError("reviewed must be a bool")
    check_key(key)
    if isinstance(rows_or_path, (str, Path)):
        path = Path(rows_or_path)
        rows = json.loads(path.read_text(encoding="utf-8")) if path.suffix == ".json" else read_csv(path)
    else:
        rows = list(rows_or_path)
    mapping = key["mapping"]
    errors = []
    if dataset is not None:
        if dataset.fingerprint() != key["dataset_sha256"]:
            if not allow_dataset_change:
                raise AnnotationValidationError(["annotation pool was built from a different dataset "
                                                 "(pass allow_dataset_change=True to re-verify item evidence)"])
        units = dataset.units(dataset.searches.values())
        for bid, item in sorted(mapping.items()):
            current = _dataset_evidence(dataset, item["question_id"], item["paper_key"])
            in_dataset = current is not None and (item["question_id"], item["paper_key"]) in units
            if not in_dataset:
                errors.append(f"{bid}: paper is not in this dataset for question {item['question_id']}")
            elif _evidence(**current) != {k: item[k] for k in ("question_sha256", "title_sha256", "abstract_sha256")}:
                errors.append(f"{bid}: evidence in this dataset differs from the annotated evidence")
    # Required fields are checked per row, never across the union of columns: one complete
    # row must not let a sparse row through. Whole rows may still be omitted (partial files).
    required = ("blind_id", "label") if label_only else ("blind_id", "label", "question_id", *EVIDENCE_COLUMNS)
    seen = {}
    for n, row in enumerate(rows, 2):
        if not isinstance(row, dict):
            errors.append(f"row {n}: not a mapping of column names to values")
            continue
        absent = [c for c in required if c not in row]
        if absent:
            hint = "" if label_only else "; pass label_only=True to import label-only rows"
            errors.append(f"row {n}: missing required fields {absent}{hint}")
            continue
        bid = str(row.get("blind_id") or "").strip()
        if not bid:
            errors.append(f"row {n}: missing blind_id")
            continue
        if bid not in mapping:
            errors.append(f"row {n}: unknown blind_id {bid!r} (not in this pool)")
            continue
        item = mapping[bid]
        if "question_id" in row:
            q = str(row.get("question_id") or "").strip()
            if q != item["question_id"]:
                errors.append(f"row {n}: question_id {q!r} does not match key")
        for column in EVIDENCE_COLUMNS:
            if column in row and not _matches(row.get(column), item[f"{column}_sha256"]):
                errors.append(f"row {n}: {column} differs from the exported evidence for {bid}")
        raw = row.get("label")
        raw = "" if raw is None else str(raw).strip()
        if raw == "":
            label = None
        elif raw in ("0", "1", "2", "3"):
            label = int(raw)
        else:
            errors.append(f"row {n}: label {raw!r} is not 0, 1, 2, 3 or blank")
            continue
        entry = (label, str(row.get("rationale", "") or "").strip(),
                 str(row.get("annotator", "") or "").strip() or default_annotator)
        if bid in seen and seen[bid][0] != label:
            errors.append(f"row {n}: conflicting duplicate for {bid}")
        seen.setdefault(bid, entry)
    if errors:
        raise AnnotationValidationError(errors)
    judgments, unjudged = [], []
    for bid in sorted(seen):
        label, rationale, annotator = seen[bid]
        if label is None:
            unjudged.append(bid)
            continue
        judgments.append(RelevanceJudgment(mapping[bid]["question_id"], mapping[bid]["paper_key"], label,
                                           assessor=annotator, assessor_kind=assessor_kind, reviewed=reviewed,
                                           rationale=rationale,
                                           provenance=f"{provenance}:{key['dataset_sha256'][:12]}:{bid}"))
    missing = sorted(set(mapping) - set(seen))
    return AnnotationImport(judgments, unjudged, missing)
