from dataclasses import dataclass
from typing import Protocol

from baanbanchi.domain import Category


@dataclass(frozen=True, slots=True)
class AmountSpan:
    amount_satang: int
    start: int
    end: int


class AmountExtractor(Protocol):
    def extract(self, text: str) -> list[AmountSpan]: ...


class CategoryClassifier(Protocol):
    def classify(self, text: str) -> Category | None: ...
