import pytest

from baanbanchi.domain import CATEGORY_GUIDE, ITEM_RULES, Category, Transaction, TransactionType
from baanbanchi.llm import (
    SYSTEM_PROMPT,
    FewShotPrompt,
    LabeledExample,
    LLMOutput,
    ZeroShotPrompt,
    select_examples,
)


def _example(text: str, *categories: Category) -> LabeledExample:
    return LabeledExample(
        text, tuple(Transaction(f"{text} item", 100, category) for category in categories)
    )


FOOD_1 = _example("ข้าว 50", Category.FOOD)
FOOD_2 = _example("กาแฟ 65", Category.FOOD)
FOOD_3 = _example("ชา 30", Category.FOOD)
TRANSPORT_1 = _example("แท็กซี่ 120", Category.TRANSPORT)
TRANSPORT_2 = _example("bts 44", Category.TRANSPORT)
SALARY_1 = LabeledExample(
    "รับ เงินเดือน 15000",
    (Transaction("เงินเดือน", 1_500_000, Category.SALARY, TransactionType.INCOME),),
)
NOT_A_TRANSACTION = _example("สวัสดี")
EXAMPLES = (FOOD_1, FOOD_2, NOT_A_TRANSACTION, FOOD_3, SALARY_1, TRANSPORT_1, TRANSPORT_2)


@pytest.mark.parametrize("category", list(Category))
def test_system_prompt_lists_every_category_with_its_guide_line(category: Category) -> None:
    assert f"- {category.value}: {CATEGORY_GUIDE[category]}" in SYSTEM_PROMPT


@pytest.mark.parametrize("rule", ITEM_RULES)
def test_system_prompt_states_every_item_rule(rule: str) -> None:
    assert f"- {rule}" in SYSTEM_PROMPT


@pytest.mark.parametrize("kind", list(TransactionType))
def test_system_prompt_names_every_transaction_type(kind: TransactionType) -> None:
    assert f'"{kind.value}"' in SYSTEM_PROMPT


def test_system_prompt_asks_for_json() -> None:
    assert "JSON" in SYSTEM_PROMPT


def test_zero_shot_is_system_then_user() -> None:
    messages = ZeroShotPrompt().build("ค่าข้าว 50")

    assert [(m.role, m.content) for m in messages] == [
        ("system", SYSTEM_PROMPT),
        ("user", "ค่าข้าว 50"),
    ]


@pytest.mark.parametrize(
    ("limit", "expected"),
    [
        (0, ()),
        (1, (FOOD_1,)),
        (3, (FOOD_1, TRANSPORT_1, SALARY_1)),
        (5, (FOOD_1, TRANSPORT_1, SALARY_1, NOT_A_TRANSACTION, FOOD_2)),
        (7, (FOOD_1, TRANSPORT_1, SALARY_1, NOT_A_TRANSACTION, FOOD_2, TRANSPORT_2, FOOD_3)),
        (50, (FOOD_1, TRANSPORT_1, SALARY_1, NOT_A_TRANSACTION, FOOD_2, TRANSPORT_2, FOOD_3)),
    ],
)
def test_selection_spreads_across_categories(
    limit: int, expected: tuple[LabeledExample, ...]
) -> None:
    assert select_examples(EXAMPLES, limit) == expected


def test_multi_transaction_examples_are_grouped_by_their_first_category() -> None:
    mixed = _example("ข้าว 50 แท็กซี่ 80", Category.TRANSPORT, Category.FOOD)

    assert select_examples((FOOD_1, mixed), 2) == (FOOD_1, mixed)
    assert select_examples((TRANSPORT_1, mixed, FOOD_1), 2) == (FOOD_1, TRANSPORT_1)


def test_few_shot_turns_precede_the_user_message() -> None:
    messages = FewShotPrompt(EXAMPLES, limit=3).build("ค่าน้ำ 200")

    assert [m.role for m in messages] == [
        "system",
        "user",
        "assistant",
        "user",
        "assistant",
        "user",
        "assistant",
        "user",
    ]
    assert messages[0].content == SYSTEM_PROMPT
    assert [m.content for m in messages[1::2]] == [
        FOOD_1.text,
        TRANSPORT_1.text,
        SALARY_1.text,
        "ค่าน้ำ 200",
    ]


def test_assistant_turns_are_the_exact_expected_output() -> None:
    messages = FewShotPrompt(EXAMPLES, limit=len(EXAMPLES)).build("x")
    examples = select_examples(EXAMPLES, len(EXAMPLES))

    replies = [m.content for m in messages if m.role == "assistant"]

    parsed = [LLMOutput.model_validate_json(reply).to_domain() for reply in replies]
    assert parsed == [example.transactions for example in examples]


def test_few_shot_is_deterministic() -> None:
    first = FewShotPrompt(EXAMPLES, limit=4).build("x")
    second = FewShotPrompt(list(EXAMPLES), limit=4).build("x")

    assert first == second


def test_few_shot_without_examples_matches_zero_shot() -> None:
    assert FewShotPrompt((), limit=8).build("x") == ZeroShotPrompt().build("x")


def test_negative_limit_is_rejected() -> None:
    with pytest.raises(ValueError, match="limit"):
        FewShotPrompt(EXAMPLES, limit=-1)
