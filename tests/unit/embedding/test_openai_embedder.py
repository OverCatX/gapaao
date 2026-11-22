from unittest.mock import MagicMock

import openai
import pytest
from openai.types import CreateEmbeddingResponse

from baanbanchi.embedding import (
    EmbeddingBatch,
    EmbeddingError,
    OpenAIEmbedder,
    supports_dimensions,
)
from baanbanchi.embedding import openai_embedder as module
from baanbanchi.pipeline import Usage


def _response(vectors_by_index: dict[int, list[float]], tokens: int) -> CreateEmbeddingResponse:
    return CreateEmbeddingResponse.model_validate(
        {
            "object": "list",
            "model": "text-embedding-3-small",
            "data": [
                {"object": "embedding", "index": index, "embedding": vector}
                for index, vector in vectors_by_index.items()
            ],
            "usage": {"prompt_tokens": tokens, "total_tokens": tokens},
        }
    )


def _sdk(*responses: CreateEmbeddingResponse) -> MagicMock:
    sdk = MagicMock()
    sdk.embeddings.create.side_effect = list(responses)
    return sdk


def test_orders_vectors_by_index_and_reports_tokens() -> None:
    sdk = _sdk(_response({1: [0.0, 1.0], 0: [1.0, 0.0]}, tokens=7))

    batch = OpenAIEmbedder(sdk, "text-embedding-3-small").embed(["ข้าว", "กาแฟ"])

    assert batch == EmbeddingBatch(((1.0, 0.0), (0.0, 1.0)), tokens=7)
    sdk.embeddings.create.assert_called_once_with(
        input=["ข้าว", "กาแฟ"], model="text-embedding-3-small", dimensions=openai.omit
    )


def test_passes_requested_dimensions() -> None:
    sdk = _sdk(_response({0: [1.0]}, tokens=1))

    OpenAIEmbedder(sdk, "text-embedding-3-small", dimensions=256).embed(["ข้าว"])

    assert sdk.embeddings.create.call_args.kwargs["dimensions"] == 256


@pytest.mark.parametrize(
    ("model", "supported"),
    [
        ("text-embedding-3-small", True),
        ("text-embedding-3-large", True),
        ("text-embedding-ada-002", False),
    ],
)
def test_only_v3_models_accept_dimensions(model: str, supported: bool) -> None:
    assert supports_dimensions(model) is supported


def test_dimensions_for_a_fixed_size_model_are_rejected() -> None:
    with pytest.raises(ValueError, match="does not accept a dimensions setting"):
        OpenAIEmbedder(MagicMock(), "text-embedding-ada-002", dimensions=256)


@pytest.mark.parametrize("dimensions", [0, -1])
def test_dimensions_must_be_positive(dimensions: int) -> None:
    with pytest.raises(ValueError, match="positive"):
        OpenAIEmbedder(MagicMock(), "text-embedding-3-small", dimensions=dimensions)


def test_fixed_size_model_works_without_dimensions() -> None:
    sdk = _sdk(_response({0: [1.0]}, tokens=1))

    OpenAIEmbedder(sdk, "text-embedding-ada-002").embed(["ข้าว"])

    assert sdk.embeddings.create.call_args.kwargs["dimensions"] is openai.omit


def test_large_inputs_are_split_into_requests(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(module, "MAX_INPUTS_PER_REQUEST", 2)
    sdk = _sdk(
        _response({0: [1.0], 1: [2.0]}, tokens=3),
        _response({0: [3.0]}, tokens=4),
    )

    batch = OpenAIEmbedder(sdk, "m").embed(["a", "b", "c"])

    assert batch == EmbeddingBatch(((1.0,), (2.0,), (3.0,)), tokens=7)
    assert [call.kwargs["input"] for call in sdk.embeddings.create.call_args_list] == [
        ["a", "b"],
        ["c"],
    ]


def test_empty_input_makes_no_request() -> None:
    sdk = _sdk()

    assert OpenAIEmbedder(sdk, "m").embed([]) == EmbeddingBatch((), 0)
    sdk.embeddings.create.assert_not_called()


@pytest.mark.parametrize(
    "error",
    [
        openai.APIConnectionError(request=MagicMock()),
        openai.RateLimitError("slow down", response=MagicMock(), body=None),
    ],
    ids=["connection", "rate-limit"],
)
def test_sdk_errors_become_embedding_errors(error: openai.OpenAIError) -> None:
    sdk = MagicMock()
    sdk.embeddings.create.side_effect = error

    with pytest.raises(EmbeddingError, match=type(error).__name__):
        OpenAIEmbedder(sdk, "m").embed(["ข้าว"])


def test_missing_vectors_are_an_error_carrying_the_tokens_spent() -> None:
    sdk = _sdk(_response({0: [1.0]}, tokens=1))

    with pytest.raises(EmbeddingError, match="expected 2 embeddings") as raised:
        OpenAIEmbedder(sdk, "m").embed(["a", "b"])

    assert raised.value.usage == Usage(embedding_tokens=1)


def test_a_failing_later_chunk_keeps_the_tokens_of_earlier_chunks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(module, "MAX_INPUTS_PER_REQUEST", 1)
    sdk = MagicMock()
    sdk.embeddings.create.side_effect = [
        _response({0: [1.0]}, tokens=3),
        openai.APIConnectionError(request=MagicMock()),
    ]

    with pytest.raises(EmbeddingError) as raised:
        OpenAIEmbedder(sdk, "m").embed(["a", "b"])

    assert raised.value.usage == Usage(embedding_tokens=3)
