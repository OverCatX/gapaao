import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Self

from baanbanchi.domain import Transaction, normalize
from baanbanchi.embedding.embedder import Embedder, Vector
from baanbanchi.llm.examples import LabeledExample


@dataclass(frozen=True, slots=True)
class IndexEntry:
    """A single-transaction example and the text of it that was embedded."""

    example: LabeledExample
    text: str

    def __post_init__(self) -> None:
        if len(self.example.transactions) != 1:
            raise ValueError(
                f"an index entry needs exactly one transaction, "
                f"got {len(self.example.transactions)} for {self.example.text!r}"
            )

    @classmethod
    def of(cls, example: LabeledExample) -> Self:
        item = example.transactions[0].item if example.transactions else ""
        return cls(example, normalize(item))

    @property
    def transaction(self) -> Transaction:
        return self.example.transactions[0]


@dataclass(frozen=True, slots=True)
class Neighbour:
    entry: IndexEntry
    similarity: float


class VectorIndex:
    """Exact cosine search; ties keep the order the entries were given in."""

    def __init__(self, entries: Sequence[IndexEntry], vectors: Sequence[Sequence[float]]) -> None:
        if len(entries) != len(vectors):
            raise ValueError(f"{len(entries)} entries but {len(vectors)} vectors")
        if len({len(vector) for vector in vectors}) > 1:
            raise ValueError("all vectors must have the same dimensions")
        self._entries = tuple(entries)
        self._unit_vectors = tuple(_unit(vector) for vector in vectors)

    @classmethod
    def build(cls, embedder: Embedder, examples: Sequence[LabeledExample]) -> Self:
        """Indexes the item of every single-transaction example, so amounts never drive search."""
        entries = [IndexEntry.of(example) for example in examples if len(example.transactions) == 1]
        batch = embedder.embed([entry.text for entry in entries])
        return cls(entries, batch.vectors)

    def __len__(self) -> int:
        return len(self._entries)

    def search(self, vector: Sequence[float], k: int) -> list[Neighbour]:
        if k <= 0:
            raise ValueError(f"k must be positive, got {k}")
        if self._unit_vectors and len(vector) != len(self._unit_vectors[0]):
            raise ValueError(
                f"query has {len(vector)} dimensions, index has {len(self._unit_vectors[0])}"
            )
        query = _unit(vector)
        scored = [
            (_dot(query, candidate), position)
            for position, candidate in enumerate(self._unit_vectors)
        ]
        scored.sort(key=lambda pair: (-pair[0], pair[1]))
        return [
            Neighbour(self._entries[position], similarity) for similarity, position in scored[:k]
        ]


def _unit(vector: Sequence[float]) -> Vector:
    norm = math.sqrt(sum(value * value for value in vector))
    if norm == 0.0:
        return tuple(0.0 for _ in vector)
    return tuple(value / norm for value in vector)


def _dot(left: Vector, right: Vector) -> float:
    return math.fsum(a * b for a, b in zip(left, right, strict=True))
