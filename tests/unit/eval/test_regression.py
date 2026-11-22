import pytest

from baanbanchi.eval import Metrics, Regression, compute_metrics, find_regressions
from tests.unit.eval.builders import decided, example, outcome, tx

BASELINE_SCORES: dict[str, float | None] = {
    "record_exact_match": 0.80,
    "amount": 0.90,
    "category": 0.85,
    "category_macro_f1": 0.70,
}


@pytest.fixture
def template() -> Metrics:
    return compute_metrics([outcome(example("e1", [tx()]), decided("regex", [tx()]))])


def _scored(template: Metrics, **overrides: float | None) -> Metrics:
    scores = {**BASELINE_SCORES, **overrides}
    field_recall = template.field_recall.model_copy(
        update={"amount": scores["amount"], "category": scores["category"]}
    )
    return template.model_copy(
        update={
            "record_exact_match": scores["record_exact_match"],
            "field_recall": field_recall,
            "category_macro_f1": scores["category_macro_f1"],
        }
    )


@pytest.fixture
def baseline(template: Metrics) -> Metrics:
    return _scored(template)


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        pytest.param({}, [], id="unchanged"),
        pytest.param({"record_exact_match": 0.795}, [], id="within-tolerance"),
        pytest.param({"record_exact_match": 0.95}, [], id="improvement"),
        pytest.param(
            {"record_exact_match": 0.75},
            [Regression("record_exact_match", 0.80, 0.75, 0.01)],
            id="record-em",
        ),
        pytest.param(
            {"amount": 0.5, "category": 0.6},
            [
                Regression("field_recall.amount", 0.90, 0.5, 0.01),
                Regression("field_recall.category", 0.85, 0.6, 0.01),
            ],
            id="field-recall",
        ),
        pytest.param(
            {"category_macro_f1": 0.5},
            [Regression("category_macro_f1", 0.70, 0.5, 0.01)],
            id="macro-f1",
        ),
        pytest.param({"category_macro_f1": None}, [], id="undefined-is-skipped"),
    ],
)
def test_find_regressions(
    template: Metrics,
    baseline: Metrics,
    changes: dict[str, float | None],
    expected: list[Regression],
) -> None:
    assert find_regressions(_scored(template, **changes), baseline) == expected


def test_custom_tolerance(template: Metrics, baseline: Metrics) -> None:
    current = _scored(template, record_exact_match=0.75)

    assert find_regressions(current, baseline, tolerance=0.1) == []


def test_regression_delta() -> None:
    assert Regression("m", 0.8, 0.7, 0.01).delta == pytest.approx(-0.1)


def test_negative_tolerance_is_rejected(baseline: Metrics) -> None:
    with pytest.raises(ValueError, match="tolerance"):
        find_regressions(baseline, baseline, tolerance=-0.1)
