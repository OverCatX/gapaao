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
_AMBIGUOUS_SHORTHAND_DIGIT = "หนึ่ง"
_SMALLEST_SHORTHAND_MULTIPLIER = 1_000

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
    follows_million = len(groups) > 1
    remainder = _parse_below_million(groups[-1], follows_million=follows_million)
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


def _parse_below_million(words: Sequence[str], *, follows_million: bool = False) -> int | None:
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
    if pending_digit is None:
        return total
    has_higher_places = follows_million or total > 0
    trailing = _trailing_digit_value(pending_digit, previous_multiplier if has_higher_places else 1)
    return None if trailing is None else total + trailing


def _trailing_digit_value(digit: str, previous_multiplier: int) -> int | None:
    if digit == _TENS_ONLY_DIGIT:
        return None
    if digit == _TRAILING_ONLY_DIGIT:
        return _DIGIT_VALUES[digit] if previous_multiplier > 1 else None
    if previous_multiplier < _SMALLEST_SHORTHAND_MULTIPLIER:
        return _DIGIT_VALUES[digit]
    # Spoken shorthand: พันสอง is 1,200, not 1,002. พันหนึ่ง can mean 1,000 or 1,100, so it is
    # rejected and left to a later stage.
    if digit == _AMBIGUOUS_SHORTHAND_DIGIT:
        return None
    return _DIGIT_VALUES[digit] * previous_multiplier // 10


def _digit_value(digit: str | None) -> int:
    return 1 if digit is None else _DIGIT_VALUES[digit]


def _digit_fits_multiplier(digit: str | None, multiplier: str) -> bool:
    if digit == _TRAILING_ONLY_DIGIT:
        return False
    return digit != _TENS_ONLY_DIGIT or multiplier == _TENS_MULTIPLIER
