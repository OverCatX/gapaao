import pytest

from baanbanchi.parsing import THAI_NUMBER_WORDS, parse_thai_number


@pytest.mark.parametrize(
    ("words", "expected"),
    [
        ("หนึ่ง", 1),
        ("ห้า", 5),
        ("เก้า", 9),
        ("สิบ", 10),
        ("สิบเอ็ด", 11),
        ("สิบห้า", 15),
        ("ยี่สิบ", 20),
        ("ยี่สิบเอ็ด", 21),
        ("ห้าสิบ", 50),
        ("เก้าสิบเก้า", 99),
        ("ร้อย", 100),
        ("ร้อยห้า", 105),
        ("ร้อยเอ็ด", 101),
        ("หนึ่งร้อยหนึ่ง", 101),
        ("ร้อยสิบ", 110),
        ("สามร้อยห้าสิบ", 350),
        ("พัน", 1_000),
        ("หนึ่งพันสองร้อย", 1_200),
        ("สองพันห้าร้อยยี่สิบเอ็ด", 2_521),
        ("หมื่น", 10_000),
        ("สามหมื่นห้าพัน", 35_000),
        ("แสน", 100_000),
        ("ห้าแสน", 500_000),
        ("ล้าน", 1_000_000),
        ("สองล้าน", 2_000_000),
        ("สองล้านห้าแสน", 2_500_000),
        ("สิบล้าน", 10_000_000),
        ("ร้อยล้าน", 100_000_000),
        ("หนึ่งล้านเอ็ด", 1_000_001),
        ("ล้านล้าน", 1_000_000_000_000),
        ("  ห้าสิบ  ", 50),
    ],
)
def test_parses_thai_number_words(words: str, expected: int) -> None:
    assert parse_thai_number(words) == expected


@pytest.mark.parametrize(
    ("words", "expected"),
    [
        ("พันสอง", 1_200),
        ("สามพันห้า", 3_500),
        ("หมื่นสอง", 12_000),
        ("สองหมื่นห้า", 25_000),
        ("แสนแปด", 180_000),
        ("ล้านห้า", 1_500_000),
        ("สองล้านห้า", 2_500_000),
        ("สองหมื่นสามพันห้า", 23_500),
        ("สองล้านสามแสนห้า", 2_350_000),
        ("พันสองร้อยห้า", 1_205),
        ("พันเอ็ด", 1_001),
        ("สองร้อยห้า", 205),
    ],
)
def test_trailing_digit_after_a_thousand_or_more_counts_the_next_place_down(
    words: str, expected: int
) -> None:
    assert parse_thai_number(words) == expected


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("", id="empty"),
        pytest.param("ข้าว", id="not-a-number"),
        pytest.param("ห้าง", id="number-prefix-of-word"),
        pytest.param("50", id="digits"),
        pytest.param("ห้าสิบบาท", id="trailing-currency"),
        pytest.param("เอ็ด", id="et-alone"),
        pytest.param("เอ็ดสิบ", id="et-before-multiplier"),
        pytest.param("ยี่", id="yi-alone"),
        pytest.param("ยี่ร้อย", id="yi-before-hundred"),
        pytest.param("สิบยี่", id="yi-in-units"),
        pytest.param("ห้าห้า", id="two-digits-in-a-row"),
        pytest.param("สิบร้อย", id="multipliers-ascending"),
        pytest.param("ร้อยร้อย", id="multiplier-repeated"),
        pytest.param("พันหนึ่ง", id="ambiguous-one-after-thousand"),
        pytest.param("ล้านหนึ่ง", id="ambiguous-one-after-million"),
        pytest.param("สองล้านแสนร้อยพันสิบ", id="disordered-after-million"),
    ],
)
def test_rejects_non_numbers(text: str) -> None:
    assert parse_thai_number(text) is None


def test_vocabulary_lists_longer_words_first_for_greedy_matching() -> None:
    lengths = [len(word) for word in THAI_NUMBER_WORDS]

    assert lengths == sorted(lengths, reverse=True)
    assert {"หนึ่ง", "เอ็ด", "ยี่", "สิบ", "ล้าน"} <= set(THAI_NUMBER_WORDS)
