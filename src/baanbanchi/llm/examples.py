from dataclasses import dataclass

from baanbanchi.domain import Transaction


@dataclass(frozen=True, slots=True)
class LabeledExample:
    text: str
    transactions: tuple[Transaction, ...]
