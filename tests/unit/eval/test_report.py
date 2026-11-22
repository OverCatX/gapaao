from datetime import UTC, datetime

import pytest

from baanbanchi.domain import Category
from baanbanchi.eval import (
    DataProvenance,
    ExampleOutcome,
    Metrics,
    RunManifest,
    compute_metrics,
    render_ablation,
    render_report,
)
from baanbanchi.eval import formatting as fmt
from baanbanchi.eval.report import REPLAYED_LATENCY_NOTE, WORST_FAILURE_LIMIT
from tests.unit.eval.builders import decided, example, outcome, result, tx

MANIFEST = RunManifest(
    config_name="baseline",
    data=DataProvenance(
        split="test",
        dataset_version="abc123def456",
        examples_split="train",
        examples_version="fedcba654321",
    ),
    example_count=3,
    llm_mode="live",
    llm_latency_replayed=False,
    git_sha=None,
    created_at=datetime(2026, 11, 22, tzinfo=UTC),
    package_version="0.1.0",
)


@pytest.fixture
def outcomes() -> tuple[ExampleOutcome, ...]:
    return (
        outcome(example("ok", [tx()], tags=["simple"]), decided("regex", [tx()], latency_ms=1.25)),
        outcome(
            example("wrong-category", [tx("กาแฟ", 6_500)], text="กาแฟ | 65"),
            decided("regex", [tx("กาแฟ", 6_500, Category.SHOPPING)], latency_ms=3.0),
        ),
        outcome(example("missed", [tx("ค่าแท็กซี่", 12_000), tx("ข้าว", 5_000)]), result()),
    )


@pytest.fixture
def report(outcomes: tuple[ExampleOutcome, ...]) -> str:
    return render_report(MANIFEST, compute_metrics(outcomes), outcomes)


@pytest.mark.parametrize(
    "heading",
    [
        "# Evaluation report: baseline",
        "## Headline",
        "## Fields (recall over gold, precision over predicted transactions)",
        "## Stages",
        "## Usage & cost",
        "## Category confusion (gold → predicted, matched pairs)",
        "## Category scores",
        "## Tags",
        "## Worst failures (2 of 2)",
    ],
)
def test_report_has_sections(report: str, heading: str) -> None:
    assert f"\n{heading}\n" in f"\n{report}"


@pytest.mark.parametrize(
    "row",
    [
        "| Record exact match | 33.3% |",
        "| Split | test @ abc123def456 |",
        "| Examples from | train @ fedcba654321 |",
        "| LLM mode | live |",
        "| Amount | 50.0% | 100.0% |",
        "| Category | 25.0% | 50.0% |",
        "| Latency p50 (ms) | 1.2 |",
        "| Git SHA | n/a |",
        "| regex | 66.7% | 50.0% | 2 | 2 | 0 | 0 | 0 | 0 | 2.1 | 2.9 |",
        "| unresolved | 33.3% |  |  |  |  |  |  |  |  |  |",
        "| Cost total (USD) | n/a |",
        "| food | 1 | 1 |",
        "| simple | 1 | 100.0% |",
    ],
)
def test_report_rows(report: str, row: str) -> None:
    assert row in report


def test_worst_failures_are_ordered_by_error_count_and_escaped(report: str) -> None:
    failures = report.split("## Worst failures")[1]

    assert failures.index("| missed |") < failures.index("| wrong-category |")
    assert "| กาแฟ \\| 65 |" in failures
    assert (
        "ค่าแท็กซี่ 120.00 [food/expense]; ข้าว 50.00 [food/expense] | (none) | unresolved | 2 |"
        in failures
    )


def test_worst_failures_are_limited() -> None:
    outcomes = [outcome(example(f"e{i}", [tx()]), result()) for i in range(WORST_FAILURE_LIMIT + 5)]

    report = render_report(MANIFEST, compute_metrics(outcomes), outcomes)

    assert f"## Worst failures ({WORST_FAILURE_LIMIT} of {WORST_FAILURE_LIMIT + 5})" in report
    assert "| e19 |" in report
    assert "| e20 |" not in report


def test_report_says_when_llm_latency_was_replayed(
    outcomes: tuple[ExampleOutcome, ...],
) -> None:
    replayed = MANIFEST.model_copy(update={"llm_mode": "replay", "llm_latency_replayed": True})

    report = render_report(replayed, compute_metrics(outcomes), outcomes)

    assert REPLAYED_LATENCY_NOTE in report
    assert "replayed, not measured" in REPLAYED_LATENCY_NOTE


def test_report_omits_replay_note_for_measured_latency(report: str) -> None:
    assert REPLAYED_LATENCY_NOTE not in report


def test_unresolved_non_financial_message_is_a_failure() -> None:
    outcomes = [outcome(example("chit-chat", []), result())]

    report = render_report(MANIFEST, compute_metrics(outcomes), outcomes)

    assert "## Worst failures (1 of 1)" in report
    assert "| chit-chat | text of chit-chat | (none) | (none) | unresolved | 1 |" in report


def test_report_without_failures_or_tags() -> None:
    outcomes = [outcome(example("e1", []), decided("regex", []))]

    report = render_report(MANIFEST, compute_metrics(outcomes), outcomes)

    assert "No failures." in report
    assert "No tagged examples." in report
    assert "No matched transactions." in report


def test_render_ablation(outcomes: tuple[ExampleOutcome, ...]) -> None:
    metrics: Metrics = compute_metrics(outcomes)

    table = render_ablation([("regex-only", metrics), ("full", metrics)])

    lines = table.splitlines()
    assert lines[0].startswith("| Config | Record EM | Category macro-F1 |")
    assert lines[2] == "| regex-only | 33.3% | 20.0% | 66.7% | 0.0% | 0.0 | n/a | 2.8 |"
    assert lines[3].startswith("| full |")
    assert len(lines) == 4


def test_amounts_are_formatted_from_satang_with_thousands_separator() -> None:
    salary = tx("เงินเดือน", 1_850_050, Category.SALARY)

    assert fmt.transactions([salary]) == "เงินเดือน 18,500.50 [salary/expense]"
