from typing import Protocol

from baanbanchi.domain import Transaction


class PipelineObserver(Protocol):
    def on_decided(self, text: str, stage: str, transactions: tuple[Transaction, ...]) -> None: ...
