from pydantic import BaseModel, ConfigDict

from baanbanchi.domain import Category, Transaction, TransactionType
from baanbanchi.eval.metrics import ExampleOutcome, UsageTotals
from baanbanchi.pipeline import Outcome, StageAttempt


class _Record(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class TransactionRecord(_Record):
    item: str
    amount_satang: int
    category: Category
    type: TransactionType

    @classmethod
    def from_transaction(cls, transaction: Transaction) -> "TransactionRecord":
        return cls(
            item=transaction.item,
            amount_satang=transaction.amount_satang,
            category=transaction.category,
            type=transaction.type,
        )


class AttemptRecord(_Record):
    stage: str
    outcome: Outcome
    latency_ms: float
    confidence: float | None
    usage: UsageTotals
    detail: str | None

    @classmethod
    def from_attempt(cls, attempt: StageAttempt) -> "AttemptRecord":
        return cls(
            stage=attempt.stage,
            outcome=attempt.outcome,
            latency_ms=attempt.latency_ms,
            confidence=attempt.confidence,
            usage=UsageTotals.from_usage(attempt.usage),
            detail=attempt.detail,
        )


class PredictionRecord(_Record):
    id: str
    text: str
    tags: tuple[str, ...]
    gold: tuple[TransactionRecord, ...]
    predicted: tuple[TransactionRecord, ...]
    decided_by: str | None
    attempts: tuple[AttemptRecord, ...]
    latency_ms: float
    exact_match: bool

    @classmethod
    def from_outcome(cls, outcome: ExampleOutcome) -> "PredictionRecord":
        example, result = outcome.example, outcome.result
        return cls(
            id=example.id,
            text=example.text,
            tags=tuple(sorted(example.tags)),
            gold=tuple(TransactionRecord.from_transaction(t) for t in example.transactions),
            predicted=tuple(TransactionRecord.from_transaction(t) for t in result.transactions),
            decided_by=result.decided_by,
            attempts=tuple(AttemptRecord.from_attempt(a) for a in result.attempts),
            latency_ms=result.latency_ms,
            exact_match=outcome.exact_match,
        )
