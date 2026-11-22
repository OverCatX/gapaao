import re

from baanbanchi.parsing.patterns import WORD_ENDS

BAHT_SIGN = "฿"
LATIN_CURRENCY = r"(?<![a-z])thb(?![a-z])"
_BAHT_WORD = r"บาท(?:ถ้วน)?"
_BAHT_ABBREVIATION = r"บ\."
_BARE_BAHT = f"บ{WORD_ENDS}"
_EXACT = "ถ้วน"
_DASH_PRICE = r"\.-"

CURRENCY_WORD = rf"(?:{_BAHT_WORD}|{_BAHT_ABBREVIATION}|{BAHT_SIGN}|{LATIN_CURRENCY})"
PRICE_MARK = rf"(?:{CURRENCY_WORD}|{_BARE_BAHT}|{_EXACT}|{_DASH_PRICE})"

PRICE_MARKS_AFTER = re.compile(rf"(?:\s*{PRICE_MARK})+", re.IGNORECASE)
CURRENCY_BEFORE = re.compile(rf"(?:{BAHT_SIGN}|{LATIN_CURRENCY})\s*$", re.IGNORECASE)
CURRENCY_WORDS = re.compile(CURRENCY_WORD, re.IGNORECASE)
