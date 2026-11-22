from dataclasses import dataclass, field
from typing import Protocol

from baanbanchi.domain import Transaction


@dataclass(frozen=True, slots=True)
class Usage:
    llm_calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    embedding_tokens: int = 0

    def __add__(self, other: "Usage") -> "Usage":
        return Usage(
            llm_calls=self.llm_calls + other.llm_calls,
            input_tokens=self.input_tokens + other.input_tokens,
            output_tokens=self.output_tokens + other.output_tokens,
            embedding_tokens=self.embedding_tokens + other.embedding_tokens,
        )


@dataclass(frozen=True, slots=True)
class StageOutput:
    transactions: tuple[Transaction, ...]
    confidence: float
    usage: Usage = field(default_factory=Usage)

    def __post_init__(self) -> None:
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError(f"confidence must be within [0, 1], got {self.confidence}")


@dataclass(frozen=True, slots=True)
class Abstention:
    usage: Usage = field(default_factory=Usage)


ABSTAIN = Abstention()
StageResult = StageOutput | Abstention


class StageError(Exception):
    """Recoverable failure: the pipeline records it and falls through to the next stage."""

    def __init__(self, message: str, usage: Usage | None = None) -> None:
        super().__init__(message)
        self.usage = usage or Usage()


class Stage(Protocol):
    @property
    def name(self) -> str: ...

    def run(self, text: str) -> StageResult: ...
