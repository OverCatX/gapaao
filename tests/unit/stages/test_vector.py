import re
from collections.abc import Mapping, Sequence

import pytest

from baanbanchi.domain import Category, Transaction, TransactionType
from baanbanchi.embedding import (
    EmbeddingBatch,
    EmbeddingError,
    HashingEmbedder,
    IndexEntry,
    VectorIndex,
)
from baanbanchi.llm import LabeledExample
from baanbanchi.parsing.ports import AmountSpan
from baanbanchi.pipeline import ABSTAIN, Abstention, StageError, Usage
from baanbanchi.stages.vector import VectorStage
from tests.support import decided

_DIGITS = re.compile(r"\d+")


class DigitsExtractor:
    def extract(self, text: str) -> list[AmountSpan]:
        return [
            AmountSpan(int(match.group()) * 100, match.start(), match.end())
            for match in _DIGITS.finditer(text)
        ]


class TableEmbedder:
    def __init__(self, vectors: Mapping[str, tuple[float, ...]], tokens: int = 3) -> None:
        self._vectors = vectors
        self._tokens = tokens
        self.calls: list[list[str]] = []

    def embed(self, texts: Sequence[str]) -> EmbeddingBatch:
        self.calls.append(list(texts))
        return EmbeddingBatch(tuple(self._vectors[text] for text in texts), self._tokens)


class EmptyEmbedder:
    def embed(self, texts: Sequence[str]) -> EmbeddingBatch:
        return EmbeddingBatch((), 4)


class FailingEmbedder:
    def embed(self, texts: Sequence[str]) -> EmbeddingBatch:
        raise EmbeddingError("connection refused", Usage(embedding_tokens=2))


class SpyEmbedder:
    def __init__(self) -> None:
        self._inner = HashingEmbedder()
        self.calls: list[list[str]] = []

    def embed(self, texts: Sequence[str]) -> EmbeddingBatch:
        self.calls.append(list(texts))
        return self._inner.embed(texts)


def _example(text: str, category: Category, kind: TransactionType) -> LabeledExample:
    return LabeledExample(text, (Transaction(text, 100, category, kind),))


FOOD = _example("ข้าว", Category.FOOD, TransactionType.EXPENSE)
SNACK = _example("ขนม", Category.FOOD, TransactionType.EXPENSE)
TAXI = _example("แท็กซี่", Category.TRANSPORT, TransactionType.EXPENSE)
SALARY = _example("เงินเดือน", Category.SALARY, TransactionType.INCOME)


def _index(entries: Sequence[tuple[LabeledExample, tuple[float, ...]]]) -> VectorIndex:
    return VectorIndex(
        [IndexEntry.of(example) for example, _ in entries], [vector for _, vector in entries]
    )


def _stage(
    query_vector: tuple[float, ...],
    entries: Sequence[tuple[LabeledExample, tuple[float, ...]]],
    neighbours: int = 5,
    item: str = "ค่าข้าว",
) -> tuple[VectorStage, TableEmbedder]:
    embedder = TableEmbedder({item: query_vector})
    return VectorStage(embedder, _index(entries), DigitsExtractor(), neighbours), embedder


@pytest.mark.parametrize("text", ["ค่าข้าว", "ข้าว 50 น้ำ 20", "สวัสดี"])
def test_abstains_without_exactly_one_amount_and_skips_embedding(text: str) -> None:
    stage, embedder = _stage((1.0, 0.0), [(FOOD, (1.0, 0.0))])

    assert stage.run(text) is ABSTAIN
    assert embedder.calls == []


def test_abstains_when_nothing_but_the_amount_is_left() -> None:
    stage, embedder = _stage((1.0, 0.0), [(FOOD, (1.0, 0.0))])

    assert stage.run("50 บาท") is ABSTAIN
    assert embedder.calls == []


def test_unanimous_exact_match_is_fully_confident() -> None:
    entries = [(FOOD, (1.0, 0.0)), (SNACK, (1.0, 0.0))]
    stage, embedder = _stage((1.0, 0.0), entries)

    output = decided(stage.run("  ค่าข้าว   ๕๐ บาท"))

    assert embedder.calls == [["ค่าข้าว"]]
    assert output is not None
    assert output.transactions == (
        Transaction("ค่าข้าว", 5000, Category.FOOD, TransactionType.EXPENSE),
    )
    assert output.confidence == pytest.approx(1.0)
    assert output.usage == Usage(embedding_tokens=3)


def test_unanimous_vote_is_as_confident_as_the_closest_neighbour() -> None:
    entries = [(FOOD, (0.8, 0.6)), (SNACK, (0.6, 0.8)), (TAXI, (0.0, 1.0))]
    stage, _ = _stage((1.0, 0.0), entries)

    output = decided(stage.run("ค่าข้าว 50"))

    assert output is not None
    assert output.transactions[0].category is Category.FOOD
    assert output.confidence == pytest.approx(0.8)


def test_split_vote_lowers_confidence() -> None:
    entries = [(FOOD, (1.0, 0.0)), (TAXI, (0.8, 0.6)), (SALARY, (0.6, 0.8))]
    stage, _ = _stage((1.0, 0.0), entries)

    output = decided(stage.run("ค่าข้าว 50"))

    assert output is not None
    assert output.transactions[0].category is Category.FOOD
    assert output.transactions[0].type is TransactionType.EXPENSE
    total = 1.0 + 0.8 + 0.6
    category_share = 1.0 / total
    type_share = (1.0 + 0.8) / total
    assert output.confidence == pytest.approx(min(category_share, type_share) * 1.0)


def test_type_is_voted_independently_of_category() -> None:
    gift_received = _example("อั่งเปา", Category.GIFT, TransactionType.INCOME)
    entries = [(SALARY, (1.0, 0.0)), (gift_received, (1.0, 0.0)), (TAXI, (0.6, 0.8))]
    stage, _ = _stage((1.0, 0.0), entries, neighbours=3)

    output = decided(stage.run("ค่าข้าว 50"))

    assert output is not None
    assert output.transactions[0].type is TransactionType.INCOME
    assert output.transactions[0].category is Category.SALARY


def test_neighbour_count_limits_the_vote() -> None:
    entries = [(FOOD, (1.0, 0.0)), (TAXI, (0.99, 0.141)), (TAXI, (0.98, 0.199))]
    stage, _ = _stage((1.0, 0.0), entries, neighbours=1)

    output = decided(stage.run("ค่าข้าว 50"))

    assert output is not None
    assert output.transactions[0].category is Category.FOOD


@pytest.mark.parametrize(
    "entries",
    [[], [(FOOD, (-1.0, 0.0))], [(FOOD, (0.0, 1.0))]],
    ids=["empty-index", "opposite", "orthogonal"],
)
def test_abstaining_after_embedding_reports_the_embedding_usage(
    entries: list[tuple[LabeledExample, tuple[float, ...]]],
) -> None:
    stage, embedder = _stage((1.0, 0.0), entries)

    assert stage.run("ค่าข้าว 50") == Abstention(Usage(embedding_tokens=3))
    assert len(embedder.calls) == 1


def test_missing_embedding_is_a_stage_error_carrying_its_usage() -> None:
    stage = VectorStage(EmptyEmbedder(), _index([(FOOD, (1.0,))]), DigitsExtractor())

    with pytest.raises(EmbeddingError) as raised:
        stage.run("ค่าข้าว 50")

    assert raised.value.usage == Usage(embedding_tokens=4)


def test_embedder_failures_propagate_as_stage_errors_with_their_usage() -> None:
    stage = VectorStage(FailingEmbedder(), _index([(FOOD, (1.0,))]), DigitsExtractor())

    with pytest.raises(StageError, match="connection refused") as raised:
        stage.run("ค่าข้าว 50")

    assert raised.value.usage == Usage(embedding_tokens=2)


def test_the_item_is_embedded_so_the_amount_does_not_affect_similarity() -> None:
    medicine = _example("ยา", Category.HEALTH, TransactionType.EXPENSE)
    tea = _example("ชา", Category.FOOD, TransactionType.EXPENSE)
    examples = [
        LabeledExample("ยา 45", medicine.transactions),
        LabeledExample("ชา 30", tea.transactions),
    ]
    embedder = SpyEmbedder()
    index = VectorIndex.build(embedder, examples)
    stage = VectorStage(embedder, index, DigitsExtractor(), neighbours=1)

    same_amount = decided(stage.run("ชา 45"))
    other_amount = decided(stage.run("ชา 9999"))

    assert embedder.calls == [["ยา", "ชา"], ["ชา"], ["ชา"]]
    assert same_amount.transactions[0].category is Category.FOOD
    assert same_amount.confidence == other_amount.confidence == pytest.approx(1.0)


def test_rejects_non_positive_neighbours() -> None:
    with pytest.raises(ValueError, match="neighbours"):
        VectorStage(EmptyEmbedder(), _index([]), DigitsExtractor(), neighbours=0)


def test_name_is_configurable() -> None:
    stage = VectorStage(EmptyEmbedder(), _index([]), DigitsExtractor(), name="knn")

    assert stage.name == "knn"
