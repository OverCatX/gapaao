import pytest

from baanbanchi.parsing.currency import CURRENCY_BEFORE, CURRENCY_WORDS, PRICE_MARKS_AFTER


@pytest.mark.parametrize(
    ("tail", "expected"),
    [
        (" บาท", " บาท"),
        ("บาท", "บาท"),
        (" บาทถ้วน", " บาทถ้วน"),
        (" ถ้วน", " ถ้วน"),
        (" บ.", " บ."),
        ("บ", "บ"),
        (" บ ร้านป้า", " บ"),
        (".-", ".-"),
        (".- บาท", ".- บาท"),
        ("฿", "฿"),
        (" thb", " thb"),
        ("thb", "thb"),
    ],
)
def test_price_marks_after_an_amount(tail: str, expected: str) -> None:
    match = PRICE_MARKS_AFTER.match(tail)

    assert match is not None
    assert match.group() == expected


@pytest.mark.parametrize("tail", [" บวก", "บะหมี่", " thbx", " ร้าน", ".5"])
def test_words_that_only_start_like_a_price_mark_are_not_one(tail: str) -> None:
    assert PRICE_MARKS_AFTER.match(tail) is None


@pytest.mark.parametrize(
    ("head", "found"), [("฿", True), ("฿ ", True), ("thb ", True), ("xthb ", False)]
)
def test_currency_before_an_amount(head: str, found: bool) -> None:
    assert (CURRENCY_BEFORE.search(head) is not None) is found


def test_standalone_currency_words_exclude_bare_baht_letter() -> None:
    assert CURRENCY_WORDS.findall("บ บาท บ. ฿ thb") == ["บาท", "บ.", "฿", "thb"]
