"""Strict scalar conversion for rows from CSV, JSON or ``DataFrame.to_dict("records")``.

Rules (documented in docs/mining-evaluation.md):

* Missing = ``None``, ``""`` (after strip), float NaN, or pandas ``NA``/``NaT``.
* Integers: ``int`` (not ``bool``), integral floats (``3.0``, as pandas produces for
  columns with gaps), or strings of ASCII digits. ``2.9``, ``"2.9"``, ``"3.0"``, ``True``
  and anything else are errors; nothing is truncated.
* Booleans: ``bool`` (or a NumPy bool) or the strings ``true``/``false`` in any case.
  ``"1"``, ``"yes"``, ``0`` and other truthy/falsy values are errors.
* String lists: a list/tuple of strings, or one string split on ``;`` (the CSV export form).
* Identifier strings: strings, or integers (e.g. a PMID column parsed as numbers).
"""
from __future__ import annotations

import json
import math
import numbers
import re

from .contracts import ContractError

_DIGITS = re.compile(r"[0-9]+")


def is_missing(value) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return value.strip() == ""
    if isinstance(value, float):
        return math.isnan(value)
    return type(value).__name__ in ("NAType", "NaTType")


def to_int(value, name: str, *, required: bool = False, default=None):
    if is_missing(value):
        if required:
            raise ContractError(f"{name} is required")
        return default
    if isinstance(value, bool) or type(value).__name__ == "bool_":
        raise ContractError(f"{name} must be an integer, got boolean {value!r}")
    if isinstance(value, numbers.Integral):
        return int(value)
    if isinstance(value, float):
        if value.is_integer():
            return int(value)
        raise ContractError(f"{name} must be an integer, got {value!r}")
    if isinstance(value, str) and _DIGITS.fullmatch(value.strip()):
        return int(value.strip())
    raise ContractError(f"{name} must be an integer, got {value!r}")


def to_bool(value, name: str, *, required: bool = False, default=None):
    if is_missing(value):
        if required:
            raise ContractError(f"{name} is required (true or false)")
        return default
    if isinstance(value, bool):
        return value
    if type(value).__name__ == "bool_":
        return bool(value)
    if isinstance(value, str) and value.strip().lower() in ("true", "false"):
        return value.strip().lower() == "true"
    raise ContractError(f"{name} must be true or false, got {value!r}")


def to_str(value, name: str, *, required: bool = False, default=None):
    if is_missing(value):
        if required:
            raise ContractError(f"{name} is required")
        return default
    if isinstance(value, str):
        return value
    if isinstance(value, numbers.Integral) and not isinstance(value, bool):
        return str(int(value))
    raise ContractError(f"{name} must be a string, got {value!r}")


def to_strings(value, name: str) -> tuple[str, ...]:
    if is_missing(value):
        return ()
    if isinstance(value, str):
        return tuple(part.strip() for part in value.split(";") if part.strip())
    if isinstance(value, (list, tuple)):
        return tuple(to_str(v, name, required=True) for v in value)
    raise ContractError(f"{name} must be a list of strings or a ';'-separated string, got {value!r}")


def to_mapping(value, name: str) -> dict:
    if is_missing(value):
        return {}
    if isinstance(value, dict):
        return dict(value)
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
        except json.JSONDecodeError as exc:
            raise ContractError(f"{name} must be a JSON object") from exc
        if isinstance(parsed, dict):
            return parsed
    raise ContractError(f"{name} must be a mapping, got {value!r}")


def convert(row: dict, spec: dict, where: str) -> dict:
    """Convert the fields named in ``spec`` ({field: (converter, kwargs)}); others are ignored."""
    out, errors = {}, []
    for name, (converter, kwargs) in spec.items():
        if name not in row and not kwargs.get("required"):
            continue
        try:
            value = converter(row.get(name), name, **kwargs)
        except ContractError as exc:
            errors.append(f"{where}: {exc}")
            continue
        if value is not None:
            out[name] = value
    if errors:
        raise ContractError("; ".join(errors))
    return out
