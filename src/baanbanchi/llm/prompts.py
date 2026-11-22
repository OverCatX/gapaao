from collections import defaultdict
from collections.abc import Iterator, Sequence
from itertools import chain, islice, zip_longest
from typing import Protocol

from baanbanchi.domain import CATEGORY_GUIDE, ITEM_RULES, Category, TransactionType
from baanbanchi.llm.client import ChatMessage
from baanbanchi.llm.examples import LabeledExample
from baanbanchi.llm.schema import render_output

_ITEM_LINES = "\n".join(f"- {rule}" for rule in ITEM_RULES)
_CATEGORY_LINES = "\n".join(
    f"- {category.value}: {CATEGORY_GUIDE[category]}" for category in Category
)
_TYPE_VALUES = " | ".join(f'"{kind.value}"' for kind in TransactionType)

SYSTEM_PROMPT = f"""\
You extract personal finance transactions from short chat messages written mostly in Thai.

Reply with a single JSON object and nothing else, in this shape:
{{"transactions": [{{"item": string, "amount_baht": number, "category": string, \
"type": {_TYPE_VALUES}}}]}}

Rules:
- amount_baht: the positive total amount of that transaction in Thai baht as a number.
- type: "income" when the user received the money, otherwise "expense".
- category: exactly one of the values listed under Categories.
- A message may contain several transactions; return one entry for each.
- When the message has no amount or is not about money, return {{"transactions": []}}.

Item rules:
{_ITEM_LINES}

Categories:
{_CATEGORY_LINES}
"""


class PromptBuilder(Protocol):
    def build(self, text: str) -> tuple[ChatMessage, ...]: ...


class ZeroShotPrompt:
    def build(self, text: str) -> tuple[ChatMessage, ...]:
        return ChatMessage("system", SYSTEM_PROMPT), ChatMessage("user", text)


class FewShotPrompt:
    def __init__(self, examples: Sequence[LabeledExample], limit: int) -> None:
        if limit < 0:
            raise ValueError(f"limit must not be negative, got {limit}")
        selected = select_examples(examples, limit)
        self._example_turns = tuple(
            chain.from_iterable(
                (
                    ChatMessage("user", example.text),
                    ChatMessage("assistant", render_output(example.transactions)),
                )
                for example in selected
            )
        )

    def build(self, text: str) -> tuple[ChatMessage, ...]:
        system = ChatMessage("system", SYSTEM_PROMPT)
        return system, *self._example_turns, ChatMessage("user", text)


def select_examples(examples: Sequence[LabeledExample], limit: int) -> tuple[LabeledExample, ...]:
    """Round-robin over categories in enum order, keeping the given order within each one."""
    return tuple(islice(_round_robin(_group_by_category(examples)), limit))


def _group_by_category(
    examples: Sequence[LabeledExample],
) -> list[list[LabeledExample]]:
    groups: defaultdict[Category | None, list[LabeledExample]] = defaultdict(list)
    for example in examples:
        primary = example.transactions[0].category if example.transactions else None
        groups[primary].append(example)
    ordered_keys: list[Category | None] = [*Category, None]
    return [groups[key] for key in ordered_keys if key in groups]


def _round_robin(groups: list[list[LabeledExample]]) -> Iterator[LabeledExample]:
    for row in zip_longest(*groups):
        yield from (example for example in row if example is not None)
