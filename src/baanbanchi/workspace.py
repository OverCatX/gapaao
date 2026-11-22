from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import openai
import yaml
from pydantic import ValidationError

from baanbanchi.bench import BenchmarkResult, benchmark
from baanbanchi.config import PipelineConfig, load_config
from baanbanchi.embedding import EmbeddingError
from baanbanchi.eval import (
    DEFAULT_TOLERANCE,
    Baseline,
    BilledModels,
    CostEstimator,
    DataProvenance,
    Dataset,
    Evaluator,
    Metrics,
    ProgressCallback,
    Regression,
    RunInputs,
    RunManifest,
    RunWriter,
    compute_metrics,
    current_git_sha,
    describe_validation_error,
    find_regressions,
    load_dataset,
    load_price_table,
)
from baanbanchi.factory import LLMMode, PipelineFactory, llm_client
from baanbanchi.llm import LabeledExample, MissingRecordingError, RecordingStore, create_sdk
from baanbanchi.pipeline import ParseResult, TieredPipeline

EXAMPLES_SPLIT = "train"
HELD_OUT_SPLIT = "test"


class WorkspaceError(Exception):
    pass


class ConfigurationError(WorkspaceError):
    pass


class RecordingsNotFoundError(WorkspaceError):
    pass


class RecordingsError(WorkspaceError):
    pass


class SplitNotAllowedError(WorkspaceError):
    pass


@dataclass(frozen=True, slots=True)
class EvaluationRun:
    run_dir: Path
    manifest: RunManifest
    metrics: Metrics
    regressions: tuple[Regression, ...] = ()


def read_config(path: Path) -> PipelineConfig:
    try:
        return load_config(path)
    except OSError as error:
        raise ConfigurationError(f"{path}: cannot read config: {error.strerror}") from error
    except yaml.YAMLError as error:
        raise ConfigurationError(f"{path}: invalid YAML: {_one_line(str(error))}") from error
    except ValidationError as error:
        detail = describe_validation_error(error)
        raise ConfigurationError(f"{path}: invalid config: {detail}") from error


@dataclass(frozen=True, slots=True)
class Workspace:
    data_dir: Path = Path("data/gold")
    runs_dir: Path = Path("runs")
    recordings_dir: Path = Path("recordings")
    pricing: Path = Path("configs/pricing.yaml")
    examples_split: str = EXAMPLES_SPLIT
    held_out_split: str = HELD_OUT_SPLIT

    def dataset(self, split: str) -> Dataset:
        return load_dataset(self.data_dir / f"{split}.jsonl", name=split)

    def recordings(self, recordings_name: str) -> Path:
        return self.recordings_dir / f"{recordings_name}.jsonl"

    def pipeline(
        self,
        config: PipelineConfig,
        mode: LLMMode,
        recordings_name: str,
        *,
        simulate_latency: bool = False,
    ) -> TieredPipeline:
        recordings = self.recordings(recordings_name)
        examples = [
            LabeledExample(example.text, example.transactions)
            for example in self.dataset(self.examples_split).examples
        ]
        factory = PipelineFactory(
            examples,
            llm=lambda: llm_client(
                mode, recordings, _create_sdk, simulate_latency=simulate_latency
            ),
            sdk=_create_sdk,
        )
        try:
            return factory.build(config)
        except EmbeddingError as error:
            raise ConfigurationError(f"cannot build the vector index: {error}") from error

    def parse(
        self, config: PipelineConfig, text: str, mode: LLMMode, recordings_name: str
    ) -> ParseResult:
        self._check_recordings(config, mode, recordings_name)
        pipeline = self.pipeline(config, mode, recordings_name)
        with self._replay_errors(recordings_name):
            return pipeline.run(text)

    def evaluate(
        self,
        config: PipelineConfig,
        split: str,
        mode: LLMMode,
        recordings_name: str,
        *,
        baseline: Baseline | None = None,
        tolerance: float = DEFAULT_TOLERANCE,
        on_progress: ProgressCallback | None = None,
    ) -> EvaluationRun:
        self._require_scorable(split)
        dataset, examples = self.dataset(split), self.dataset(self.examples_split)
        if baseline is not None:
            baseline.require_comparable(DataProvenance.of(dataset, examples))
        self._check_recordings(config, mode, recordings_name)
        pipeline = self.pipeline(config, mode, recordings_name)
        with self._replay_errors(recordings_name):
            outcomes = Evaluator(pipeline).run(dataset, on_progress)
        metrics = compute_metrics(outcomes, cost_estimator=self._cost_estimator(config))
        replayed = mode is LLMMode.REPLAY and config.llm is not None
        inputs = RunInputs(dataset, examples, mode.value, llm_latency_replayed=replayed)
        writer = RunWriter(self.runs_dir, clock=lambda: datetime.now(UTC), git_sha=current_git_sha)
        stored = writer.write(config, inputs, outcomes, metrics)
        regressions = (
            find_regressions(metrics, baseline.metrics, tolerance) if baseline is not None else []
        )
        return EvaluationRun(stored.path, stored.manifest, metrics, tuple(regressions))

    def sweep(
        self,
        variants: Sequence[PipelineConfig],
        split: str,
        mode: LLMMode,
        recordings_name: str,
        on_progress: ProgressCallback | None = None,
    ) -> list[EvaluationRun]:
        if split == self.held_out_split:
            raise SplitNotAllowedError(
                f"refusing to sweep on {split!r}: tune on dev, then score the chosen config "
                f"once with bb eval --split {split}"
            )
        self._require_scorable(split)
        return [
            self.evaluate(variant, split, mode, recordings_name, on_progress=on_progress)
            for variant in variants
        ]

    def benchmark(
        self,
        config: PipelineConfig,
        split: str,
        mode: LLMMode,
        recordings_name: str,
        concurrency: int,
    ) -> BenchmarkResult:
        texts = [example.text for example in self.dataset(split).examples]
        self._check_recordings(config, mode, recordings_name)
        pipeline = self.pipeline(
            config, mode, recordings_name, simulate_latency=mode is LLMMode.REPLAY
        )
        with self._replay_errors(recordings_name):
            return benchmark(pipeline, texts, concurrency)

    def _require_scorable(self, split: str) -> None:
        if split == self.examples_split:
            raise SplitNotAllowedError(
                f"refusing to score on {split!r}: it builds the vector index and few-shot "
                "prompts, so scores on it are inflated"
            )

    def _cost_estimator(self, config: PipelineConfig) -> CostEstimator | None:
        if not self.pricing.exists():
            return None
        return load_price_table(self.pricing).estimator(BilledModels.from_config(config))

    def _check_recordings(
        self, config: PipelineConfig, mode: LLMMode, recordings_name: str
    ) -> None:
        if config.llm is None or mode is LLMMode.LIVE:
            return
        recordings = self.recordings(recordings_name)
        if not recordings.exists():
            if mode is LLMMode.REPLAY:
                raise RecordingsNotFoundError(
                    f"no recordings at {recordings}; run once with --llm record to create them"
                )
            return
        try:
            len(RecordingStore(recordings))  # loads eagerly so a bad file fails before any run
        except ValueError as error:
            message = f"{error}; fix or delete it, then run with --llm record"
            raise RecordingsError(message) from error

    @contextmanager
    def _replay_errors(self, recordings_name: str) -> Iterator[None]:
        try:
            yield
        except MissingRecordingError as error:
            raise RecordingsError(f"{self.recordings(recordings_name)}: {error}") from error


def _create_sdk() -> openai.OpenAI:
    try:
        return create_sdk()
    except openai.OpenAIError as error:
        raise ConfigurationError(f"cannot create the OpenAI client: {error}") from error


def _one_line(text: str) -> str:
    return " ".join(text.split())
