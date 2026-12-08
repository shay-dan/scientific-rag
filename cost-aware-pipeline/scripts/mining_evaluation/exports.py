"""CSV/JSON writers and optional Pandas conversion. Pandas is imported lazily."""
from __future__ import annotations

import csv
from dataclasses import asdict, is_dataclass
import io
import json
from pathlib import Path
from typing import Iterable

from .contracts import EvaluationResult

_FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def records(items) -> list[dict]:
    """Normalize EvaluationResults, dataclasses or dicts into plain dict rows."""
    out = []
    for item in items:
        if isinstance(item, EvaluationResult):
            out.append(item.flat())
        elif is_dataclass(item):
            out.append(asdict(item))
        else:
            out.append(dict(item))
    return out


def _cell(value, sanitize):
    if isinstance(value, (list, tuple, set, frozenset)):
        value = ";".join(map(str, sorted(value) if isinstance(value, (set, frozenset)) else value))
    elif isinstance(value, dict):
        value = json.dumps(value, sort_keys=True, ensure_ascii=False)
    if value is None:
        return ""
    if sanitize and isinstance(value, str) and value.startswith(_FORMULA_START):
        # External titles/abstracts are untrusted; prevent spreadsheet formula execution.
        return "'" + value
    return value


def to_csv_text(rows: Iterable, *, sanitize: bool = True) -> str:
    rows = records(rows)
    fields = []
    for row in rows:
        fields += [k for k in row if k not in fields]
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({k: _cell(row.get(k), sanitize) for k in fields})
    return buffer.getvalue()


def write_csv(path, rows: Iterable, *, sanitize: bool = True) -> Path:
    path = Path(path)
    path.write_text(to_csv_text(rows, sanitize=sanitize), encoding="utf-8", newline="")
    return path


def _default(value):
    if isinstance(value, (set, frozenset)):
        return sorted(value)
    if is_dataclass(value):
        return asdict(value)
    raise TypeError(f"not JSON serializable: {type(value).__name__}")


def to_json_text(data) -> str:
    if isinstance(data, list):
        data = [r.flat() if isinstance(r, EvaluationResult) else r for r in data]
    return json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False, default=_default, allow_nan=False) + "\n"


def write_json(path, data) -> Path:
    path = Path(path)
    path.write_text(to_json_text(data), encoding="utf-8", newline="\n")
    return path


def read_csv(path) -> list[dict]:
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def to_frame(rows: Iterable):
    """Return a pandas DataFrame. Requires pandas in the notebook environment only."""
    try:
        import pandas as pd
    except ImportError as exc:  # pragma: no cover - depends on the environment
        raise ImportError("to_frame needs pandas; install it in the notebook environment "
                          "(it is not a service dependency)") from exc
    return pd.DataFrame(records(rows))
