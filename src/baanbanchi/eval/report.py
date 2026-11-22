from collections.abc import Sequence

from baanbanchi.domain import Category
from baanbanchi.eval import formatting as fmt
from baanbanchi.eval.manifest import RunManifest
from baanbanchi.eval.metrics import UNRESOLVED, ExampleOutcome, Metrics, StageMetrics
from baanbanchi.pipeline import Outcome

WORST_FAILURE_LIMIT = 20
REPLAYED_LATENCY_NOTE = (
    "> **LLM latency was replayed, not measured.** LLM responses came from recordings, "
    "so latency figures leave out the time real LLM calls take. "
    "Use `bb bench` or `--llm live` to measure it."
)


def render_report(
    manifest: RunManifest, metrics: Metrics, outcomes: Sequence[ExampleOutcome]
) -> str:
    sections = [
        _title(manifest),
        _headline(metrics),
        _fields(metrics),
        _stages(metrics),
        _usage_and_cost(metrics),
        _confusion(metrics),
        _category_scores(metrics),
        _tags(metrics),
        _worst_failures(outcomes),
    ]
    return "\n\n".join("\n".join(section) for section in sections) + "\n"


def render_ablation(rows: Sequence[tuple[str, Metrics]]) -> str:
    headers = [
        "Config",
        "Record EM",
        "Category macro-F1",
        "Resolution",
        "LLM call rate",
        "LLM tokens/example",
        "Cost / 1k (USD)",
        "p95 latency (ms)",
    ]
    body = [
        [
            name,
            fmt.percent(m.record_exact_match),
            fmt.percent(m.category_macro_f1),
            fmt.percent(m.resolution_rate),
            fmt.percent(m.usage.llm_call_rate),
            fmt.decimal(m.usage.per_example.llm_tokens),
            fmt.usd(m.cost_usd_per_1k),
            fmt.decimal(m.latency.p95_ms),
        ]
        for name, m in rows
    ]
    return "\n".join(fmt.table(headers, body)) + "\n"


def _title(manifest: RunManifest) -> list[str]:
    data = manifest.data
    details = [
        ["Split", f"{data.split} @ {data.dataset_version}"],
        ["Examples from", f"{data.examples_split} @ {data.examples_version}"],
        ["Messages", str(manifest.example_count)],
        ["LLM mode", manifest.llm_mode],
        ["Git SHA", manifest.git_sha or fmt.MISSING],
        ["Package version", manifest.package_version or fmt.MISSING],
        ["Created", manifest.created_at.isoformat()],
    ]
    lines = [
        f"# Evaluation report: {manifest.config_name}",
        "",
        *fmt.table(["Field", "Value"], details),
    ]
    if manifest.llm_latency_replayed:
        lines += ["", REPLAYED_LATENCY_NOTE]
    return lines


def _headline(metrics: Metrics) -> list[str]:
    latency = metrics.latency
    rows = [
        ["Record exact match", fmt.percent(metrics.record_exact_match)],
        ["Category macro-F1", fmt.percent(metrics.category_macro_f1)],
        ["Resolution rate", fmt.percent(metrics.resolution_rate)],
        ["Latency p50 (ms)", fmt.decimal(latency.p50_ms)],
        ["Latency p95 (ms)", fmt.decimal(latency.p95_ms)],
        ["Latency p99 (ms)", fmt.decimal(latency.p99_ms)],
    ]
    return ["## Headline", "", *fmt.table(["Metric", "Value"], rows)]


def _fields(metrics: Metrics) -> list[str]:
    recall, precision = metrics.field_recall, metrics.field_precision
    rows = [
        ["Amount", fmt.percent(recall.amount), fmt.percent(precision.amount)],
        ["Category", fmt.percent(recall.category), fmt.percent(precision.category)],
        ["Type", fmt.percent(recall.type), fmt.percent(precision.type)],
        ["Item", fmt.percent(recall.item), fmt.percent(precision.item)],
    ]
    return [
        "## Fields (recall over gold, precision over predicted transactions)",
        "",
        *fmt.table(["Field", "Recall", "Precision"], rows),
    ]


def _stages(metrics: Metrics) -> list[str]:
    headers = [
        "Stage",
        "Coverage",
        "Precision",
        "Attempts",
        *(outcome.value for outcome in Outcome),
        "p50 (ms)",
        "p95 (ms)",
    ]
    rows = [_stage_row(stage, metrics.coverage[stage.name]) for stage in metrics.stages]
    unresolved = [UNRESOLVED, fmt.percent(metrics.coverage[UNRESOLVED])]
    rows.append(unresolved + [""] * (len(headers) - len(unresolved)))
    return ["## Stages", "", *fmt.table(headers, rows)]


def _stage_row(stage: StageMetrics, coverage: float) -> list[str]:
    return [
        stage.name,
        fmt.percent(coverage),
        fmt.percent(stage.precision),
        str(stage.attempts),
        *(str(stage.outcomes.get(outcome, 0)) for outcome in Outcome),
        fmt.decimal(stage.latency.p50_ms),
        fmt.decimal(stage.latency.p95_ms),
    ]


def _usage_and_cost(metrics: Metrics) -> list[str]:
    total, average, llm = metrics.usage.total, metrics.usage.per_example, metrics.llm
    usage_rows = [
        ["LLM calls", str(total.llm_calls), fmt.decimal(average.llm_calls)],
        ["Input tokens", str(total.input_tokens), fmt.decimal(average.input_tokens)],
        ["Output tokens", str(total.output_tokens), fmt.decimal(average.output_tokens)],
        ["Embedding tokens", str(total.embedding_tokens), fmt.decimal(average.embedding_tokens)],
    ]
    prices_as_of = metrics.prices_as_of.isoformat() if metrics.prices_as_of else fmt.MISSING
    signal_rows = [
        ["LLM call rate", fmt.percent(metrics.usage.llm_call_rate)],
        [f"LLM attempts (stage `{llm.stage}`)", str(llm.attempts)],
        ["LLM calls per attempt", fmt.decimal(llm.calls_per_attempt)],
        ["LLM invalid rate", fmt.percent(llm.invalid_rate)],
        ["LLM failed rate", fmt.percent(llm.failed_rate)],
        ["Cost total (USD)", fmt.usd(metrics.cost_usd_total)],
        ["Cost per 1k examples (USD)", fmt.usd(metrics.cost_usd_per_1k)],
        ["Prices as of", prices_as_of],
    ]
    return [
        "## Usage & cost",
        "",
        *fmt.table(["Usage", "Total", "Per example"], usage_rows),
        "",
        *fmt.table(["Signal", "Value"], signal_rows),
    ]


def _confusion(metrics: Metrics) -> list[str]:
    heading = ["## Category confusion (gold → predicted, matched pairs)", ""]
    matrix = metrics.confusion_matrix
    if not matrix:
        return [*heading, "No matched transactions."]
    predicted_seen = {category for row in matrix.values() for category in row}
    columns = [category for category in Category if category in predicted_seen]
    rows = [
        [gold.value, *(str(row.get(predicted, 0)) for predicted in columns)]
        for gold, row in matrix.items()
    ]
    return [*heading, *fmt.table(["gold \\ predicted", *columns], rows)]


def _category_scores(metrics: Metrics) -> list[str]:
    heading = ["## Category scores", ""]
    if not metrics.category_scores:
        return [*heading, "No categories in gold or predictions."]
    rows = [
        [
            category.value,
            str(score.support),
            str(score.predicted),
            fmt.percent(score.precision),
            fmt.percent(score.recall),
            fmt.percent(score.f1),
        ]
        for category, score in metrics.category_scores.items()
    ]
    headers = ["Category", "Support", "Predicted", "Precision", "Recall", "F1"]
    return [*heading, *fmt.table(headers, rows)]


def _tags(metrics: Metrics) -> list[str]:
    heading = ["## Tags", ""]
    if not metrics.tags:
        return [*heading, "No tagged examples."]
    rows = [
        [tag, str(tag_metrics.example_count), fmt.percent(tag_metrics.record_exact_match)]
        for tag, tag_metrics in metrics.tags.items()
    ]
    return [*heading, *fmt.table(["Tag", "Examples", "Record EM"], rows)]


def _worst_failures(outcomes: Sequence[ExampleOutcome]) -> list[str]:
    failures = [outcome for outcome in outcomes if not outcome.exact_match]
    worst = sorted(failures, key=lambda o: -o.error_count)[:WORST_FAILURE_LIMIT]
    heading = [f"## Worst failures ({len(worst)} of {len(failures)})", ""]
    if not worst:
        return [*heading, "No failures."]
    rows = [
        [
            outcome.example.id,
            outcome.example.text,
            fmt.transactions(outcome.example.transactions),
            fmt.transactions(outcome.result.transactions),
            outcome.result.decided_by or UNRESOLVED,
            str(outcome.error_count),
        ]
        for outcome in worst
    ]
    headers = ["ID", "Text", "Gold", "Predicted", "Decided by", "Errors"]
    return [*heading, *fmt.table(headers, rows)]
