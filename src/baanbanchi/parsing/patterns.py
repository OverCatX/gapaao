import re
from collections.abc import Iterable

THAI_LETTER = "[ก-๎]"
WORD_ENDS = f"(?!{THAI_LETTER})"


def alternation(words: Iterable[str]) -> str:
    return "|".join(map(re.escape, sorted(words, key=len, reverse=True)))
