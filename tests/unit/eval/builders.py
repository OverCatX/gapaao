from collections.abc import Sequence

from baanbanchi.domain import Category, Transaction, TransactionType
from baanbanchi.eval import Dataset, ExampleOutcome, GoldExample
from baanbanchi.pipeline import Outcome, ParseResult, StageAttempt, Usage


def tx(
    item: str = "ข้าว",
    amount_satang: int = 5_000,
    category: Category = Category.FOOD,
    type_: TransactionType = TransactionType.EXPENSE,
) -> Transaction:
    return Transaction(item, amount_satang, category, type_)


def example(
    id_: str = "ex-1",
    transactions: Sequence[Transaction] = (),
    tags: Sequence[str] = (),
    text: str | None = None,
) -> GoldExample:
    return GoldExample(id_, text or f"text of {id_}", tuple(transactions), frozenset(tags))


def attempt(
    stage: str,
    outcome: Outcome = Outcome.ACCEPTED,
    latency_ms: float = 1.0,
    usage: Usage | None = None,
    confidence: float | None = None,
) -> StageAttempt:
    return StageAttempt(stage, outcome, latency_ms, confidence, usage or Usage())


def result(
    transactions: Sequence[Transaction] = (),
    decided_by: str | None = None,
    attempts: Sequence[StageAttempt] = (),
    text: str = "",
) -> ParseResult:
    return ParseResult(text, tuple(transactions), decided_by, tuple(attempts))


def decided(
    stage: str, transactions: Sequence[Transaction], latency_ms: float = 1.0
) -> ParseResult:
    return result(transactions, stage, [attempt(stage, latency_ms=latency_ms)])


def outcome(gold: GoldExample, parsed: ParseResult) -> ExampleOutcome:
    return ExampleOutcome(gold, parsed)


def dataset(examples: Sequence[GoldExample], name: str = "gold") -> Dataset:
    return Dataset(name, "abc123def456", tuple(examples))
