"""Single-writer v3 campaign storage and read-only historical record readers."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import tempfile
from uuid import UUID, uuid4

from scientific_rag.planning.configuration import PlannerConfig, Question
from scientific_rag.planning.generation import digest, schedule
from scientific_rag.planning.prompts import PROMPTS
from scientific_rag.planning.schemas import SCHEMAS


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def atomic_json(path: Path, data) -> None:
    """Replace only after a complete, flushed JSON document exists on the same filesystem."""
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".writing-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as out:
            json.dump(data, out, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":"))
            out.flush()
            os.fsync(out.fileno())
        os.replace(tmp, path)
        if os.name == "posix":
            fd = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
    finally:
        Path(tmp).unlink(missing_ok=True)


@contextmanager
def single_writer(directory: Path):
    directory.mkdir(parents=True, mode=0o700, exist_ok=True)
    # Keep the inode across runs. Closing the handle releases the OS lock even on process death.
    with (directory / ".writer.lock").open("a+b") as lock:
        if os.name == "nt":
            import msvcrt
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


class CampaignStore:
    def __init__(self, directory: Path):
        self.directory = directory
        self.path = directory / "journal.json"

    def locked(self):
        return single_writer(self.directory)

    def load(self, manifest: dict) -> list:
        path = self.directory / "manifest.json"
        if not path.exists():
            if any(f.name != ".writer.lock" for f in self.directory.iterdir()):
                raise ValueError("Refusing to initialize over existing campaign files")
            atomic_json(path, manifest)
            self.campaign_id = uuid4().hex
            self.save(manifest, [])
        if read_json(path) != manifest:
            raise ValueError("Resume manifest mismatch")
        journal = read_json(self.path)
        if journal.get("version") not in (3, 4):
            raise ValueError("Unsupported campaign journal version")
        if journal["version"] == 4 and journal.get("configuration_fingerprint") != digest(manifest):
            raise ValueError("Campaign configuration fingerprint mismatch")
        if journal["version"] == 3:
            self.campaign_id = digest(manifest)[:32]
            checksum_input = [manifest, journal["events"]]
        else:
            self.campaign_id = journal["campaign_id"]
            if UUID(self.campaign_id).hex != self.campaign_id:
                raise ValueError("Invalid campaign identity")
            checksum_input = [manifest, self.campaign_id, journal["events"]]
        if journal["checksum"] != digest(checksum_input):
            raise ValueError("Campaign journal checksum mismatch")
        return journal["events"]

    def save(self, manifest: dict, events: list) -> None:
        atomic_json(self.path, {"version": 4, "campaign_id": self.campaign_id,
                               "configuration_fingerprint": digest(manifest), "events": events,
                               "checksum": digest([manifest, self.campaign_id, events])})

    def export(self, rows: list) -> None:
        atomic_json(self.directory / "results.json", rows)


def read_v2_config(path: Path) -> tuple[dict, PlannerConfig]:
    record = read_json(path)
    if record.get("checkpoint_contract") != "v2":
        raise ValueError("Expected notebook v2 configuration")
    fields = set(PlannerConfig.model_fields) & record.keys()
    config = PlannerConfig.model_validate({k: record[k] for k in fields})
    if (record["prompts"] != {name: PROMPTS[name] for name in config.planner_variants}
            or record["schemas"] != {sid: cls.model_json_schema() for sid, cls in SCHEMAS.items()}
            or record["max_plan_steps"] != config.max_execution
            or record["question_ids"] != [q["id"] for q in record["questions"]]):
        raise ValueError("Invalid frozen notebook contract")
    schedule([Question.model_validate(q) for q in record["questions"]], config)
    return record, config


def read_v2_checkpoint(path: Path, campaign_id: str, call_id: str) -> dict:
    record = read_json(path)
    if (record["campaign_id"] != campaign_id or record["call_id"] != call_id or record["schema"] not in SCHEMAS
            or not {"seconds", "response", "error"} <= record.keys()):
        raise ValueError("Invalid v2 checkpoint")
    return record
