from collections.abc import Callable
from dataclasses import dataclass

from baanbanchi.eval.metrics import Metrics

DEFAULT_TOLERANCE = 0.01

MetricGetter = Callable[[Metrics], float | None]

GATED_METRICS: tuple[tuple[str, MetricGetter], ...] = (
    ("record_exact_match", lambda m: m.record_exact_match),
    ("field_recall.amount", lambda m: m.field_recall.amount),
    ("field_recall.category", lambda m: m.field_recall.category),
    ("category_macro_f1", lambda m: m.category_macro_f1),
)


@dataclass(frozen=True, slots=True)
class Regression:
    metric: str
    baseline: float
    current: float
    tolerance: float

    @property
    def delta(self) -> float:
        return self.current - self.baseline


def find_regressions(
    current: Metrics, baseline: Metrics, tolerance: float = DEFAULT_TOLERANCE
) -> list[Regression]:
    if tolerance < 0:
        raise ValueError(f"tolerance must be non-negative, got {tolerance}")
    regressions: list[Regression] = []
    for name, value_of in GATED_METRICS:
        before, after = value_of(baseline), value_of(current)
        # A metric undefined on either side (e.g. no gold transactions) cannot be compared.
        if before is None or after is None:
            continue
        if after < before - tolerance:
            regressions.append(Regression(name, before, after, tolerance))
    return regressions
