from collections.abc import Sequence
from pathlib import Path

import pytest

from baanbanchi.config import OutputMode
from baanbanchi.domain import Category, Transaction, TransactionType
from baanbanchi.llm import (
    ChatMessage,
    LLMError,
    LLMRequest,
    LLMResponse,
    MissingRecordingError,
    RecordingStore,
    ReplayClient,
    ZeroShotPrompt,
    response_format,
)
from baanbanchi.pipeline import (
    GatedStage,
    StageError,
    StageOutput,
    TieredPipeline,
    TransactionValidator,
    Usage,
)
from baanbanchi.stages.llm import LLM_CONFIDENCE, InvalidLLMOutputError, LLMStage

VALID = (
    '{"transactions": [{"item": "ค่าข้าว", "amount_baht": 50, "category": "food", '
    '"type": "expense"}]}'
)
TWO_TRANSACTIONS = (
    '{"transactions": ['
    '{"item": "ค่าข้าว", "amount_baht": 50, "category": "food", "type": "expense"}, '
    '{"item": "เงินเดือน", "amount_baht": 15000, "category": "salary", "type": "income"}]}'
)
EMPTY = '{"transactions": []}'
BROKEN = '{"transactions": [{"item": "ค่าข้าว"'
WRONG_CATEGORY = (
    '{"transactions": [{"item": "ค่าข้าว", "amount_baht": 50, "category": "meal", '
    '"type": "expense"}]}'
)
ZERO_AMOUNT = (
    '{"transactions": [{"item": "ค่าข้าว", "amount_baht": 0, "category": "food", "type": "expense"}]}'
)
NEGATIVE_AMOUNT = ZERO_AMOUNT.replace('"amount_baht": 0', '"amount_baht": -50')
BLANK_ITEM = VALID.replace('"item": "ค่าข้าว"', '"item": "  "')
RICE = Transaction("ค่าข้าว", 5000, Category.FOOD, TransactionType.EXPENSE)


class ScriptedClient:
    def __init__(self, replies: Sequence[str], input_tokens: int = 100) -> None:
        self._replies = list(replies)
        self._input_tokens = input_tokens
        self.requests: list[LLMRequest] = []

    def complete(self, request: LLMRequest) -> LLMResponse:
        self.requests.append(request)
        return LLMResponse(self._replies.pop(0), self._input_tokens, 20)


class FailingClient:
    def complete(self, request: LLMRequest) -> LLMResponse:
        raise LLMError("connection refused")


def _stage(client: ScriptedClient | FailingClient, max_retries: int = 1) -> LLMStage:
    return LLMStage(
        client, ZeroShotPrompt(), "gpt-4o-mini", OutputMode.JSON_SCHEMA, max_retries=max_retries
    )


@pytest.mark.parametrize(
    ("reply", "expected"),
    [
        (VALID, (RICE,)),
        (
            TWO_TRANSACTIONS,
            (
                RICE,
                Transaction("เงินเดือน", 1_500_000, Category.SALARY, TransactionType.INCOME),
            ),
        ),
        (EMPTY, ()),
    ],
)
def test_valid_reply_is_returned_with_full_confidence(
    reply: str, expected: tuple[Transaction, ...]
) -> None:
    output = _stage(ScriptedClient([reply])).run("ค่าข้าว 50")

    assert output == StageOutput(expected, LLM_CONFIDENCE, Usage(1, 100, 20))


@pytest.mark.parametrize("mode", list(OutputMode))
def test_request_carries_model_settings_and_prompt(mode: OutputMode) -> None:
    client = ScriptedClient([VALID])
    stage = LLMStage(client, ZeroShotPrompt(), "gpt-4o", mode, temperature=0.3)

    stage.run("ค่าข้าว 50")

    (request,) = client.requests
    assert request.model == "gpt-4o"
    assert request.temperature == 0.3
    assert request.response_format == response_format(mode)
    assert request.messages == ZeroShotPrompt().build("ค่าข้าว 50")


@pytest.mark.parametrize(
    ("bad_reply", "problem"),
    [
        (BROKEN, "Invalid JSON"),
        (WRONG_CATEGORY, "transactions.0.category"),
        (ZERO_AMOUNT, "transactions.0.amount_baht"),
        (NEGATIVE_AMOUNT, "transactions.0.amount_baht"),
        (BLANK_ITEM, "transactions.0.item"),
    ],
    ids=["broken-json", "wrong-category", "zero-amount", "negative-amount", "blank-item"],
)
def test_invalid_reply_is_retried_with_feedback(bad_reply: str, problem: str) -> None:
    client = ScriptedClient([bad_reply, VALID])

    output = _stage(client, max_retries=1).run("ค่าข้าว 50")

    assert output.transactions == (RICE,)
    assert output.usage == Usage(llm_calls=2, input_tokens=200, output_tokens=40)
    first, retry = client.requests
    assert retry.messages[: len(first.messages)] == first.messages
    bad_turn, feedback = retry.messages[len(first.messages) :]
    assert bad_turn == ChatMessage("assistant", bad_reply)
    assert feedback.role == "user"
    assert problem in feedback.content


@pytest.mark.parametrize("max_retries", [0, 1, 3])
def test_gives_up_after_the_retry_budget(max_retries: int) -> None:
    attempts = max_retries + 1
    client = ScriptedClient([BROKEN] * attempts)

    with pytest.raises(InvalidLLMOutputError, match=f"after {attempts} attempt") as raised:
        _stage(client, max_retries=max_retries).run("ค่าข้าว 50")

    assert len(client.requests) == attempts
    assert raised.value.usage == Usage(attempts, 100 * attempts, 20 * attempts)
    assert isinstance(raised.value, LLMError)


def test_feedback_lists_a_bounded_number_of_problems() -> None:
    many_errors = '{"transactions": [{}, {}, {}]}'
    client = ScriptedClient([many_errors, many_errors])

    with pytest.raises(InvalidLLMOutputError, match=r"and \d+ more"):
        _stage(client, max_retries=1).run("x")


def test_client_errors_propagate_as_stage_errors() -> None:
    with pytest.raises(LLMError, match="connection refused"):
        _stage(FailingClient()).run("ค่าข้าว 50")


def test_negative_retry_budget_is_rejected() -> None:
    with pytest.raises(ValueError, match="max_retries"):
        _stage(ScriptedClient([]), max_retries=-1)


def test_name_is_configurable() -> None:
    client = ScriptedClient([])

    assert _stage(client).name == "llm"
    assert LLMStage(client, ZeroShotPrompt(), "m", OutputMode.JSON_OBJECT, name="gpt").name == "gpt"


class RateLimitedError(LLMError):
    pass


class FailsAfterFirstReplyClient:
    def __init__(self) -> None:
        self._calls = 0
        self.error = RateLimitedError("rate limited", Usage(llm_calls=1))

    def complete(self, request: LLMRequest) -> LLMResponse:
        self._calls += 1
        if self._calls > 1:
            raise self.error
        return LLMResponse(BROKEN, 100, 20)


def test_client_error_during_retry_keeps_its_type_and_the_tokens_already_spent() -> None:
    client = FailsAfterFirstReplyClient()
    stage = LLMStage(client, ZeroShotPrompt(), "m", OutputMode.JSON_SCHEMA)

    with pytest.raises(RateLimitedError, match="rate limited") as raised:
        stage.run("ค่าข้าว 50")

    assert raised.value is client.error
    assert raised.value.usage == Usage(llm_calls=2, input_tokens=100, output_tokens=20)


def _replay_stage(tmp_path: Path) -> LLMStage:
    client = ReplayClient(RecordingStore(tmp_path / "llm.jsonl"))
    return LLMStage(client, ZeroShotPrompt(), "m", OutputMode.JSON_SCHEMA)


def test_a_replay_miss_propagates_out_of_the_stage_untouched(tmp_path: Path) -> None:
    with pytest.raises(MissingRecordingError) as raised:
        _replay_stage(tmp_path).run("ค่าข้าว 50")

    assert type(raised.value) is MissingRecordingError
    assert not isinstance(raised.value, StageError)


def test_a_replay_miss_stops_the_pipeline_instead_of_failing_the_stage(tmp_path: Path) -> None:
    pipeline = TieredPipeline([GatedStage(_replay_stage(tmp_path), 0.5)], TransactionValidator())

    with pytest.raises(MissingRecordingError):
        pipeline.run("ค่าข้าว 50")
