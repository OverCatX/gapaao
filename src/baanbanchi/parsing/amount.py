import re
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from decimal import Decimal
from enum import Enum, auto
from types import MappingProxyType

from baanbanchi.domain.money import to_satang
from baanbanchi.domain.text import THAI_DIGITS
from baanbanchi.parsing.currency import (
    CURRENCY_BEFORE,
    LATIN_CURRENCY,
    PRICE_MARK,
    PRICE_MARKS_AFTER,
)
from baanbanchi.parsing.patterns import THAI_LETTER, WORD_ENDS, alternation
from baanbanchi.parsing.ports import AmountSpan
from baanbanchi.parsing.thai_numbers import THAI_NUMBER_WORDS, parse_thai_number

DEFAULT_UNIT_CLASSIFIERS: tuple[str, ...] = (
    "แก้ว", "จาน", "ชิ้น", "อัน", "ขวด", "ห่อ", "กล่อง", "ใบ", "ตัว", "คน", "ที่", "ถุง",
    "ลูก", "ชาม", "แพ็ค", "เล่ม", "ถ้วย", "ไม้", "ซอง", "แท่ง", "คู่", "ชุด", "แผ่น", "เม็ด",
    "กระป๋อง", "โหล", "กิโล", "กก.",
)  # fmt: skip
DEFAULT_PERIOD_CLASSIFIERS: tuple[str, ...] = (
    "คืน", "วัน", "สัปดาห์", "อาทิตย์", "เดือน", "ปี", "รอบ", "ครั้ง", "ชั่วโมง", "ชม.",
)  # fmt: skip

_MAGNITUDES: Mapping[str, int] = MappingProxyType(
    {"k": 1_000, "ร้อย": 100, "พัน": 1_000, "หมื่น": 10_000, "แสน": 100_000, "ล้าน": 1_000_000}
)

_APPROXIMATELY = "กว่า"
_THAI_MAGNITUDE = rf"(?:ร้อย|พัน|หมื่น|แสน|ล้าน)(?={PRICE_MARK}|{_APPROXIMATELY}|{WORD_ENDS})"
_MAGNITUDE = rf"(?:k|{_THAI_MAGNITUDE})"
# Digits glued to latin letters, separators or other digits belong to codes, dates, times,
# phone numbers or brands (a4, 5/11, 14:30, 081-234-5678, 7-11), never to an amount.
_NOT_GLUED_BEFORE = r"(?<![0-9a-z.,/:\-])"
_NOT_GLUED_AFTER = rf"(?!(?!{LATIN_CURRENCY})[0-9a-z]|[.,/:\-][0-9a-z])"
_DIGIT_NUMBER = (
    rf"{_NOT_GLUED_BEFORE}"
    r"(?P<digits>\d{1,3}(?:,\d{3})+|\d+)(?:\.(?P<fraction>\d{1,2}))?"
    rf"(?:\s*(?P<magnitude>{_MAGNITUDE}))?"
    rf"{_NOT_GLUED_AFTER}"
)
_SPELLED_NUMBER = rf"(?P<words>(?:{alternation(THAI_NUMBER_WORDS)})+)"

_NUMBER = re.compile(rf"{_DIGIT_NUMBER}|{_SPELLED_NUMBER}", re.IGNORECASE)
_NON_MONEY_AFTER = re.compile(r"\s*(?:โมง|ทุ่ม|นาฬิกา|น\.|นาที|%|เปอร์เซ็นต์|กม\.)")
_NON_MONEY_BEFORE = re.compile(r"(?:วันที่|ครั้งที่|เวลา)\s*$")
_THAI_LETTER_PATTERN = re.compile(THAI_LETTER)
_LINE_TOTAL_GLUE = re.compile(r"[\s,]*(?:ราคา\s*)?")
_RATE_WORD = r"(?:ต่อ|/)"


class _Role(Enum):
    MONEY = auto()
    QUANTITY = auto()
    PERIODS = auto()
    UNIT_PRICE = auto()


_COUNT_ROLES = frozenset({_Role.QUANTITY, _Role.PERIODS})
_PRICE_ROLES = frozenset({_Role.MONEY, _Role.UNIT_PRICE})


@dataclass(frozen=True, slots=True)
class _Number:
    value: Decimal
    start: int
    end: int
    spelled_out: bool


@dataclass(frozen=True, slots=True)
class _Term:
    role: _Role
    value: Decimal
    start: int
    end: int


@dataclass(frozen=True, slots=True)
class _Count:
    end: int
    of_periods: bool


class _UnitGrammar:
    def __init__(self, classifiers: Iterable[str], periods: Iterable[str]) -> None:
        objects = set(classifiers)
        if not objects:
            raise ValueError("at least one unit classifier is required")
        self._periods = frozenset(periods)
        unit = f"(?P<unit>{alternation(objects | self._periods)})"
        self._count_after = re.compile(rf"\s*{unit}(?=(?P=unit)ละ|{WORD_ENDS})")
        self._unit_price_before = re.compile(rf"{unit}\s*ละ\s*$")
        self._rate_after = (
            re.compile(rf"\s*{_RATE_WORD}\s*(?:{alternation(self._periods)}){WORD_ENDS}")
            if self._periods
            else None
        )

    def count_after(self, text: str, number_end: int) -> _Count | None:
        match = self._count_after.match(text, number_end)
        return _Count(match.end(), match["unit"] in self._periods) if match else None

    def unit_price_start(self, text: str, number_start: int) -> int | None:
        match = self._unit_price_before.search(text, 0, number_start)
        return match.start() if match else None

    def rate_end(self, text: str, money_end: int) -> int:
        match = self._rate_after.match(text, money_end) if self._rate_after else None
        return match.end() if match else money_end


class ThaiAmountExtractor:
    def __init__(
        self,
        unit_classifiers: Iterable[str] = DEFAULT_UNIT_CLASSIFIERS,
        period_classifiers: Iterable[str] = DEFAULT_PERIOD_CLASSIFIERS,
    ) -> None:
        self._units = _UnitGrammar(unit_classifiers, period_classifiers)

    def extract(self, text: str) -> list[AmountSpan]:
        text = text.translate(THAI_DIGITS)
        terms = [term for n in _scan_numbers(text) if (term := self._classify(text, n))]
        spans = (_to_span(term) for term in _amount_terms(text, terms))
        return [span for span in spans if span.amount_satang > 0]

    def _classify(self, text: str, number: _Number) -> _Term | None:
        if (start := self._units.unit_price_start(text, number.start)) is not None:
            return _Term(_Role.UNIT_PRICE, number.value, start, _end_with_currency(text, number))
        if count := self._units.count_after(text, number.end):
            return _Term(_count_role(count, number), number.value, number.start, count.end)
        start = _start_with_currency(text, number)
        end = self._units.rate_end(text, _end_with_currency(text, number))
        if (start, end) != (number.start, number.end):
            return _Term(_Role.MONEY, number.value, start, end)
        if _looks_like_non_money(text, number):
            return None
        if number.spelled_out and not _stands_alone(text, number):
            return None
        return _Term(_Role.MONEY, number.value, start, end)


def _count_role(count: _Count, number: _Number) -> _Role:
    # "599 เดือน" can be a monthly price, but "สามเดือน" is only ever a duration.
    return _Role.PERIODS if count.of_periods and not number.spelled_out else _Role.QUANTITY


def _scan_numbers(text: str) -> Iterator[_Number]:
    for match in _NUMBER.finditer(text):
        if match["words"]:
            spelled = parse_thai_number(match["words"])
            if spelled is not None:
                yield _Number(Decimal(spelled), match.start(), match.end(), spelled_out=True)
        else:
            yield _Number(_digit_value(match), match.start(), match.end(), spelled_out=False)


def _digit_value(match: re.Match[str]) -> Decimal:
    value = Decimal(match["digits"].replace(",", ""))
    if fraction := match["fraction"]:
        value += Decimal(f"0.{fraction}")
    if magnitude := match["magnitude"]:
        value *= _MAGNITUDES[magnitude.casefold()]
    return value


def _start_with_currency(text: str, number: _Number) -> int:
    match = CURRENCY_BEFORE.search(text, 0, number.start)
    return match.start() if match else number.start


def _end_with_currency(text: str, number: _Number) -> int:
    match = PRICE_MARKS_AFTER.match(text, number.end)
    return match.end() if match else number.end


def _looks_like_non_money(text: str, number: _Number) -> bool:
    return bool(
        _NON_MONEY_AFTER.match(text, number.end) or _NON_MONEY_BEFORE.search(text, 0, number.start)
    )


def _stands_alone(text: str, number: _Number) -> bool:
    # Spelled-out numbers hide inside ordinary words (ห้าง, เก้าอี้, ผูกพัน), so without a
    # currency or unit they only count when nothing Thai is glued to either side.
    glued_before = number.start > 0 and _THAI_LETTER_PATTERN.match(text, number.start - 1)
    glued_after = _THAI_LETTER_PATTERN.match(text, number.end)
    return not (glued_before or glued_after)


def _amount_terms(text: str, terms: Sequence[_Term]) -> Iterator[_Term]:
    index = 0
    while index < len(terms):
        term = terms[index]
        partner = terms[index + 1] if index + 1 < len(terms) else None
        if partner is not None and _forms_line_total(text, term, partner):
            yield _Term(_Role.MONEY, term.value * partner.value, term.start, partner.end)
            index += 2
            continue
        if term.role in _PRICE_ROLES:
            yield term
        elif term.role is _Role.PERIODS and not _next_to_price(text, terms, index):
            yield replace(term, role=_Role.MONEY)
        index += 1


def _forms_line_total(text: str, first: _Term, second: _Term) -> bool:
    roles = {first.role, second.role}
    paired = _Role.UNIT_PRICE in roles and len(roles & _COUNT_ROLES) == 1
    return paired and _adjacent(text, first, second)


def _next_to_price(text: str, terms: Sequence[_Term], index: int) -> bool:
    # A period count beside a price is a duration ("3 เดือน 15000"), not money of its own.
    before = terms[index - 1] if index > 0 else None
    after = terms[index + 1] if index + 1 < len(terms) else None
    term = terms[index]
    return bool(
        (before and before.role in _PRICE_ROLES and _adjacent(text, before, term))
        or (after and after.role in _PRICE_ROLES and _adjacent(text, term, after))
    )


def _adjacent(text: str, first: _Term, second: _Term) -> bool:
    return _LINE_TOTAL_GLUE.fullmatch(text, first.end, second.start) is not None


def _to_span(term: _Term) -> AmountSpan:
    return AmountSpan(to_satang(term.value), term.start, term.end)
