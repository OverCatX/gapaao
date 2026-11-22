from collections.abc import Iterator

import pytest

from baanbanchi.bench import benchmark
from baanbanchi.eval import latency_summary
from baanbanchi.pipeline import Outcome, ParseResult, StageAttempt


class FixedLatencyParser:
    def __init__(self, latency_ms: float) -> None:
        self._latency_ms = latency_ms

    def run(self, text: str) -> ParseResult:
        attempt = StageAttempt("regex", Outcome.ABSTAINED, self._latency_ms)
        return ParseResult(text, (), None, (attempt,))


def clock_of(*readings: float) -> Iterator[float]:
    yield from readings


def test_reports_throughput_and_latency_percentiles() -> None:
    readings = clock_of(10.0, 12.0)

    result = benchmark(
        FixedLatencyParser(3.0), ["a"] * 8, concurrency=2, clock=lambda: next(readings)
    )

    assert result.messages == 8
    assert result.wall_seconds == pytest.approx(2.0)
    assert result.throughput == pytest.approx(4.0)
    assert result.latency == latency_summary([3.0] * 8)


def test_latency_percentiles_match_eval_summary() -> None:
    latencies = iter([float(value) for value in range(1, 101)])

    class StepParser:
        def run(self, text: str) -> ParseResult:
            attempt = StageAttempt("regex", Outcome.ABSTAINED, next(latencies))
            return ParseResult(text, (), None, (attempt,))

    result = benchmark(StepParser(), ["a"] * 100, concurrency=1)

    assert result.latency.p50_ms == pytest.approx(50.5)
    assert result.latency.p95_ms == pytest.approx(95.05)
    assert result.latency.p99_ms == pytest.approx(99.01)


def test_rejects_non_positive_concurrency() -> None:
    with pytest.raises(ValueError, match="concurrency"):
        benchmark(FixedLatencyParser(1.0), ["a"], concurrency=0)
