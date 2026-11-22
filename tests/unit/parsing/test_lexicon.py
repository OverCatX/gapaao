import pytest

from baanbanchi.domain import Category, TransactionType
from baanbanchi.parsing import DEFAULT_LEXICON, KeywordCategoryClassifier, detect_type


@pytest.fixture(scope="module")
def classifier() -> KeywordCategoryClassifier:
    return KeywordCategoryClassifier()


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("ค่าข้าว", Category.FOOD),
        ("ข้าวมันไก่", Category.FOOD),
        ("กาแฟ", Category.FOOD),
        ("ก๋วยเตี๋ยวเรือ", Category.FOOD),
        ("ชานมไข่มุก", Category.FOOD),
        ("ส้มตำปูปลาร้า", Category.FOOD),
        ("ขนม 7-11", Category.FOOD),
        ("Starbucks", Category.FOOD),
        ("แท็กซี่", Category.TRANSPORT),
        ("Grab ไปมหาลัย", Category.TRANSPORT),
        ("bolt", Category.TRANSPORT),
        ("BTS", Category.TRANSPORT),
        ("mrt", Category.TRANSPORT),
        ("วินมอไซค์", Category.TRANSPORT),
        ("เติมน้ำมัน", Category.TRANSPORT),
        ("ค่าทางด่วน", Category.TRANSPORT),
        ("รองเท้าผ้าใบ", Category.SHOPPING),
        ("shopee", Category.SHOPPING),
        ("ค่าไฟ", Category.BILLS),
        ("ค่าน้ำ", Category.BILLS),
        ("ค่าเน็ต", Category.BILLS),
        ("ค่าโทรศัพท์", Category.BILLS),
        ("ค่าเช่า", Category.HOUSING),
        ("ค่าหอ", Category.HOUSING),
        ("ยาแก้ไข้", Category.HEALTH),
        ("หาหมอ", Category.HEALTH),
        ("โรงพยาบาล", Category.HEALTH),
        ("ดูหนัง", Category.ENTERTAINMENT),
        ("Netflix", Category.ENTERTAINMENT),
        ("เกม", Category.ENTERTAINMENT),
        ("หนังสือ", Category.EDUCATION),
        ("ค่าเรียน", Category.EDUCATION),
        ("คอร์ส python", Category.EDUCATION),
        ("เงินเดือน", Category.SALARY),
        ("โบนัส", Category.SALARY),
        ("ค่าจ้าง", Category.SALARY),
        ("ของขวัญวันเกิด", Category.GIFT),
        ("อั่งเปา", Category.GIFT),
    ],
)
def test_classifies_common_keywords(
    classifier: KeywordCategoryClassifier, text: str, expected: Category
) -> None:
    assert classifier.classify(text) is expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param("ค่าน้ำมัน", Category.TRANSPORT, id="fuel-over-water-bill"),
        pytest.param("หนังสือเรียน", Category.EDUCATION, id="book-over-movie"),
        pytest.param("ยาสีฟัน", Category.SHOPPING, id="toothpaste-over-medicine"),
        pytest.param("ยางรถ", Category.TRANSPORT, id="tyre-over-medicine"),
        pytest.param("ซื้อของขวัญ", Category.GIFT, id="gift-not-split"),
        pytest.param("กระเป๋าหนัง", Category.SHOPPING, id="longest-wins-across-categories"),
        pytest.param("ข้าว กาแฟ ขนม", Category.FOOD, id="many-matches-one-category"),
    ],
)
def test_longer_keywords_win_over_the_words_they_contain(
    classifier: KeywordCategoryClassifier, text: str, expected: Category
) -> None:
    assert classifier.classify(text) is expected


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("", id="empty"),
        pytest.param("บางอย่าง", id="unknown-word"),
        pytest.param("transfer", id="latin-keyword-inside-word"),
        pytest.param("subtitle", id="bts-inside-word"),
        pytest.param("ค่าไฟ ค่าหอ", id="tie-between-categories"),
    ],
)
def test_returns_none_without_a_clear_category(
    classifier: KeywordCategoryClassifier, text: str
) -> None:
    assert classifier.classify(text) is None


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("ค่าส่ง", Category.SHOPPING),
        ("ค่าส่งของ", Category.SHOPPING),
        ("ค่าจัดส่ง", Category.SHOPPING),
        ("น้ำมันพืช", Category.FOOD),
        ("น้ำมันหอย", Category.FOOD),
        ("ค่าน้ำมัน", Category.TRANSPORT),
        ("ค่าเช่ารถ", Category.TRANSPORT),
        ("เช่ารถ", Category.TRANSPORT),
        ("ค่าเช่ามอไซค์", Category.TRANSPORT),
        ("ค่าเช่าห้อง", Category.HOUSING),
        ("ค่าที่จอดรถ", Category.TRANSPORT),
        ("netflix", Category.ENTERTAINMENT),
        ("spotify", Category.ENTERTAINMENT),
        ("youtube premium", Category.ENTERTAINMENT),
        ("ค่าเน็ต", Category.BILLS),
        ("ให้แม่", Category.GIFT),
        ("ให้พ่อ", Category.GIFT),
        ("โอนให้น้อง", Category.GIFT),
        ("เบียร์", Category.FOOD),
        ("เหล้า", Category.FOOD),
        ("บาร์", Category.ENTERTAINMENT),
        ("หมูบาร์บีคิว", Category.FOOD),
        ("เฟอร์นิเจอร์", Category.SHOPPING),
        ("ชีทสรุป", Category.EDUCATION),
        ("ยางลบ", Category.EDUCATION),
        ("ค่าสอนพิเศษ", Category.SALARY),
        ("น้ำยาล้างจาน", Category.SHOPPING),
        ("ยาคูลท์", Category.FOOD),
    ],
)
def test_lexicon_agrees_with_the_category_guide(
    classifier: KeywordCategoryClassifier, text: str, expected: Category
) -> None:
    assert classifier.classify(text) is expected


@pytest.mark.parametrize("text", ["ภาษี", "ค่าบัตรเครดิต", "ซ่อมบ้าน"])
def test_payments_outside_every_category_are_left_unclassified(
    classifier: KeywordCategoryClassifier, text: str
) -> None:
    assert classifier.classify(text) is None


@pytest.mark.parametrize(
    ("text", "expected"), [("กาเเฟ", Category.FOOD), ("เเชมพู", Category.SHOPPING)]
)
def test_doubled_sara_e_is_read_as_sara_ae(
    classifier: KeywordCategoryClassifier, text: str, expected: Category
) -> None:
    assert classifier.classify(text) is expected


def test_uses_the_injected_lexicon_only() -> None:
    classifier = KeywordCategoryClassifier({Category.FOOD: ["Pad Thai"]})

    assert classifier.classify("pad thai ร้านดัง") is Category.FOOD
    assert classifier.classify("ค่าไฟ") is None


@pytest.mark.parametrize(
    "lexicon",
    [
        pytest.param({}, id="no-keywords"),
        pytest.param({Category.FOOD: [" "]}, id="blank-keyword"),
        pytest.param({Category.FOOD: ["ชา"], Category.GIFT: ["ชา"]}, id="duplicate-keyword"),
    ],
)
def test_rejects_invalid_lexicons(lexicon: dict[Category, list[str]]) -> None:
    with pytest.raises(ValueError, match="keyword"):
        KeywordCategoryClassifier(lexicon)


def test_default_lexicon_covers_every_category_except_other() -> None:
    assert set(DEFAULT_LEXICON) == set(Category) - {Category.OTHER}


@pytest.mark.parametrize(
    ("text", "category", "expected"),
    [
        ("รับ ค่าสอน", None, TransactionType.INCOME),
        ("รายรับ ขายของ", Category.SHOPPING, TransactionType.INCOME),
        ("ได้อั่งเปา", Category.GIFT, TransactionType.INCOME),
        ("  ได้ เงินคืน", None, TransactionType.INCOME),
        ("เงินเดือน", Category.SALARY, TransactionType.INCOME),
        ("ซื้ออั่งเปาให้หลาน", Category.GIFT, TransactionType.EXPENSE),
        ("ค่าข้าว", Category.FOOD, TransactionType.EXPENSE),
        ("ข้าว", None, TransactionType.EXPENSE),
        ("ค่าข้าวที่ได้กิน", Category.FOOD, TransactionType.EXPENSE),
        ("รับประทานข้าว 50", Category.FOOD, TransactionType.EXPENSE),
        ("รับส่งลูก 500", None, TransactionType.EXPENSE),
        ("ได้ยินว่าข้าว 50", Category.FOOD, TransactionType.EXPENSE),
        ("รับ เงินเดือน 15000", Category.SALARY, TransactionType.INCOME),
        ("ได้อั่งเปา 1000", Category.GIFT, TransactionType.INCOME),
        ("ได้โบนัส 12,000", Category.SALARY, TransactionType.INCOME),
        ("ได้เงินเดือน 18,500", Category.SALARY, TransactionType.INCOME),
        ("เมื่อวานได้อั่งเปา 1000", Category.GIFT, TransactionType.INCOME),
    ],
)
def test_detects_transaction_type(
    text: str, category: Category | None, expected: TransactionType
) -> None:
    assert detect_type(text, category) is expected


def test_detect_type_defaults_to_expense_without_category() -> None:
    assert detect_type("ค่าเช่า") is TransactionType.EXPENSE
