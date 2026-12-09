# Stage 2A reproducibility

Use Python 3.11 with the repository's `cost-aware-pipeline/requirements.txt` and `constraints.txt`. The reference environment is Docker/Compose; a local Python installation is not a substitute for the full service baseline. Open [`stage2a_research.ipynb`](../../cost-aware-pipeline/scripts/planning_mining/stage2a_research.ipynb) in VS Code with `cost-aware-pipeline/` as the working directory. A Colab session can mount/upload the checkout and handoff, set the same environment variables and run the notebook with a compatible kernel; hosted Colab behavior is not part of the local acceptance gate.

```powershell
$env:STAGE1B_HANDOFF = 'C:\src\handoffs\scientific-rag-stage1b'
$env:STAGE2A_OUTPUT = 'C:\src\scientific-rag-stage2a-private-output\campaign'
Set-Location cost-aware-pipeline
python -m scripts.planning_mining.replay $env:STAGE1B_HANDOFF
python -m unittest -v tests.test_stage2a_notebook tests.test_mining_evaluation_audit
```

The notebook verifies `SHA256SUMS.txt` plus all 24 listed files, runs the immutable planning replay, builds the six-arm manifest with the frozen reference code, checks design counts and inspects checkpoints. With `LIVE_MINING=False` it sends no model or academic requests. The completed campaign uses the external output path above; adapt it to the owner's machine if needed. Its 66/66 checkpoints should reopen without a new academic request. The five-key [pilot runbook](stage2a-pilot-runbook.md) is historical. The notebook still has guarded live-mining controls, but the frozen campaign is complete and this documentation closure authorizes no more requests. Keep the manifest and original checkpoints unchanged.

The evaluation adapter reads `checkpoints/*.json` as authoritative, validates the task hashes and preserves the intentional compile-failed status. The notebook shows DataFrames for selected plan steps, compiled tasks, search outcomes and metrics. The existing 86-item blinded pool is external to Git; share only its `annotation-blinded.csv` with reviewers. To import independently reviewed labels, set `STAGE2A_ANNOTATIONS`, `STAGE2A_PRIVATE_KEY` and the explicit notebook `HUMAN_GOLD_CONFIRMATION` string only after owner acceptance. The private key binds the dataset and evidence fields. The adapter uses `gold_only`; provisional or Silver judgments do not become gold metrics. The [independent acceptance](../../cost-aware-pipeline/evaluation/stage2a-independent-acceptance-2026-12-09.md) covers collection and descriptive accounting, not annotation binding or scientific effectiveness. Metrics report denominators; retrieved papers and structural citations are not semantic claim validation.

Commit code, the empty notebook, tests, small synthetic fixtures, documentation, design counts and sanitized aggregate reports. Keep full questions, raw provider responses, paper full text, native HTTP bodies, checkpoint journals, unrestricted logs, real annotation keys, reviewer identities and unreviewed full exports external. Do not commit credentials or copyrighted source content. The provenance records the initial and resumed Git revision/dirty status, Python and dependency versions, and manifest checksum. Historical evaluation files in Git are immutable records and should be linked rather than overwritten.
