import pytest

from baanbanchi.domain import normalize
from baanbanchi.parsing import ThaiAmountExtractor


def _amounts(text: str, extractor: ThaiAmountExtractor | None = None) -> list[tuple[int, str]]:
    extractor = extractor or ThaiAmountExtractor()
    normalized = normalize(text)
    return [
        (span.amount_satang, normalized[span.start : span.end])
        for span in extractor.extract(normalized)
    ]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("ค่าข้าว 50", [(5_000, "50")]),
        ("50 ค่าข้าว", [(5_000, "50")]),
        ("ข้าว50", [(5_000, "50")]),
        ("ชานม 45.50", [(4_550, "45.50")]),
        ("ชานม 45.5", [(4_550, "45.5")]),
        ("ค่าเช่า 1,200", [(120_000, "1,200")]),
        ("ค่าเทอม 25,000.75", [(2_500_075, "25,000.75")]),
        ("ค่าหอ 4500", [(450_000, "4500")]),
        ("ข้าว ๕๐", [(5_000, "50")]),
    ],
)
def test_extracts_plain_digit_amounts(text: str, expected: list[tuple[int, str]]) -> None:
    assert _amounts(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("ข้าว 50 บาท", [(5_000, "50 บาท")]),
        ("ข้าว 50บาท", [(5_000, "50บาท")]),
        ("ข้าว 50 บ.", [(5_000, "50 บ.")]),
        ("ข้าว 50฿", [(5_000, "50฿")]),
        ("ข้าว ฿50", [(5_000, "฿50")]),
        ("ข้าว ฿ 50", [(5_000, "฿ 50")]),
        ("taxi 120 THB", [(12_000, "120 thb")]),
        ("taxi 120thb", [(12_000, "120thb")]),
        ("taxi THB 120", [(12_000, "thb 120")]),
        ("ข้าว 50.-", [(5_000, "50.-")]),
        ("ข้าว 50บ", [(5_000, "50บ")]),
        ("ข้าว 50 บ", [(5_000, "50 บ")]),
        ("ข้าว 50 บ ร้านป้า", [(5_000, "50 บ")]),
        ("กาแฟ 60 บาทถ้วน", [(6_000, "60 บาทถ้วน")]),
        ("กาแฟ 60 ถ้วน", [(6_000, "60 ถ้วน")]),
        ("ข้าว ฿50฿", [(5_000, "฿50฿")]),
        ("ค่าเทอม 3 หมื่นบ", [(3_000_000, "3 หมื่นบ")]),
    ],
)
def test_currency_markers_belong_to_the_amount_span(
    text: str, expected: list[tuple[int, str]]
) -> None:
    assert _amounts(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("โบนัส 5k", [(500_000, "5k")]),
        ("ค่าข้าว 2 พันกว่า", [(200_000, "2 พัน")]),
        ("ค่าข้าว 5 ร้อยกว่าบาท", [(50_000, "5 ร้อย")]),
        ("โบนัส 5K", [(500_000, "5k")]),
        ("โบนัส 1.5k", [(150_000, "1.5k")]),
        ("โบนัส 2 k", [(200_000, "2 k")]),
        ("เงินเดือน 2 หมื่น", [(2_000_000, "2 หมื่น")]),
        ("ค่าเทอม 3 หมื่นบาท", [(3_000_000, "3 หมื่นบาท")]),
        ("ผ่อนบ้าน 1.5 ล้าน", [(150_000_000, "1.5 ล้าน")]),
        ("ค่าเสื้อ 3 ร้อย", [(30_000, "3 ร้อย")]),
        ("ทอง 5พัน", [(500_000, "5พัน")]),
    ],
)
def test_magnitude_suffixes_scale_the_number(text: str, expected: list[tuple[int, str]]) -> None:
    assert _amounts(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("ห้าสิบบาท", [(5_000, "ห้าสิบบาท")]),
        ("ข้าวห้าสิบบาท", [(5_000, "ห้าสิบบาท")]),
        ("ข้าว ห้าสิบ", [(5_000, "ห้าสิบ")]),
        ("ห้าสิบ ข้าว", [(5_000, "ห้าสิบ")]),
        ("ค่าเช่า สามพันห้าร้อย", [(350_000, "สามพันห้าร้อย")]),
        ("ข้าว ยี่สิบเอ็ด บาท", [(2_100, "ยี่สิบเอ็ด บาท")]),
        ("รับ เงินเดือน สองหมื่น", [(2_000_000, "สองหมื่น")]),
    ],
)
def test_extracts_spelled_out_thai_amounts(text: str, expected: list[tuple[int, str]]) -> None:
    assert _amounts(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("ไปห้าง", id="ha-inside-hang"),
        pytest.param("ซื้อเก้าอี้", id="kao-inside-chair"),
        pytest.param("ผูกพัน", id="phan-ending-a-word"),
        pytest.param("ราคาห้าสิบ", id="glued-without-currency"),
        pytest.param("รถสิบล้อ", id="sip-inside-truck"),
        pytest.param("แสนดี", id="saen-as-adverb"),
    ],
)
def test_ignores_number_words_hidden_inside_ordinary_words(text: str) -> None:
    assert _amounts(text) == []


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("กาแฟ 2 แก้ว แก้วละ 65", [(13_000, "2 แก้ว แก้วละ 65")]),
        ("กาแฟ แก้วละ 65 2 แก้ว", [(13_000, "แก้วละ 65 2 แก้ว")]),
        ("กาแฟ2แก้วแก้วละ65", [(13_000, "2แก้วแก้วละ65")]),
        ("กาแฟ 2 แก้ว แก้วละ 65 บาท", [(13_000, "2 แก้ว แก้วละ 65 บาท")]),
        ("กาแฟ 2 แก้ว ราคาแก้วละ 65", [(13_000, "2 แก้ว ราคาแก้วละ 65")]),
        ("หมูปิ้ง 5 ไม้ ไม้ละ 10", [(5_000, "5 ไม้ ไม้ละ 10")]),
        ("ค่าข้าว 3 คน คนละ 80", [(24_000, "3 คน คนละ 80")]),
        ("หมู 1.5 กิโล กิโลละ 120.25", [(18_038, "1.5 กิโล กิโลละ 120.25")]),
        ("ข้าว สองจาน จานละ ห้าสิบ", [(10_000, "สองจาน จานละ ห้าสิบ")]),
        ("ห้องพัก 2 คืน คืนละ 1,500", [(300_000, "2 คืน คืนละ 1,500")]),
    ],
)
def test_quantity_times_unit_price_is_one_amount(
    text: str, expected: list[tuple[int, str]]
) -> None:
    assert _amounts(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("กาแฟ 2 แก้ว", []),
        ("กาแฟ 2 แก้ว 130", [(13_000, "130")]),
        ("น้ำ 3 ขวด 30 บาท", [(3_000, "30 บาท")]),
        ("ขนม 2ห่อ 40", [(4_000, "40")]),
        ("กาแฟ แก้วละ 65", [(6_500, "แก้วละ 65")]),
        ("ข้าว 50 ที่ร้านป้า", [(5_000, "50")]),
        ("ข้าว 50 อันนี้อร่อย", [(5_000, "50")]),
    ],
)
def test_quantity_alone_is_not_money(text: str, expected: list[tuple[int, str]]) -> None:
    assert _amounts(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("ข้าว 50 กาแฟ 60", [(5_000, "50"), (6_000, "60")]),
        ("50 ข้าว 60 กาแฟ", [(5_000, "50"), (6_000, "60")]),
        ("กาแฟ 2 แก้ว แก้วละ 65 ข้าว 50", [(13_000, "2 แก้ว แก้วละ 65"), (5_000, "50")]),
        ("น้ำ ขวดละ 15 ข้าว 2 จาน 100", [(1_500, "ขวดละ 15"), (10_000, "100")]),
    ],
)
def test_extracts_several_amounts_in_order(text: str, expected: list[tuple[int, str]]) -> None:
    assert _amounts(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("10 โมง ข้าว 50", [(5_000, "50")]),
        ("บ่าย 3โมง กาแฟ 60", [(6_000, "60")]),
        ("2 ทุ่ม ข้าวต้ม 80", [(8_000, "80")]),
        ("14:30 ข้าว 50", [(5_000, "50")]),
        ("ข้าว 50 ตอน 12.30 น.", [(5_000, "50")]),
        ("5/11 ข้าว 50", [(5_000, "50")]),
        ("5/11/2568 ข้าว 50", [(5_000, "50")]),
        ("วันที่ 5 ข้าว 50", [(5_000, "50")]),
        ("ครั้งที่ 2 ค่าเรียน 500", [(50_000, "500")]),
        ("ลด 20% เสื้อ 300", [(30_000, "300")]),
        ("7-11 80", [(8_000, "80")]),
        ("7-eleven 80", [(8_000, "80")]),
        ("โทร 081-234-5678 ค่าโทร 100", [(10_000, "100")]),
        ("กระดาษ a4 120", [(12_000, "120")]),
        ("หมู 1kg 150", [(15_000, "150")]),
        ("วิ่ง 5 กม. ค่าน้ำ 20", [(2_000, "20")]),
    ],
)
def test_ignores_numbers_that_are_clearly_not_money(
    text: str, expected: list[tuple[int, str]]
) -> None:
    assert _amounts(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("", id="empty"),
        pytest.param("ค่าข้าว", id="no-number"),
        pytest.param("ฟรี 0 บาท", id="zero"),
        pytest.param("ราคา 45.505", id="three-decimals"),
        pytest.param("ราคา 1,2000", id="bad-grouping"),
        pytest.param("ราคา 50-60", id="range"),
    ],
)
def test_returns_nothing_without_a_credible_amount(text: str) -> None:
    assert _amounts(text) == []


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("ค่าเน็ต 599 เดือน", [(59_900, "599 เดือน")]),
        ("ค่าเน็ต 599 ต่อเดือน", [(59_900, "599 ต่อเดือน")]),
        ("ค่าเน็ต 599 บาท/เดือน", [(59_900, "599 บาท/เดือน")]),
        ("เติมเงิน 100 ครั้ง", [(10_000, "100 ครั้ง")]),
        ("ค่าประกัน 5000 ปี", [(500_000, "5000 ปี")]),
        ("ค่าที่พัก วันละ 300 3 วัน", [(90_000, "วันละ 300 3 วัน")]),
        ("ค่าที่พัก 3 วัน วันละ 300", [(90_000, "3 วัน วันละ 300")]),
        ("ค่าเช่า 3 เดือน 15000", [(1_500_000, "15000")]),
        ("ค่าเช่า 15000 3 เดือน", [(1_500_000, "15000")]),
        ("ค่าเช่าสามเดือน", []),
        ("ข้าว 50 ค่าเน็ต 599 เดือน", [(5_000, "50"), (59_900, "599 เดือน")]),
        ("ค่าไฟเดือนนี้ 1,480.50", [(148_050, "1,480.50")]),
    ],
)
def test_a_period_word_counts_only_beside_a_price(
    text: str, expected: list[tuple[int, str]]
) -> None:
    assert _amounts(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("กาแฟ 2 แก้ว", id="object-quantity-alone"),
        pytest.param("เสื้อ 3 ตัว", id="clothes-quantity-alone"),
    ],
)
def test_object_quantity_alone_is_still_not_money(text: str) -> None:
    assert _amounts(text) == []


def test_period_classifiers_can_be_customised() -> None:
    extractor = ThaiAmountExtractor(period_classifiers=[])

    assert _amounts("ค่าเน็ต 599 ต่อเดือน", extractor) == [(59_900, "599")]
    assert _amounts("ค่าเน็ต 599 เดือน", extractor) == [(59_900, "599")]


def test_spans_are_offsets_into_the_given_text() -> None:
    text = "ข้าว 50 บาท"

    [span] = ThaiAmountExtractor().extract(text)

    assert (span.start, span.end) == (5, len(text))


def test_unit_classifiers_can_be_customised() -> None:
    extractor = ThaiAmountExtractor(unit_classifiers=["โหล"])

    assert _amounts("ไข่ 2 โหล โหลละ 50", extractor) == [(10_000, "2 โหล โหลละ 50")]
    assert _amounts("กาแฟ 2 แก้ว 130", extractor) == [(200, "2"), (13_000, "130")]


def test_requires_at_least_one_unit_classifier() -> None:
    with pytest.raises(ValueError, match="classifier"):
        ThaiAmountExtractor(unit_classifiers=[])
