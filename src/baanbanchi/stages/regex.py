from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise

from baanbanchi.domain import Category, Transaction, normalize
from baanbanchi.parsing import detect_type, extract_item
from baanbanchi.parsing.ports import AmountExtractor, AmountSpan, CategoryClassifier
from baanbanchi.pipeline.stage import ABSTAIN, StageOutput, StageResult

SINGLE_KNOWN_CATEGORY_CONFIDENCE = 0.95
SINGLE_UNKNOWN_CATEGORY_CONFIDENCE = 0.5
MULTI_KNOWN_CATEGORY_CONFIDENCE = 0.8
MULTI_UNKNOWN_CATEGORY_CONFIDENCE = 0.4


@dataclass(frozen=True, slots=True)
class _Segment:
    text: str
    span: AmountSpan


@dataclass(frozen=True, slots=True)
class _Classified:
    transaction: Transaction
    category_known: bool


class RegexStage:
    def __init__(
        self,
        extractor: AmountExtractor,
        classifier: CategoryClassifier,
        name: str = "regex",
    ) -> None:
        self._extractor = extractor
        self._classifier = classifier
        self._name = name

    @property
    def name(self) -> str:
        return self._name

    def run(self, text: str) -> StageResult:
        normalized = normalize(text)
        spans = sorted(self._extractor.extract(normalized), key=lambda span: span.start)
        if not spans:
            return ABSTAIN
        classified: list[_Classified] = []
        for segment in _split_segments(normalized, spans):
            entry = self._classify(segment)
            if entry is None:
                return ABSTAIN
            classified.append(entry)
        transactions = tuple(entry.transaction for entry in classified)
        all_known = all(entry.category_known for entry in classified)
        return StageOutput(transactions, _confidence(len(transactions), all_known=all_known))

    def _classify(self, segment: _Segment) -> _Classified | None:
        item = extract_item(segment.text, [segment.span])
        if not item:
            return None
        category = self._classifier.classify(item)
        transaction = Transaction(
            item=item,
            amount_satang=segment.span.amount_satang,
            category=category or Category.OTHER,
            type=detect_type(segment.text, category),
        )
        return _Classified(transaction, category_known=category is not None)


def _split_segments(text: str, spans: Sequence[AmountSpan]) -> list[_Segment]:
    bounds = list(pairwise([0, *_cut_points(text, spans), len(text)]))
    return [
        _Segment(text[start:end], _shift(span, start))
        for (start, end), span in zip(bounds, spans, strict=True)
    ]


def _cut_points(text: str, spans: Sequence[AmountSpan]) -> list[int]:
    # "ข้าว 50 กาแฟ 60" closes each item with its amount; "50 ข้าว 60 กาแฟ" opens it.
    if extract_item(text[: spans[0].start], []):
        return [span.end for span in spans[:-1]]
    return [span.start for span in spans[1:]]


def _shift(span: AmountSpan, offset: int) -> AmountSpan:
    return AmountSpan(span.amount_satang, span.start - offset, span.end - offset)


def _confidence(transaction_count: int, *, all_known: bool) -> float:
    if transaction_count == 1:
        return SINGLE_KNOWN_CATEGORY_CONFIDENCE if all_known else SINGLE_UNKNOWN_CATEGORY_CONFIDENCE
    return MULTI_KNOWN_CATEGORY_CONFIDENCE if all_known else MULTI_UNKNOWN_CATEGORY_CONFIDENCE
