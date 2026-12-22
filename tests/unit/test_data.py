import itertools
import re
from difflib import SequenceMatcher
from pathlib import Path

import pytest

from baanbanchi.domain import Category, normalize
from baanbanchi.eval import Dataset, GoldExample, load_dataset

ROOT = Path(__file__).parents[2]
DATA = ROOT / "data" / "gold"
LABELING_GUIDE = ROOT / "docs" / "labeling.md"
DISJOINT_SPLITS = ("train", "dev", "test")
ALL_SPLITS = (*DISJOINT_SPLITS, "stress")
NEAR_DUPLICATE_SIMILARITY = 0.9

# Near-duplicates usually differ only in the amount, the currency or the spacing,
# or in a double sara e typed for sara ae.
_AMOUNT = re.compile(r"฿?\d[\d,.]*(?:k(?![a-z]))?|บาท|บ\.")
_WHITESPACE = re.compile(r"\s+")
_DOUBLE_SARA_E = ("เเ", "แ")

CrossSplitPair = tuple[GoldExample, GoldExample]


@pytest.fixture(scope="module")
def splits() -> dict[str, Dataset]:
    return {split: load_dataset(DATA / f"{split}.jsonl", name=split) for split in ALL_SPLITS}


@pytest.fixture(scope="module")
def cross_split_pairs(splits: dict[str, Dataset]) -> list[CrossSplitPair]:
    return [
        (first, second)
        for left, right in itertools.combinations([splits[name] for name in DISJOINT_SPLITS], 2)
        for first in left.examples
        for second in right.examples
    ]


def duplicate_key(text: str) -> str:
    folded = normalize(text).replace(*_DOUBLE_SARA_E)
    return _WHITESPACE.sub("", _AMOUNT.sub("", folded))


def similarity(first: str, second: str) -> float:
    return SequenceMatcher(
        None, duplicate_key(first), duplicate_key(second), autojunk=False
    ).ratio()


def documented_tags() -> set[str]:
    section = LABELING_GUIDE.read_text(encoding="utf-8").split("## Tags", 1)[1].split("\n## ")[0]
    return set(re.findall(r"`([a-z_]+)`", section))


def documented_categories() -> set[str]:
    guide = LABELING_GUIDE.read_text(encoding="utf-8")
    table = guide.split("**category** is one of:", 1)[1].split("Ambiguous cases:")[0]
    return set(re.findall(r"^\| `([a-z]+)` \|", table, flags=re.MULTILINE))


def describe(pairs: list[CrossSplitPair]) -> list[str]:
    return [f"{first.id} {first.text!r} ~ {second.id} {second.text!r}" for first, second in pairs]


@pytest.mark.parametrize(
    ("first", "second"),
    [
        pytest.param("ข้าวมันไก่ 55", "ข้าวมันไก่ 50 บ.", id="amount-and-currency"),
        pytest.param("ได้ โบนัส 5000", "ได้โบนัส 12,000", id="spacing-and-comma"),
        pytest.param("กาแฟ 45", "กาเเฟ 45", id="double-sara-e"),
        pytest.param("ค่าเช่า 5.5k", "ค่าเช่า", id="k-suffix"),
    ],
)
def test_duplicate_key_catches_known_near_duplicates(first: str, second: str) -> None:
    assert similarity(first, second) >= NEAR_DUPLICATE_SIMILARITY


@pytest.mark.parametrize(
    ("first", "second"),
    [
        pytest.param("ค่าข้าว 50", "ค่าข้าว ห้าสิบ", id="number-words"),
        pytest.param("กาแฟ 45", "กาแฟเย็น ๔๕", id="different-item"),
        pytest.param("netflix 419", "spotify 149", id="english"),
    ],
)
def test_duplicate_key_keeps_distinct_messages_apart(first: str, second: str) -> None:
    assert similarity(first, second) < NEAR_DUPLICATE_SIMILARITY


def test_every_split_loads(splits: dict[str, Dataset]) -> None:
    assert all(len(dataset) > 0 for dataset in splits.values())


def test_ids_are_unique_across_splits(splits: dict[str, Dataset]) -> None:
    ids = [example.id for dataset in splits.values() for example in dataset.examples]

    assert sorted(i for i in set(ids) if ids.count(i) > 1) == []


def test_no_identical_text_across_splits(cross_split_pairs: list[CrossSplitPair]) -> None:
    identical = [
        (first, second)
        for first, second in cross_split_pairs
        if normalize(first.text) == normalize(second.text)
    ]

    assert describe(identical) == []


def test_no_near_duplicates_across_splits(cross_split_pairs: list[CrossSplitPair]) -> None:
    near = [
        (first, second)
        for first, second in cross_split_pairs
        if similarity(first.text, second.text) >= NEAR_DUPLICATE_SIMILARITY
    ]

    assert describe(near) == []


def test_every_tag_is_documented(splits: dict[str, Dataset]) -> None:
    used = {
        tag for dataset in splits.values() for example in dataset.examples for tag in example.tags
    }

    assert used - documented_tags() == set()


def test_every_category_is_documented(splits: dict[str, Dataset]) -> None:
    used = {
        transaction.category.value
        for dataset in splits.values()
        for example in dataset.examples
        for transaction in example.transactions
    }

    assert used - documented_categories() == set()
    assert documented_categories() == {category.value for category in Category}
