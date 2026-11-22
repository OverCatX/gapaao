import json
from collections.abc import Sequence
from decimal import Decimal
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator

from baanbanchi.config import OutputMode
from baanbanchi.domain import (
    MAX_AMOUNT_SATANG,
    MAX_ITEM_LENGTH,
    SATANG_PER_BAHT,
    Category,
    Transaction,
    TransactionType,
    to_baht,
    to_satang,
)

JSON_SCHEMA_NAME = "expense_transactions"
MIN_AMOUNT_SATANG = 1

ItemText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_ITEM_LENGTH)
]


class LLMTransaction(BaseModel):
    model_config = ConfigDict(frozen=True)

    item: ItemText
    amount_baht: Decimal
    category: Category
    type: TransactionType

    @field_validator("amount_baht")
    @classmethod
    def _within_domain_range(cls, amount: Decimal) -> Decimal:
        if not MIN_AMOUNT_SATANG <= to_satang(amount) <= MAX_AMOUNT_SATANG:
            low, high = to_baht(MIN_AMOUNT_SATANG), to_baht(MAX_AMOUNT_SATANG)
            raise ValueError(f"amount_baht must be between {low} and {high}")
        return amount

    def to_domain(self) -> Transaction:
        return Transaction(
            item=self.item,
            amount_satang=to_satang(self.amount_baht),
            category=self.category,
            type=self.type,
        )


class LLMOutput(BaseModel):
    model_config = ConfigDict(frozen=True)

    transactions: list[LLMTransaction]

    def to_domain(self) -> tuple[Transaction, ...]:
        return tuple(transaction.to_domain() for transaction in self.transactions)


def output_schema() -> dict[str, Any]:
    properties: dict[str, Any] = {
        "item": {"type": "string"},
        "amount_baht": {"type": "number", "exclusiveMinimum": 0},
        "category": {"type": "string", "enum": [category.value for category in Category]},
        "type": {"type": "string", "enum": [kind.value for kind in TransactionType]},
    }
    transaction = {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }
    return {
        "type": "object",
        "properties": {"transactions": {"type": "array", "items": transaction}},
        "required": ["transactions"],
        "additionalProperties": False,
    }


def response_format(mode: OutputMode) -> dict[str, Any]:
    match mode:
        case OutputMode.JSON_SCHEMA:
            return {
                "type": "json_schema",
                "json_schema": {
                    "name": JSON_SCHEMA_NAME,
                    "strict": True,
                    "schema": output_schema(),
                },
            }
        case OutputMode.JSON_OBJECT:
            return {"type": "json_object"}


def render_output(transactions: Sequence[Transaction]) -> str:
    """The exact JSON the model is expected to answer with for these transactions."""
    rendered = [
        {
            "item": transaction.item,
            "amount_baht": _baht(transaction.amount_satang),
            "category": transaction.category.value,
            "type": transaction.type.value,
        }
        for transaction in transactions
    ]
    return json.dumps({"transactions": rendered}, ensure_ascii=False)


def _baht(amount_satang: int) -> int | float:
    baht, satang = divmod(amount_satang, SATANG_PER_BAHT)
    return baht if satang == 0 else amount_satang / SATANG_PER_BAHT
