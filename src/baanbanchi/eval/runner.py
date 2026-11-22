from collections.abc import Callable
from typing import Protocol

from baanbanchi.eval.dataset import Dataset
from baanbanchi.eval.metrics import ExampleOutcome
from baanbanchi.pipeline import ParseResult

ProgressCallback = Callable[[int, int], None]


class Parser(Protocol):
    def run(self, text: str) -> ParseResult: ...


class Evaluator:
    def __init__(self, parser: Parser) -> None:
        self._parser = parser

    def run(
        self, dataset: Dataset, on_progress: ProgressCallback | None = None
    ) -> tuple[ExampleOutcome, ...]:
        outcomes: list[ExampleOutcome] = []
        total = len(dataset)
        for example in dataset.examples:
            outcomes.append(ExampleOutcome(example, self._parser.run(example.text)))
            if on_progress is not None:
                on_progress(len(outcomes), total)
        return tuple(outcomes)
