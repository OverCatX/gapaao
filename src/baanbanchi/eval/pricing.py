from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Protocol

import yaml
from pydantic import BaseModel, ConfigDict, Field

from baanbanchi.config import EmbeddingProvider, PipelineConfig, VectorStageConfig
from baanbanchi.pipeline import Usage

TOKENS_PER_MILLION = 1_000_000


class _PriceModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class ChatPrice(_PriceModel):
    input_per_million: float = Field(ge=0.0)
    output_per_million: float = Field(ge=0.0)

    def cost(self, usage: Usage) -> float:
        input_cost = usage.input_tokens * self.input_per_million
        output_cost = usage.output_tokens * self.output_per_million
        return (input_cost + output_cost) / TOKENS_PER_MILLION


class EmbeddingPrice(_PriceModel):
    per_million: float = Field(ge=0.0)

    def cost(self, usage: Usage) -> float:
        return usage.embedding_tokens * self.per_million / TOKENS_PER_MILLION


@dataclass(frozen=True, slots=True)
class BilledModels:
    chat: str | None
    embedding: str | None

    @classmethod
    def from_config(cls, config: PipelineConfig) -> "BilledModels":
        llm = config.llm
        return cls(chat=llm.model if llm else None, embedding=_billed_embedding_model(config))


class PriceTable(_PriceModel):
    as_of: date
    chat: dict[str, ChatPrice] = Field(default_factory=dict)
    embedding: dict[str, EmbeddingPrice] = Field(default_factory=dict)

    def cost(
        self, usage: Usage, chat_model: str | None, embedding_model: str | None
    ) -> float | None:
        # A kind of usage that occurred with an unknown or unpriced model yields None:
        # an incomplete cost is never reported as if it were complete.
        chat_cost = self._chat_cost(usage, chat_model)
        embedding_cost = self._embedding_cost(usage, embedding_model)
        if chat_cost is None or embedding_cost is None:
            return None
        return chat_cost + embedding_cost

    def estimator(self, models: BilledModels) -> "UsagePricer":
        return UsagePricer(self, models)

    def _chat_cost(self, usage: Usage, model: str | None) -> float | None:
        if not (usage.llm_calls or usage.input_tokens or usage.output_tokens):
            return 0.0
        price = self.chat.get(model) if model else None
        return price.cost(usage) if price else None

    def _embedding_cost(self, usage: Usage, model: str | None) -> float | None:
        if not usage.embedding_tokens:
            return 0.0
        price = self.embedding.get(model) if model else None
        return price.cost(usage) if price else None


class CostEstimator(Protocol):
    @property
    def as_of(self) -> date: ...

    def cost(self, usage: Usage) -> float | None: ...


@dataclass(frozen=True, slots=True)
class UsagePricer:
    prices: PriceTable
    models: BilledModels

    @property
    def as_of(self) -> date:
        return self.prices.as_of

    def cost(self, usage: Usage) -> float | None:
        return self.prices.cost(usage, self.models.chat, self.models.embedding)


def _billed_embedding_model(config: PipelineConfig) -> str | None:
    vector = next((s for s in config.stages if isinstance(s, VectorStageConfig)), None)
    if vector is None or vector.embedding.provider is EmbeddingProvider.HASHING:
        return None
    return vector.embedding.model


def load_price_table(path: Path) -> PriceTable:
    with path.open(encoding="utf-8") as handle:
        return PriceTable.model_validate(yaml.safe_load(handle))
