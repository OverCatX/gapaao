from collections.abc import Mapping

import pytest

from baanbanchi.domain import Category, Transaction, TransactionType
from baanbanchi.parsing import KeywordCategoryClassifier, ThaiAmountExtractor
from baanbanchi.parsing.ports import AmountSpan
from baanbanchi.pipeline import Abstention, Stage, Usage
from baanbanchi.stages.regex import (
    MULTI_KNOWN_CATEGORY_CONFIDENCE,
    MULTI_UNKNOWN_CATEGORY_CONFIDENCE,
    SINGLE_KNOWN_CATEGORY_CONFIDENCE,
    SINGLE_UNKNOWN_CATEGORY_CONFIDENCE,
    RegexStage,
)
from tests.support import decided

EXPENSE = TransactionType.EXPENSE
INCOME = TransactionType.INCOME


class FixedAmounts:
    def __init__(self, *fragments: tuple[str, int]) -> None:
        self._fragments = fragments
        self.seen: list[str] = []

    def extract(self, text: str) -> list[AmountSpan]:
        self.seen.append(text)
        spans = []
        for fragment, satang in self._fragments:
            start = text.index(fragment)
            spans.append(AmountSpan(satang, start, start + len(fragment)))
        return spans


class FixedCategories:
    def __init__(self, categories: Mapping[str, Category]) -> None:
        self._categories = categories

    def classify(self, text: str) -> Category | None:
        return self._categories.get(text)


@pytest.fixture(scope="module")
def stage() -> RegexStage:
    return RegexStage(ThaiAmountExtractor(), KeywordCategoryClassifier())


def test_satisfies_the_stage_protocol(stage: RegexStage) -> None:
    as_stage: Stage = stage

    assert as_stage.name == "regex"
    assert RegexStage(FixedAmounts(), FixedCategories({}), name="rules").name == "rules"


def test_passes_normalized_text_to_the_extractor() -> None:
    extractor = FixedAmounts(("50", 5_000))

    RegexStage(extractor, FixedCategories({})).run("  ค่าข้าว   ๕๐  ")

    assert extractor.seen == ["ค่าข้าว 50"]


def test_single_amount_with_known_category_is_confident() -> None:
    stage = RegexStage(FixedAmounts(("50", 5_000)), FixedCategories({"ข้าว": Category.FOOD}))

    output = decided(stage.run("ข้าว 50"))

    assert output is not None
    assert output.transactions == (Transaction("ข้าว", 5_000, Category.FOOD, EXPENSE),)
    assert output.confidence == SINGLE_KNOWN_CATEGORY_CONFIDENCE
    assert output.usage == Usage()


def test_unknown_category_falls_back_to_other_with_low_confidence() -> None:
    stage = RegexStage(FixedAmounts(("50", 5_000)), FixedCategories({}))

    output = decided(stage.run("บางอย่าง 50"))

    assert output is not None
    assert output.transactions == (Transaction("บางอย่าง", 5_000, Category.OTHER, EXPENSE),)
    assert output.confidence == SINGLE_UNKNOWN_CATEGORY_CONFIDENCE


@pytest.mark.parametrize(
    ("text", "fragments"),
    [
        pytest.param("ค่าข้าว", (), id="no-amount"),
        pytest.param("50", (("50", 5_000),), id="amount-only"),
        pytest.param("50 บาท", (("50", 5_000),), id="amount-and-currency-only"),
        pytest.param("รับ 500", (("500", 50_000),), id="income-prefix-only"),
        pytest.param("ข้าว 50 60", (("50", 5_000), ("60", 6_000)), id="multi-with-empty-item"),
    ],
)
def test_abstains_when_amount_or_item_is_missing(
    text: str, fragments: tuple[tuple[str, int], ...]
) -> None:
    stage = RegexStage(FixedAmounts(*fragments), FixedCategories({"ข้าว": Category.FOOD}))

    assert isinstance(stage.run(text), Abstention)


@pytest.mark.parametrize(
    ("categories", "expected_confidence"),
    [
        ({"ข้าว": Category.FOOD, "กาแฟ": Category.FOOD}, MULTI_KNOWN_CATEGORY_CONFIDENCE),
        ({"ข้าว": Category.FOOD}, MULTI_UNKNOWN_CATEGORY_CONFIDENCE),
    ],
)
def test_multiple_amounts_split_into_transactions_with_lower_confidence(
    categories: Mapping[str, Category], expected_confidence: float
) -> None:
    extractor = FixedAmounts(("50", 5_000), ("60", 6_000))

    output = decided(RegexStage(extractor, FixedCategories(categories)).run("ข้าว 50 กาแฟ 60"))

    assert output is not None
    assert [(t.item, t.amount_satang) for t in output.transactions] == [
        ("ข้าว", 5_000),
        ("กาแฟ", 6_000),
    ]
    assert output.confidence == expected_confidence


def test_confidence_levels_are_ordered() -> None:
    assert (
        SINGLE_KNOWN_CATEGORY_CONFIDENCE
        > MULTI_KNOWN_CATEGORY_CONFIDENCE
        > SINGLE_UNKNOWN_CATEGORY_CONFIDENCE
        > MULTI_UNKNOWN_CATEGORY_CONFIDENCE
    )


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("ค่าข้าว 50", [("ค่าข้าว", 5_000, Category.FOOD, EXPENSE)]),
        ("ข้าวมันไก่ 50 บาท", [("ข้าวมันไก่", 5_000, Category.FOOD, EXPENSE)]),
        ("50 ค่าข้าว", [("ค่าข้าว", 5_000, Category.FOOD, EXPENSE)]),
        ("กาแฟ 2 แก้ว แก้วละ 65", [("กาแฟ", 13_000, Category.FOOD, EXPENSE)]),
        ("กาแฟ แก้วละ 65 2 แก้ว", [("กาแฟ", 13_000, Category.FOOD, EXPENSE)]),
        ("ข้าว ห้าสิบ", [("ข้าว", 5_000, Category.FOOD, EXPENSE)]),
        ("ชานม 45.50", [("ชานม", 4_550, Category.FOOD, EXPENSE)]),
        ("Grab 120 บาท", [("grab", 12_000, Category.TRANSPORT, EXPENSE)]),
        ("ค่าเช่า 1,200", [("ค่าเช่า", 120_000, Category.HOUSING, EXPENSE)]),
        ("ค่าไฟ ๑,๒๐๐ บาท", [("ค่าไฟ", 120_000, Category.BILLS, EXPENSE)]),
        ("รับ เงินเดือน 15000", [("เงินเดือน", 1_500_000, Category.SALARY, INCOME)]),
        ("โบนัส 5k", [("โบนัส", 500_000, Category.SALARY, INCOME)]),
        ("ได้อั่งเปา 500", [("อั่งเปา", 50_000, Category.GIFT, INCOME)]),
        ("ซื้อของขวัญ 500", [("ซื้อของขวัญ", 50_000, Category.GIFT, EXPENSE)]),
        ("รับ ค่าสอนพิเศษ 800", [("ค่าสอนพิเศษ", 80_000, Category.SALARY, INCOME)]),
        (
            "ข้าว 50 กาแฟ 60",
            [("ข้าว", 5_000, Category.FOOD, EXPENSE), ("กาแฟ", 6_000, Category.FOOD, EXPENSE)],
        ),
        (
            "50 ข้าว 60 กาแฟ",
            [("ข้าว", 5_000, Category.FOOD, EXPENSE), ("กาแฟ", 6_000, Category.FOOD, EXPENSE)],
        ),
        (
            "กาแฟ 2 แก้ว แก้วละ 65 ข้าวผัด 60 บาท",
            [("กาแฟ", 13_000, Category.FOOD, EXPENSE), ("ข้าวผัด", 6_000, Category.FOOD, EXPENSE)],
        ),
        (
            "รับเงินเดือน 15000 จ่ายค่าหอ 4500",
            [
                ("เงินเดือน", 1_500_000, Category.SALARY, INCOME),
                ("ค่าหอ", 450_000, Category.HOUSING, EXPENSE),
            ],
        ),
    ],
)
def test_parses_thai_expense_messages(
    stage: RegexStage, text: str, expected: list[tuple[str, int, Category, TransactionType]]
) -> None:
    output = decided(stage.run(text))

    assert output is not None
    assert [(t.item, t.amount_satang, t.category, t.type) for t in output.transactions] == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("รับประทานข้าว 50", ("รับประทานข้าว", 5_000, Category.FOOD, EXPENSE)),
        ("ได้เงินเดือน 18,500", ("เงินเดือน", 1_850_000, Category.SALARY, INCOME)),
        ("วันนี้ได้อั่งเปา 1000", ("อั่งเปา", 100_000, Category.GIFT, INCOME)),
        ("ข้าว 50.-", ("ข้าว", 5_000, Category.FOOD, EXPENSE)),
        ("กาแฟ 60 บาทถ้วน", ("กาแฟ", 6_000, Category.FOOD, EXPENSE)),
        ("taxi 120thb", ("taxi", 12_000, Category.TRANSPORT, EXPENSE)),
        ("เมื่อเช้ากินข้าวไป 65", ("กินข้าว", 6_500, Category.FOOD, EXPENSE)),
        ("เมื่อกี้จ่ายค่าแท็กซี่ไป 180", ("ค่าแท็กซี่", 18_000, Category.TRANSPORT, EXPENSE)),
        ("ขนมจีน 50 😋", ("ขนมจีน", 5_000, Category.FOOD, EXPENSE)),
        ("ค่าเน็ต 599 ต่อเดือน", ("ค่าเน็ต", 59_900, Category.BILLS, EXPENSE)),
        ("ค่าเน็ต 599 เดือน", ("ค่าเน็ต", 59_900, Category.BILLS, EXPENSE)),
        ("฿89 ค่าส่งของ", ("ค่าส่งของ", 8_900, Category.SHOPPING, EXPENSE)),
        ("ให้แม่ 2000", ("ให้แม่", 200_000, Category.GIFT, EXPENSE)),
        ("กาเเฟ 45", ("กาเเฟ", 4_500, Category.FOOD, EXPENSE)),
    ],
)
def test_regressions_from_review(
    stage: RegexStage, text: str, expected: tuple[str, int, Category, TransactionType]
) -> None:
    output = decided(stage.run(text))

    assert output is not None
    assert [(t.item, t.amount_satang, t.category, t.type) for t in output.transactions] == [
        expected
    ]
    assert output.confidence == SINGLE_KNOWN_CATEGORY_CONFIDENCE


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("กินข้าวกับเพื่อน", id="no-number"),
        pytest.param("กาแฟ 2 แก้ว", id="quantity-only"),
        pytest.param("ประชุม 10 โมง", id="time-only"),
        pytest.param("150", id="bare-amount"),
        pytest.param("", id="empty"),
    ],
)
def test_abstains_on_messages_it_cannot_parse(stage: RegexStage, text: str) -> None:
    assert isinstance(stage.run(text), Abstention)


def test_approximate_amounts_keep_the_magnitude_and_a_clean_item(stage: RegexStage) -> None:
    output = decided(stage.run("ค่าข้าว 2 พันกว่า"))

    assert output is not None
    assert output.transactions == (Transaction("ค่าข้าว", 200_000, Category.FOOD, EXPENSE),)
