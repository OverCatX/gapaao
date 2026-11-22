import hashlib
import math
from collections.abc import Iterator, Sequence

from baanbanchi.embedding.embedder import EmbeddingBatch, Vector

BOUNDARY = " "
DIGEST_BYTES = 8
SIGN_BIT = DIGEST_BYTES * 8 - 1


class HashingEmbedder:
    """Offline embedder: signed hashing trick over character n-grams, L2-normalised."""

    def __init__(self, dimensions: int = 512, ngram_range: tuple[int, int] = (2, 4)) -> None:
        shortest, longest = ngram_range
        if dimensions <= 0:
            raise ValueError(f"dimensions must be positive, got {dimensions}")
        if not 1 <= shortest <= longest:
            raise ValueError(f"invalid ngram_range {ngram_range}")
        self._dimensions = dimensions
        self._ngram_sizes = range(shortest, longest + 1)

    @property
    def dimensions(self) -> int:
        return self._dimensions

    def embed(self, texts: Sequence[str]) -> EmbeddingBatch:
        return EmbeddingBatch(tuple(self._vector(text) for text in texts), tokens=0)

    def _vector(self, text: str) -> Vector:
        counts = [0.0] * self._dimensions
        for ngram in self._ngrams(text):
            digest = hashlib.blake2b(ngram.encode("utf-8"), digest_size=DIGEST_BYTES).digest()
            hashed = int.from_bytes(digest, byteorder="big")
            sign = -1.0 if hashed >> SIGN_BIT else 1.0
            counts[hashed % self._dimensions] += sign
        norm = math.sqrt(sum(value * value for value in counts))
        if norm == 0.0:
            return tuple(counts)
        return tuple(value / norm for value in counts)

    def _ngrams(self, text: str) -> Iterator[str]:
        if not text:
            return
        padded = f"{BOUNDARY}{text}{BOUNDARY}"
        for size in self._ngram_sizes:
            for start in range(len(padded) - size + 1):
                yield padded[start : start + size]
