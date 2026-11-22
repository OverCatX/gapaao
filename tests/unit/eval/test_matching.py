import pytest

from baanbanchi.domain import Category, Transaction, TransactionType
from baanbanchi.eval import ITEM_SIMILARITY_THRESHOLD, align_transactions, item_similarity
from baanbanchi.eval.matching import MatchedPair
from tests.unit.eval.builders import tx

COFFEE = tx("กาแฟ", 13_000, Category.FOOD)
TAXI = tx("แท็กซี่", 12_000, Category.TRANSPORT)
SALARY = tx("เงินเดือน", 1_500_000, Category.SALARY, TransactionType.INCOME)


@pytest.mark.parametrize(
    ("first", "second", "similar"),
    [
        pytest.param("กาแฟ", "กาแฟ", True, id="identical"),
        pytest.param("Coffee  Latte", "coffee latte", True, id="case-and-whitespace"),
        pytest.param("ข้าว๒จาน", "ข้าว2จาน", True, id="thai-digits"),
        pytest.param("กาแฟเย็น", "กาแฟ เย็น", True, id="inner-space"),
        pytest.param("ค่าข้าว", "ข้าว", False, id="prefix-word-below-threshold"),
        pytest.param("กาแฟ", "แท็กซี่", False, id="different"),
    ],
)
def test_item_similarity_threshold(first: str, second: str, similar: bool) -> None:
    assert (item_similarity(first, second) >= ITEM_SIMILARITY_THRESHOLD) is similar


@pytest.mark.parametrize(
    ("gold", "predicted", "shape", "exact"),
    [
        pytest.param([], [], (0, 0, 0), True, id="both-empty"),
        pytest.param([COFFEE], [COFFEE], (1, 0, 0), True, id="identical"),
        pytest.param([COFFEE, TAXI], [TAXI, COFFEE], (2, 0, 0), True, id="order-insensitive"),
        pytest.param([COFFEE], [], (0, 1, 0), False, id="missed"),
        pytest.param([], [COFFEE], (0, 0, 1), False, id="hallucinated"),
        pytest.param([COFFEE], [COFFEE, TAXI], (1, 0, 1), False, id="extra-prediction"),
        pytest.param([COFFEE], [tx("กาแฟ", 6_500)], (1, 0, 0), False, id="item-match-wrong-amount"),
        pytest.param(
            [COFFEE], [tx("ลาเต้", 13_000, Category.SHOPPING)], (1, 0, 0), False, id="amount-match"
        ),
        pytest.param([COFFEE], [tx("ลาเต้", 1)], (0, 1, 1), False, id="neither-matches"),
        pytest.param(
            [SALARY], [tx("เงินเดือน", 1_500_000, Category.SALARY)], (1, 0, 0), False, id="wrong-type"
        ),
    ],
)
def test_alignment_shapes(
    gold: list[Transaction],
    predicted: list[Transaction],
    shape: tuple[int, int, int],
    exact: bool,
) -> None:
    alignment = align_transactions(gold, predicted)

    counts = (
        len(alignment.pairs),
        len(alignment.unmatched_gold),
        len(alignment.unmatched_predicted),
    )
    assert counts == shape
    assert alignment.is_exact_match is exact


def test_alignment_prefers_pairing_that_maximises_matches() -> None:
    # Greedy pairing of the first gold with the identical-amount prediction would leave the
    # second gold unmatched; the optimum pairs both.
    gold = [tx("กาแฟ", 5_000), tx("ชาเย็น", 4_000)]
    predicted = [tx("ชาเย็น", 5_000), tx("กาแฟ", 9_900)]

    alignment = align_transactions(gold, predicted)

    assert len(alignment.pairs) == 2
    assert {(p.gold.item, p.predicted.item) for p in alignment.pairs} == {
        ("กาแฟ", "กาแฟ"),
        ("ชาเย็น", "ชาเย็น"),
    }


def test_alignment_prefers_pair_with_more_agreeing_fields() -> None:
    gold = [tx("กาแฟ", 6_500, Category.FOOD)]
    predicted = [tx("กาแฟ", 6_500, Category.SHOPPING), tx("กาแฟ", 6_500, Category.FOOD)]

    alignment = align_transactions(gold, predicted)

    assert alignment.pairs == (MatchedPair(gold[0], predicted[1]),)
    assert alignment.unmatched_predicted == (predicted[0],)


def test_matched_pair_field_checks_and_error_count() -> None:
    pair = MatchedPair(COFFEE, tx("กาแฟ", 6_500, Category.SHOPPING))

    assert (pair.amount_correct, pair.category_correct, pair.type_correct, pair.item_correct) == (
        False,
        False,
        True,
        True,
    )
    assert align_transactions([COFFEE, TAXI], [pair.predicted]).error_count == 3
