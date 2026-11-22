from decimal import ROUND_HALF_UP, Decimal

SATANG_PER_BAHT = 100


def to_satang(baht: Decimal) -> int:
    return int((baht * SATANG_PER_BAHT).to_integral_value(rounding=ROUND_HALF_UP))


def to_baht(satang: int) -> Decimal:
    return Decimal(satang) / SATANG_PER_BAHT


def format_baht(satang: int) -> str:
    return f"{to_baht(satang):,.2f}"
