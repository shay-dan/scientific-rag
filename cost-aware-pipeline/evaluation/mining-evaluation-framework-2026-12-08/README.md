# Mining evaluation framework — example outputs (2026-12-08)

Generated offline, with no network or model calls, in the reference `python:3.11-slim` image:

```powershell
python -m scripts.mining_evaluation.examples evaluation/mining-evaluation-framework-2026-12-08
```

| Folder | Contents | Evidence status |
| --- | --- | --- |
| `synthetic/` | Synthetic fixture inputs (`input-*.csv`), every metric table, a blinded annotation pool and its example private key | **SYNTHETIC: engineering only, not scientific evidence** |
| `historical-planning-mining-2026-12-01/` | Re-tabulation of the published study's `searches.jsonl` and `labels.jsonl` | Labels are 106 **unreviewed model judgments** (question-level `overall` grade). They are not gold labels. All five arms reuse one fixed plan per question, so the arms are paired, not independent. |

The historical study files are read-only inputs and were not modified.
Metric definitions, denominators and missing-data rules are in `docs/mining-evaluation.md`.
In real use, `*-PRIVATE-key.json` must not be shared with annotators. The key committed here maps synthetic records only.

These outputs were regenerated on 2026-12-08 after the targeted audit remediation (strict coercion, identity quarantine, label provenance, blinding key v2, search accounting). Historical metric values are unchanged; new columns were added. See `remediation-acceptance-report.md`.
