from collections.abc import Mapping
from types import MappingProxyType

from baanbanchi.domain.transaction import Category

CATEGORY_GUIDE: Mapping[Category, str] = MappingProxyType(
    {
        Category.FOOD: "meals, drinks, snacks, groceries, convenience-store food",
        Category.TRANSPORT: "fares, ride hailing, fuel, tolls, parking, vehicle rental",
        Category.SHOPPING: "goods that are not food, clothes, personal items, delivery fees",
        Category.BILLS: "electricity, water, internet, phone plans",
        Category.HOUSING: "rent and dorm fees",
        Category.HEALTH: "medicine, doctors, dental, hospital",
        Category.ENTERTAINMENT: "movies, games, streaming subscriptions, concerts",
        Category.EDUCATION: "tuition, courses, books, study sheets",
        Category.SALARY: "pay for work, including bonuses, wages and tutoring income",
        Category.GIFT: "gifts, donations, merit making, red envelopes, transfers to family",
        Category.OTHER: "anything that fits none of the other categories",
    }
)

ITEM_RULES: tuple[str, ...] = (
    "the item is what the money was for, in the user's own words and language",
    "remove the amount, quantity and unit price",
    "remove currency words such as บาท, บ. and ฿",
    "remove income prefixes such as รับ, ได้ and รายรับ",
    "remove time and filler words such as เมื่อเช้า, เมื่อกี้, วันนี้, จ่าย and a trailing ไป",
    "remove emoji; keep purchase verbs such as ซื้อ, กิน, ดู and keep typos as typed",
    "quantity times unit price is one transaction with the total amount",
)
