"""Offline preparation for a checkout or an owner-identified source archive."""
import os
from pathlib import Path
import re
import subprocess

from scientific_rag.planning.generation import schedule


def source_revision(root: Path) -> str:
    revision = os.environ.get("STAGE1B_SOURCE_REVISION")
    if not revision:
        revision = subprocess.check_output(
            ["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Supply the full verified archive commit in STAGE1B_SOURCE_REVISION")
    return revision


def schedule_summary(questions, config):
    jobs = schedule(questions, config)
    return {"unique_generations": len(jobs),
            "projection_rows": sum(len(job.targets) for job in jobs),
            "configured_lifetime_invocations": config.max_logical_calls,
            "initial_schedule_fits": len(jobs) <= config.max_logical_calls,
            "retry_allowance_is_shared": True}
