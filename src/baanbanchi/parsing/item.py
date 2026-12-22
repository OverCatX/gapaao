import re
from collections.abc import Sequence
from dataclasses import dataclass

from baanbanchi.domain.text import WHITESPACE
from baanbanchi.parsing.currency import CURRENCY_WORDS
from baanbanchi.parsing.patterns import alternation
from baanbanchi.parsing.ports import AmountSpan


@dataclass(frozen=True, slots=True)
class EdgeWords:
    words: tuple[str, ...]
    compounds: tuple[str, ...] = ()

    def leads(self, text: str) -> bool:
        return self._leading(text) is not None

    def strip_leading(self, text: str) -> str:
        word = self._leading(text)
        return text[len(word) :].lstrip() if word else text

    def strip_trailing(self, text: str) -> str:
        if text.endswith(self.compounds):
            return text
        word = next((w for w in self._longest_first() if text.endswith(w)), None)
        return text[: -len(word)].rstrip() if word else text

    def _leading(self, text: str) -> str | None:
        if text.startswith(self.compounds):
            return None
        return next((w for w in self._longest_first() if text.startswith(w)), None)

    def _longest_first(self) -> list[str]:
        return sorted(self.words, key=len, reverse=True)


INCOME_PREFIX = EdgeWords(
    words=("ได้รับ", "รายรับ", "รับ", "ได้"),
    compounds=(
        "รับประทาน", "รับประกัน", "รับปริญญา", "รับส่ง", "รับจ้าง", "รับรอง", "รับแขก",
        "รับฝาก", "ได้ยิน", "ได้แก่",
    ),
)  # fmt: skip
PAYMENT_PREFIX = EdgeWords(words=("รายจ่าย", "จ่าย"), compounds=("จ่ายตลาด",))
TRAILING_FILLER = EdgeWords(
    words=("ไป", "จ่าย", "กว่า"), compounds=("ทั่วไป", "เกินไป", "ค่าใช้จ่าย", "รายจ่าย")
)
TIME_WORDS: tuple[str, ...] = (
    "เมื่อเช้า", "เมื่อกี้", "เมื่อกี๊", "เมื่อวาน", "เมื่อวานนี้", "เมื่อวานซืน", "เมื่อคืน",
    "เมื่อเย็น", "เมื่อบ่าย", "เมื่อตอนเช้า", "เมื่อตอนเที่ยง", "วันนี้", "เช้านี้", "เย็นนี้",
    "คืนนี้", "ตอนเช้า", "ตอนเที่ยง", "ตอนบ่าย", "ตอนเย็น",
)  # fmt: skip

_TIME_WORD = re.compile(alternation(TIME_WORDS))
_EMOJI = re.compile(
    "[\U0001f000-\U0001faff\U00002600-\U000027bf\U00002b00-\U00002bff\U0000fe0f\U0000200d\U000020e3]"
)
_NOISE = (CURRENCY_WORDS, _EMOJI, _TIME_WORD)


def extract_item(text: str, spans: Sequence[AmountSpan]) -> str:
    remaining = text
    for span in sorted(spans, key=lambda s: s.start, reverse=True):
        remaining = f"{remaining[: span.start]} {remaining[span.end :]}"
    return _without_edge_words(_without_noise(remaining))


def has_income_prefix(text: str) -> bool:
    return INCOME_PREFIX.leads(_without_noise(text))


def _without_noise(text: str) -> str:
    for pattern in _NOISE:
        text = pattern.sub(" ", text)
    return WHITESPACE.sub(" ", text).strip()


def _without_edge_words(text: str) -> str:
    while True:
        stripped = INCOME_PREFIX.strip_leading(text)
        stripped = PAYMENT_PREFIX.strip_leading(stripped)
        stripped = TRAILING_FILLER.strip_trailing(stripped)
        if stripped == text:
            return text
        text = stripped
