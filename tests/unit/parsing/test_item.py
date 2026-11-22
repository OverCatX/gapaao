import pytest

from baanbanchi.parsing import extract_item, has_income_prefix
from baanbanchi.parsing.ports import AmountSpan


def _span_of(text: str, fragment: str, amount_satang: int = 100) -> AmountSpan:
    start = text.index(fragment)
    return AmountSpan(amount_satang, start, start + len(fragment))


@pytest.mark.parametrize(
    ("text", "amount_fragments", "expected"),
    [
        ("ค่าข้าว 50", ["50"], "ค่าข้าว"),
        ("50 ค่าข้าว", ["50"], "ค่าข้าว"),
        ("ข้าวมันไก่ 50 บาท", ["50"], "ข้าวมันไก่"),
        ("ข้าวมันไก่ 50 บาท", ["50 บาท"], "ข้าวมันไก่"),
        ("ข้าว 50 บ. ร้านป้า", ["50"], "ข้าว ร้านป้า"),
        ("฿ 120 grab", ["120"], "grab"),
        ("taxi 120 thb", ["120"], "taxi"),
        ("กาแฟ 2 แก้ว แก้วละ 65", ["2 แก้ว แก้วละ 65"], "กาแฟ"),
        ("รับ เงินเดือน 15000", ["15000"], "เงินเดือน"),
        ("รายรับ ค่าสอน 500", ["500"], "ค่าสอน"),
        ("ได้อั่งเปา 500", ["500"], "อั่งเปา"),
        ("ข้าว 50 กาแฟ 60", ["50", "60"], "ข้าว กาแฟ"),
        ("50", ["50"], ""),
        ("50 บาท", ["50"], ""),
        ("รับ 500", ["500"], ""),
    ],
)
def test_item_is_what_remains_without_amounts_currency_and_income_prefix(
    text: str, amount_fragments: list[str], expected: str
) -> None:
    spans = [_span_of(text, fragment) for fragment in amount_fragments]

    assert extract_item(text, spans) == expected


def test_spans_may_be_given_in_any_order() -> None:
    text = "ข้าว 50 กาแฟ 60"
    spans = [_span_of(text, "60"), _span_of(text, "50")]

    assert extract_item(text, spans) == "ข้าว กาแฟ"


def test_without_spans_only_cleans_the_text() -> None:
    assert extract_item("  ได้   โบนัส  บาท ", []) == "โบนัส"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("รับ เงินเดือน", "เงินเดือน"),
        ("รับเงินเดือน", "เงินเดือน"),
        ("ได้อั่งเปา", "อั่งเปา"),
        ("ได้ โบนัส", "โบนัส"),
        ("ได้รับเงินคืน", "เงินคืน"),
        ("รายรับ ค่าสอน", "ค่าสอน"),
        ("รับประทานข้าว", "รับประทานข้าว"),
        ("รับส่งลูก", "รับส่งลูก"),
        ("รับปริญญา", "รับปริญญา"),
        ("รับจ้างทำเว็บ", "รับจ้างทำเว็บ"),
        ("ได้ยินว่าแพง", "ได้ยินว่าแพง"),
    ],
)
def test_income_prefix_is_removed_but_compounds_are_kept(text: str, expected: str) -> None:
    assert extract_item(text, []) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("เมื่อเช้ากินข้าวไป", "กินข้าว"),
        ("เมื่อกี้จ่ายค่าแท็กซี่ไป", "ค่าแท็กซี่"),
        ("เมื่อวานซื้อเสื้อ", "ซื้อเสื้อ"),
        ("วันนี้ดูหนัง", "ดูหนัง"),
        ("จ่ายค่าหอ", "ค่าหอ"),
        ("รายจ่าย ค่าไฟ", "ค่าไฟ"),
        ("ค่าแท็กซี่ จ่ายไป", "ค่าแท็กซี่"),
        ("ขนมจีน 😋", "ขนมจีน"),
        ("ไอติม 🍦", "ไอติม"),
        ("❤️ ของขวัญ", "ของขวัญ"),
        ("grab ไปมหาลัย", "grab ไปมหาลัย"),
        ("ค่าไฟเดือนนี้", "ค่าไฟเดือนนี้"),
        ("ของใช้ทั่วไป", "ของใช้ทั่วไป"),
        ("ค่าใช้จ่าย", "ค่าใช้จ่าย"),
        ("จ่ายตลาด", "จ่ายตลาด"),
        ("กาเเฟ", "กาเเฟ"),
    ],
)
def test_time_filler_words_and_emoji_are_removed_but_purchase_verbs_kept(
    text: str, expected: str
) -> None:
    assert extract_item(text, []) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("taxi thb", "taxi"),
        ("taxi THB", "taxi"),
        ("กาแฟ บาทถ้วน", "กาแฟ"),
        ("ข้าว บ.", "ข้าว"),
        ("thbx", "thbx"),
    ],
)
def test_currency_words_are_removed_anywhere(text: str, expected: str) -> None:
    assert extract_item(text, []) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("รับ เงินเดือน", True),
        ("ได้อั่งเปา", True),
        ("วันนี้ได้โบนัส", True),
        ("รับประทานข้าว", False),
        ("รับส่งลูก", False),
        ("ได้ยิน", False),
        ("ค่าข้าวที่ได้กิน", False),
    ],
)
def test_has_income_prefix(text: str, expected: bool) -> None:
    assert has_income_prefix(text) is expected
