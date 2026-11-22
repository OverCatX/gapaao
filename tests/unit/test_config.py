from pathlib import Path

import pytest
from pydantic import ValidationError

from baanbanchi.config import LLMStageConfig, PipelineConfig, RegexStageConfig, load_config

CONFIGS = sorted((Path(__file__).parents[2] / "configs").glob("e*.yaml"))


@pytest.mark.parametrize("path", CONFIGS, ids=lambda p: p.stem)
def test_shipped_configs_are_valid(path: Path) -> None:
    config = load_config(path)

    assert config.name == path.stem


def test_shipped_configs_exist() -> None:
    assert len(CONFIGS) >= 7


def test_parses_stage_union_by_kind() -> None:
    config = PipelineConfig.model_validate(
        {"name": "x", "stages": [{"kind": "regex", "threshold": 0.8}, {"kind": "llm"}]}
    )

    assert isinstance(config.stages[0], RegexStageConfig)
    assert isinstance(config.llm, LLMStageConfig)


@pytest.mark.parametrize(
    ("stages", "message"),
    [
        ([], "at least one stage"),
        ([{"kind": "regex"}, {"kind": "regex"}], "once"),
        ([{"kind": "llm"}, {"kind": "regex"}], "last stage"),
        ([{"kind": "regex", "threshold": 1.5}], "less than or equal"),
        ([{"kind": "regex", "unknown": 1}], "Extra inputs"),
    ],
)
def test_rejects_invalid_pipelines(stages: list[dict[str, object]], message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        PipelineConfig.model_validate({"name": "x", "stages": stages})


def test_with_threshold_overrides_one_stage_and_renames() -> None:
    config = PipelineConfig.model_validate(
        {"name": "x", "stages": [{"kind": "regex", "threshold": 0.9}, {"kind": "llm"}]}
    )

    variant = config.with_threshold("regex", 0.7)

    assert variant.name == "x-regex-0.7"
    assert variant.stages[0].threshold == 0.7
    assert variant.stages[1] == config.stages[1]


def test_with_threshold_rejects_missing_stage() -> None:
    config = PipelineConfig.model_validate({"name": "x", "stages": [{"kind": "regex"}]})

    with pytest.raises(ValueError, match="no vector stage"):
        config.with_threshold("vector", 0.5)
