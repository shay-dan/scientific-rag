"""Blinded pooled annotation: reproducible ordering, private key, import validation.

The annotator file contains only the question, title, abstract and an opaque blind ID.
It never contains configuration, query, plan, rank, source identifiers or occurrence
counts. The private key maps blind IDs back to papers and arms; keep it away from
annotators. This module never produces relevance labels.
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

KEY_FORMAT = "mining-evaluation-blinding-key/v1"
ANNOTATION_COLUMNS = ("blind_id", "question_id", "question", "title", "abstract", "label", "rationale", "annotator")


class AnnotationValidationError(ValueError):
    def __init__(self, errors: list[str]):
        super().__init__(f"{len(errors)} annotation error(s): " + "; ".join(errors[:10]))
        self.errors = errors


def _mac(seed: str, *parts: str) -> str:
    return hmac.new(seed.encode(), "\x1f".join(parts).encode(), hashlib.sha256).hexdigest()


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
    identical file on every platform and Python version.
    """
    if not isinstance(seed, str) or len(seed) < 8:
        raise ValueError("seed must be a string of at least 8 characters")
    wanted = set(question_ids) if question_ids is not None else None
    pool = {}
    selected = {s.search_id for s in ds.select(**filters)}
    for row in ds.paper_table():
        q, pkey = row["question_id"], row["paper_key"]
        if wanted is not None and q not in wanted:
            continue
        if not include_unidentified and row["identity_status"] == "unidentified":
            continue
        if not include_judged and row["judged"]:
            continue
        if not selected & set(row["search_ids"]):
            continue
        pool[q, pkey] = row
    ordered = sorted(pool, key=lambda k: (_mac(seed, "order", *k), k))
    items, mapping = [], {}
    for q, pkey in ordered:
        blind_id = "B" + _mac(seed, "id", q, pkey)[:12].upper()
        if blind_id in mapping:  # pragma: no cover - 48-bit collision
            raise ValueError("blind ID collision; choose another seed")
        meta = ds.paper_meta[pkey]
        question = ds.questions.get(q)
        items.append(dict(blind_id=blind_id, question_id=q, question=question.text if question and question.text else "",
                          title=meta["title"] or "", abstract=meta["abstract"] or "", label="", rationale="",
                          annotator=""))
        row = pool[q, pkey]
        mapping[blind_id] = dict(question_id=q, paper_key=pkey, identifiers=row["identifiers"],
                                 configuration_ids=row["configuration_ids"], plan_ids=row["plan_ids"],
                                 query_ids=row["query_ids"], search_ids=row["search_ids"],
                                 occurrences=row["occurrences"])
    content = json.dumps(items, sort_keys=True, ensure_ascii=False).encode()
    key = dict(format=KEY_FORMAT, seed=seed, items=len(items),
               annotation_sha256=hashlib.sha256(content).hexdigest(), mapping=mapping,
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


def load_key(path) -> dict:
    key = json.loads(Path(path).read_text(encoding="utf-8"))
    if key.get("format") != KEY_FORMAT:
        raise ValueError("unrecognized blinding key format")
    return key


def import_annotations(rows_or_path, key: dict, *, assessor_kind: str, reviewed: bool,
                       default_annotator: str = "", provenance: str = "blinded_annotation") -> AnnotationImport:
    """Validate a completed annotation file and map it back to paper-level judgments.

    Blank labels stay unjudged. Unknown IDs, mismatched questions, labels outside 0-3,
    and conflicting duplicate rows are errors; nothing is imported if any error occurs.
    ``assessor_kind``/``reviewed`` must be stated explicitly by the caller.
    """
    if assessor_kind not in ASSESSOR_KINDS:
        raise ValueError(f"assessor_kind must be one of {ASSESSOR_KINDS}")
    if key.get("format") != KEY_FORMAT:
        raise ValueError("unrecognized blinding key format")
    if isinstance(rows_or_path, (str, Path)):
        path = Path(rows_or_path)
        rows = json.loads(path.read_text(encoding="utf-8")) if path.suffix == ".json" else read_csv(path)
    else:
        rows = list(rows_or_path)
    mapping = key["mapping"]
    errors, seen = [], {}
    if rows and not {"blind_id", "label"} <= set(rows[0]):
        raise AnnotationValidationError(["missing required columns blind_id and label"])
    for n, row in enumerate(rows, 2):
        bid = str(row.get("blind_id", "")).strip()
        if bid not in mapping:
            errors.append(f"row {n}: unknown blind_id {bid!r}")
            continue
        q = str(row.get("question_id", "") or "").strip()
        if q and q != mapping[bid]["question_id"]:
            errors.append(f"row {n}: question_id {q!r} does not match key")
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
                                           rationale=rationale, provenance=f"{provenance}:{bid}"))
    missing = sorted(set(mapping) - set(seen))
    return AnnotationImport(judgments, unjudged, missing)
