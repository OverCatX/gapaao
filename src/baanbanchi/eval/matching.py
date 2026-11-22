from collections.abc import Sequence
from dataclasses import dataclass
from difflib import SequenceMatcher

from baanbanchi.domain import Transaction, normalize
from baanbanchi.eval.assignment import max_weight_assignment

ITEM_SIMILARITY_THRESHOLD = 0.8
COMPARED_FIELDS = 4
_INELIGIBLE = 0


def item_similarity(first: str, second: str) -> float:
    return SequenceMatcher(None, normalize(first), normalize(second), autojunk=False).ratio()


def items_similar(first: str, second: str) -> bool:
    return item_similarity(first, second) >= ITEM_SIMILARITY_THRESHOLD


@dataclass(frozen=True, slots=True)
class MatchedPair:
    gold: Transaction
    predicted: Transaction

    @property
    def amount_correct(self) -> bool:
        return self.gold.amount_satang == self.predicted.amount_satang

    @property
    def category_correct(self) -> bool:
        return self.gold.category is self.predicted.category

    @property
    def type_correct(self) -> bool:
        return self.gold.type is self.predicted.type

    @property
    def item_correct(self) -> bool:
        return items_similar(self.gold.item, self.predicted.item)

    @property
    def correct_fields(self) -> int:
        checks = (self.amount_correct, self.category_correct, self.type_correct, self.item_correct)
        return sum(checks)

    @property
    def is_exact(self) -> bool:
        return self.correct_fields == COMPARED_FIELDS


@dataclass(frozen=True, slots=True)
class TransactionAlignment:
    pairs: tuple[MatchedPair, ...]
    unmatched_gold: tuple[Transaction, ...]
    unmatched_predicted: tuple[Transaction, ...]

    @property
    def is_exact_match(self) -> bool:
        unmatched = self.unmatched_gold or self.unmatched_predicted
        return not unmatched and all(pair.is_exact for pair in self.pairs)

    @property
    def error_count(self) -> int:
        field_errors = sum(COMPARED_FIELDS - pair.correct_fields for pair in self.pairs)
        return field_errors + len(self.unmatched_gold) + len(self.unmatched_predicted)


def align_transactions(
    gold: Sequence[Transaction], predicted: Sequence[Transaction]
) -> TransactionAlignment:
    weights = _pair_weights(gold, predicted)
    assignment = sorted(
        (g, p) for g, p in max_weight_assignment(weights) if weights[g][p] != _INELIGIBLE
    )
    matched_gold = {g for g, _ in assignment}
    matched_predicted = {p for _, p in assignment}
    return TransactionAlignment(
        pairs=tuple(MatchedPair(gold[g], predicted[p]) for g, p in assignment),
        unmatched_gold=tuple(t for i, t in enumerate(gold) if i not in matched_gold),
        unmatched_predicted=tuple(t for i, t in enumerate(predicted) if i not in matched_predicted),
    )


def _pair_weights(gold: Sequence[Transaction], predicted: Sequence[Transaction]) -> list[list[int]]:
    # The bonus exceeds any total of field agreements, so the assignment first maximises
    # the number of pairs and only then the number of agreeing fields.
    pair_bonus = COMPARED_FIELDS * min(len(gold), len(predicted)) + 1
    return [[_pair_weight(g, p, pair_bonus) for p in predicted] for g in gold]


def _pair_weight(gold: Transaction, predicted: Transaction, pair_bonus: int) -> int:
    pair = MatchedPair(gold, predicted)
    if not (pair.amount_correct or pair.item_correct):
        return _INELIGIBLE
    return pair_bonus + pair.correct_fields
