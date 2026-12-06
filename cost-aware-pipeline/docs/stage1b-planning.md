# Stage 1B research planner

The opt-in planner turns a single saved or newly generated candidate pool into a selected `scientific_rag.domain.QueryPlan`. The existing Orchestrator still implements the Original control and its optional V3 branch. The API, gatekeeper, source policy, query compilers and miner have no imports from the new package.

| Approved decision | Implementation and scope |
|---|---|
| Exact prompts | `planning/prompts.json` holds the three UTF-8 templates. `prompts.py` checks placeholder names and the hash of the entire string. Leading and trailing newlines matter. The V3 acceptance test also compares the production constant. |
| Configurable representations | `schemas.py` imports S0 from `domain.py`. S1 extends each step with its objective, required/optional local concepts and exploratory entities. S2 adds priority 1 through 12. Every representation has a separate schema digest. |
| Recovery | `validation.py` retains strict, whole-step and component salvage policies. The default is component salvage. The validated selected rich plan and final S0 are checked again. |
| Grounding | `planner.py` partitions global entities using case-sensitive literal substring matching against the question. Well-formed non-verbatim global candidates remain in the audit. Unusable roles on verbatim text produce an anchor warning. Local exploratory concepts stay attached to their step. |
| Candidate lifecycle | `PlanningResult` exposes the original parsed input, validated candidates with original zero-based indices, selection, reserves, overflow, grounded and exploratory globals, audit, rich response and S0. A failed result has an error and an absent production plan. Only the selected S0 goes to a consumer. |
| Caps | `PlannerConfig` enforces 1 ≤ execution ≤ candidates ≤ 12. New research defaults to 12 candidates and at most four selections. Overflow contains valid steps past the candidate cap. Invalid steps have separate paths. |
| Selection | `selection.py` implements first-four (the new research default), ascending priority and lexical diversity. `scripts/planning_mining/selection_v1.py` contains both additional experimental selectors, their weights, exhaustive subset scoring and fallback labels. Debug profiles are keyed by a hash of the normalized historical question. |
| Interface | `generation.py` prepares immutable requests, schema instructions and a manifest. `campaign.py` owns scheduling outcomes and retries. `checkpoints.py` owns persistence. `replay.py` and `stage1b_lab.ipynb` use these modules offline. |

## Offline entry points

Run the following in Windows PowerShell from the repository root. The image supplies the repository dependencies. The checkout supplies all imported source and tests. For a new machine, build the repository Dockerfile and substitute the resulting image tag.

```powershell
Set-Location cost-aware-pipeline
$handoff = 'C:\src\handoffs\scientific-rag-stage1b'
$image = 'scientific-rag-planning-study:base'
$mounts = @('--rm','--network','none','-v',"${PWD}:/app:ro",'-v',"${handoff}:/handoff:ro",'-e','STAGE1B_HANDOFF=/handoff')
docker run @mounts $image python -m scripts.planning_mining.replay /handoff
docker run @mounts $image python -m unittest -v tests.test_stage1b_campaign tests.test_stage1b_planning tests.test_planning_mining_study
```

To keep all regenerated rows, use a new private output folder outside the handoff. The CLI checks the immutable bundle and refuses an existing destination.

```powershell
$exportRoot = New-Item -ItemType Directory -Path (Join-Path $env:TEMP ('stage1b-' + [guid]::NewGuid()))
docker run @mounts -v "${exportRoot}:/out" $image python -m scripts.planning_mining.replay /handoff --output /out/replay
```

For Colab, upload the local reviewed source revision and original handoff separately. In a Python 3.11 runtime with the app at `/content/scientific-rag/cost-aware-pipeline`, install the application requirements in a setup cell, then run the thin notebook. The first code cell accepts local paths or a mounted Drive. Use a local filesystem for active checkpoint writes. Copy completed exports to Drive. Advisory locking and durable rename depend on filesystem support.

```python
%cd /content/scientific-rag/cost-aware-pipeline
%pip install -r requirements.txt
%env STAGE1B_REPO=/content/scientific-rag
%env STAGE1B_HANDOFF=/content/handoff
```

For a quick offline projection in a configured application interpreter:

```python
from scientific_rag.planning.configuration import PlannerConfig
from scientific_rag.planning.planner import plan_from_raw

settings = PlannerConfig()
result = plan_from_raw(parsed_s2_payload, original_question, "s2", settings)
if result.error:
    raise ValueError("Inspect the private validation audit")
selected_s0 = result.production_plan
```

## Generation, persistence and accounting

Shared projection schedules one S2 generation per question, prompt and repetition. Independent mode schedules one generation per requested schema. The notebook's alternating generation order is preserved. The default projection arm is S2. Request `schema_arms=("s0","s1","s2")` for all representations. Explicit expansion appends the original experimental size instruction to the schema instructions. The stored prompt stays byte-identical. Expansion is off by default.

New manifests use checkpoint contract v3, schema version 1 and selector version 1. Supply the actual source revision to `run_campaign`. Settings include the single provider/model, output token cap, both timeouts, selection and recovery policies, repetitions, schema arms, expansion and absolute attempt limits. The manifest includes schema, prompt, question text and fully rendered message hashes alongside the scheduled IDs. Resume requires equality of the entire manifest. Historical v2 manifests, results and available checkpoint records are read-only inputs. Use the offline replay CLI for the two supplied result files. No v2 per-call checkpoint files were supplied.

A new campaign uses a private directory and an OS file lock across the entire run. The runner atomically replaces a checksummed journal while only appending events. A started event reserves one logical request before provider entry. A finished event stores the raw content and sanitized gateway attempt details before parsing. Results are deterministic projections of this journal. Missing or corrupt state in an existing campaign fails closed. A process death between provider entry and the finished event leaves a possibly billed in-flight request. A process death after the finished event can replay without a provider. A crash during first-time initialization before the empty journal is durable requires inspection and a new directory.

The runner is offline unless `live=True` and an explicit positive `max_logical_calls` are supplied. The default limit is zero. Each gateway invocation, including an explicit retry, consumes one logical allowance. Gateway attempts, token counts, provider-reported cost and unknown charge status are recorded separately. A logical request limit cannot establish a dollar or physical-transmission ceiling. The legacy gateway can observe its own attempts. Upstream execution or billing after a timeout can remain unknown. Missing usage and cost stay unknown.

For separately authorized generation, configure a dedicated research process. Specify `LLM_ROUTING_POLICY=legacy`, `LLM_PROVIDER_ORDER_ORCHESTRATOR=openrouter`, `OPENROUTER_MODEL_ORCHESTRATOR=openai/gpt-oss-120b`, `LLM_OPENROUTER_TIMEOUT_SECONDS=90` and `LLM_REQUEST_TIMEOUT_SECONDS=120`. Use the repository's environment-based secret handling. Groq uses its corresponding provider, model and timeout variables. The adapter verifies effective routing and timeouts and uses a bounded-output gateway call. Production environment settings are untouched. The gateway disables SDK retries. Its legacy OpenRouter route does not expose upstream routing details.

Each scheduled job gets at most one provider invocation per runner invocation. Quota/429 stops the campaign. Typed transient failures and uncertain in-flight attempts remain pending. Use `retry_ids={call_id}` only after reviewing the possible charge, with an existing allowance and a configured `max_attempts_per_call` above one. An optional monotonic deadline bounds the remaining wait. Parser, schema and permanent provider failures are terminal unless explicitly retried. A job with any successful projection reuses the immutable original generation for all arms. Completed rows never trigger a fresh request. The new parser requires complete JSON, optionally fenced. V2 replay starts from the archived parsed payload.

Raw content, questions, validated steps and audits are **private research data**. Use a local access-controlled directory outside Git. Console output from the replay command contains aggregate results. Provider exception messages, headers and environment variables are excluded from attempt records. The runner refuses recognized credentials in inputs and quarantines credential-bearing output with a digest. Protect and inspect these files before sharing.

For progress logging, pass an optional `on_event` callback to `run_campaign`. It receives request and attempt numbers after each durable write. Finished events also report the number of captured gateway attempts and the charge status. The callback receives neither question text nor model output.

## Compatibility and rollback

Stage 1B-R adds journal version 4 with a persistent random campaign UUID and a separate
configuration fingerprint. Identity and attempts share one atomic checksum-protected record.
Existing v3 journals retain their original configuration-derived ID on resume. Their
pre-existing collisions cannot be resolved from settings alone. Keep each old campaign
directory as an independent archive and investigate conflicting aggregation keys.
Any subsequent write upgrades that journal to v4 while preserving its ID and event history.
New campaign UUIDs enter the canonical selector row identity. Conflicting duplicate
campaign/row keys are rejected during aggregation.

The v2 flat and v3 nested configuration readers preserve expansion metadata in selector
exports. New result rows include prompt hashes, parsed input, strict validation audits and
measured duration. Missing durations on older cached records remain null.

Accounting exposes logical invocations, total trace records, skipped records, observed
non-skipped attempts, incomplete traces and requests with unknown charges. Observed
attempts cannot establish physical transmission or billing. Nonfinite cost and telemetry
become null. Invalid JSON constants and malformed content blocks produce terminal parser
errors, and completed raw responses remain replayable without another call. Recognized
credentials anywhere in a provider reply quarantine the reply before persistence.

For an uploaded source archive, set `STAGE1B_SOURCE_REVISION` to the full verified commit
associated with the archive. This is an owner-supplied provenance assertion. The helper
validates its format. A checkout can resolve HEAD directly. Active notebooks use
`STAGE1B_LOCAL_CHECKPOINT` (default `/tmp/stage1b-campaign`) for the journal, even when
Drive is mounted. After the runner returns and releases its lock, copy the entire directory
to a new private persistent backup. Restore the complete backup to local storage before
resuming with the same questions and settings. A copied journal retains the same campaign
identity and represents a resume. Start with a new empty directory for an independent run.

`schedule_summary(questions, config)` reports logical generation and projection counts
without invoking a provider. The absolute lifetime budget includes explicit retries.
Increasing it on resume is rejected. Exhausted campaigns can be replayed and exported.
Additional spending requires a separately approved campaign and allowance. No automated
budget amendment is provided.

Historical strict validation uses the notebook's Pydantic coercions before strict final
validation. For example, a valid priority string may normalize to an integer. Raw-type
strictness would require a separately versioned experiment.

Keep the original Orchestrator entry points to retain deployed behavior. The research API returns a separate selected plan. Use a fresh copy when passing it to the existing mutating source policy. Reserves have no execution path. Rollback consists of discontinuing the research entry point or reverting the local Stage 1B changes. There are no dependency changes, cache invalidations, pipeline-version changes, migrations or deployment steps for this stage.

### Response-boundary hardening (2026-12-06)

The research runner accepts text strings and text blocks, ignoring recognized `reasoning`,
`thinking` and `redacted_thinking` metadata blocks. Missing/non-string text and unknown
block shapes remain parser errors. Parsed JSON must be finite, UTF-8 representable and
at most 64 container levels deep. Invalid Unicode in raw evidence is backslash escaped;
unsupported objects, excessive object nesting and oversized integers receive safe markers.
These representations preserve inspectable evidence without exporting an invalid plan.
A completed malformed response is terminal on ordinary resume; later eligible jobs can
proceed. Successful generations are never automatically repeated.

Credential quarantine scans raw values, JSON string tokens and decoded plan values before
saving a new reply, including split text blocks. Cached replies are screened again before
export. Existing historical journals are not rewritten; keep old private evidence protected.
Detection covers configured credentials and recognized token patterns, not every unknown
or arbitrarily obfuscated secret. Missing/invalid costs remain unknown. Telemetry integers
outside the nonnegative signed-64-bit range become unknown. Only literal `skipped=False`
counts as an observed attempt; `True` counts as skipped, and absent/invalid flags count in
neither category. The difference from total trace records is unknown trace classification.
Empty or malformed traces are incomplete, independent of billing uncertainty.
Async preflight is bounded by the remaining timeout, and the deadline is checked again
before reserving or invoking a provider. No retry or allowance extension is introduced.

Legacy V3 journal compatibility requires the **exact original manifest**, including
`code_version`. Upgrading source and using its new revision will fail manifest equality;
the default notebook cannot transparently resume an old-revision campaign. Do not assert
an old revision for new code, edit manifests, or silently migrate them. Preserve a complete
private backup and inspect the old manifest/journal read-only. Replay with its verified
original source/environment when needed; any cross-revision migration requires a separate,
explicit provenance-preserving procedure. This patch supplies no such migration. Frozen
V2 replay is unaffected. Local `/tmp` checkpoints are not persistent backups; copy the
whole unlocked directory to private durable storage as described above.
