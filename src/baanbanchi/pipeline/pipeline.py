import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from baanbanchi.pipeline.ports import PipelineObserver
from baanbanchi.pipeline.result import Outcome, ParseResult, StageAttempt
from baanbanchi.pipeline.stage import Abstention, Stage, StageError, StageOutput
from baanbanchi.pipeline.validation import Validator

Clock = Callable[[], float]


@dataclass(frozen=True, slots=True)
class GatedStage:
    stage: Stage
    threshold: float

    def __post_init__(self) -> None:
        if not 0.0 <= self.threshold <= 1.0:
            raise ValueError(f"threshold must be within [0, 1], got {self.threshold}")


class TieredPipeline:
    def __init__(
        self,
        stages: Sequence[GatedStage],
        validator: Validator,
        observers: Sequence[PipelineObserver] = (),
        clock: Clock = time.perf_counter,
    ) -> None:
        if not stages:
            raise ValueError("a pipeline needs at least one stage")
        self._stages = tuple(stages)
        self._validator = validator
        self._observers = tuple(observers)
        self._clock = clock

    @property
    def stage_names(self) -> tuple[str, ...]:
        return tuple(gated.stage.name for gated in self._stages)

    def run(self, text: str) -> ParseResult:
        attempts: list[StageAttempt] = []
        for gated in self._stages:
            attempt, output = self._attempt(gated, text)
            attempts.append(attempt)
            if attempt.outcome is Outcome.ACCEPTED and output is not None:
                self._notify(text, gated.stage.name, output)
                return ParseResult(text, output.transactions, gated.stage.name, tuple(attempts))
        return ParseResult(text, (), None, tuple(attempts))

    def _attempt(self, gated: GatedStage, text: str) -> tuple[StageAttempt, StageOutput | None]:
        name = gated.stage.name
        started = self._clock()
        try:
            output = gated.stage.run(text)
        except StageError as error:
            failed = StageAttempt(
                name, Outcome.FAILED, self._elapsed(started), usage=error.usage, detail=str(error)
            )
            return failed, None
        latency = self._elapsed(started)

        if isinstance(output, Abstention):
            return StageAttempt(name, Outcome.ABSTAINED, latency, usage=output.usage), None
        if output.confidence < gated.threshold:
            outcome = Outcome.BELOW_THRESHOLD
            return StageAttempt(name, outcome, latency, output.confidence, output.usage), None
        if problems := self._validator.errors(output.transactions):
            detail = "; ".join(problems)
            attempt = StageAttempt(
                name, Outcome.INVALID, latency, output.confidence, output.usage, detail
            )
            return attempt, None
        attempt = StageAttempt(name, Outcome.ACCEPTED, latency, output.confidence, output.usage)
        return attempt, output

    def _elapsed(self, started: float) -> float:
        return (self._clock() - started) * 1000

    def _notify(self, text: str, stage: str, output: StageOutput) -> None:
        for observer in self._observers:
            observer.on_decided(text, stage, output.transactions)
