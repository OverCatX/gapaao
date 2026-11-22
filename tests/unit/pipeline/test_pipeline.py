from collections.abc import Iterator
from dataclasses import dataclass, field

import pytest

from baanbanchi.domain import Category, Transaction
from baanbanchi.pipeline import (
    ABSTAIN,
    Abstention,
    GatedStage,
    Outcome,
    StageError,
    StageOutput,
    StageResult,
    TieredPipeline,
    TransactionValidator,
    Usage,
)

RICE = Transaction(item="ข้าว", amount_satang=5000, category=Category.FOOD)
FREE = Transaction(item="ข้าว", amount_satang=0, category=Category.FOOD)


@dataclass
class ScriptedStage:
    name: str
    output: StageResult = ABSTAIN
    error: StageError | None = None
    calls: list[str] = field(default_factory=list)

    def run(self, text: str) -> StageResult:
        self.calls.append(text)
        if self.error is not None:
            raise self.error
        return self.output


@dataclass
class RecordingObserver:
    decisions: list[tuple[str, str]] = field(default_factory=list)

    def on_decided(self, text: str, stage: str, transactions: tuple[Transaction, ...]) -> None:
        self.decisions.append((text, stage))


def ticking_clock(step: float = 0.002) -> Iterator[float]:
    now = 0.0
    while True:
        yield now
        now += step


def build(*stages: GatedStage, observer: RecordingObserver | None = None) -> TieredPipeline:
    clock = ticking_clock()
    return TieredPipeline(
        stages,
        TransactionValidator(),
        observers=[observer] if observer else [],
        clock=lambda: next(clock),
    )


def test_first_confident_stage_decides_and_later_stages_are_skipped() -> None:
    first = ScriptedStage("regex", StageOutput((RICE,), confidence=0.95))
    second = ScriptedStage("llm", StageOutput((RICE,), confidence=1.0))

    result = build(GatedStage(first, 0.9), GatedStage(second, 0.0)).run("ข้าว 50")

    assert result.decided_by == "regex"
    assert result.transactions == (RICE,)
    assert second.calls == []
    assert [a.outcome for a in result.attempts] == [Outcome.ACCEPTED]


@pytest.mark.parametrize(
    ("first", "expected_outcome"),
    [
        (ScriptedStage("regex"), Outcome.ABSTAINED),
        (ScriptedStage("regex", StageOutput((RICE,), confidence=0.5)), Outcome.BELOW_THRESHOLD),
        (ScriptedStage("regex", StageOutput((FREE,), confidence=0.99)), Outcome.INVALID),
        (ScriptedStage("regex", error=StageError("boom")), Outcome.FAILED),
    ],
)
def test_falls_through_when_a_stage_cannot_decide(
    first: ScriptedStage, expected_outcome: Outcome
) -> None:
    fallback = ScriptedStage("llm", StageOutput((RICE,), confidence=1.0))

    result = build(GatedStage(first, 0.9), GatedStage(fallback, 0.0)).run("ข้าว 50")

    assert result.decided_by == "llm"
    assert [a.outcome for a in result.attempts] == [expected_outcome, Outcome.ACCEPTED]


def test_unresolved_when_no_stage_decides() -> None:
    result = build(GatedStage(ScriptedStage("regex"), 0.9)).run("สวัสดี")

    assert not result.resolved
    assert result.transactions == ()


def test_invalid_amount_is_rejected_by_validator() -> None:
    zero = Transaction(item="ข้าว", amount_satang=0, category=Category.FOOD)
    stage = ScriptedStage("regex", StageOutput((zero,), confidence=1.0))

    result = build(GatedStage(stage, 0.0)).run("ข้าว 0")

    assert result.attempts[0].outcome is Outcome.INVALID
    assert "amount out of range" in (result.attempts[0].detail or "")


def test_aggregates_latency_and_usage_across_attempts() -> None:
    usage = Usage(llm_calls=1, input_tokens=120, output_tokens=30)
    first = ScriptedStage("vector", StageOutput((RICE,), 0.2, Usage(embedding_tokens=8)))
    second = ScriptedStage("llm", StageOutput((RICE,), 1.0, usage))

    result = build(GatedStage(first, 0.9), GatedStage(second, 0.0)).run("ข้าว 50")

    assert result.latency_ms == pytest.approx(4.0)
    assert result.usage == usage + Usage(embedding_tokens=8)


def test_observers_are_notified_only_on_decision() -> None:
    observer = RecordingObserver()
    stage = ScriptedStage("llm", StageOutput((RICE,), 1.0))

    pipeline = build(GatedStage(stage, 0.0), observer=observer)
    pipeline.run("ข้าว 50")

    assert observer.decisions == [("ข้าว 50", "llm")]


@pytest.mark.parametrize("value", [-0.1, 1.1])
def test_rejects_out_of_range_threshold(value: float) -> None:
    with pytest.raises(ValueError, match="threshold"):
        GatedStage(ScriptedStage("regex"), value)


def test_rejects_empty_pipeline() -> None:
    with pytest.raises(ValueError, match="at least one stage"):
        TieredPipeline([], TransactionValidator())


def test_failed_attempt_keeps_the_usage_it_spent() -> None:
    spent = Usage(llm_calls=2, input_tokens=300, output_tokens=40)
    stage = ScriptedStage("llm", error=StageError("invalid output", spent))

    result = build(GatedStage(stage, 0.0)).run("ข้าว 50")

    assert result.attempts[0].outcome is Outcome.FAILED
    assert result.usage == spent


def test_an_empty_answer_is_a_decision_that_the_message_is_not_a_transaction() -> None:
    stage = ScriptedStage("llm", StageOutput((), confidence=1.0))

    result = build(GatedStage(stage, 0.0)).run("สวัสดีครับ")

    assert result.resolved
    assert result.transactions == ()


def test_abstaining_stage_still_reports_the_usage_it_spent() -> None:
    stage = ScriptedStage("vector", Abstention(Usage(embedding_tokens=6)))

    result = build(GatedStage(stage, 0.0)).run("ข้าว 50")

    assert result.attempts[0].outcome is Outcome.ABSTAINED
    assert result.usage == Usage(embedding_tokens=6)
