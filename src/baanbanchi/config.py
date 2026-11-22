from enum import StrEnum
from pathlib import Path
from typing import Annotated, Literal, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

Threshold = Annotated[float, Field(ge=0.0, le=1.0)]


class _Model(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class StageKind(StrEnum):
    REGEX = "regex"
    CACHE = "cache"
    VECTOR = "vector"
    LLM = "llm"


class PromptVariant(StrEnum):
    ZERO_SHOT = "zero_shot"
    FEW_SHOT = "few_shot"


class OutputMode(StrEnum):
    JSON_SCHEMA = "json_schema"
    JSON_OBJECT = "json_object"


class EmbeddingProvider(StrEnum):
    HASHING = "hashing"
    OPENAI = "openai"


class EmbeddingConfig(_Model):
    provider: EmbeddingProvider = EmbeddingProvider.HASHING
    model: str = "text-embedding-3-small"
    dimensions: int = Field(default=512, gt=0)


class RegexStageConfig(_Model):
    kind: Literal["regex"] = "regex"
    threshold: Threshold = 0.9


class CacheStageConfig(_Model):
    kind: Literal["cache"] = "cache"
    threshold: Threshold = 1.0


class VectorStageConfig(_Model):
    kind: Literal["vector"] = "vector"
    threshold: Threshold = 0.85
    neighbours: int = Field(default=5, gt=0)
    embedding: EmbeddingConfig = EmbeddingConfig()


class LLMStageConfig(_Model):
    kind: Literal["llm"] = "llm"
    threshold: Threshold = 0.0
    model: str = "gpt-4o-mini"
    prompt: PromptVariant = PromptVariant.ZERO_SHOT
    output: OutputMode = OutputMode.JSON_SCHEMA
    few_shot_examples: int = Field(default=8, ge=0)
    max_retries: int = Field(default=1, ge=0)
    temperature: float = Field(default=0.0, ge=0.0, le=2.0)


StageConfig = Annotated[
    RegexStageConfig | CacheStageConfig | VectorStageConfig | LLMStageConfig,
    Field(discriminator="kind"),
]


class PipelineConfig(_Model):
    name: str
    description: str = ""
    stages: tuple[StageConfig, ...]

    @model_validator(mode="after")
    def _check_stages(self) -> Self:
        if not self.stages:
            raise ValueError("at least one stage is required")
        kinds = [stage.kind for stage in self.stages]
        if len(kinds) != len(set(kinds)):
            raise ValueError(f"each stage kind may appear once, got {kinds}")
        if "llm" in kinds and kinds[-1] != "llm":
            raise ValueError("the llm stage must be the last stage")
        return self

    @property
    def llm(self) -> LLMStageConfig | None:
        return next((s for s in self.stages if isinstance(s, LLMStageConfig)), None)

    def with_threshold(self, kind: str, threshold: float) -> Self:
        if kind not in {stage.kind for stage in self.stages}:
            raise ValueError(f"{self.name} has no {kind} stage")
        stages = tuple(
            stage.model_copy(update={"threshold": threshold}) if stage.kind == kind else stage
            for stage in self.stages
        )
        data = {**self.model_dump(), "name": f"{self.name}-{kind}-{threshold:g}"}
        data["stages"] = [stage.model_dump() for stage in stages]
        return self.model_validate(data)


def load_config(path: Path) -> PipelineConfig:
    with path.open(encoding="utf-8") as handle:
        return PipelineConfig.model_validate(yaml.safe_load(handle))
