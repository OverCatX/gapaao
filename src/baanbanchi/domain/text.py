import re
import unicodedata

WHITESPACE = re.compile(r"\s+")
THAI_DIGITS = str.maketrans("๐๑๒๓๔๕๖๗๘๙", "0123456789")


def normalize(text: str) -> str:
    folded = unicodedata.normalize("NFC", text).translate(THAI_DIGITS).casefold()
    return WHITESPACE.sub(" ", folded).strip()
