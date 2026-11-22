from collections.abc import Sequence

import openai

from baanbanchi.embedding.embedder import EmbeddingBatch, EmbeddingError, Vector
from baanbanchi.pipeline.stage import Usage

MAX_INPUTS_PER_REQUEST = 2048
VARIABLE_DIMENSION_MODEL_PREFIX = "text-embedding-3-"


def supports_dimensions(model: str) -> bool:
    return model.startswith(VARIABLE_DIMENSION_MODEL_PREFIX)


class OpenAIEmbedder:
    def __init__(self, sdk: openai.OpenAI, model: str, dimensions: int | None = None) -> None:
        if dimensions is not None:
            if dimensions <= 0:
                raise ValueError(f"dimensions must be positive, got {dimensions}")
            if not supports_dimensions(model):
                raise ValueError(f"{model} does not accept a dimensions setting")
        self._sdk = sdk
        self._model = model
        self._dimensions = dimensions

    def embed(self, texts: Sequence[str]) -> EmbeddingBatch:
        vectors: list[Vector] = []
        tokens = 0
        for start in range(0, len(texts), MAX_INPUTS_PER_REQUEST):
            chunk = texts[start : start + MAX_INPUTS_PER_REQUEST]
            try:
                chunk_vectors, chunk_tokens = self._embed_chunk(chunk)
            except EmbeddingError as error:
                error.usage = Usage(embedding_tokens=tokens) + error.usage
                raise
            vectors.extend(chunk_vectors)
            tokens += chunk_tokens
        return EmbeddingBatch(tuple(vectors), tokens)

    def _embed_chunk(self, texts: Sequence[str]) -> tuple[list[Vector], int]:
        try:
            response = self._sdk.embeddings.create(
                input=list(texts),
                model=self._model,
                dimensions=openai.omit if self._dimensions is None else self._dimensions,
            )
        except openai.OpenAIError as error:
            raise EmbeddingError(f"{type(error).__name__}: {error}") from error
        tokens = response.usage.prompt_tokens
        if len(response.data) != len(texts):
            raise EmbeddingError(
                f"expected {len(texts)} embeddings, got {len(response.data)}",
                Usage(embedding_tokens=tokens),
            )
        ordered = sorted(response.data, key=lambda item: item.index)
        return [tuple(item.embedding) for item in ordered], tokens
