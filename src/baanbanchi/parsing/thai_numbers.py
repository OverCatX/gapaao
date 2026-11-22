from collections.abc import Mapping, Sequence
from types import MappingProxyType

_DIGIT_VALUES: Mapping[str, int] = MappingProxyType(
    {
        "หนึ่ง": 1,
        "เอ็ด": 1,
        "สอง": 2,
        "ยี่": 2,
        "สาม": 3,
        "สี่": 4,
        "ห้า": 5,
        "หก": 6,
        "เจ็ด": 7,
        "แปด": 8,
        "เก้า": 9,
    }
)
_MULTIPLIER_VALUES: Mapping[str, int] = MappingProxyType(
    {
        "สิบ": 10,
        "ร้อย": 100,
        "พัน": 1_000,
        "หมื่น": 10_000,
        "แสน": 100_000,
    }
)
_MILLION_WORD = "ล้าน"
_MILLION = 1_000_000

_TENS_ONLY_DIGIT = "ยี่"
_TENS_MULTIPLIER = "สิบ"
_TRAILING_ONLY_DIGIT = "เอ็ด"

THAI_NUMBER_WORDS: tuple[str, ...] = tuple(
    sorted([*_DIGIT_VALUES, *_MULTIPLIER_VALUES, _MILLION_WORD], key=len, reverse=True)
)


def parse_thai_number(text: str) -> int | None:
    words = _split_words(text.strip())
    if not words:
        return None
    return _parse_with_millions(words)


def _split_words(text: str) -> list[str] | None:
    words: list[str] = []
    position = 0
    while position < len(text):
        word = next((w for w in THAI_NUMBER_WORDS if text.startswith(w, position)), None)
        if word is None:
            return None
        words.append(word)
        position += len(word)
    return words


def _parse_with_millions(words: Sequence[str]) -> int | None:
    groups = _split_on_millions(words)
    total = 0
    for group in groups[:-1]:
        group_value = _parse_below_million(group) if group else _implicit_group_value(total)
        if group_value is None:
            return None
        total = (total + group_value) * _MILLION
    remainder = _parse_below_million(groups[-1]) if groups[-1] else 0
    if remainder is None:
        return None
    return total + remainder


def _split_on_millions(words: Sequence[str]) -> list[list[str]]:
    groups: list[list[str]] = [[]]
    for word in words:
        if word == _MILLION_WORD:
            groups.append([])
        else:
            groups[-1].append(word)
    return groups


def _implicit_group_value(total_so_far: int) -> int:
    # A bare leading ล้าน means one million; a bare inner ล้าน (ล้านล้าน) only scales.
    return 0 if total_so_far else 1


def _parse_below_million(words: Sequence[str]) -> int | None:
    total = 0
    pending_digit: str | None = None
    previous_multiplier = _MILLION
    for word in words:
        if word in _DIGIT_VALUES:
            if pending_digit is not None:
                return None
            pending_digit = word
            continue
        multiplier = _MULTIPLIER_VALUES[word]
        if multiplier >= previous_multiplier or not _digit_fits_multiplier(pending_digit, word):
            return None
        total += _digit_value(pending_digit) * multiplier
        previous_multiplier = multiplier
        pending_digit = None
    if pending_digit is not None:
        if not _digit_fits_units(pending_digit, has_higher_places=total > 0):
            return None
        total += _DIGIT_VALUES[pending_digit]
    return total


def _digit_value(digit: str | None) -> int:
    return 1 if digit is None else _DIGIT_VALUES[digit]


def _digit_fits_multiplier(digit: str | None, multiplier: str) -> bool:
    if digit == _TRAILING_ONLY_DIGIT:
        return False
    return digit != _TENS_ONLY_DIGIT or multiplier == _TENS_MULTIPLIER


def _digit_fits_units(digit: str, *, has_higher_places: bool) -> bool:
    if digit == _TENS_ONLY_DIGIT:
        return False
    return digit != _TRAILING_ONLY_DIGIT or has_higher_places
