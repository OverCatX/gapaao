from dataclasses import dataclass, field
from enum import StrEnum
from functools import reduce

from baanbanchi.domain import Transaction
from baanbanchi.pipeline.stage import Usage


class Outcome(StrEnum):
    ACCEPTED = "accepted"
    BELOW_THRESHOLD = "below_threshold"
    INVALID = "invalid"
    ABSTAINED = "abstained"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class StageAttempt:
    stage: str
    outcome: Outcome
    latency_ms: float
    confidence: float | None = None
    usage: Usage = field(default_factory=Usage)
    detail: str | None = None


@dataclass(frozen=True, slots=True)
class ParseResult:
    text: str
    transactions: tuple[Transaction, ...]
    decided_by: str | None
    attempts: tuple[StageAttempt, ...]

    @property
    def resolved(self) -> bool:
        return self.decided_by is not None

    @property
    def latency_ms(self) -> float:
        return sum(attempt.latency_ms for attempt in self.attempts)

    @property
    def usage(self) -> Usage:
        return reduce(lambda total, attempt: total + attempt.usage, self.attempts, Usage())
