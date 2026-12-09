# Stage 2A reproducibility

Use Python 3.11 with the repository's `cost-aware-pipeline/requirements.txt` and `constraints.txt`. The reference environment is Docker/Compose; a local Python installation is not a substitute for the full service baseline. Open [`stage2a_research.ipynb`](../../cost-aware-pipeline/scripts/planning_mining/stage2a_research.ipynb) in VS Code with `cost-aware-pipeline/` as the working directory. A Colab session can mount/upload the checkout and handoff, set the same environment variables and run the notebook with a compatible kernel; hosted Colab behavior is not part of the local acceptance gate.

```powershell
$env:STAGE1B_HANDOFF = 'C:\src\handoffs\scientific-rag-stage1b'
$env:STAGE2A_OUTPUT = Join-Path $env:TEMP 'scientific-rag-stage2a'
Set-Location cost-aware-pipeline
python -m scripts.planning_mining.replay $env:STAGE1B_HANDOFF
python -m unittest -v tests.test_stage2a_notebook tests.test_mining_evaluation_audit
```

The notebook verifies `SHA256SUMS.txt` plus all 24 listed files, runs the immutable planning replay, builds the six-arm manifest with the frozen reference code, checks design counts and inspects checkpoints. With `LIVE_MINING=False` it sends no model or academic requests. The live cell requires both `LIVE_MINING=True` and `OWNER_AUTHORIZED=True`, plus `MAX_NEW_SEARCHES` between 1 and 40. Set `ENTREZ_EMAIL` for a PubMed task. Owner authorization for a particular bounded campaign remains a separate decision. `max_new_searches` limits native tasks; the reference runner can make more than one HTTP request per task, including retries. It is not a cost or HTTP-request cap. On interruption, restart with the same handoff and output directory; successful task checkpoints are reused. Inspect pending, failed and ambiguous outcomes before any resumed requests. Do not edit the manifest or retry failed tasks implicitly.

The evaluation adapter reads `checkpoints/*.json` as authoritative, validates the task hashes and preserves pending/failed/compile-failed statuses. A partial campaign is incomplete and its arms must not be ranked. `STAGE2A_ANNOTATION_SEED` enables a blinded paper pool; share only `annotation-blinded.csv` with a reviewer. Set `STAGE2A_ANNOTATIONS` and `STAGE2A_PRIVATE_KEY` to import reviewed labels. The private key binds the dataset and evidence fields. The owner must separately accept gold labels. Metrics report denominators and missing outcomes; retrieved papers and structural citations are not semantic claim validation.

Commit code, the empty notebook, tests, small synthetic fixtures, documentation, design counts and sanitized aggregate reports. Keep full questions, raw provider responses, paper full text, native HTTP bodies, checkpoint journals, unrestricted logs, real annotation keys, reviewer identities and unreviewed full exports external. Do not commit credentials or copyrighted source content. The output default is a directory under the system temporary folder; move it to a controlled external location for retention. Historical evaluation files in Git are immutable records and should be linked rather than overwritten.
