import math
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from functools import cached_property, reduce
from statistics import fmean

from pydantic import BaseModel, ConfigDict

from baanbanchi.config import StageKind
from baanbanchi.domain import Category
from baanbanchi.eval.dataset import GoldExample
from baanbanchi.eval.matching import TransactionAlignment, align_transactions
from baanbanchi.eval.pricing import CostEstimator
from baanbanchi.pipeline import Outcome, ParseResult, StageAttempt, Usage

UNRESOLVED = "unresolved"
EXAMPLES_PER_COST_UNIT = 1_000
LLM_ERROR_OUTCOMES = frozenset({Outcome.INVALID, Outcome.FAILED})


@dataclass(frozen=True)
class ExampleOutcome:
    example: GoldExample
    result: ParseResult

    @cached_property
    def alignment(self) -> TransactionAlignment:
        return align_transactions(self.example.transactions, self.result.transactions)

    @property
    def exact_match(self) -> bool:
        return self.result.resolved and self.alignment.is_exact_match

    @property
    def error_count(self) -> int:
        return max(self.alignment.error_count, int(not self.exact_match))


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class FieldScores(_Frozen):
    amount: float | None
    category: float | None
    type: float | None
    item: float | None


class CategoryScore(_Frozen):
    support: int
    predicted: int
    precision: float | None
    recall: float | None
    f1: float


class LatencySummary(_Frozen):
    p50_ms: float | None
    p95_ms: float | None
    p99_ms: float | None


class StageMetrics(_Frozen):
    name: str
    attempts: int
    outcomes: dict[Outcome, int]
    decided: int
    precision: float | None
    latency: LatencySummary


class UsageTotals(_Frozen):
    llm_calls: int
    input_tokens: int
    output_tokens: int
    embedding_tokens: int

    @classmethod
    def from_usage(cls, usage: Usage) -> "UsageTotals":
        return cls(
            llm_calls=usage.llm_calls,
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            embedding_tokens=usage.embedding_tokens,
        )


class UsageAverages(_Frozen):
    llm_calls: float
    input_tokens: float
    output_tokens: float
    embedding_tokens: float

    @property
    def llm_tokens(self) -> float:
        return self.input_tokens + self.output_tokens


class UsageSummary(_Frozen):
    total: UsageTotals
    per_example: UsageAverages
    llm_call_rate: float


class LLMSignals(_Frozen):
    stage: str
    attempts: int
    calls_per_attempt: float | None
    invalid_rate: float | None
    failed_rate: float | None
    error_rate: float | None


class TagMetrics(_Frozen):
    example_count: int
    record_exact_match: float


class Metrics(_Frozen):
    example_count: int
    gold_transaction_count: int
    predicted_transaction_count: int
    record_exact_match: float
    field_recall: FieldScores
    field_precision: FieldScores
    category_macro_f1: float | None
    category_scores: dict[Category, CategoryScore]
    resolution_rate: float
    coverage: dict[str, float]
    stages: tuple[StageMetrics, ...]
    latency: LatencySummary
    usage: UsageSummary
    llm: LLMSignals
    confusion_matrix: dict[Category, dict[Category, int]]
    tags: dict[str, TagMetrics]
    cost_usd_total: float | None
    cost_usd_per_1k: float | None
    prices_as_of: date | None


def compute_metrics(
    outcomes: Sequence[ExampleOutcome],
    *,
    cost_estimator: CostEstimator | None = None,
    llm_stage: str = StageKind.LLM.value,
) -> Metrics:
    if not outcomes:
        raise ValueError("cannot compute metrics without outcomes")
    alignments = [outcome.alignment for outcome in outcomes]
    category_scores = _category_scores(alignments)
    total_usage = _total_usage(outcome.result for outcome in outcomes)
    cost_total = cost_estimator.cost(total_usage) if cost_estimator else None
    return Metrics(
        example_count=len(outcomes),
        gold_transaction_count=sum(len(o.example.transactions) for o in outcomes),
        predicted_transaction_count=sum(len(o.result.transactions) for o in outcomes),
        record_exact_match=_exact_match_rate(outcomes),
        field_recall=_field_recall(alignments),
        field_precision=_field_precision(alignments),
        category_macro_f1=_macro_f1(category_scores.values()),
        category_scores=category_scores,
        resolution_rate=_share(sum(o.result.resolved for o in outcomes), len(outcomes)),
        coverage=_coverage(outcomes),
        stages=_stage_metrics(outcomes),
        latency=latency_summary([outcome.result.latency_ms for outcome in outcomes]),
        usage=_usage_summary(outcomes, total_usage),
        llm=_llm_signals(outcomes, llm_stage),
        confusion_matrix=_confusion_matrix(alignments),
        tags=_tag_metrics(outcomes),
        cost_usd_total=cost_total,
        cost_usd_per_1k=_per_cost_unit(cost_total, len(outcomes)),
        prices_as_of=cost_estimator.as_of if cost_estimator else None,
    )


def percentile(values: Sequence[float], q: float) -> float | None:
    # Linear interpolation between closest ranks (Hyndman-Fan type 7, numpy's default):
    # rank = (n - 1) * q / 100.
    if not 0.0 <= q <= 100.0:
        raise ValueError(f"percentile must be within [0, 100], got {q}")
    if not values:
        return None
    ordered = sorted(values)
    rank = (len(ordered) - 1) * q / 100.0
    lower, upper = math.floor(rank), math.ceil(rank)
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (rank - lower)


def _share(part: int, whole: int) -> float:
    return part / whole


def _optional_share(part: int, whole: int) -> float | None:
    return part / whole if whole else None


def _exact_match_rate(outcomes: Sequence[ExampleOutcome]) -> float:
    return _share(sum(outcome.exact_match for outcome in outcomes), len(outcomes))


def _field_recall(alignments: Sequence[TransactionAlignment]) -> FieldScores:
    gold_count = sum(len(a.pairs) + len(a.unmatched_gold) for a in alignments)
    return _field_scores(alignments, gold_count)


def _field_precision(alignments: Sequence[TransactionAlignment]) -> FieldScores:
    predicted_count = sum(len(a.pairs) + len(a.unmatched_predicted) for a in alignments)
    return _field_scores(alignments, predicted_count)


def _field_scores(alignments: Sequence[TransactionAlignment], whole: int) -> FieldScores:
    pairs = [pair for alignment in alignments for pair in alignment.pairs]
    return FieldScores(
        amount=_optional_share(sum(p.amount_correct for p in pairs), whole),
        category=_optional_share(sum(p.category_correct for p in pairs), whole),
        type=_optional_share(sum(p.type_correct for p in pairs), whole),
        item=_optional_share(sum(p.item_correct for p in pairs), whole),
    )


@dataclass
class _CategoryTally:
    true_positive: Counter[Category]
    false_positive: Counter[Category]
    false_negative: Counter[Category]

    @classmethod
    def from_alignments(cls, alignments: Iterable[TransactionAlignment]) -> "_CategoryTally":
        tally = cls(Counter(), Counter(), Counter())
        for alignment in alignments:
            for pair in alignment.pairs:
                if pair.category_correct:
                    tally.true_positive[pair.gold.category] += 1
                else:
                    tally.false_negative[pair.gold.category] += 1
                    tally.false_positive[pair.predicted.category] += 1
            tally.false_negative.update(t.category for t in alignment.unmatched_gold)
            tally.false_positive.update(t.category for t in alignment.unmatched_predicted)
        return tally

    def score(self, category: Category) -> CategoryScore:
        hits = self.true_positive[category]
        support = hits + self.false_negative[category]
        predicted = hits + self.false_positive[category]
        return CategoryScore(
            support=support,
            predicted=predicted,
            precision=_optional_share(hits, predicted),
            recall=_optional_share(hits, support),
            f1=_share(2 * hits, support + predicted),
        )

    def present(self) -> list[Category]:
        seen = self.true_positive + self.false_positive + self.false_negative
        return [category for category in Category if seen[category]]


def _category_scores(alignments: Sequence[TransactionAlignment]) -> dict[Category, CategoryScore]:
    tally = _CategoryTally.from_alignments(alignments)
    return {category: tally.score(category) for category in tally.present()}


def _macro_f1(scores: Iterable[CategoryScore]) -> float | None:
    f1_scores = [score.f1 for score in scores]
    return fmean(f1_scores) if f1_scores else None


def _stage_order(outcomes: Sequence[ExampleOutcome]) -> list[str]:
    names = [attempt.stage for outcome in outcomes for attempt in outcome.result.attempts]
    names += [o.result.decided_by for o in outcomes if o.result.decided_by is not None]
    return list(dict.fromkeys(names))


def _coverage(outcomes: Sequence[ExampleOutcome]) -> dict[str, float]:
    decided = Counter(outcome.result.decided_by or UNRESOLVED for outcome in outcomes)
    names = [*_stage_order(outcomes), UNRESOLVED]
    return {name: _share(decided[name], len(outcomes)) for name in names}


def _stage_metrics(outcomes: Sequence[ExampleOutcome]) -> tuple[StageMetrics, ...]:
    return tuple(_single_stage_metrics(name, outcomes) for name in _stage_order(outcomes))


def _single_stage_metrics(name: str, outcomes: Sequence[ExampleOutcome]) -> StageMetrics:
    attempts = _attempts_of(name, outcomes)
    outcome_counts = Counter(attempt.outcome for attempt in attempts)
    decided = [outcome for outcome in outcomes if outcome.result.decided_by == name]
    return StageMetrics(
        name=name,
        attempts=len(attempts),
        outcomes={outcome: outcome_counts[outcome] for outcome in Outcome},
        decided=len(decided),
        precision=_optional_share(sum(o.exact_match for o in decided), len(decided)),
        latency=latency_summary([attempt.latency_ms for attempt in attempts]),
    )


def _attempts_of(stage: str, outcomes: Sequence[ExampleOutcome]) -> list[StageAttempt]:
    return [
        attempt
        for outcome in outcomes
        for attempt in outcome.result.attempts
        if attempt.stage == stage
    ]


def latency_summary(latencies_ms: Sequence[float]) -> LatencySummary:
    return LatencySummary(
        p50_ms=percentile(latencies_ms, 50),
        p95_ms=percentile(latencies_ms, 95),
        p99_ms=percentile(latencies_ms, 99),
    )


def _total_usage(results: Iterable[ParseResult]) -> Usage:
    return reduce(lambda total, result: total + result.usage, results, Usage())


def _usage_summary(outcomes: Sequence[ExampleOutcome], total: Usage) -> UsageSummary:
    count = len(outcomes)
    with_llm_call = sum(outcome.result.usage.llm_calls > 0 for outcome in outcomes)
    return UsageSummary(
        total=UsageTotals.from_usage(total),
        per_example=UsageAverages(
            llm_calls=total.llm_calls / count,
            input_tokens=total.input_tokens / count,
            output_tokens=total.output_tokens / count,
            embedding_tokens=total.embedding_tokens / count,
        ),
        llm_call_rate=_share(with_llm_call, count),
    )


def _llm_signals(outcomes: Sequence[ExampleOutcome], stage: str) -> LLMSignals:
    attempts = _attempts_of(stage, outcomes)
    count = len(attempts)
    outcome_counts = Counter(attempt.outcome for attempt in attempts)
    errors = sum(outcome_counts[outcome] for outcome in LLM_ERROR_OUTCOMES)
    calls = sum(attempt.usage.llm_calls for attempt in attempts)
    return LLMSignals(
        stage=stage,
        attempts=count,
        calls_per_attempt=_optional_share(calls, count),
        invalid_rate=_optional_share(outcome_counts[Outcome.INVALID], count),
        failed_rate=_optional_share(outcome_counts[Outcome.FAILED], count),
        error_rate=_optional_share(errors, count),
    )


def _confusion_matrix(
    alignments: Sequence[TransactionAlignment],
) -> dict[Category, dict[Category, int]]:
    counts = Counter(
        (pair.gold.category, pair.predicted.category)
        for alignment in alignments
        for pair in alignment.pairs
    )
    matrix: dict[Category, dict[Category, int]] = {}
    for gold in Category:
        row = {predicted: counts[gold, predicted] for predicted in Category}
        if any(row.values()):
            matrix[gold] = {predicted: n for predicted, n in row.items() if n}
    return matrix


def _tag_metrics(outcomes: Sequence[ExampleOutcome]) -> dict[str, TagMetrics]:
    tags = sorted({tag for outcome in outcomes for tag in outcome.example.tags})
    return {tag: _single_tag_metrics(tag, outcomes) for tag in tags}


def _single_tag_metrics(tag: str, outcomes: Sequence[ExampleOutcome]) -> TagMetrics:
    tagged = [outcome for outcome in outcomes if tag in outcome.example.tags]
    return TagMetrics(example_count=len(tagged), record_exact_match=_exact_match_rate(tagged))


def _per_cost_unit(cost_total: float | None, example_count: int) -> float | None:
    if cost_total is None:
        return None
    return cost_total / example_count * EXAMPLES_PER_COST_UNIT
