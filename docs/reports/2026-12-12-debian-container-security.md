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
production recipe already removes its packaging tools. A green full
candidate image scan remains required.

A routine full candidate image build and image-based application verification
were blocked by dependency download failures in this environment. No
provider requests, deployment or merge took place. Rollback is a revert of
the Dockerfile change, with any proposed replacement image subject to the
same package verification and unchanged security scan.
