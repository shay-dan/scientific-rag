# R2 follow-up — lease renewal cancellation

12 December 2026. Base `790e9f076dfc420f4dcfa16b2289eb1c3e9a4af8`.
Branch `agent/lifecycle-renewal-cancellation`. Scope is the lease heartbeat
and regression evidence. Pending owner review.

## Reproduction and cause

The accepted baseline and the two research tips have identical Git blobs for
`app/job_lifecycle.py` and `tests/test_job_lifecycle.py`. Ran their original
`LeaseDeadlineTests.test_connectivity_returning_before_deadline_keeps_execution`
four times per revision in Python 3.11.17 using one CPU, 512 MiB, no network and
read-only source mounts. Reused each revision's imported unittest module so the
measurement excludes import and container startup time.

| Revision | Original method, pass / fail | Event-controlled renewal continued after context exit began |
|---|---:|---:|
| Accepted main `790e9f0` | 4 / 0 | 3 / 3 |
| Agent B retrieval `9791c3c` | 4 / 0 | 3 / 3 |
| Subsystem C `bd841fb` | 3 / 1 | 3 / 3 |
| Isolated correction | 4 / 0 | 0 / 3 |

The Subsystem C original test failed its `lease.lost` assertion after 4.146 s.
Most passes took around 0.7–0.8 s. The separate controlled reproduction starts
a renewal, schedules its successful return and context exit on the same event
loop turn, and detects whether another heartbeat begins. The new regression
uses an explicit cancellation callback so it also reproduces in unittest's
debug event loop. It failed before the production change because renewal
continued after cancellation.

The failure is a runtime cancellation race on the supported Python 3.11
environment. The heartbeat was awaiting a child renewal through
`asyncio.wait_for`. When the child completes as cancellation reaches the
waiter, `wait_for` can return the result and consume the cancellation.
`LeaseKeeper.__aexit__` is then still awaiting a live heartbeat. In the
original test, the heartbeat can eventually exhaust the finite scripted
renewals, causing renewal failures and lease loss after the intended exit.
The scheduler governs when the race occurs. The event-controlled result
establishes the runtime behavior independently of container contention.

## Correction and scope

Use `asyncio.timeout` around a direct await of `renew_lease` in the heartbeat task.
This retains the same computed renewal deadline and propagates task
cancellation without the child/waiter handoff. Existing definitive fencing,
timeout and unverifiable-lease handling remain in force. The original
assertions and timeout settings are preserved. The regression asserts that
cancellation completes and no subsequent renewal starts.

Changed application files are `app/job_lifecycle.py` and
`tests/test_job_lifecycle.py` within `cost-aware-pipeline/`. There is no
dependency, schema or API version change. The correction affects heartbeat
shutdown only, with no cache namespace, pipeline version, provider route
or reservation change. Roll back by reverting the isolated correction commit.

## Executed verification

Tests ran in `scientific-rag-agent-b:base` using Python 3.11.17. Application
suites used `--network none`. The targeted integration suite used a disposable
PostgreSQL 16/pgvector and Redis 7 internal-only Docker network, with provider
activity replaced by deterministic fakes.

| Command, from the application directory in Docker | Collected | Passed | Failed or errored | Skipped |
|---|---:|---:|---:|---:|
| Before correction: `python -m unittest -v tests.test_job_lifecycle.LeaseKeeperTests.test_cancellation_propagates_when_renewal_completes` | 1 | 0 | 1 | 0 |
| `python -m unittest -v tests.test_job_lifecycle` | 19 | 19 | 0 | 0 |
| Repository CI discovery: `python -m unittest discover -s tests -v` | 1,278 | 1,218 | 0 | 60 |
| `RUN_INTEGRATION_TESTS=1 python -m unittest -v tests.integration.test_job_lifecycle_integration tests.integration.test_r2_defect_reproduction` | 35 | 35 | 0 | 0 |

`alembic upgrade head` and `alembic current --check-heads` succeeded on the fixture
database, whose head was `20261111_0002`. An initial full-suite invocation with
`-t .` collected 1,272 entries (1,211 passed, one import error, 60 skipped).
That invocation imports the stage-deadline module under a package name even
though it uses a top-level test support import. The repository CI command
resolved the helper and passed. An initial subprocess timing probe included
import time and was discarded in favor of the warm-module measurements above.

No provider calls were made. The remaining step is engineering review of this
isolated branch before any integration.
