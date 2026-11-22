from datetime import UTC, datetime
from pathlib import Path

import pytest

from baanbanchi.eval import (
    Baseline,
    BaselineError,
    BaselineMismatchError,
    DataProvenance,
    RunManifest,
    compute_metrics,
    load_baseline,
    save_baseline,
)
from tests.unit.eval.builders import dataset, decided, example, outcome, tx

PROVENANCE = DataProvenance(
    split="dev", dataset_version="dev-v1", examples_split="train", examples_version="train-v1"
)
MANIFEST = RunManifest(
    config_name="e7_offline",
    data=PROVENANCE,
    example_count=1,
    llm_mode="replay",
    llm_latency_replayed=False,
    git_sha=None,
    created_at=datetime(2026, 11, 22, tzinfo=UTC),
    package_version=None,
)


@pytest.fixture
def baseline() -> Baseline:
    metrics = compute_metrics([outcome(example("e1", [tx()]), decided("regex", [tx()]))])
    return Baseline.from_run(MANIFEST, metrics)


def test_baseline_carries_provenance_of_its_run(baseline: Baseline) -> None:
    assert (baseline.config_name, baseline.data) == ("e7_offline", PROVENANCE)


def test_save_and_load_round_trip(tmp_path: Path, baseline: Baseline) -> None:
    path = tmp_path / "nested" / "e7_offline.json"

    save_baseline(path, baseline)

    assert load_baseline(path) == baseline


def test_provenance_of_datasets() -> None:
    dev = dataset([example("d1")], name="dev")
    train = dataset([example("t1")], name="train")

    provenance = DataProvenance.of(dev, train)

    assert (provenance.split, provenance.examples_split) == ("dev", "train")
    assert provenance.dataset_version == provenance.examples_version == dev.version


def test_comparable_data_passes(baseline: Baseline) -> None:
    baseline.require_comparable(PROVENANCE)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        pytest.param({"split": "test"}, "split is 'test', expected 'dev'", id="split"),
        pytest.param({"dataset_version": "dev-v2"}, "dataset_version is 'dev-v2'", id="dataset"),
        pytest.param(
            {"examples_version": "train-v2"}, "examples_version is 'train-v2'", id="examples"
        ),
    ],
)
def test_refuses_to_compare_against_different_data(
    baseline: Baseline, change: dict[str, str], message: str
) -> None:
    with pytest.raises(BaselineMismatchError, match=message):
        baseline.require_comparable(PROVENANCE.model_copy(update=change))


def test_plain_metrics_file_is_not_a_baseline(tmp_path: Path, baseline: Baseline) -> None:
    path = tmp_path / "metrics.json"
    path.write_text(baseline.metrics.model_dump_json(), encoding="utf-8")

    with pytest.raises(BaselineError, match="not a baseline file"):
        load_baseline(path)


@pytest.mark.parametrize(
    ("content", "message"),
    [
        pytest.param(None, "cannot read baseline", id="missing"),
        pytest.param("{not json", "not a baseline file", id="invalid-json"),
    ],
)
def test_unreadable_baselines_fail_clearly(
    tmp_path: Path, content: str | None, message: str
) -> None:
    path = tmp_path / "baseline.json"
    if content is not None:
        path.write_text(content, encoding="utf-8")

    with pytest.raises(BaselineError, match=message):
        load_baseline(path)
