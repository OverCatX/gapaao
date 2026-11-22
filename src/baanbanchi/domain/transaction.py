from dataclasses import dataclass
from enum import StrEnum

MAX_ITEM_LENGTH = 100
MAX_AMOUNT_SATANG = 10_000_000 * 100


class TransactionType(StrEnum):
    EXPENSE = "expense"
    INCOME = "income"


class Category(StrEnum):
    FOOD = "food"
    TRANSPORT = "transport"
    SHOPPING = "shopping"
    BILLS = "bills"
    HOUSING = "housing"
    HEALTH = "health"
    ENTERTAINMENT = "entertainment"
    EDUCATION = "education"
    SALARY = "salary"
    GIFT = "gift"
    OTHER = "other"


@dataclass(frozen=True, slots=True)
class Transaction:
    item: str
    amount_satang: int
    category: Category
    type: TransactionType = TransactionType.EXPENSE
