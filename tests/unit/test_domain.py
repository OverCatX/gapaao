import pytest

from baanbanchi.domain import normalize
from baanbanchi.domain.text import THAI_DIGITS, WHITESPACE


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("  ค่าข้าว   ๕๐  ", "ค่าข้าว 50"),
        ("Grab\t120", "grab 120"),
        ("กาแฟ\n45.50", "กาแฟ 45.50"),
    ],
)
def test_normalize(raw: str, expected: str) -> None:
    assert normalize(raw) == expected


def test_shared_text_constants() -> None:
    assert "๐๑๒๓๔๕๖๗๘๙".translate(THAI_DIGITS) == "0123456789"
    assert WHITESPACE.sub(" ", "a \t\n b") == "a b"
