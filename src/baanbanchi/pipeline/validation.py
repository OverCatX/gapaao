from collections.abc import Sequence
from typing import Protocol

from baanbanchi.domain import MAX_AMOUNT_SATANG, MAX_ITEM_LENGTH, Transaction


class Validator(Protocol):
    def errors(self, transactions: Sequence[Transaction]) -> list[str]: ...


class TransactionValidator:
    def errors(self, transactions: Sequence[Transaction]) -> list[str]:
        problems: list[str] = []
        for index, transaction in enumerate(transactions):
            problems.extend(f"[{index}] {problem}" for problem in self._check(transaction))
        return problems

    @staticmethod
    def _check(transaction: Transaction) -> list[str]:
        problems: list[str] = []
        if not 0 < transaction.amount_satang <= MAX_AMOUNT_SATANG:
            problems.append(f"amount out of range: {transaction.amount_satang}")
        item = transaction.item.strip()
        if not item:
            problems.append("item is empty")
        elif len(item) > MAX_ITEM_LENGTH:
            problems.append(f"item longer than {MAX_ITEM_LENGTH} characters")
        return problems
