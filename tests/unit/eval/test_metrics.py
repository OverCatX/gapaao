import json
from datetime import date

import pytest

from baanbanchi.config import StageKind
from baanbanchi.domain import Category, TransactionType
from baanbanchi.eval import (
    UNRESOLVED,
    BilledModels,
    ChatPrice,
    ExampleOutcome,
    Metrics,
    PriceTable,
    compute_metrics,
    percentile,
)
from baanbanchi.pipeline import Outcome, ParseResult, Usage
from tests.unit.eval.builders import attempt, decided, example, outcome, result, tx

RICE = tx("ข้าว", 5_000, Category.FOOD)
COFFEE = tx("กาแฟ", 13_000, Category.FOOD)
SALARY = tx("เงินเดือน", 1_500_000, Category.SALARY, TransactionType.INCOME)
LLM_USAGE = Usage(llm_calls=1, input_tokens=100, output_tokens=20)
INVALID_USAGE = Usage(llm_calls=1, input_tokens=50, output_tokens=10)


@pytest.fixture
def outcomes() -> tuple[ExampleOutcome, ...]:
    # e1: regex decides correctly.             e2: llm decides, wrong category.
    # e3: llm fails, gold transaction missed.  e4: non-financial, llm invalid -> unresolved.
    return (
        outcome(
            example("e1", [RICE], tags=["simple"]),
            result([RICE], "regex", [attempt("regex", latency_ms=2.0)]),
        ),
        outcome(
            example("e2", [COFFEE], tags=["simple", "llm"]),
            result(
                [tx("กาแฟ", 13_000, Category.SHOPPING)],
                "llm",
                [
                    attempt("regex", Outcome.BELOW_THRESHOLD, 1.0),
                    attempt("llm", Outcome.ACCEPTED, 100.0, LLM_USAGE),
                ],
            ),
        ),
        outcome(
            example("e3", [SALARY]),
            result(
                attempts=[
                    attempt("regex", Outcome.ABSTAINED, 1.0),
                    attempt("llm", Outcome.FAILED, 50.0),
                ]
            ),
        ),
        outcome(
            example("e4", []),
            result(
                attempts=[
                    attempt("regex", Outcome.ABSTAINED, 1.0),
                    attempt("llm", Outcome.INVALID, 80.0, INVALID_USAGE),
                ]
            ),
        ),
    )


@pytest.fixture
def metrics(outcomes: tuple[ExampleOutcome, ...]) -> Metrics:
    return compute_metrics(outcomes)


@pytest.mark.parametrize(
    ("values", "q", "expected"),
    [
        pytest.param([], 50, None, id="empty"),
        pytest.param([7.0], 99, 7.0, id="single"),
        pytest.param([1.0, 2.0, 3.0, 4.0], 50, 2.5, id="median-even"),
        pytest.param([4.0, 1.0, 3.0, 2.0], 0, 1.0, id="minimum-unsorted"),
        pytest.param([1.0, 2.0, 3.0, 4.0], 100, 4.0, id="maximum"),
        pytest.param([1.0, 1.0, 1.0, 2.0], 95, 1.85, id="interpolated"),
        pytest.param([float(v) for v in range(1, 101)], 99, 99.01, id="p99-of-100"),
    ],
)
def test_percentile_linear_interpolation(
    values: list[float], q: float, expected: float | None
) -> None:
    assert percentile(values, q) == (None if expected is None else pytest.approx(expected))


@pytest.mark.parametrize("q", [-1, 101])
def test_percentile_rejects_out_of_range(q: float) -> None:
    with pytest.raises(ValueError, match="percentile"):
        percentile([1.0], q)


def test_counts_and_record_exact_match(metrics: Metrics) -> None:
    assert metrics.example_count == 4
    assert metrics.gold_transaction_count == 3
    assert metrics.predicted_transaction_count == 2
    assert metrics.record_exact_match == 0.25
    assert metrics.resolution_rate == 0.5


@pytest.mark.parametrize(
    ("parsed", "exact"),
    [
        pytest.param(decided("regex", []), True, id="resolved-as-not-a-transaction"),
        pytest.param(result(), False, id="unresolved"),
        pytest.param(
            result(attempts=[attempt("llm", Outcome.FAILED)]), False, id="crashed-on-every-stage"
        ),
    ],
)
def test_empty_gold_counts_as_exact_only_when_resolved(parsed: ParseResult, exact: bool) -> None:
    scored = outcome(example("chit-chat", [], tags=["non_financial"]), parsed)

    assert scored.exact_match is exact
    assert scored.error_count == int(not exact)
    assert compute_metrics([scored]).record_exact_match == float(exact)


def test_abstaining_on_everything_scores_zero() -> None:
    golds = [example("e1", [RICE]), example("e2", [], tags=["non_financial"]), example("e3", [])]

    metrics = compute_metrics([outcome(gold, result()) for gold in golds])

    assert metrics.record_exact_match == 0.0
    assert metrics.tags["non_financial"].record_exact_match == 0.0


def test_field_recall_counts_missed_gold_as_wrong(metrics: Metrics) -> None:
    recall = metrics.field_recall

    assert recall.amount == pytest.approx(2 / 3)
    assert recall.category == pytest.approx(1 / 3)
    assert recall.type == pytest.approx(2 / 3)
    assert recall.item == pytest.approx(2 / 3)


def test_field_precision_is_over_predicted_transactions(metrics: Metrics) -> None:
    precision = metrics.field_precision

    assert (precision.amount, precision.type, precision.item) == (1.0, 1.0, 1.0)
    assert precision.category == pytest.approx(1 / 2)


def test_extra_predictions_lower_precision_but_not_recall() -> None:
    gold = example("e1", [RICE])
    extra = tx("น้ำ", 1_500)

    metrics = compute_metrics([outcome(gold, decided("regex", [RICE, extra]))])

    assert metrics.field_recall.amount == 1.0
    assert metrics.field_precision.amount == 0.5
    assert metrics.record_exact_match == 0.0


def test_category_scores_and_macro_f1(metrics: Metrics) -> None:
    scores = metrics.category_scores

    assert list(scores) == [Category.FOOD, Category.SHOPPING, Category.SALARY]
    food, shopping, salary = scores.values()
    assert (food.support, food.predicted, food.precision, food.recall) == (2, 1, 1.0, 0.5)
    assert food.f1 == pytest.approx(2 / 3)
    assert (shopping.support, shopping.precision, shopping.recall, shopping.f1) == (
        0,
        0.0,
        None,
        0.0,
    )
    assert (salary.support, salary.precision, salary.recall, salary.f1) == (1, None, 0.0, 0.0)
    assert metrics.category_macro_f1 == pytest.approx(2 / 9)


def test_coverage_includes_unresolved(metrics: Metrics) -> None:
    assert metrics.coverage == {"regex": 0.25, "llm": 0.25, UNRESOLVED: 0.5}


def test_stage_metrics(metrics: Metrics) -> None:
    regex, llm = metrics.stages

    assert (regex.name, regex.attempts, regex.decided, regex.precision) == ("regex", 4, 1, 1.0)
    assert regex.outcomes == {
        Outcome.ACCEPTED: 1,
        Outcome.BELOW_THRESHOLD: 1,
        Outcome.INVALID: 0,
        Outcome.ABSTAINED: 2,
        Outcome.FAILED: 0,
    }
    assert (llm.name, llm.attempts, llm.decided, llm.precision) == ("llm", 3, 1, 0.0)
    assert llm.latency.p50_ms == pytest.approx(80.0)
    assert llm.latency.p95_ms == pytest.approx(98.0)
    assert regex.latency.p95_ms == pytest.approx(1.85)


def test_overall_latency_uses_example_totals(metrics: Metrics) -> None:
    assert metrics.latency.p50_ms == pytest.approx(66.0)
    assert metrics.latency.p95_ms == pytest.approx(98.0)
    assert metrics.latency.p99_ms == pytest.approx(100.4)


def test_usage_summary(metrics: Metrics) -> None:
    usage = metrics.usage

    assert (usage.total.llm_calls, usage.total.input_tokens, usage.total.output_tokens) == (
        2,
        150,
        30,
    )
    assert usage.per_example.input_tokens == 37.5
    assert usage.per_example.output_tokens == 7.5
    assert usage.per_example.llm_tokens == 45.0
    assert usage.llm_call_rate == 0.5


def test_llm_signals(metrics: Metrics) -> None:
    llm = metrics.llm

    assert (llm.stage, llm.attempts) == (StageKind.LLM.value, 3)
    assert llm.calls_per_attempt == pytest.approx(2 / 3)
    assert llm.invalid_rate == pytest.approx(1 / 3)
    assert llm.failed_rate == pytest.approx(1 / 3)
    assert llm.error_rate == pytest.approx(2 / 3)


def test_llm_signals_undefined_without_llm_attempts(outcomes: tuple[ExampleOutcome, ...]) -> None:
    llm = compute_metrics(outcomes, llm_stage="openai").llm

    assert (llm.attempts, llm.calls_per_attempt, llm.error_rate) == (0, None, None)


def test_confusion_matrix_over_matched_pairs(metrics: Metrics) -> None:
    assert metrics.confusion_matrix == {Category.FOOD: {Category.FOOD: 1, Category.SHOPPING: 1}}


def test_per_tag_exact_match(metrics: Metrics) -> None:
    assert list(metrics.tags) == ["llm", "simple"]
    assert (metrics.tags["llm"].example_count, metrics.tags["llm"].record_exact_match) == (1, 0.0)
    assert (metrics.tags["simple"].example_count, metrics.tags["simple"].record_exact_match) == (
        2,
        0.5,
    )


def test_cost_is_none_without_estimator(metrics: Metrics) -> None:
    assert (metrics.cost_usd_total, metrics.cost_usd_per_1k, metrics.prices_as_of) == (
        None,
        None,
        None,
    )


def test_cost_from_price_table(outcomes: tuple[ExampleOutcome, ...]) -> None:
    prices = PriceTable(
        as_of=date(2026, 11, 1),
        chat={"chat-model": ChatPrice(input_per_million=1.0, output_per_million=4.0)},
    )
    estimator = prices.estimator(BilledModels(chat="chat-model", embedding=None))

    metrics = compute_metrics(outcomes, cost_estimator=estimator)

    assert metrics.cost_usd_total == pytest.approx(270 / 1_000_000)
    assert metrics.cost_usd_per_1k == pytest.approx(270 / 1_000_000 / 4 * 1_000)
    assert metrics.prices_as_of == date(2026, 11, 1)


def test_cost_unknown_when_model_unpriced(outcomes: tuple[ExampleOutcome, ...]) -> None:
    estimator = PriceTable(as_of=date(2026, 11, 1)).estimator(BilledModels("chat-model", None))

    metrics = compute_metrics(outcomes, cost_estimator=estimator)

    assert (metrics.cost_usd_total, metrics.cost_usd_per_1k) == (None, None)


def test_metrics_without_gold_transactions_have_undefined_field_scores() -> None:
    metrics = compute_metrics([outcome(example("e1", []), result())])

    assert metrics.record_exact_match == 0.0
    assert metrics.field_recall.amount is None
    assert metrics.field_precision.amount is None
    assert metrics.category_macro_f1 is None
    assert metrics.coverage == {UNRESOLVED: 1.0}
    assert metrics.latency.p50_ms == 0.0


def test_compute_metrics_rejects_empty_outcomes() -> None:
    with pytest.raises(ValueError, match="without outcomes"):
        compute_metrics([])


def test_metrics_json_round_trip_keeps_field_order(metrics: Metrics) -> None:
    serialized = metrics.model_dump_json()

    assert list(json.loads(serialized)) == list(Metrics.model_fields)
    assert Metrics.model_validate_json(serialized) == metrics
