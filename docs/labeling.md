# Labeling guide

Every number in the README comes from these labels, so every rule here is applied the same way to every message.

## Format

`data/gold/{train,dev,test,stress}.jsonl`, one message per line:

```json
{"id": "dev-004", "text": "ชานม 2 แก้ว แก้วละ 55", "transactions": [{"item": "ชานม", "amount_satang": 11000, "category": "food", "type": "expense"}], "tags": ["quantity_price"]}
```

## Splits

| Split | Used for | Rule |
| --- | --- | --- |
| `train` | Vector index and few-shot examples | Never scored |
| `dev` | Tuning thresholds, prompts and lexicon | Score as often as needed |
| `test` | Held-out results | Score once per final config |
| `stress` | Hard cases: slang, number words, typos, mixed languages | Score as often as needed; treat it as development data |

A message, or a near-duplicate of it, appears in only one of `train`, `dev` and `test`; `stress` contains some variants of messages from the other splits. `tests/unit/test_data.py` enforces this: it compares texts with amounts, currency and spacing removed and treats a similarity of 0.9 or more as a duplicate.

## Fields

**amount_satang** is baht × 100 as an integer. Quantity × unit price is one transaction with the total: `กาแฟ 2 แก้ว แก้วละ 60` → `12000`.

**item** is what the money was for, in the user's own words, after removing:

- the amount, quantity and unit price (`2 แก้ว แก้วละ 60`)
- currency words (`บาท`, `บ.`, `฿`)
- income prefixes (`รับ`, `ได้`, `รายรับ`)
- time and filler words (`เมื่อเช้า`, `เมื่อกี้`, `วันนี้`, `จ่าย`, trailing `ไป`)
- emoji

Keep verbs that describe the purchase (`ซื้อเสื้อ`, `กินข้าว`, `ดูหนัง`) and keep typos as typed.

**type** is `income` when the user received the money, otherwise `expense`.

**category** is one of:

| Category | Covers | Examples |
| --- | --- | --- |
| `food` | Meals, drinks, snacks, groceries | ข้าว, กาแฟ, เบียร์, ขนมเซเว่น |
| `transport` | Fares, fuel, tolls, parking | grab, bts, น้ำมัน, ทางด่วน, ค่าที่จอดรถ |
| `shopping` | Goods that are not food, delivery fees | เสื้อ, แชมพู, ค่าส่งของ |
| `bills` | Recurring utilities and subscriptions for services | ค่าไฟ, ค่าน้ำ, ค่าเน็ต, ค่าโทรศัพท์ |
| `housing` | Rent and dorm fees | ค่าเช่า, ค่าหอ |
| `health` | Medicine, doctors, dental | ยา, หาหมอ |
| `entertainment` | Movies, games, streaming, concerts | ดูหนัง, netflix, เติมเกม |
| `education` | Tuition, courses, books, study sheets | ค่าเทอม, คอร์สเรียน, ชีทสรุป |
| `salary` | Pay for work, including bonuses and tutoring | เงินเดือน, โบนัส, ค่าจ้าง |
| `gift` | Gifts, donations, red envelopes, family transfers | อั่งเปา, ทำบุญ, ให้แม่, ใส่ซอง |
| `other` | Anything that fits none of the above | |

Ambiguous cases:

- Grab or Bolt alone is `transport`. GrabFood or a named dish is `food`.
- A convenience-store purchase is `food` unless the item is clearly not food.
- Streaming subscriptions are `entertainment`; internet and phone plans are `bills`.

**transactions** is an empty list when the message has no amount or is not about money (`สวัสดีครับ`, `ค่าข้าว`, `ประชุม 10 โมง`).

## Tags

Tags group hard cases so the report can show where the pipeline fails. Add every tag that applies.

`amount_first`, `comma`, `conversational`, `currency_symbol`, `currency_word`, `date`, `decimal`, `emoji`, `english`, `income`, `k_suffix`, `multi_item`, `no_amount`, `non_financial`, `number_words`, `quantity_price`, `thai_digits`, `time`, `typo`

## Workflow

1. Write or collect raw messages. Use invented messages or remove names and account details before committing.
2. Pre-label with the LLM if useful, then check every field by hand against this guide.
3. When a rule changes, relabel every affected line and note the change in the commit message.
