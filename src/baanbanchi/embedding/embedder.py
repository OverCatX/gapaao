from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from baanbanchi.pipeline.stage import StageError

Vector = tuple[float, ...]


class EmbeddingError(StageError):
    pass


@dataclass(frozen=True, slots=True)
class EmbeddingBatch:
    vectors: tuple[Vector, ...]
    tokens: int


class Embedder(Protocol):
    def embed(self, texts: Sequence[str]) -> EmbeddingBatch: ...
