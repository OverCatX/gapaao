import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType

from baanbanchi.domain import Category, TransactionType, normalize
from baanbanchi.parsing.item import has_income_prefix

DEFAULT_LEXICON: Mapping[Category, tuple[str, ...]] = MappingProxyType(
    {
        Category.FOOD: (
            "ข้าว", "กาแฟ", "ก๋วยเตี๋ยว", "ชานม", "ชาไข่มุก", "ส้มตำ", "ขนม", "อาหาร", "มื้อ",
            "ผัดกะเพรา", "กะเพรา", "ข้าวมันไก่", "หมูกระทะ", "ชาบู", "บุฟเฟ่ต์", "ไก่ทอด",
            "หมูปิ้ง", "โจ๊ก", "บะหมี่", "ราเมน", "ซูชิ", "พิซซ่า", "เบเกอรี่", "เค้ก", "ไอติม",
            "ไอศกรีม", "น้ำดื่ม", "น้ำเปล่า", "น้ำแข็ง", "ผลไม้", "กับข้าว", "ตลาด", "มาม่า",
            "ชาเย็น", "ชาเขียว", "ชาไทย", "ลาเต้", "อเมริกาโน่", "7-11", "เซเว่น", "starbucks",
            "สตาร์บัคส์", "kfc", "mcdonald", "แมคโดนัลด์", "grabfood", "lineman", "foodpanda",
            "coffee", "food", "lunch", "dinner", "breakfast", "เบียร์", "เหล้า", "ไวน์",
            "น้ำมันพืช", "น้ำมันหอย", "น้ำมันมะกอก", "น้ำมันงา", "บาร์บีคิว", "ยาคูลท์",
        ),
        Category.TRANSPORT: (
            "แท็กซี่", "taxi", "grab", "bolt", "bts", "mrt", "รถไฟฟ้า", "รถไฟ", "รถเมล์",
            "รถตู้", "วิน", "มอไซค์", "สองแถว", "เรือ", "น้ำมัน", "ค่าน้ำมัน", "เติมน้ำมัน",
            "ทางด่วน", "ค่าทางด่วน", "จอดรถ", "ค่าที่จอดรถ", "ค่าจอดรถ", "ยางรถ", "ล้างรถ",
            "ตั๋วเครื่องบิน", "เครื่องบิน", "เที่ยวบิน", "ค่ารถ", "ค่าเดินทาง", "easy pass",
            "rabbit", "เช่ารถ", "ค่าเช่ารถ", "เช่ามอไซค์", "ค่าเช่ามอไซค์",
        ),
        Category.SHOPPING: (
            "เสื้อ", "กางเกง", "รองเท้า", "กระเป๋า", "เสื้อผ้า", "shopee", "lazada", "ช้อปปิ้ง",
            "ของใช้", "สบู่", "แชมพู", "ยาสีฟัน", "ทิชชู่", "ผงซักฟอก", "เครื่องสำอาง",
            "ลิปสติก", "หูฟัง", "สายชาร์จ", "มือถือ", "หมอน", "uniqlo", "big c", "บิ๊กซี",
            "lotus", "โลตัส", "ikea", "เฟอร์นิเจอร์", "ค่าส่ง", "ค่าส่งของ", "ค่าจัดส่ง",
            "ค่าขนส่ง", "น้ำหอม", "น้ำยา",
        ),
        Category.BILLS: (
            "ค่าไฟ", "ค่าน้ำ", "ค่าน้ำประปา", "ค่าเน็ต", "ค่าอินเทอร์เน็ต", "ค่าโทรศัพท์",
            "ค่ามือถือ", "เติมเงิน", "ค่าโทร", "ค่าประกัน", "ประกัน", "ค่าส่วนกลาง", "ค่าขยะ",
            "ais", "true", "dtac", "3bb",
        ),
        Category.HOUSING: (
            "ค่าเช่า", "ค่าหอ", "ค่าห้อง", "ค่าบ้าน", "ค่าคอนโด", "ผ่อนบ้าน", "ผ่อนคอนโด",
            "ค่ามัดจำ", "rent",
        ),
        Category.HEALTH: (
            "ยา", "ค่ายา", "หมอ", "ค่าหมอ", "โรงพยาบาล", "คลินิก", "ทำฟัน", "หาหมอ", "ร้านยา",
            "วิตามิน", "ฟิตเนส", "ยิม", "gym", "fitness", "นวด", "ตรวจสุขภาพ", "แว่นตา",
        ),
        Category.ENTERTAINMENT: (
            "หนัง", "ดูหนัง", "ตั๋วหนัง", "netflix", "spotify", "youtube premium", "youtube",
            "disney+", "prime video", "apple music", "joox", "viu", "wetv", "iqiyi", "เกม",
            "game", "steam", "คอนเสิร์ต", "คาราโอเกะ", "เที่ยว", "ปาร์ตี้", "บาร์", "ผับ",
            "โบว์ลิ่ง", "สวนสนุก", "major",
        ),
        Category.EDUCATION: (
            "หนังสือ", "ค่าเรียน", "ค่าเทอม", "คอร์ส", "เรียนพิเศษ", "ติว", "ค่าสอบ", "สมัครสอบ",
            "เครื่องเขียน", "ปากกา", "สมุด", "ยางลบ", "ชีท", "ชีทสรุป", "udemy", "coursera",
            "course", "tuition",
        ),
        Category.SALARY: (
            "เงินเดือน", "โบนัส", "ค่าจ้าง", "ค่าแรง", "ค่าล่วงเวลา", "โอที", "ฟรีแลนซ์",
            "คอมมิชชั่น", "ค่าสอน", "สอนพิเศษ", "รับจ้าง", "salary", "bonus", "wage",
        ),
        Category.GIFT: (
            "ของขวัญ", "อั่งเปา", "แต๊ะเอีย", "ใส่ซอง", "ซองงาน", "ทำบุญ", "บริจาค", "ของฝาก",
            "ให้แม่", "ให้พ่อ", "ให้ยาย", "ให้ย่า", "ให้ปู่", "ให้ตายาย", "ให้หลาน", "โอนให้",
            "gift",
        ),
    }
)  # fmt: skip

# Common keyboard slips that would otherwise hide a keyword; items keep them as typed.
SPELLING_FOLDS: Mapping[str, str] = MappingProxyType({"เเ": "แ"})

_INCOME_CATEGORIES = frozenset({Category.SALARY})
_LATIN_WORD = re.compile(r"[a-z0-9][a-z0-9 +\-]*")


@dataclass(frozen=True, slots=True)
class _Match:
    keyword: str
    start: int
    category: Category

    @property
    def end(self) -> int:
        return self.start + len(self.keyword)

    def within(self, other: "_Match") -> bool:
        return other is not self and other.start <= self.start and self.end <= other.end


class KeywordCategoryClassifier:
    def __init__(self, lexicon: Mapping[Category, Sequence[str]] = DEFAULT_LEXICON) -> None:
        self._categories = _index_keywords(lexicon)
        keywords = sorted(self._categories, key=len, reverse=True)
        # A lookahead finds the longest keyword at every position, overlaps included.
        alternatives = "|".join(map(_keyword_pattern, keywords))
        self._pattern = re.compile(f"(?=({alternatives}))")

    def classify(self, text: str) -> Category | None:
        return _decide(_outermost(self._matches(_fold(text))))

    def _matches(self, text: str) -> list[_Match]:
        return [
            _Match(found[1], found.start(), self._categories[found[1]])
            for found in self._pattern.finditer(text)
        ]


def detect_type(text: str, category: Category | None = None) -> TransactionType:
    if has_income_prefix(normalize(text)) or category in _INCOME_CATEGORIES:
        return TransactionType.INCOME
    return TransactionType.EXPENSE


def _fold(text: str) -> str:
    folded = normalize(text)
    for slip, intended in SPELLING_FOLDS.items():
        folded = folded.replace(slip, intended)
    return folded


def _keyword_pattern(keyword: str) -> str:
    # Thai is written without spaces, so Thai keywords match anywhere; latin ones must be
    # whole words or short brands would fire inside unrelated words (bts in "subtitle").
    escaped = re.escape(keyword)
    if _LATIN_WORD.fullmatch(keyword):
        return rf"(?<![a-z0-9]){escaped}(?![a-z0-9])"
    return escaped


def _index_keywords(lexicon: Mapping[Category, Sequence[str]]) -> dict[str, Category]:
    categories: dict[str, Category] = {}
    for category, keywords in lexicon.items():
        for keyword in map(_fold, keywords):
            if not keyword:
                raise ValueError(f"empty keyword for {category}")
            known = categories.setdefault(keyword, category)
            if known is not category:
                raise ValueError(f"keyword {keyword!r} is listed for {known} and {category}")
    if not categories:
        raise ValueError("lexicon has no keywords")
    return categories


def _outermost(matches: Sequence[_Match]) -> list[_Match]:
    return [match for match in matches if not any(match.within(other) for other in matches)]


def _decide(matches: Sequence[_Match]) -> Category | None:
    if not matches:
        return None
    if len({match.category for match in matches}) == 1:
        return matches[0].category
    longest = max(len(match.keyword) for match in matches)
    leaders = {match.category for match in matches if len(match.keyword) == longest}
    return leaders.pop() if len(leaders) == 1 else None
