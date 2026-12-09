# Stage 2A blinded annotation guide

The completed pool is `C:\src\scientific-rag-stage2a-private-output\campaign\annotation-round-1\annotation-blinded.csv` (86 rows). Give annotators **only** this file. Keep `annotation-PRIVATE-key.json`, runner checkpoints, raw responses and arm/query tables private. The blank labels are intentional; retrieval does not imply relevance.

Judge each paper against the **original question shown in its row**, using the title and abstract as the available evidence. Do not infer findings absent from that text. Use the framework's exact four labels:

| Label | Criterion |
| --- | --- |
| 0 irrelevant | Does not address the question's population, intervention/comparator or research problem in a useful way. |
| 1 background | Provides context or general methods but does not answer a substantive part of the question. |
| 2 relevant | Addresses a substantive part of the question with pertinent evidence or analysis. |
| 3 direct | Directly answers the question or a central comparator/outcome with clearly applicable evidence. |

For Q1, look for evidence on natural remedies for gout, including the intervention and gout outcome; a general gout review without remedy evidence may be background. For Q2, assess whether the paper informs the CAR-T versus bispecific antibody comparison in diffuse large B-cell lymphoma; evidence about only one intervention can be relevant without being a direct comparison. For Q3, assess factual LLM hallucination reduction; role-playing or fictional-character use alone is not automatically relevant. These examples guide consistency, not predetermined labels.

Fill `label`, a concise `rationale` citing what in the title/abstract supports the judgment, and `annotator`. Leave `blind_id`, `question_id`, `question`, `title` and `abstract` unchanged. A blank label remains unjudged when evidence is insufficient or adjudication is needed. Review uncertain items independently, reconcile disagreements and document the protocol before owner acceptance. Do not expose arm, query, rank, paper identifier or occurrence count during annotation.

After owner acceptance of independently reviewed human labels, use `stage2a_notebook.import_human_annotations(ev, completed_csv, private_key, confirmation=stage2a_notebook.HUMAN_GOLD_CONFIRMATION)` in the same external campaign. The exact confirmation string is an explicit gate; importing blank, model or unreviewed labels as human gold is prohibited. The import validates pool identity and immutable evidence. Until then, the exported evaluation remains gold-only with zero judgments.

## Reopen in VS Code

Open `C:\src\scientific-rag-stage2-docs\cost-aware-pipeline\scripts\planning_mining\stage2a_research.ipynb` with a Python 3.11 kernel that has the repository dependencies. Set `STAGE1B_HANDOFF=C:\src\handoffs\scientific-rag-stage1b` and `STAGE2A_OUTPUT=C:\src\scientific-rag-stage2a-private-output\campaign`. Set `LIVE_MINING=False` and run the notebook cells. They verify the handoff, reconstruct the identical manifest, read all 66 checkpoints, display planned/compiled/outcome/metric DataFrames, and export offline evaluation. Do not set annotation import confirmation until owner acceptance. Existing raw responses and private mapping stay in the external campaign directory; do not copy them into Git.
