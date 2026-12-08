"""Build the actual frozen Stage 2A manifest offline with the reference runner (test helper).

Executes ``prepare_selector_retrieval`` from the checksum-verified handoff file
``reference/cell_30_selector_retrieval.py`` and ``compile_queries`` from the frozen
notebook, against the real repository modules (domain models, source policy, query
compiler). No HTTP request is made: preparation never contacts a source. IPython is not
part of the service image, so only its ``display`` function is replaced by a no-op.

``synthetic_checkpoints`` fabricates outcomes in the runner's checkpoint format to
exercise the adapter. They are SYNTHETIC test inputs, not search results.
"""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
import types


def _cell_source(notebook: Path, marker: str, end: str) -> str:
    cells = json.loads(notebook.read_text(encoding="utf-8"))["cells"]
    source = next("".join(c.get("source", [])) for c in cells if marker in "".join(c.get("source", [])))
    return source[source.index(marker):source.index(end)]


def build_frozen_manifest(root: Path, workdir: Path):
    """Return (manifest, runner_namespace, printed_output) for the frozen six-arm design."""
    from scripts.planning_mining import raw as raw_study
    from scripts.planning_mining.replay import verify_inputs
    from scientific_rag import legacy_pipeline as p
    from scientific_rag.domain import QueryPlan
    from scientific_rag.local_search import formulate

    verify_inputs(root)  # all 24 handoff files match SHA256SUMS.txt
    namespace = dict(__name__="stage2a_reference_runner", QueryPlan=QueryPlan, p=p, raw_study=raw_study,
                     formulate=formulate, ARMS=["scoped"], RECORD_BUDGET=20, RUN=str(workdir),
                     SELECTOR_ROWS=json.loads((root / "evidence" / "selector_rows.json").read_text(encoding="utf-8")),
                     BASE=(root / "reference" / "agent_a_snapshot" / "commit_sha.txt").read_text(
                         encoding="utf-8-sig").strip(), FINAL=None)
    exec(compile(_cell_source(root / "reference" / "Scientific_RAG_A_Resumable_Lab.ipynb",
                              "def compile_queries", "def show_compiled"), "frozen notebook", "exec"), namespace)
    runner = (root / "reference" / "cell_30_selector_retrieval.py").read_text(encoding="utf-8")
    runner = runner[:runner.index("# Safe preparation.")]
    added = {}
    if "IPython.display" not in sys.modules:
        ipython, display = types.ModuleType("IPython"), types.ModuleType("IPython.display")
        display.display = lambda *args, **kwargs: None
        ipython.display = display
        added = {"IPython": ipython, "IPython.display": display}
        sys.modules.update(added)
    try:
        exec(compile(runner, "cell_30_selector_retrieval.py", "exec"), namespace)
        printed = io.StringIO()
        with redirect_stdout(printed):
            manifest, _folder = namespace["prepare_selector_retrieval"]()
    finally:
        for name in added:
            sys.modules.pop(name, None)
    return manifest, namespace, printed.getvalue()


SYNTHETIC_KINDS = ("ok", "zero", "failed", "ok_with_loss", "blocked", "pending")


def synthetic_checkpoints(manifest: dict, retr_hash) -> list[dict]:
    """SYNTHETIC checkpoint records in the runner's format, one outcome kind per distinct key.

    The first ready task of each execution key is a ``miss`` with the key's outcome kind;
    later tasks with the same key reuse a successful origin as ``persistent_hit`` (as the
    runner does). ``pending`` keys get no checkpoint. Non-ready tasks get the runner's
    ``not_submitted`` record.
    """
    keys, records, origin = {}, [], {}
    for task in manifest["tasks"]:
        base = {**task, "task_sha256": retr_hash(task), "seconds": 0.0, "native_directory": "synthetic",
                "attempt_id": "synthetic"}
        if task["status"] != "ready":
            records.append({**base, "records": [], "total": None, "cache": "not_submitted",
                            "error": task.get("error_type", task["status"])})
            continue
        key = (task.get("source"), task.get("expression"), task.get("limit"))
        index = keys.setdefault(key, len(keys))
        kind = SYNTHETIC_KINDS[index % len(SYNTHETIC_KINDS)]
        if kind == "pending":
            continue
        if key in origin:
            first = origin[key]
            records.append({**base, **{k: first[k] for k in ("records", "total", "warnings", "translation", "raw_ids")},
                            "cache": "persistent_hit", "original_search_id": first["search_id"]})
            continue
        pubmed = task["source"] == "pubmed"
        ids = [str(900000000 + index * 10 + n) if pubmed else f"2412.{90000 + index * 10 + n}" for n in (1, 2, 3)]
        result = dict(records=[], total=0, warnings=None, translation=None, raw_ids=[], cache="miss")
        if kind in ("ok", "ok_with_loss"):
            result.update(total=50, raw_ids=ids, records=[
                dict(id=i, rank=n, title=f"SYNTHETIC record {i}", abstract="SYNTHETIC - not evidence", date="2024")
                for n, i in enumerate(ids, 1)])
            if kind == "ok_with_loss":
                result["records"][1] = dict(id=ids[1], rank=2, loss="missing_or_unsupported_efetch_record")
        elif kind == "failed":
            result.update(total=None, error="http_503", records=[dict(rank=n, id=i, loss="fetch_failed")
                                                                 for n, i in enumerate(ids, 1)], raw_ids=ids)
        elif kind == "blocked":
            result.update(total=None, error="source_circuit_open", cache="not_submitted")
        record = {**base, **result}
        records.append(record)
        if not result.get("error"):
            origin[key] = record
    return records
