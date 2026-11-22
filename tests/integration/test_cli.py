import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from typer.testing import CliRunner, Result

from baanbanchi import cli
from baanbanchi.cli import app
from baanbanchi.config import load_config
from baanbanchi.eval import load_baseline
from baanbanchi.eval.report import REPLAYED_LATENCY_NOTE
from baanbanchi.factory import LLMMode
from baanbanchi.workspace import Workspace

ROOT = Path(__file__).parents[2]
CONFIGS = ROOT / "configs"
DATA = ROOT / "data" / "gold"
OFFLINE = CONFIGS / "e7_offline.yaml"
TIERED = CONFIGS / "e3_tiered.yaml"
NOT_A_TRANSACTION = '{"transactions": []}'

runner = CliRunner()


def invoke(*args: str) -> Result:
    return runner.invoke(app, list(args))


def assert_user_error(result: Result, message: str) -> None:
    assert result.exit_code == 1, result.output
    assert isinstance(result.exception, SystemExit), result.exception
    assert "Traceback" not in result.output
    assert len(result.stderr.strip().splitlines()) == 1, result.stderr
    assert message in result.stderr


def assert_usage_error(result: Result) -> None:
    assert result.exit_code == 2, result.output


def offline_args(runs: Path, *extra: str) -> list[str]:
    return ["--config", str(OFFLINE), "--data-dir", str(DATA), "--runs-dir", str(runs), *extra]


def only_run(runs: Path) -> Path:
    (run,) = runs.iterdir()
    return run


class FakeCompletions:
    def create(self, **_: Any) -> SimpleNamespace:
        message = SimpleNamespace(content=NOT_A_TRANSACTION, refusal=None)
        usage = SimpleNamespace(prompt_tokens=10, completion_tokens=3)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)], usage=usage)


def fake_sdk() -> SimpleNamespace:
    return SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions()))


@pytest.mark.parametrize("path", sorted(CONFIGS.glob("e*.yaml")), ids=lambda p: p.stem)
def test_every_shipped_config_builds_offline(path: Path, tmp_path: Path) -> None:
    workspace = Workspace(data_dir=DATA, recordings_dir=tmp_path)

    pipeline = workspace.pipeline(load_config(path), LLMMode.REPLAY, path.stem)

    assert pipeline.stage_names == tuple(stage.kind for stage in load_config(path).stages)


def test_cli_does_not_depend_on_the_provider_sdk() -> None:
    assert not hasattr(cli, "openai")


def test_parse_reports_the_deciding_stage() -> None:
    result = invoke(
        "parse", "กาแฟ 2 แก้ว แก้วละ 60", "--config", str(OFFLINE), "--data-dir", str(DATA)
    )

    assert result.exit_code == 0
    parsed = json.loads(result.stdout)
    assert parsed["decided_by"] == "regex"
    assert parsed["transactions"] == [
        {"item": "กาแฟ", "amount_baht": "120.00", "category": "food", "type": "expense"}
    ]


def test_eval_writes_a_run_with_full_provenance(tmp_path: Path) -> None:
    runs = tmp_path / "runs"

    assert invoke("eval", *offline_args(runs)).exit_code == 0

    run = only_run(runs)
    assert {p.name for p in run.iterdir()} >= {"metrics.json", "predictions.jsonl", "report.md"}
    manifest = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
    workspace = Workspace(data_dir=DATA)
    assert manifest["data"] == {
        "split": "dev",
        "dataset_version": workspace.dataset("dev").version,
        "examples_split": "train",
        "examples_version": workspace.dataset("train").version,
    }
    assert (manifest["llm_mode"], manifest["llm_latency_replayed"]) == ("replay", False)
    assert REPLAYED_LATENCY_NOTE not in (run / "report.md").read_text(encoding="utf-8")


def test_eval_refuses_the_examples_split(tmp_path: Path) -> None:
    runs = tmp_path / "runs"

    result = invoke("eval", *offline_args(runs, "--split", "train"))

    assert_user_error(result, "refusing to score on 'train'")
    assert not runs.exists()


def test_eval_on_test_is_allowed(tmp_path: Path) -> None:
    assert invoke("eval", *offline_args(tmp_path / "runs", "--split", "test")).exit_code == 0


def test_eval_on_a_missing_split_fails_clearly(tmp_path: Path) -> None:
    result = invoke("eval", *offline_args(tmp_path / "runs", "--split", "holdout"))

    assert_user_error(result, "holdout.jsonl: cannot read dataset")


def test_saved_baseline_records_provenance_and_passes_against_itself(tmp_path: Path) -> None:
    runs, baseline = tmp_path / "runs", tmp_path / "baselines" / "e7_offline.json"

    assert invoke("eval", *offline_args(runs, "--save-baseline", str(baseline))).exit_code == 0
    saved = load_baseline(baseline)
    assert (saved.config_name, saved.data.split, saved.data.examples_split) == (
        "e7_offline",
        "dev",
        "train",
    )

    assert invoke("eval", *offline_args(runs, "--baseline", str(baseline))).exit_code == 0


def test_eval_fails_when_metrics_regress(tmp_path: Path) -> None:
    runs, baseline = tmp_path / "runs", tmp_path / "baseline.json"
    invoke("eval", *offline_args(runs, "--save-baseline", str(baseline)))
    raw = json.loads(baseline.read_text(encoding="utf-8"))
    raw["metrics"]["record_exact_match"] = 1.0
    baseline.write_text(json.dumps(raw), encoding="utf-8")

    result = invoke("eval", *offline_args(runs, "--baseline", str(baseline)))

    assert result.exit_code == 1
    assert "regression: record_exact_match" in result.stderr


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        pytest.param("split", "test", "split is 'dev', expected 'test'", id="split"),
        pytest.param("dataset_version", "0ld", "dataset_version is", id="dataset-version"),
        pytest.param("examples_version", "0ld", "examples_version is", id="examples-version"),
    ],
)
def test_eval_refuses_a_baseline_scored_on_different_data(
    tmp_path: Path, field: str, value: str, message: str
) -> None:
    runs, baseline = tmp_path / "runs", tmp_path / "baseline.json"
    invoke("eval", *offline_args(runs, "--save-baseline", str(baseline)))
    raw = json.loads(baseline.read_text(encoding="utf-8"))
    raw["data"][field] = value
    baseline.write_text(json.dumps(raw), encoding="utf-8")

    result = invoke("eval", *offline_args(runs, "--baseline", str(baseline)))

    assert_user_error(result, message)
    assert len(list(runs.iterdir())) == 1


def test_eval_refuses_a_plain_metrics_file_as_baseline(tmp_path: Path) -> None:
    runs = tmp_path / "runs"
    invoke("eval", *offline_args(runs))

    result = invoke("eval", *offline_args(runs, "--baseline", str(only_run(runs) / "metrics.json")))

    assert_user_error(result, "not a baseline file")


def test_eval_rejects_negative_tolerance(tmp_path: Path) -> None:
    assert_usage_error(invoke("eval", *offline_args(tmp_path / "runs", "--tolerance", "-0.1")))


def test_replay_without_recordings_explains_how_to_create_them(tmp_path: Path) -> None:
    result = invoke(
        "eval",
        "--config",
        str(TIERED),
        "--data-dir",
        str(DATA),
        "--runs-dir",
        str(tmp_path / "runs"),
        "--recordings-dir",
        str(tmp_path / "recordings"),
    )

    assert_user_error(result, "--llm record")


@pytest.mark.parametrize("command", ["eval", "parse", "bench"])
def test_replay_with_a_missing_recording_explains_how_to_add_it(
    tmp_path: Path, command: str
) -> None:
    recordings = tmp_path / "recordings"
    recordings.mkdir()
    (recordings / "e3_tiered.jsonl").write_text("", encoding="utf-8")
    common = ["--config", str(TIERED), "--data-dir", str(DATA)]
    common += ["--recordings-dir", str(recordings), "--llm", "replay"]
    args = {
        "eval": ["eval", *common, "--runs-dir", str(tmp_path / "runs")],
        "parse": ["parse", "สวัสดีครับ", *common],
        "bench": ["bench", *common],
    }[command]

    result = invoke(*args)

    assert_user_error(result, "--llm record")
    assert "no recorded response" in result.stderr


def test_malformed_recordings_fail_clearly(tmp_path: Path) -> None:
    recordings = tmp_path / "recordings"
    recordings.mkdir()
    (recordings / "e3_tiered.jsonl").write_text("{not json\n", encoding="utf-8")

    result = invoke(
        "eval",
        "--config",
        str(TIERED),
        "--data-dir",
        str(DATA),
        "--runs-dir",
        str(tmp_path / "runs"),
        "--recordings-dir",
        str(recordings),
    )

    assert_user_error(result, "e3_tiered.jsonl:1: malformed recording")


def test_live_without_api_key_fails_clearly(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    result = invoke(
        "parse", "สวัสดีครับ", "--config", str(TIERED), "--data-dir", str(DATA), "--llm", "live"
    )

    assert_user_error(result, "OPENAI_API_KEY")


def test_recorded_run_replays_and_says_latency_was_not_measured(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("baanbanchi.workspace.create_sdk", fake_sdk)
    runs, recordings = tmp_path / "runs", tmp_path / "recordings"
    common = ["--config", str(TIERED), "--data-dir", str(DATA), "--runs-dir", str(runs)]
    common += ["--recordings-dir", str(recordings)]

    assert invoke("eval", *common, "--llm", "record").exit_code == 0
    recorded = only_run(runs)
    monkeypatch.setattr("baanbanchi.workspace.create_sdk", lambda: pytest.fail("called the API"))
    assert invoke("eval", *common, "--llm", "replay").exit_code == 0

    (replayed,) = set(runs.iterdir()) - {recorded}
    manifest = json.loads((replayed / "manifest.json").read_text(encoding="utf-8"))
    assert (manifest["llm_mode"], manifest["llm_latency_replayed"]) == ("replay", True)
    assert REPLAYED_LATENCY_NOTE in (replayed / "report.md").read_text(encoding="utf-8")
    assert REPLAYED_LATENCY_NOTE not in (recorded / "report.md").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("content", "message"),
    [
        pytest.param("name: [unclosed\n", "invalid YAML", id="yaml"),
        pytest.param("name: x\nstages: []\n", "invalid config", id="no-stages"),
        pytest.param("name: x\nstages:\n  - kind: magic\n", "invalid config", id="unknown-stage"),
    ],
)
def test_invalid_config_fails_clearly(tmp_path: Path, content: str, message: str) -> None:
    config = tmp_path / "broken.yaml"
    config.write_text(content, encoding="utf-8")

    result = invoke(
        "eval", "--config", str(config), "--data-dir", str(DATA), "--runs-dir", str(tmp_path)
    )

    assert_user_error(result, message)


def test_sweep_prints_one_row_per_threshold(tmp_path: Path) -> None:
    result = invoke("sweep", *offline_args(tmp_path, "--stage", "vector", "--values", "0.5,0.9"))

    assert result.exit_code == 0
    assert "e7_offline-vector-0.5" in result.stdout
    assert "e7_offline-vector-0.9" in result.stdout


@pytest.mark.parametrize(
    ("split", "message"),
    [
        pytest.param("test", "refusing to sweep on 'test'", id="held-out"),
        pytest.param("train", "refusing to score on 'train'", id="examples"),
    ],
)
def test_sweep_refuses_test_and_examples_splits(tmp_path: Path, split: str, message: str) -> None:
    runs = tmp_path / "runs"
    args = offline_args(runs, "--stage", "vector", "--values", "0.5", "--split", split)

    assert_user_error(invoke("sweep", *args), message)
    assert not runs.exists()


@pytest.mark.parametrize("values", ["", " , ", "0.5,high"])
def test_sweep_rejects_empty_or_invalid_values(tmp_path: Path, values: str) -> None:
    assert_usage_error(
        invoke("sweep", *offline_args(tmp_path, "--stage", "vector", "--values", values))
    )


def test_bench_reports_latency_percentiles() -> None:
    result = invoke("bench", "--config", str(OFFLINE), "--data-dir", str(DATA))

    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert {"p50_ms", "p95_ms", "p99_ms", "throughput"} <= set(payload)
    assert payload["llm_mode"] == "replay"


def test_report_compares_runs(tmp_path: Path) -> None:
    runs = tmp_path / "runs"
    invoke("eval", *offline_args(runs))

    result = invoke("report", str(only_run(runs)))

    assert result.exit_code == 0
    assert "| e7_offline |" in result.stdout


def test_report_on_a_directory_that_is_not_a_run_fails_clearly(tmp_path: Path) -> None:
    assert_user_error(invoke("report", str(tmp_path)), "is not a run directory")


@pytest.mark.parametrize("override", ["vector", "llm=0.5", "vector=high"])
def test_rejects_bad_threshold_overrides(override: str, tmp_path: Path) -> None:
    assert_usage_error(invoke("eval", *offline_args(tmp_path, "--threshold", override)))
