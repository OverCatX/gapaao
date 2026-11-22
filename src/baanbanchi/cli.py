import json
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Annotated

import typer

from baanbanchi.bench import BenchmarkResult
from baanbanchi.config import PipelineConfig
from baanbanchi.domain import format_baht
from baanbanchi.eval import (
    DEFAULT_TOLERANCE,
    Baseline,
    BaselineError,
    DatasetError,
    ProgressCallback,
    Regression,
    RunError,
    load_baseline,
    load_manifest,
    load_metrics,
    render_ablation,
    save_baseline,
)
from baanbanchi.factory import LLMMode
from baanbanchi.pipeline import ParseResult
from baanbanchi.workspace import EvaluationRun, Workspace, WorkspaceError, read_config

app = typer.Typer(no_args_is_help=True, add_completion=False)

USER_ERRORS = (WorkspaceError, DatasetError, BaselineError, RunError)

ConfigOption = Annotated[Path, typer.Option("--config", "-c", exists=True, dir_okay=False)]
SplitOption = Annotated[str, typer.Option(help="Dataset split under the data directory.")]
DataOption = Annotated[Path, typer.Option(file_okay=False)]
RunsOption = Annotated[Path, typer.Option(file_okay=False)]
RecordingsOption = Annotated[
    Path, typer.Option(file_okay=False, help="Directory of <config>.jsonl LLM recordings.")
]
LLMOption = Annotated[
    LLMMode,
    typer.Option(
        "--llm",
        help="live calls the API, record also saves responses, replay reuses them offline.",
    ),
]


@contextmanager
def _user_errors() -> Iterator[None]:
    try:
        yield
    except USER_ERRORS as error:
        typer.secho(str(error), err=True, fg=typer.colors.RED)
        raise typer.Exit(code=1) from error


@app.command()
def parse(
    text: str,
    config: ConfigOption = Path("configs/e3_tiered.yaml"),
    llm: LLMOption = LLMMode.LIVE,
    data_dir: DataOption = Path("data/gold"),
    recordings_dir: RecordingsOption = Path("recordings"),
) -> None:
    """Parse one message and show which stage decided it."""
    workspace = Workspace(data_dir=data_dir, recordings_dir=recordings_dir)
    with _user_errors():
        result = workspace.parse(read_config(config), text, llm, config.stem)
    typer.echo(_render_parse(result))


@app.command("eval")
def evaluate(
    config: ConfigOption,
    split: SplitOption = "dev",
    llm: LLMOption = LLMMode.REPLAY,
    threshold: Annotated[
        list[str] | None, typer.Option(help="Override a stage threshold, e.g. vector=0.7.")
    ] = None,
    baseline: Annotated[
        Path | None,
        typer.Option(exists=True, dir_okay=False, help="Fail if metrics regress from it."),
    ] = None,
    save_baseline_to: Annotated[
        Path | None,
        typer.Option("--save-baseline", dir_okay=False, help="Write this run as a baseline."),
    ] = None,
    tolerance: Annotated[float, typer.Option(min=0.0)] = DEFAULT_TOLERANCE,
    data_dir: DataOption = Path("data/gold"),
    runs_dir: RunsOption = Path("runs"),
    recordings_dir: RecordingsOption = Path("recordings"),
) -> None:
    """Score a config on a split and write a run directory."""
    workspace = Workspace(data_dir=data_dir, runs_dir=runs_dir, recordings_dir=recordings_dir)
    with _user_errors():
        pipeline_config = _apply_thresholds(read_config(config), threshold or [])
        reference = load_baseline(baseline) if baseline is not None else None
        with _progress(len(workspace.dataset(split)), pipeline_config.name) as advance:
            run = workspace.evaluate(
                pipeline_config,
                split,
                llm,
                config.stem,
                baseline=reference,
                tolerance=tolerance,
                on_progress=advance,
            )
    _echo_run(run)
    if save_baseline_to is not None:
        save_baseline(save_baseline_to, Baseline.from_run(run.manifest, run.metrics))
        typer.echo(f"baseline written to {save_baseline_to}")
    _fail_on_regressions(run.regressions)


@app.command()
def sweep(
    config: ConfigOption,
    stage: Annotated[str, typer.Option(help="Stage kind whose threshold is swept.")],
    values: Annotated[str, typer.Option(help="Comma-separated thresholds.")],
    split: SplitOption = "dev",
    llm: LLMOption = LLMMode.REPLAY,
    data_dir: DataOption = Path("data/gold"),
    runs_dir: RunsOption = Path("runs"),
    recordings_dir: RecordingsOption = Path("recordings"),
) -> None:
    """Evaluate one config at several thresholds of one stage (never on test)."""
    thresholds = _parse_floats(values)
    workspace = Workspace(data_dir=data_dir, runs_dir=runs_dir, recordings_dir=recordings_dir)
    with _user_errors():
        base = read_config(config)
        variants = [_apply_thresholds(base, [f"{stage}={value}"]) for value in thresholds]
        total = len(workspace.dataset(split)) * len(variants)
        with _progress(total, f"sweep {stage}") as advance:
            runs = workspace.sweep(variants, split, llm, config.stem, on_progress=advance)
    for run in runs:
        _echo_run(run)
    typer.echo(render_ablation([(run.manifest.config_name, run.metrics) for run in runs]))


@app.command()
def bench(
    config: ConfigOption,
    split: SplitOption = "dev",
    concurrency: Annotated[int, typer.Option(min=1)] = 4,
    llm: LLMOption = LLMMode.REPLAY,
    data_dir: DataOption = Path("data/gold"),
    recordings_dir: RecordingsOption = Path("recordings"),
) -> None:
    """Measure latency and throughput under concurrent load."""
    workspace = Workspace(data_dir=data_dir, recordings_dir=recordings_dir)
    with _user_errors():
        result = workspace.benchmark(read_config(config), split, llm, config.stem, concurrency)
    typer.echo(_render_bench(result, llm))


@app.command()
def report(runs: Annotated[list[Path], typer.Argument(exists=True, file_okay=False)]) -> None:
    """Compare finished runs in one table."""
    with _user_errors():
        rows = [(load_manifest(run).config_name, load_metrics(run)) for run in sorted(runs)]
    typer.echo(render_ablation(rows))


@contextmanager
def _progress(total: int, label: str) -> Iterator[ProgressCallback]:
    with typer.progressbar(length=total, label=label) as bar:
        yield lambda *_: bar.update(1)


def _echo_run(run: EvaluationRun) -> None:
    metrics = run.metrics
    typer.echo(
        f"{run.manifest.config_name}: record exact match {metrics.record_exact_match:.1%}, "
        f"LLM call rate {metrics.usage.llm_call_rate:.1%} -> {run.run_dir}"
    )


def _fail_on_regressions(regressions: Sequence[Regression]) -> None:
    for regression in regressions:
        typer.secho(
            f"regression: {regression.metric} {regression.baseline:.3f} -> "
            f"{regression.current:.3f}",
            err=True,
            fg=typer.colors.RED,
        )
    if regressions:
        raise typer.Exit(code=1)


def _apply_thresholds(config: PipelineConfig, overrides: list[str]) -> PipelineConfig:
    for override in overrides:
        kind, separator, value = override.partition("=")
        if not separator:
            raise typer.BadParameter(f"expected kind=value, got {override!r}")
        try:
            config = config.with_threshold(kind.strip(), float(value))
        except ValueError as error:
            raise typer.BadParameter(str(error)) from error
    return config


def _parse_floats(values: str) -> list[float]:
    try:
        parsed = [float(value) for value in values.split(",") if value.strip()]
    except ValueError as error:
        raise typer.BadParameter(f"invalid threshold list: {values!r}") from error
    if not parsed:
        raise typer.BadParameter("expected at least one threshold", param_hint="--values")
    return parsed


def _render_parse(result: ParseResult) -> str:
    payload = {
        "decided_by": result.decided_by,
        "transactions": [
            {
                "item": transaction.item,
                "amount_baht": format_baht(transaction.amount_satang),
                "category": transaction.category.value,
                "type": transaction.type.value,
            }
            for transaction in result.transactions
        ],
        "latency_ms": round(result.latency_ms, 2),
        "attempts": [
            {
                "stage": attempt.stage,
                "outcome": attempt.outcome.value,
                "confidence": attempt.confidence,
                "detail": attempt.detail,
            }
            for attempt in result.attempts
        ],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def _render_bench(result: BenchmarkResult, mode: LLMMode) -> str:
    payload = {
        "messages": result.messages,
        "concurrency": result.concurrency,
        "llm_mode": mode.value,
        "wall_seconds": result.wall_seconds,
        "throughput": result.throughput,
        **result.latency.model_dump(),
    }
    return json.dumps(payload, indent=2)
