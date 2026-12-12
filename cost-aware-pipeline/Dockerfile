FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src

WORKDIR /app
# R4: commit recorded in evaluation provenance (docker build --build-arg GIT_SHA=$(git rev-parse HEAD)).
ARG GIT_SHA=unknown
ENV SCIENTIFIC_RAG_GIT_SHA=${GIT_SHA}
# Refresh affected base-image packages from Debian security repositories.
# Refresh libc6 and libc-bin together for CVE-2026-136270.
# Upgrading openssl also upgrades its libssl3t64 and openssl-provider-legacy
# dependencies, fixing CVE-2026-107494 and CVE-2026-124709.
RUN apt-get update \
    && apt-get install -y --no-install-recommends --only-upgrade libc6 libc-bin zlib1g libzstd1 openssl \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt constraints.txt ./
RUN pip install --no-cache-dir -r requirements.txt \
    && python -m pip uninstall --yes pip setuptools wheel
COPY . .
RUN useradd --create-home --uid 1000 appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=3)"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
