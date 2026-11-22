from baanbanchi.eval import Evaluator
from baanbanchi.pipeline import ParseResult
from tests.unit.eval.builders import dataset, decided, example, tx


class FakeParser:
    def __init__(self, canned: dict[str, ParseResult]) -> None:
        self._canned = canned
        self.seen: list[str] = []

    def run(self, text: str) -> ParseResult:
        self.seen.append(text)
        return self._canned[text]


def test_evaluator_runs_examples_in_dataset_order() -> None:
    examples = [example("b", [tx()], text="ข้าว 50"), example("a", [], text="สวัสดี")]
    canned = {"ข้าว 50": decided("regex", [tx()]), "สวัสดี": decided("regex", [tx()])}
    parser = FakeParser(canned)

    outcomes = Evaluator(parser).run(dataset(examples))

    assert parser.seen == ["ข้าว 50", "สวัสดี"]
    assert [o.example.id for o in outcomes] == ["b", "a"]
    assert [o.result for o in outcomes] == [canned["ข้าว 50"], canned["สวัสดี"]]
    assert [o.exact_match for o in outcomes] == [True, False]


def test_evaluator_reports_progress() -> None:
    examples = [example(f"e{i}", text=f"t{i}") for i in range(3)]
    parser = FakeParser({e.text: decided("regex", []) for e in examples})
    progress: list[tuple[int, int]] = []

    Evaluator(parser).run(
        dataset(examples), on_progress=lambda done, total: progress.append((done, total))
    )

    assert progress == [(1, 3), (2, 3), (3, 3)]
