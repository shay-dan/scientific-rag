"""Regenerate the example outputs offline: ``python -m scripts.mining_evaluation.examples OUT``.

Writes two clearly separated folders:

* ``synthetic/``: the SYNTHETIC engineering fixture, a blinded pool and its private key.
* ``historical-planning-mining-2026-12-01/``: a re-tabulation of the published study
  artifacts using their *unreviewed model* labels. Not gold evidence.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from . import MiningEvaluation, exports
from .synthetic import SYNTHETIC_NOTICE, synthetic_tables

STUDY = Path(__file__).resolve().parents[2] / "evaluation" / "planning-mining-2026-12-01"
EXAMPLE_SEED = "synthetic-example-seed-v1"


def run(output: Path) -> dict:
    output = Path(output)
    synthetic = output / "synthetic"
    synthetic.mkdir(parents=True, exist_ok=True)
    tables = synthetic_tables()
    for name, rows in tables.items():
        exports.write_csv(synthetic / f"input-{name}.csv", rows)
    ev = MiningEvaluation.from_tables(**tables, judgment_conflicts="error")
    written = {"synthetic": ev.export(synthetic)}
    written["synthetic_blinded"] = ev.blind(EXAMPLE_SEED).write(synthetic, "annotation")
    (synthetic / "NOTICE.txt").write_text(SYNTHETIC_NOTICE + "\n", encoding="utf-8")
    if (STUDY / "searches.jsonl").exists():
        historical = output / "historical-planning-mining-2026-12-01"
        hist = MiningEvaluation.historical(STUDY)
        written["historical"] = hist.export(historical, by=("configuration_id", "question_id"))
        exports.write_csv(historical / "summary_by_configuration.csv", hist.summary(by=("configuration_id",)))
        (historical / "NOTICE.txt").write_text(
            "Re-tabulation of evaluation/planning-mining-2026-12-01. Labels are the study's 106 UNREVIEWED "
            "model judgments (question-level 'overall' grade); they are not gold labels. All five arms reuse "
            "one fixed plan per question (shared generation group), so arms are paired, not independent.\n",
            encoding="utf-8")
    return written


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    for group, files in run(parser.parse_args().output).items():
        print(group, len(files), "files")
