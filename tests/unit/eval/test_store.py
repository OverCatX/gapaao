import json
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import pytest

from baanbanchi.config import LLMStageConfig, PipelineConfig, RegexStageConfig, load_config
from baanbanchi.eval import (
    ExampleOutcome,
    Metrics,
    RunError,
    RunInputs,
    RunWriter,
    compute_metrics,
    current_git_sha,
    load_manifest,
    load_metrics,
)
from baanbanchi.eval.store import run_id
from baanbanchi.pipeline import Outcome, Usage
from tests.unit.eval.builders import attempt, dataset, decided, example, outcome, result, tx

CREATED_AT = datetime(2026, 11, 22, 9, 30, 5, tzinfo=UTC)
CONFIG = PipelineConfig(name="regex+llm", stages=(RegexStageConfig(), LLMStageConfig()))
EXPECTED_FILES = {"config.yaml", "manifest.json", "predictions.jsonl", "metrics.json", "report.md"}
EXAMPLES = dataset([example("train-1", [tx()])], name="train")


@pytest.fixture
def outcomes() -> tuple[ExampleOutcome, ...]:
    return (
        outcome(example("e1", [tx()], tags=["simple"]), decided("regex", [tx()], latency_ms=2.5)),
        outcome(
            example("e2", [tx("กาแฟ", 6_500)]),
            result(
                attempts=[
                    attempt("regex", Outcome.ABSTAINED, 1.0),
                    attempt("llm", Outcome.INVALID, 90.0, Usage(1, 40, 8), confidence=0.4),
                ]
            ),
        ),
    )


@pytest.fixture
def metrics(outcomes: tuple[ExampleOutcome, ...]) -> Metrics:
    return compute_metrics(outcomes)


@pytest.fixture
def run_dir(tmp_path: Path, outcomes: tuple[ExampleOutcome, ...], metrics: Metrics) -> Path:
    writer = RunWriter(
        tmp_path / "runs",
        clock=lambda: CREATED_AT,
        git_sha=lambda: "abc123",
        package_version=lambda: "9.9.9",
    )
    gold = dataset([o.example for o in outcomes], name="test")
    inputs = RunInputs(gold, EXAMPLES, "replay", llm_latency_replayed=True)
    return writer.write(CONFIG, inputs, outcomes, metrics).path


def test_run_directory_layout(tmp_path: Path, run_dir: Path) -> None:
    assert run_dir == tmp_path / "runs" / "20261122-093005-regex_llm"
    assert {path.name for path in run_dir.iterdir()} == EXPECTED_FILES


def test_config_snapshot_round_trips(run_dir: Path) -> None:
    assert load_config(run_dir / "config.yaml") == CONFIG


def test_manifest(run_dir: Path) -> None:
    raw = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))

    assert raw == {
        "config_name": "regex+llm",
        "data": {
            "split": "test",
            "dataset_version": "abc123def456",
            "examples_split": "train",
            "examples_version": "abc123def456",
        },
        "example_count": 2,
        "llm_mode": "replay",
        "llm_latency_replayed": True,
        "git_sha": "abc123",
        "created_at": "2026-11-22T09:30:05Z",
        "package_version": "9.9.9",
    }
    assert load_manifest(run_dir).created_at == CREATED_AT


def test_predictions_jsonl(run_dir: Path) -> None:
    lines = (run_dir / "predictions.jsonl").read_text(encoding="utf-8").splitlines()
    first, second = (json.loads(line) for line in lines)

    assert first["id"] == "e1"
    assert first["exact_match"] is True
    assert first["decided_by"] == "regex"
    assert first["tags"] == ["simple"]
    assert first["gold"] == first["predicted"]
    assert first["latency_ms"] == 2.5
    assert second["decided_by"] is None
    assert second["predicted"] == []
    assert second["gold"] == [
        {"item": "กาแฟ", "amount_satang": 6500, "category": "food", "type": "expense"}
    ]
    assert second["attempts"][1] == {
        "stage": "llm",
        "outcome": "invalid",
        "latency_ms": 90.0,
        "confidence": 0.4,
        "usage": {"llm_calls": 1, "input_tokens": 40, "output_tokens": 8, "embedding_tokens": 0},
        "detail": None,
    }
    assert "กาแฟ" in lines[1]


def test_load_metrics(run_dir: Path, metrics: Metrics) -> None:
    assert load_metrics(run_dir) == metrics


@pytest.mark.parametrize("load", [load_manifest, load_metrics])
def test_loading_a_directory_that_is_not_a_run_fails_clearly(
    tmp_path: Path, load: Callable[[Path], object]
) -> None:
    with pytest.raises(RunError, match="is not a run directory"):
        load(tmp_path)


def test_loading_a_corrupt_manifest_fails_clearly(run_dir: Path) -> None:
    (run_dir / "manifest.json").write_text("{}", encoding="utf-8")

    with pytest.raises(RunError, match=r"invalid manifest\.json \(config_name: Field required"):
        load_manifest(run_dir)


def test_report_is_written(run_dir: Path) -> None:
    assert (
        (run_dir / "report.md")
        .read_text(encoding="utf-8")
        .startswith("# Evaluation report: regex+llm")
    )


def test_never_overwrites_a_run_created_in_the_same_second(
    tmp_path: Path, run_dir: Path, outcomes: tuple[ExampleOutcome, ...], metrics: Metrics
) -> None:
    writer = RunWriter(tmp_path / "runs", clock=lambda: CREATED_AT, git_sha=lambda: None)
    inputs = RunInputs(dataset([o.example for o in outcomes]), EXAMPLES, "live", False)

    second = writer.write(CONFIG, inputs, outcomes, metrics)

    assert second.path.name == f"{run_dir.name}-2"
    assert second.manifest.llm_mode == "live"
    assert (run_dir / "metrics.json").exists()


@pytest.mark.parametrize(
    ("config_name", "expected"),
    [
        pytest.param("baseline", "20261122-093005-baseline", id="plain"),
        pytest.param("regex+llm v2", "20261122-093005-regex_llm_v2", id="unsafe-characters"),
        pytest.param("../escape", "20261122-093005-.._escape", id="path-separator"),
        pytest.param("///", "20261122-093005-config", id="nothing-left"),
    ],
)
def test_run_id_is_path_safe(config_name: str, expected: str) -> None:
    assert run_id(CREATED_AT, config_name) == expected


def test_current_git_sha_is_none_outside_a_repository(tmp_path: Path) -> None:
    assert current_git_sha(tmp_path) is None
