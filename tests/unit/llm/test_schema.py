from collections.abc import Iterator
from typing import Any

import pytest
from pydantic import ValidationError

from baanbanchi.config import OutputMode
from baanbanchi.domain import (
    MAX_AMOUNT_SATANG,
    MAX_ITEM_LENGTH,
    Category,
    Transaction,
    TransactionType,
)
from baanbanchi.llm import LLMOutput, LLMTransaction, output_schema, render_output, response_format

RICE_REPLY = (
    '{"transactions": [{"item": " ค่าข้าว ", "amount_baht": AMOUNT, '
    '"category": "food", "type": "expense"}]}'
)


@pytest.mark.parametrize(
    ("amount", "satang"),
    [("50", 5000), ("65.5", 6550), ("12.345", 1235), ("0.005", 1), ('"120"', 12000)],
)
def test_amounts_convert_to_satang_rounding_half_up(amount: str, satang: int) -> None:
    content = RICE_REPLY.replace("AMOUNT", amount)

    (transaction,) = LLMOutput.model_validate_json(content).to_domain()

    assert transaction == Transaction("ค่าข้าว", satang, Category.FOOD, TransactionType.EXPENSE)


@pytest.mark.parametrize(
    "content",
    [
        "not json",
        "{}",
        '{"transactions": [{"item": "x", "amount_baht": 1, "category": "car", "type": "expense"}]}',
        '{"transactions": [{"item": "x", "amount_baht": 1, "category": "food", "type": "loan"}]}',
        '{"transactions": [{"item": "x", "amount_baht": "NaN", "category": "food", '
        '"type": "expense"}]}',
        '{"transactions": [{"item": "x", "category": "food", "type": "expense"}]}',
    ],
)
def test_invalid_output_is_rejected(content: str) -> None:
    with pytest.raises(ValidationError):
        LLMOutput.model_validate_json(content)


def _reply(item: str, amount: str) -> str:
    return (
        f'{{"transactions": [{{"item": "{item}", "amount_baht": {amount}, '
        '"category": "food", "type": "expense"}]}'
    )


@pytest.mark.parametrize(
    ("item", "amount", "field"),
    [
        ("ข้าว", "0", "amount_baht"),
        ("ข้าว", "-50", "amount_baht"),
        ("ข้าว", "0.004", "amount_baht"),
        ("ข้าว", "100000000.01", "amount_baht"),
        ("", "50", "item"),
        ("   ", "50", "item"),
        ("ข" * (MAX_ITEM_LENGTH + 1), "50", "item"),
    ],
    ids=["zero", "negative", "below-one-satang", "above-max", "empty", "blank", "too-long"],
)
def test_output_breaking_domain_rules_is_rejected(item: str, amount: str, field: str) -> None:
    with pytest.raises(ValidationError) as raised:
        LLMOutput.model_validate_json(_reply(item, amount))

    assert raised.value.errors()[0]["loc"] == ("transactions", 0, field)


def test_largest_allowed_amount_is_accepted() -> None:
    (transaction,) = LLMOutput.model_validate_json(_reply("คอนโด", "10000000")).to_domain()

    assert transaction.amount_satang == MAX_AMOUNT_SATANG


def test_strict_schema_requires_a_positive_amount() -> None:
    transaction = output_schema()["properties"]["transactions"]["items"]["properties"]

    assert transaction["amount_baht"] == {"type": "number", "exclusiveMinimum": 0}


def test_empty_transaction_list_is_valid() -> None:
    assert LLMOutput.model_validate_json('{"transactions": []}').to_domain() == ()


def _objects(schema: Any) -> Iterator[dict[str, Any]]:
    if isinstance(schema, dict):
        if schema.get("type") == "object":
            yield schema
        for value in schema.values():
            yield from _objects(value)


def test_strict_schema_requires_every_field_and_forbids_extras() -> None:
    objects = list(_objects(output_schema()))

    assert len(objects) == 2
    for schema in objects:
        assert schema["additionalProperties"] is False
        assert schema["required"] == list(schema["properties"])


def test_strict_schema_matches_the_model_and_enums() -> None:
    transaction = output_schema()["properties"]["transactions"]["items"]["properties"]

    assert list(transaction) == list(LLMTransaction.model_fields)
    assert transaction["category"]["enum"] == [category.value for category in Category]
    assert transaction["type"]["enum"] == [kind.value for kind in TransactionType]


def test_json_schema_response_format_is_strict() -> None:
    format_ = response_format(OutputMode.JSON_SCHEMA)

    assert format_["type"] == "json_schema"
    assert format_["json_schema"]["strict"] is True
    assert format_["json_schema"]["schema"] == output_schema()


def test_json_object_response_format() -> None:
    assert response_format(OutputMode.JSON_OBJECT) == {"type": "json_object"}


@pytest.mark.parametrize(
    "transactions",
    [
        (),
        (Transaction("ค่าข้าว", 5000, Category.FOOD),),
        (
            Transaction("กาแฟ", 13050, Category.FOOD),
            Transaction("เงินเดือน", 1_500_000, Category.SALARY, TransactionType.INCOME),
        ),
    ],
)
def test_rendered_output_parses_back_to_the_same_transactions(
    transactions: tuple[Transaction, ...],
) -> None:
    assert LLMOutput.model_validate_json(render_output(transactions)).to_domain() == transactions


def test_rendered_output_uses_plain_numbers_and_thai_text() -> None:
    rendered = render_output(
        (Transaction("ค่าข้าว", 5000, Category.FOOD), Transaction("ชา", 2550, Category.FOOD))
    )

    assert rendered == (
        '{"transactions": [{"item": "ค่าข้าว", "amount_baht": 50, "category": "food", '
        '"type": "expense"}, {"item": "ชา", "amount_baht": 25.5, "category": "food", '
        '"type": "expense"}]}'
    )
