"""Validated settings for new research campaigns. No environment or provider access."""
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

Schema = Literal["s0", "s1", "s2"]
Prompt = Literal["ponytail_v3", "ponytail_v3_custom", "ponytail_v3_hybrid"]
Selector = Literal["first_four", "priority", "diversity", "coverage_aware", "weighted_priority"]
ValidationPolicy = Literal["strict", "salvage_valid_steps", "salvage_valid_components"]


class PlannerConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

    provider: Literal["openrouter", "groq"] = "openrouter"
    model: str = Field(default="openai/gpt-oss-120b", pattern=r"^[A-Za-z0-9._/-]+$")
    schema_mode: Literal["shared_projection", "independent"] = "shared_projection"
    schema_arms: tuple[Schema, ...] = ("s2",)
    planner_variants: tuple[Prompt, ...] = ("ponytail_v3",)
    validation_policy: ValidationPolicy = "salvage_valid_components"
    entity_policy: Literal["strict", "grounded_only"] = "grounded_only"
    selection_policy: Selector = "first_four"
    repetitions: int = Field(1, ge=1, strict=True)
    max_candidates: int = Field(12, ge=1, le=12, strict=True)
    max_execution: int = Field(4, ge=1, le=12, strict=True)
    allow_candidate_expansion: bool = False
    max_output_tokens: int = Field(4096, ge=1, strict=True)
    attempt_timeout: float = Field(90, gt=0)
    gateway_timeout: float = Field(120, gt=0)
    # Absolute lifetime limits, including explicit retries. Zero logical calls is offline.
    max_logical_calls: int = Field(0, ge=0, strict=True)
    max_attempts_per_call: int = Field(1, ge=1, strict=True)

    @model_validator(mode="after")
    def check_bounds(self) -> Self:
        for arms in (self.schema_arms, self.planner_variants):
            if not arms or len(set(arms)) != len(arms):
                raise ValueError("Arms must be nonempty and distinct")
        if self.max_execution > self.max_candidates or self.attempt_timeout > self.gateway_timeout:
            raise ValueError("Execution or attempt limit exceeds its enclosing limit")
        return self


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    id: str = Field(pattern=r"^[A-Za-z0-9_-]+$")
    question: str = Field(min_length=1)
