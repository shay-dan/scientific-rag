# Debian container security refresh

12 December 2026. Local R12 review on `agent/r12-container-glibc`.
The base is public main `790e9f076dfc420f4dcfa16b2289eb1c3e9a4af8`.
The image recipe correction is `63569f490cf470116b8100672fe4ee7c090af1c9`.

## Reproduction and correction

The shared-planning branch contains the OpenSSL refresh introduced by
`6435e11`. Its Security scan found glibc CVE-2026-136270. The ingestion
branch predates that refresh and also reported the two OpenSSL findings.
Both source and dependency jobs passed. [Planning Security run](https://github.com/shay-dan/scientific-rag/actions/runs/49000101613) · [Ingestion Security run](https://github.com/shay-dan/scientific-rag/actions/runs/49000106024)

Rerunning Security on the exact public main SHA performed a fresh hosted
production build. Source and dependencies passed. The image scan failed on
glibc `2.41-12+deb13u5`. Neither target OpenSSL CVE appeared in that scan.
[Fresh main Security run, attempt 2](https://github.com/shay-dan/scientific-rag/actions/runs/48256625177/attempts/2)

The correction adds `libc6` and `libc-bin` to the existing Debian package
refresh. The Debian Trixie Security repository installed `2.41-12+deb13u6`
for both. The existing `openssl`, `libssl3t64` and
`openssl-provider-legacy` refresh installed `3.5.10-1~deb13u1`. Debian lists
these as the fixed builds. [glibc advisory](https://security-tracker.debian.org/tracker/CVE-2026-136270) · [OpenSSL CVE-2026-107494](https://security-tracker.debian.org/tracker/CVE-2026-107494) · [OpenSSL CVE-2026-124709](https://security-tracker.debian.org/tracker/CVE-2026-124709)

The Python requirements, constraints, image user and GitHub Security gates
keep their existing configuration. The patch changes only the OS package
refresh and its documentation. It requires no schema, cache or API change.

## Validation and limit

The fresh local full builds used `docker build --pull --no-cache` against
`python:3.11-slim` base digest
`sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34`.
Both completed the Debian step. The main build stopped at a PyPI file
download read timeout and the candidate at PyPI DNS resolution.
The hosted rebuild provided the full main comparison.

The corrected package layer was built from that same base and Dockerfile
prefix. `dpkg-query -W libc6 libc-bin libssl3t64 openssl openssl-provider-legacy`
verified the installed fixed versions. Trivy 0.70.0 with the 12 December
13:08 UTC database, `--severity HIGH,CRITICAL --ignore-unfixed --exit-code 1`,
found zero Debian OS findings. The intermediate image scan exited 1 for
two Python build-tool findings (jaraco.context and wheel). The complete
production recipe already removes its packaging tools.

## Offline runtime validation

To recover from the PyPI failures, assembled an offline runtime with the
corrected Debian layer, application checkout and the already installed Python
distributions from the maintained application image at
bc053c12916c1d52cf8745e864a4ee84b9a03035. Its requirements and constraints
matched the current checkout after newline normalization. The assembly used
the production packaging-tool removal and application user setup. The offline
runtime image digest was
sha256:23cf07bac93786feecdf7b0413a2a83c7e521b4f837ab741494d9cbc6d1ac6d2.
Trivy used the same scanner, database and failure policy as the package
layer. It exited 0 with zero HIGH or CRITICAL vulnerability findings and
no reported secrets. This verifies the corrected runtime with cached
distributions. A fresh build through public PyPI and a standard Security
workflow on the unpublished candidate remain pending.

| Offline verification in the corrected runtime | Collected | Passed | Failed | Skipped |
|---|---:|---:|---:|---:|
| python -m unittest -v tests.test_api_contracts tests.test_auth | 35 | 35 | 0 | 0 |
| RUN_INTEGRATION_TESTS=1 python -m unittest discover -s tests/integration -t . -v | 59 | 59 | 0 | 0 |

The full deterministic command python -m unittest discover -s tests -v
was started and stopped after reproducing the existing heartbeat cancellation
stall in test_transient_renewal_errors_do_not_cancel. It had no final count.
The isolated heartbeat change and its successful application CI are on
draft PR [#37](https://github.com/shay-dan/scientific-rag/pull/37), separate
from the container branch. The PR's Security job reproduced the glibc
finding on the unchanged main image.

No provider requests, deployment or merge took place. Rollback is a revert
of the Dockerfile change, with any replacement image subject to the same
package verification and unchanged security scan.
