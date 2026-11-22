from datetime import date
from pathlib import Path

import pytest

from baanbanchi.config import (
    EmbeddingConfig,
    EmbeddingProvider,
    LLMStageConfig,
    PipelineConfig,
    RegexStageConfig,
    VectorStageConfig,
)
from baanbanchi.eval import BilledModels, PriceTable, load_price_table
from baanbanchi.pipeline import Usage

PRICES_YAML = """\
as_of: 2026-11-01
chat:
  chat-model:
    input_per_million: 2.0
    output_per_million: 8.0
embedding:
  embed-model:
    per_million: 0.5
"""


@pytest.fixture
def prices(tmp_path: Path) -> PriceTable:
    path = tmp_path / "prices.yaml"
    path.write_text(PRICES_YAML, encoding="utf-8")
    return load_price_table(path)


def test_load_price_table(prices: PriceTable) -> None:
    assert prices.as_of == date(2026, 11, 1)
    assert prices.chat["chat-model"].output_per_million == 8.0
    assert prices.embedding["embed-model"].per_million == 0.5


@pytest.mark.parametrize(
    ("usage", "chat_model", "embedding_model", "expected"),
    [
        pytest.param(Usage(), None, None, 0.0, id="no-usage"),
        pytest.param(Usage(), "unpriced", "unpriced", 0.0, id="unused-unpriced-models"),
        pytest.param(
            Usage(llm_calls=1, input_tokens=1_000, output_tokens=500),
            "chat-model",
            None,
            (1_000 * 2.0 + 500 * 8.0) / 1_000_000,
            id="chat",
        ),
        pytest.param(
            Usage(embedding_tokens=2_000),
            None,
            "embed-model",
            2_000 * 0.5 / 1_000_000,
            id="embedding",
        ),
        pytest.param(
            Usage(llm_calls=1, input_tokens=1_000, embedding_tokens=2_000),
            "chat-model",
            "embed-model",
            (1_000 * 2.0 + 2_000 * 0.5) / 1_000_000,
            id="both",
        ),
        pytest.param(
            Usage(llm_calls=1, input_tokens=10), "unpriced", None, None, id="unpriced-chat"
        ),
        pytest.param(
            Usage(llm_calls=1, input_tokens=10), None, None, None, id="unknown-chat-model"
        ),
        pytest.param(
            Usage(llm_calls=1, input_tokens=10, embedding_tokens=5),
            "chat-model",
            "unpriced",
            None,
            id="partially-priced",
        ),
    ],
)
def test_cost(
    prices: PriceTable,
    usage: Usage,
    chat_model: str | None,
    embedding_model: str | None,
    expected: float | None,
) -> None:
    cost = prices.cost(usage, chat_model, embedding_model)

    assert cost == (None if expected is None else pytest.approx(expected))


@pytest.mark.parametrize(
    ("stages", "expected"),
    [
        pytest.param((RegexStageConfig(),), BilledModels(None, None), id="regex-only"),
        pytest.param(
            (RegexStageConfig(), VectorStageConfig(), LLMStageConfig(model="chat-model")),
            BilledModels("chat-model", None),
            id="hashing-embedding-is-local",
        ),
        pytest.param(
            (
                VectorStageConfig(
                    embedding=EmbeddingConfig(
                        provider=EmbeddingProvider.OPENAI, model="embed-model"
                    )
                ),
            ),
            BilledModels(None, "embed-model"),
            id="remote-embedding",
        ),
    ],
)
def test_billed_models_from_config(
    stages: tuple[RegexStageConfig | VectorStageConfig | LLMStageConfig, ...],
    expected: BilledModels,
) -> None:
    assert BilledModels.from_config(PipelineConfig(name="c", stages=stages)) == expected


def test_estimator_binds_models(prices: PriceTable) -> None:
    estimator = prices.estimator(BilledModels("chat-model", None))

    assert estimator.as_of == date(2026, 11, 1)
    assert estimator.cost(Usage(llm_calls=1, output_tokens=1_000_000)) == pytest.approx(8.0)
