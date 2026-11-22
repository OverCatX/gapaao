import itertools
import re
import subprocess
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from importlib import metadata
from pathlib import Path

import yaml
from pydantic import BaseModel, ValidationError

from baanbanchi.config import PipelineConfig
from baanbanchi.eval.dataset import Dataset
from baanbanchi.eval.errors import describe_validation_error
from baanbanchi.eval.manifest import DataProvenance, RunManifest
from baanbanchi.eval.metrics import ExampleOutcome, Metrics
from baanbanchi.eval.predictions import PredictionRecord
from baanbanchi.eval.report import render_report

CONFIG_FILE = "config.yaml"
MANIFEST_FILE = "manifest.json"
PREDICTIONS_FILE = "predictions.jsonl"
METRICS_FILE = "metrics.json"
REPORT_FILE = "report.md"

RUN_TIMESTAMP_FORMAT = "%Y%m%d-%H%M%S"
PACKAGE_NAME = "baanbanchi"
GIT_TIMEOUT_SECONDS = 5.0
JSON_INDENT = 2
_UNSAFE_PATH_CHARACTERS = re.compile(r"[^\w.-]+")

Clock = Callable[[], datetime]
GitShaProvider = Callable[[], str | None]
VersionProvider = Callable[[], str | None]


class RunError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class RunInputs:
    dataset: Dataset
    examples: Dataset
    llm_mode: str
    llm_latency_replayed: bool


@dataclass(frozen=True, slots=True)
class StoredRun:
    path: Path
    manifest: RunManifest


def current_git_sha(cwd: Path | None = None) -> str | None:
    try:
        completed = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=GIT_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    sha = completed.stdout.strip()
    return sha if completed.returncode == 0 and sha else None


def _installed_package_version() -> str | None:
    try:
        return metadata.version(PACKAGE_NAME)
    except metadata.PackageNotFoundError:
        return None


class RunWriter:
    def __init__(
        self,
        root: Path,
        clock: Clock,
        git_sha: GitShaProvider,
        package_version: VersionProvider = _installed_package_version,
    ) -> None:
        self._root = root
        self._clock = clock
        self._git_sha = git_sha
        self._package_version = package_version

    def write(
        self,
        config: PipelineConfig,
        inputs: RunInputs,
        outcomes: Sequence[ExampleOutcome],
        metrics: Metrics,
    ) -> StoredRun:
        manifest = self._manifest(config, inputs)
        run_dir = self._reserve(run_id(manifest.created_at, config.name))
        _write(run_dir / CONFIG_FILE, _config_yaml(config))
        _write(run_dir / MANIFEST_FILE, manifest.model_dump_json(indent=JSON_INDENT) + "\n")
        _write(run_dir / PREDICTIONS_FILE, _predictions_jsonl(outcomes))
        _write(run_dir / METRICS_FILE, metrics.model_dump_json(indent=JSON_INDENT) + "\n")
        _write(run_dir / REPORT_FILE, render_report(manifest, metrics, outcomes))
        return StoredRun(run_dir, manifest)

    def _reserve(self, base: str) -> Path:
        self._root.mkdir(parents=True, exist_ok=True)
        for attempt in itertools.count(1):
            run_dir = self._root / (base if attempt == 1 else f"{base}-{attempt}")
            try:
                run_dir.mkdir()
            except FileExistsError:
                continue
            return run_dir
        raise AssertionError("unreachable")

    def _manifest(self, config: PipelineConfig, inputs: RunInputs) -> RunManifest:
        return RunManifest(
            config_name=config.name,
            data=DataProvenance.of(inputs.dataset, inputs.examples),
            example_count=len(inputs.dataset),
            llm_mode=inputs.llm_mode,
            llm_latency_replayed=inputs.llm_latency_replayed,
            git_sha=self._git_sha(),
            created_at=self._clock(),
            package_version=self._package_version(),
        )


def run_id(created_at: datetime, config_name: str) -> str:
    safe_name = _UNSAFE_PATH_CHARACTERS.sub("_", config_name).strip("_") or "config"
    return f"{created_at.strftime(RUN_TIMESTAMP_FORMAT)}-{safe_name}"


def load_metrics(run_dir: Path) -> Metrics:
    return _load_run_file(run_dir, METRICS_FILE, Metrics)


def load_manifest(run_dir: Path) -> RunManifest:
    return _load_run_file(run_dir, MANIFEST_FILE, RunManifest)


def _load_run_file[Model: BaseModel](run_dir: Path, name: str, model: type[Model]) -> Model:
    path = run_dir / name
    if not path.is_file():
        raise RunError(f"{run_dir} is not a run directory: {name} is missing")
    try:
        return model.model_validate_json(path.read_bytes())
    except ValidationError as error:
        raise RunError(f"{path}: invalid {name} ({describe_validation_error(error)})") from error


def _config_yaml(config: PipelineConfig) -> str:
    snapshot = config.model_dump(mode="json")
    return yaml.safe_dump(snapshot, sort_keys=False, allow_unicode=True)


def _predictions_jsonl(outcomes: Sequence[ExampleOutcome]) -> str:
    lines = [PredictionRecord.from_outcome(outcome).model_dump_json() for outcome in outcomes]
    return "".join(f"{line}\n" for line in lines)


def _write(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")
