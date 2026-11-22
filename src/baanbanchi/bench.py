import time
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from baanbanchi.eval import LatencySummary, Parser, latency_summary


@dataclass(frozen=True, slots=True)
class BenchmarkResult:
    messages: int
    concurrency: int
    wall_seconds: float
    latency: LatencySummary

    @property
    def throughput(self) -> float:
        return self.messages / self.wall_seconds if self.wall_seconds else 0.0


def benchmark(
    parser: Parser,
    texts: Sequence[str],
    concurrency: int,
    clock: Callable[[], float] = time.perf_counter,
) -> BenchmarkResult:
    if concurrency < 1:
        raise ValueError(f"concurrency must be at least 1, got {concurrency}")
    started = clock()
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        latencies = [result.latency_ms for result in pool.map(parser.run, texts)]
    wall = clock() - started
    return BenchmarkResult(
        messages=len(texts),
        concurrency=concurrency,
        wall_seconds=wall,
        latency=latency_summary(latencies),
    )
