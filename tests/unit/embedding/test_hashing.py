import json
import math
import os
import subprocess
import sys

import pytest

from baanbanchi.embedding import HashingEmbedder


def _cosine(left: tuple[float, ...], right: tuple[float, ...]) -> float:
    return sum(a * b for a, b in zip(left, right, strict=True))


@pytest.mark.parametrize("dimensions", [8, 64, 512])
def test_vectors_have_the_configured_size_and_unit_length(dimensions: int) -> None:
    batch = HashingEmbedder(dimensions=dimensions).embed(["ค่าข้าว 50", "grab 120"])

    assert batch.tokens == 0
    assert len(batch.vectors) == 2
    for vector in batch.vectors:
        assert len(vector) == dimensions
        assert math.isclose(math.sqrt(sum(v * v for v in vector)), 1.0)


def test_identical_text_embeds_identically_across_instances() -> None:
    (first,) = HashingEmbedder().embed(["ค่าข้าวมันไก่"]).vectors
    (second,) = HashingEmbedder().embed(["ค่าข้าวมันไก่"]).vectors

    assert first == second


def test_vectors_do_not_depend_on_the_process_hash_seed() -> None:
    script = (
        "import json; from baanbanchi.embedding import HashingEmbedder; "
        "print(json.dumps(HashingEmbedder(dimensions=16).embed(['ค่าข้าว']).vectors))"
    )
    outputs = {
        subprocess.run(
            [sys.executable, "-c", script],
            env={**os.environ, "PYTHONHASHSEED": seed},
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        for seed in ("1", "2")
    }

    (output,) = outputs
    assert json.loads(output) == [list(HashingEmbedder(dimensions=16).embed(["ค่าข้าว"]).vectors[0])]


@pytest.mark.parametrize(
    ("anchor", "near", "far"),
    [
        ("ค่าข้าวมันไก่", "ข้าวมันไก่", "ค่าแท็กซี่"),
        ("กาแฟเย็น", "กาแฟร้อน", "ค่าไฟฟ้า"),
        ("grab to office", "grab home", "netflix"),
    ],
)
def test_similar_texts_are_closer_than_unrelated_ones(anchor: str, near: str, far: str) -> None:
    anchor_vector, near_vector, far_vector = HashingEmbedder().embed([anchor, near, far]).vectors

    assert _cosine(anchor_vector, near_vector) > _cosine(anchor_vector, far_vector)


def test_empty_text_embeds_as_the_zero_vector() -> None:
    (vector,) = HashingEmbedder(dimensions=4).embed([""]).vectors

    assert vector == (0.0, 0.0, 0.0, 0.0)


def test_text_shorter_than_every_ngram_still_embeds() -> None:
    (vector,) = HashingEmbedder(ngram_range=(3, 4)).embed(["a"]).vectors

    assert any(vector)


@pytest.mark.parametrize(
    ("dimensions", "ngram_range"),
    [(0, (2, 4)), (-1, (2, 4)), (8, (0, 2)), (8, (3, 2))],
)
def test_invalid_settings_are_rejected(dimensions: int, ngram_range: tuple[int, int]) -> None:
    with pytest.raises(ValueError, match=r"dimensions|ngram_range"):
        HashingEmbedder(dimensions=dimensions, ngram_range=ngram_range)
