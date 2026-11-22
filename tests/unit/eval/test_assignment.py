import itertools
import math
import random

import pytest

from baanbanchi.eval.assignment import MAX_EXACT_PERMUTATIONS, max_weight_assignment


def _total(weights: list[list[int]], pairs: list[tuple[int, int]]) -> int:
    return sum(weights[row][column] for row, column in pairs)


def _brute_force_best(weights: list[list[int]]) -> int:
    rows, columns = len(weights), len(weights[0])
    if rows <= columns:
        return max(
            sum(weights[r][c] for r, c in zip(range(rows), chosen, strict=True))
            for chosen in itertools.permutations(range(columns), rows)
        )
    return max(
        sum(weights[r][c] for r, c in zip(chosen, range(columns), strict=True))
        for chosen in itertools.permutations(range(rows), columns)
    )


@pytest.mark.parametrize(
    ("weights", "expected"),
    [
        pytest.param([], [], id="empty"),
        pytest.param([[]], [], id="no-columns"),
        pytest.param([[7]], [(0, 0)], id="single"),
        pytest.param([[1, 9], [9, 1]], [(0, 1), (1, 0)], id="swap"),
        pytest.param([[5, 4], [5, 0]], [(0, 1), (1, 0)], id="greedy-would-fail"),
        pytest.param([[1], [3], [2]], [(1, 0)], id="more-rows"),
        pytest.param([[1, 3, 2]], [(0, 1)], id="more-columns"),
    ],
)
def test_known_assignments(weights: list[list[int]], expected: list[tuple[int, int]]) -> None:
    assert sorted(max_weight_assignment(weights)) == expected


@pytest.mark.parametrize("seed", range(40))
def test_matches_brute_force_optimum(seed: int) -> None:
    generator = random.Random(seed)
    rows, columns = generator.randint(1, 5), generator.randint(1, 5)
    weights = [[generator.randint(0, 9) for _ in range(columns)] for _ in range(rows)]

    pairs = max_weight_assignment(weights)

    assert len(pairs) == min(rows, columns)
    assert _is_one_to_one(pairs)
    assert _total(weights, pairs) == _brute_force_best(weights)


def _is_one_to_one(pairs: list[tuple[int, int]]) -> bool:
    return len({row for row, _ in pairs}) == len({column for _, column in pairs}) == len(pairs)


def test_exact_search_covers_eight_by_eight() -> None:
    size = 8
    weights = [[int(row == (column + 1) % size) for column in range(size)] for row in range(size)]

    assert math.perm(size, size) <= MAX_EXACT_PERMUTATIONS
    assert _total(weights, max_weight_assignment(weights)) == size


def test_falls_back_to_greedy_beyond_the_exact_limit() -> None:
    size = 9
    weights = [[10 if row == column else 1 for column in range(size)] for row in range(size)]

    pairs = max_weight_assignment(weights)

    assert math.perm(size, size) > MAX_EXACT_PERMUTATIONS
    assert sorted(pairs) == [(index, index) for index in range(size)]


def test_greedy_fallback_assigns_every_row_of_the_smaller_side() -> None:
    generator = random.Random(7)
    weights = [[generator.randint(0, 9) for _ in range(12)] for _ in range(10)]

    pairs = max_weight_assignment(weights)

    assert len(pairs) == 10
    assert _is_one_to_one(pairs)
