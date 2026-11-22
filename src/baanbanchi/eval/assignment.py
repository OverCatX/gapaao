import itertools
import math
from collections.abc import Iterable, Sequence

MAX_EXACT_PERMUTATIONS = math.factorial(8)

Pair = tuple[int, int]


def max_weight_assignment(weights: Sequence[Sequence[int]]) -> list[Pair]:
    """Pair every row of the smaller side one-to-one, maximising the total weight.

    Callers drop pairs whose weight marks them as ineligible.
    """
    if not weights or not weights[0]:
        return []
    if len(weights) > len(weights[0]):
        transposed = [list(column) for column in zip(*weights, strict=True)]
        return [(row, column) for column, row in max_weight_assignment(transposed)]
    rows, columns = len(weights), len(weights[0])
    if math.perm(columns, rows) > MAX_EXACT_PERMUTATIONS:
        return _greedy_assignment(weights)
    return _exact_assignment(weights)


def _exact_assignment(weights: Sequence[Sequence[int]]) -> list[Pair]:
    choices = itertools.permutations(range(len(weights[0])), len(weights))
    best = max(choices, key=lambda columns: _total(weights, enumerate(columns)))
    return list(enumerate(best))


def _greedy_assignment(weights: Sequence[Sequence[int]]) -> list[Pair]:
    cells = sorted(
        ((row, column) for row in range(len(weights)) for column in range(len(weights[0]))),
        key=lambda cell: -weights[cell[0]][cell[1]],
    )
    used_rows: set[int] = set()
    used_columns: set[int] = set()
    pairs: list[Pair] = []
    for row, column in cells:
        if row not in used_rows and column not in used_columns:
            pairs.append((row, column))
            used_rows.add(row)
            used_columns.add(column)
    return sorted(pairs)


def _total(weights: Sequence[Sequence[int]], pairs: Iterable[Pair]) -> int:
    return sum(weights[row][column] for row, column in pairs)
