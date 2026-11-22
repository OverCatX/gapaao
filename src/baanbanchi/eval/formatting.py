from collections.abc import Iterable, Sequence

from baanbanchi.domain import Transaction, format_baht

MISSING = "n/a"
NO_TRANSACTIONS = "(none)"


def percent(value: float | None) -> str:
    return MISSING if value is None else f"{value * 100:.1f}%"


def decimal(value: float | None) -> str:
    return MISSING if value is None else f"{value:.1f}"


def usd(value: float | None) -> str:
    return MISSING if value is None else f"${value:.4f}"


def transactions(items: Sequence[Transaction]) -> str:
    if not items:
        return NO_TRANSACTIONS
    return "; ".join(_transaction(item) for item in items)


def _transaction(transaction: Transaction) -> str:
    amount = format_baht(transaction.amount_satang)
    return f"{transaction.item} {amount} [{transaction.category}/{transaction.type}]"


def table(headers: Sequence[str], rows: Iterable[Sequence[str]]) -> list[str]:
    lines = [_row(headers), _row(["---"] * len(headers))]
    lines.extend(_row(row) for row in rows)
    return lines


def _row(cells: Sequence[str]) -> str:
    return "| " + " | ".join(_cell(cell) for cell in cells) + " |"


def _cell(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ")
