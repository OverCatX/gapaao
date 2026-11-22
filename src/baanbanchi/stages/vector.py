from collections import defaultdict
from collections.abc import Callable, Hashable, Sequence
from dataclasses import dataclass

from baanbanchi.domain import Transaction, normalize
from baanbanchi.embedding.embedder import Embedder, EmbeddingError, Vector
from baanbanchi.embedding.index import Neighbour, VectorIndex
from baanbanchi.parsing.item import extract_item
from baanbanchi.parsing.ports import AmountExtractor
from baanbanchi.pipeline.stage import ABSTAIN, Abstention, StageOutput, StageResult, Usage

DEFAULT_NEIGHBOURS = 5
MIN_VOTER_SIMILARITY = 0.0


@dataclass(frozen=True, slots=True)
class _Vote[T: Hashable]:
    winner: T
    share: float


class VectorStage:
    """Labels a single-amount message by a similarity-weighted vote of its nearest examples.

    Only the item is embedded, so the amount never influences which examples are near.
    Confidence is the weaker of the category and type vote shares, scaled by the similarity
    of the closest voting neighbour.
    """

    def __init__(
        self,
        embedder: Embedder,
        index: VectorIndex,
        extractor: AmountExtractor,
        neighbours: int = DEFAULT_NEIGHBOURS,
        name: str = "vector",
    ) -> None:
        if neighbours <= 0:
            raise ValueError(f"neighbours must be positive, got {neighbours}")
        self._embedder = embedder
        self._index = index
        self._extractor = extractor
        self._neighbours = neighbours
        self._name = name

    @property
    def name(self) -> str:
        return self._name

    def run(self, text: str) -> StageResult:
        normalized = normalize(text)
        spans = self._extractor.extract(normalized)
        if len(spans) != 1:
            return ABSTAIN
        item = extract_item(normalized, spans)
        if not item:
            return ABSTAIN

        vector, usage = self._embed(item)
        voters = [
            neighbour
            for neighbour in self._index.search(vector, self._neighbours)
            if neighbour.similarity > MIN_VOTER_SIMILARITY
        ]
        if not voters:
            return Abstention(usage)

        category = _weighted_vote(voters, lambda t: t.category)
        kind = _weighted_vote(voters, lambda t: t.type)
        top_similarity = max(voter.similarity for voter in voters)
        confidence = min(category.share, kind.share) * top_similarity
        transaction = Transaction(item, spans[0].amount_satang, category.winner, kind.winner)
        return StageOutput((transaction,), confidence=min(max(confidence, 0.0), 1.0), usage=usage)

    def _embed(self, item: str) -> tuple[Vector, Usage]:
        batch = self._embedder.embed([item])
        usage = Usage(embedding_tokens=batch.tokens)
        if len(batch.vectors) != 1:
            raise EmbeddingError(f"expected one embedding, got {len(batch.vectors)}", usage)
        return batch.vectors[0], usage


def _weighted_vote[T: Hashable](
    voters: Sequence[Neighbour], label_of: Callable[[Transaction], T]
) -> _Vote[T]:
    """Ties go to the label seen first, i.e. of the most similar neighbour."""
    weights: defaultdict[T, float] = defaultdict(float)
    for voter in voters:
        weights[label_of(voter.entry.transaction)] += voter.similarity
    winner = max(weights, key=weights.__getitem__)
    return _Vote(winner, weights[winner] / sum(weights.values()))
