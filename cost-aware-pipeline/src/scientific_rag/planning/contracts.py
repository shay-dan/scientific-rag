"""The opt-in planning boundary. Only production_plan is passed to a miner."""
from dataclasses import dataclass
from typing import Any, Callable, TypedDict

from ..domain import QueryPlan, QuestionEntity


class Candidate(TypedDict):
    index: int
    step: dict[str, Any]


Selection = tuple[list[Candidate], list[Candidate], str]
ExperimentalSelector = Callable[[list[Candidate], dict, int, str], Selection]


@dataclass
class PlanningResult:
    raw: Any
    schema: str
    candidate_pool: list[Candidate]
    selected: list[Candidate]
    reserves: list[Candidate]
    overflow: list[Candidate]
    grounded_entities: list[QuestionEntity]
    exploratory_globals: list[QuestionEntity]
    requested_selector: str
    actual_selector: str | None
    audit: dict[str, Any]
    rich_plan: QueryPlan | None
    production_plan: QueryPlan | None

    @property
    def error(self) -> str | None:
        return self.audit.get("error")
