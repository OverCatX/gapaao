from collections.abc import Sequence

import pytest

from baanbanchi.domain import Category, Transaction
from baanbanchi.embedding import EmbeddingBatch, IndexEntry, Neighbour, VectorIndex
from baanbanchi.llm import LabeledExample


def _example(text: str) -> LabeledExample:
    return LabeledExample(text, (Transaction(text, 100, Category.FOOD),))


RICE = IndexEntry.of(_example("ข้าว"))
COFFEE = IndexEntry.of(_example("กาแฟ"))
TAXI = IndexEntry.of(_example("แท็กซี่"))


class RecordingEmbedder:
    def __init__(self, vectors: Sequence[tuple[float, ...]], tokens: int = 0) -> None:
        self._vectors = tuple(vectors)
        self._tokens = tokens
        self.inputs: list[list[str]] = []

    def embed(self, texts: Sequence[str]) -> EmbeddingBatch:
        self.inputs.append(list(texts))
        return EmbeddingBatch(self._vectors, self._tokens)


def test_build_embeds_the_normalized_item_of_single_transaction_examples() -> None:
    embedder = RecordingEmbedder([(1.0, 0.0), (0.0, 1.0)])
    rice = LabeledExample("  ค่าข้าว   ๕๐ ", (Transaction(" ค่าข้าว ", 5000, Category.FOOD),))
    grab = LabeledExample("GRAB 120", (Transaction("GRAB", 12000, Category.TRANSPORT),))
    multi = LabeledExample(
        "ข้าว 50 แท็กซี่ 80",
        (Transaction("ข้าว", 5000, Category.FOOD), Transaction("แท็กซี่", 8000, Category.TRANSPORT)),
    )
    greeting = LabeledExample("สวัสดี", ())

    index = VectorIndex.build(embedder, [rice, multi, grab, greeting])

    assert embedder.inputs == [["ค่าข้าว", "grab"]]
    assert len(index) == 2
    assert [n.entry for n in index.search((1.0, 0.0), 2)] == [
        IndexEntry(rice, "ค่าข้าว"),
        IndexEntry(grab, "grab"),
    ]


@pytest.mark.parametrize("transactions", [0, 2])
def test_entries_need_exactly_one_transaction(transactions: int) -> None:
    example = LabeledExample(
        "x", tuple(Transaction(f"x{index}", 100, Category.FOOD) for index in range(transactions))
    )

    with pytest.raises(ValueError, match="exactly one transaction"):
        IndexEntry.of(example)


def test_entry_exposes_its_transaction() -> None:
    assert RICE.transaction == Transaction("ข้าว", 100, Category.FOOD)


@pytest.mark.parametrize(
    ("query", "k", "expected"),
    [
        ((1.0, 0.0), 1, [Neighbour(RICE, 1.0)]),
        ((2.0, 0.0), 3, [Neighbour(RICE, 1.0), Neighbour(COFFEE, 0.6), Neighbour(TAXI, -1.0)]),
        ((0.0, 1.0), 2, [Neighbour(COFFEE, 0.8), Neighbour(RICE, 0.0)]),
        ((1.0, 0.0), 10, [Neighbour(RICE, 1.0), Neighbour(COFFEE, 0.6), Neighbour(TAXI, -1.0)]),
    ],
)
def test_search_ranks_by_cosine_similarity(
    query: tuple[float, ...], k: int, expected: list[Neighbour]
) -> None:
    index = VectorIndex([RICE, COFFEE, TAXI], [(1.0, 0.0), (3.0, 4.0), (-5.0, 0.0)])

    result = index.search(query, k)

    assert [n.entry for n in result] == [n.entry for n in expected]
    assert [n.similarity for n in result] == pytest.approx([n.similarity for n in expected])


def test_ties_keep_insertion_order() -> None:
    index = VectorIndex([TAXI, RICE, COFFEE], [(1.0, 1.0), (2.0, 2.0), (1.0, 1.0)])

    assert [n.entry for n in index.search((1.0, 1.0), 3)] == [TAXI, RICE, COFFEE]


def test_zero_vectors_have_zero_similarity() -> None:
    index = VectorIndex([RICE], [(0.0, 0.0)])

    assert index.search((1.0, 0.0), 1) == [Neighbour(RICE, 0.0)]


def test_empty_index_finds_nothing() -> None:
    assert VectorIndex([], []).search((1.0,), 3) == []


@pytest.mark.parametrize("k", [0, -1])
def test_k_must_be_positive(k: int) -> None:
    with pytest.raises(ValueError, match="k must be positive"):
        VectorIndex([RICE], [(1.0,)]).search((1.0,), k)


def test_query_dimensions_must_match() -> None:
    with pytest.raises(ValueError, match="dimensions"):
        VectorIndex([RICE], [(1.0, 0.0)]).search((1.0,), 1)


@pytest.mark.parametrize(
    ("entries", "vectors"),
    [([RICE], []), ([RICE, COFFEE], [(1.0,), (1.0, 0.0)])],
)
def test_inconsistent_construction_is_rejected(
    entries: list[IndexEntry], vectors: list[tuple[float, ...]]
) -> None:
    with pytest.raises(ValueError, match="vectors"):
        VectorIndex(entries, vectors)
