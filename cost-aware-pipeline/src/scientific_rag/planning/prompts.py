"""Load exact UTF-8 controls and render the historical schema instructions."""
import hashlib
import json
from pathlib import Path
from string import Formatter
from types import MappingProxyType

from langchain_core.output_parsers import JsonOutputParser

from .configuration import PlannerConfig, Schema
from .schemas import SCHEMAS

PROMPTS = MappingProxyType(json.loads(Path(__file__).with_name("prompts.json").read_text(encoding="utf-8")))
HASHES = {
    "ponytail_v3": "dffbfc0e552b9422f3da4607155ee2cde2636dd7a40a9aac7808c1aff58bfb23",
    "ponytail_v3_custom": "e1065dc0b1a4f6d1337b52660aee87e7b53630859f8944f310992d414dd79616",
    "ponytail_v3_hybrid": "c359575a467d8c9342a69062e5eafd1d8b74874b983e6aab58be4ea4436cf5eb",
}


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def validate_prompt(name: str, template: str) -> None:
    fields = [field for _, field, _, _ in Formatter().parse(template) if field is not None]
    if set(fields) != {"question", "format_instructions"} or sha256(template) != HASHES[name]:
        raise ValueError(f"Invalid frozen template for {name}")


def instructions(schema: Schema, config: PlannerConfig) -> str:
    text = JsonOutputParser(pydantic_object=SCHEMAS[schema]).get_format_instructions()
    if config.allow_candidate_expansion:
        text += (f"\nFor this experiment only, override any earlier plan-size limit: return 1-{config.max_candidates} "
                 "COMPLETE candidate research directions. An execution controller will choose at most "
                 f"{config.max_execution}. Do not add standalone keywords as plan items.")
    return text
