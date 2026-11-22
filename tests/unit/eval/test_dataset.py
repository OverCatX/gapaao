import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from baanbanchi.domain import Category, Transaction, TransactionType
from baanbanchi.eval import DatasetError, load_dataset


def _record(id_: str = "ex-1", **overrides: Any) -> dict[str, Any]:
    record: dict[str, Any] = {
        "id": id_,
        "text": "ค่าข้าว 50",
        "transactions": [
            {"item": "ค่าข้าว", "amount_satang": 5000, "category": "food", "type": "expense"}
        ],
    }
    record.update(overrides)
    return record


def _write_jsonl(path: Path, lines: list[str]) -> Path:
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _dumps(record: dict[str, Any]) -> str:
    return json.dumps(record, ensure_ascii=False)


def test_load_dataset_converts_records_to_examples(tmp_path: Path) -> None:
    salary = _record(
        "ex-2",
        text="รับ เงินเดือน 15000",
        transactions=[
            {"item": "เงินเดือน", "amount_satang": 1_500_000, "category": "salary", "type": "income"}
        ],
        tags=["income", "simple"],
    )
    chit_chat = _record("ex-3", text="สวัสดี", transactions=[])
    path = _write_jsonl(
        tmp_path / "gold.jsonl", [_dumps(_record()), _dumps(salary), "", _dumps(chit_chat)]
    )

    dataset = load_dataset(path)

    assert dataset.name == "gold"
    assert dataset.version == hashlib.sha256(path.read_bytes()).hexdigest()[:12]
    assert [e.id for e in dataset.examples] == ["ex-1", "ex-2", "ex-3"]
    assert dataset.examples[0].transactions == (
        Transaction("ค่าข้าว", 5000, Category.FOOD, TransactionType.EXPENSE),
    )
    assert dataset.examples[0].tags == frozenset()
    assert dataset.examples[1].tags == frozenset({"income", "simple"})
    assert dataset.examples[1].transactions[0].type is TransactionType.INCOME
    assert dataset.examples[2].transactions == ()


def test_load_dataset_uses_explicit_name(tmp_path: Path) -> None:
    path = _write_jsonl(tmp_path / "gold.jsonl", [_dumps(_record())])

    assert load_dataset(path, name="smoke").name == "smoke"


def test_version_changes_with_content(tmp_path: Path) -> None:
    first = load_dataset(_write_jsonl(tmp_path / "a.jsonl", [_dumps(_record("a"))]))
    second = load_dataset(_write_jsonl(tmp_path / "b.jsonl", [_dumps(_record("b"))]))

    assert first.version != second.version
    assert len(first.version) == 12


@pytest.mark.parametrize(
    ("second_line", "expected"),
    [
        pytest.param("{not json", "gold.jsonl:2: Invalid JSON", id="invalid-json"),
        pytest.param(
            _dumps(_record("ex-1")),
            "gold.jsonl:2: duplicate id 'ex-1' (first seen on line 1)",
            id="duplicate-id",
        ),
        pytest.param(
            _dumps({"id": "ex-2", "text": "x"}),
            "gold.jsonl:2: transactions: Field required",
            id="missing-field",
        ),
        pytest.param(
            _dumps(_record("ex-2", tags="food")), "gold.jsonl:2: tags", id="tags-not-list"
        ),
        pytest.param(_dumps(_record("ex-2", extra=1)), "gold.jsonl:2: extra", id="unknown-field"),
        pytest.param(
            _dumps(
                _record(
                    "ex-2",
                    transactions=[
                        {"item": "x", "amount_satang": 1, "category": "pets", "type": "expense"}
                    ],
                )
            ),
            "gold.jsonl:2: transactions.0.category",
            id="unknown-category",
        ),
        pytest.param(
            _dumps(
                _record(
                    "ex-2",
                    transactions=[
                        {"item": "x", "amount_satang": 0, "category": "food", "type": "expense"}
                    ],
                )
            ),
            "gold.jsonl:2: transactions.0.amount_satang",
            id="non-positive-amount",
        ),
        pytest.param(
            _dumps(
                _record(
                    "ex-2",
                    transactions=[
                        {"item": "x", "amount_satang": "50", "category": "food", "type": "expense"}
                    ],
                )
            ),
            "gold.jsonl:2: transactions.0.amount_satang",
            id="amount-as-string",
        ),
    ],
)
def test_load_dataset_reports_line_of_invalid_record(
    tmp_path: Path, second_line: str, expected: str
) -> None:
    path = _write_jsonl(tmp_path / "gold.jsonl", [_dumps(_record("ex-1")), second_line])

    with pytest.raises(DatasetError) as caught:
        load_dataset(path)

    assert expected in str(caught.value)
    assert caught.value.line == 2


def test_load_dataset_keeps_unicode_line_separators_inside_strings(tmp_path: Path) -> None:
    path = _write_jsonl(tmp_path / "gold.jsonl", [_dumps(_record(text="ค่าข้าว  50"))])

    assert load_dataset(path).examples[0].text == "ค่าข้าว  50"


def test_load_dataset_rejects_empty_file(tmp_path: Path) -> None:
    path = _write_jsonl(tmp_path / "gold.jsonl", [""])

    with pytest.raises(DatasetError, match="no examples"):
        load_dataset(path)


def test_load_dataset_rejects_non_utf8(tmp_path: Path) -> None:
    path = tmp_path / "gold.jsonl"
    path.write_bytes(b"\xff\xfe")

    with pytest.raises(DatasetError, match="UTF-8"):
        load_dataset(path)
