import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from baanbanchi.llm import (
    ChatMessage,
    LLMRequest,
    LLMResponse,
    MissingRecordingError,
    RecordingClient,
    RecordingStore,
    ReplayClient,
)
from baanbanchi.pipeline import StageError


def _request(text: str) -> LLMRequest:
    return LLMRequest("gpt-4o-mini", (ChatMessage("user", text),), 0.0, None)


class CountingClient:
    def __init__(self) -> None:
        self.calls = 0

    def complete(self, request: LLMRequest) -> LLMResponse:
        self.calls += 1
        return LLMResponse(f"reply to {request.messages[-1].content}", 10, 2)


@pytest.fixture
def path(tmp_path: Path) -> Path:
    return tmp_path / "recordings" / "llm.jsonl"


def test_recorded_responses_replay_from_a_fresh_store(path: Path) -> None:
    inner = CountingClient()
    recorded = RecordingClient(inner, RecordingStore(path)).complete(_request("ค่าข้าว 50"))

    replayed = ReplayClient(RecordingStore(path)).complete(_request("ค่าข้าว 50"))

    assert replayed == recorded == LLMResponse("reply to ค่าข้าว 50", 10, 2)
    assert inner.calls == 1


def test_replay_of_an_unknown_request_names_its_fingerprint_and_the_fix(path: Path) -> None:
    request = _request("never recorded")

    with pytest.raises(MissingRecordingError) as raised:
        ReplayClient(RecordingStore(path)).complete(request)

    assert raised.value.fingerprint == request.fingerprint()
    assert request.fingerprint() in str(raised.value)
    assert "--llm record" in str(raised.value)


def test_a_missing_recording_is_not_a_recoverable_stage_error() -> None:
    assert not issubclass(MissingRecordingError, StageError)
    assert issubclass(MissingRecordingError, LookupError)


def test_recording_reads_through_and_calls_the_inner_client_only_on_a_miss(path: Path) -> None:
    RecordingStore(path).put(_request("ค่าข้าว 50"), LLMResponse("recorded", 7, 3, 400.0))
    inner = CountingClient()
    client = RecordingClient(inner, RecordingStore(path))

    hit = client.complete(_request("ค่าข้าว 50"))
    miss = client.complete(_request("กาแฟ 65"))

    assert hit == LLMResponse("recorded", 7, 3, 400.0)
    assert miss == LLMResponse("reply to กาแฟ 65", 10, 2)
    assert inner.calls == 1
    assert len(RecordingStore(path)) == 2


def test_a_re_record_run_returns_what_replay_will_return(path: Path) -> None:
    requests = [_request("ค่าข้าว 50"), _request("กาแฟ 65")]
    first_run = [
        RecordingClient(CountingClient(), RecordingStore(path)).complete(r) for r in requests
    ]

    rerun_inner = CountingClient()
    rerun = [RecordingClient(rerun_inner, RecordingStore(path)).complete(r) for r in requests]
    replayed = [ReplayClient(RecordingStore(path)).complete(r) for r in requests]

    assert rerun == replayed == first_run
    assert rerun_inner.calls == 0


class RecordingSleep:
    def __init__(self) -> None:
        self.seconds: list[float] = []

    def __call__(self, seconds: float) -> None:
        self.seconds.append(seconds)


def test_replay_sleeps_for_the_recorded_latency_when_simulating(path: Path) -> None:
    RecordingStore(path).put(_request("a"), LLMResponse("{}", 1, 1, latency_ms=250.0))
    sleep = RecordingSleep()
    client = ReplayClient(RecordingStore(path), simulate_latency=True, sleep=sleep)

    response = client.complete(_request("a"))

    assert sleep.seconds == [0.25]
    assert response.latency_ms == 250.0


def test_replay_does_not_sleep_by_default(path: Path) -> None:
    RecordingStore(path).put(_request("a"), LLMResponse("{}", 1, 1, latency_ms=250.0))
    sleep = RecordingSleep()

    ReplayClient(RecordingStore(path), sleep=sleep).complete(_request("a"))

    assert sleep.seconds == []


def test_a_replay_miss_does_not_sleep(path: Path) -> None:
    sleep = RecordingSleep()
    client = ReplayClient(RecordingStore(path), simulate_latency=True, sleep=sleep)

    with pytest.raises(MissingRecordingError):
        client.complete(_request("never recorded"))

    assert sleep.seconds == []


def test_lines_hold_fingerprint_request_and_response(path: Path) -> None:
    request = _request("กาแฟ 65")
    RecordingStore(path).put(request, LLMResponse("{}", 5, 1, latency_ms=812.5))

    (line,) = path.read_text(encoding="utf-8").splitlines()

    assert json.loads(line) == {
        "fingerprint": request.fingerprint(),
        "request": request.to_payload(),
        "response": {"content": "{}", "input_tokens": 5, "output_tokens": 1, "latency_ms": 812.5},
    }


def test_latency_round_trips_through_a_fresh_store(path: Path) -> None:
    request = _request("กาแฟ 65")
    RecordingStore(path).put(request, LLMResponse("{}", 5, 1, latency_ms=812.5))

    assert RecordingStore(path).get(request.fingerprint()) == LLMResponse("{}", 5, 1, 812.5)


def test_lines_recorded_before_latency_load_with_zero_latency(path: Path) -> None:
    request = _request("กาแฟ 65")
    line = {
        "fingerprint": request.fingerprint(),
        "request": request.to_payload(),
        "response": {"content": "{}", "input_tokens": 5, "output_tokens": 1},
    }
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(line) + "\n", encoding="utf-8")

    assert RecordingStore(path).get(request.fingerprint()) == LLMResponse("{}", 5, 1, 0.0)


def test_repeated_requests_are_written_once_and_first_wins(path: Path) -> None:
    store = RecordingStore(path)
    assert store.put(_request("a"), LLMResponse("first", 1, 1)) == LLMResponse("first", 1, 1)
    assert store.put(_request("a"), LLMResponse("second", 1, 1)) == LLMResponse("first", 1, 1)

    assert len(path.read_text(encoding="utf-8").splitlines()) == 1
    assert RecordingStore(path).get(_request("a").fingerprint()) == LLMResponse("first", 1, 1)


def test_writes_append_to_an_existing_file(path: Path) -> None:
    RecordingStore(path).put(_request("a"), LLMResponse("a", 1, 1))
    RecordingStore(path).put(_request("b"), LLMResponse("b", 1, 1))

    assert len(RecordingStore(path)) == 2


def test_store_does_not_touch_the_file_until_used(path: Path) -> None:
    RecordingStore(path)

    assert not path.exists()


@pytest.mark.parametrize(
    "line",
    [
        "not json",
        '{"fingerprint": "x"}',
        '{"fingerprint": "x", "response": {"content": 1}}',
        '{"fingerprint": "x", "response": '
        '{"content": "{}", "input_tokens": 1, "output_tokens": 1, "latency_ms": "slow"}}',
    ],
)
def test_malformed_lines_are_reported_with_their_position(path: Path, line: str) -> None:
    path.parent.mkdir(parents=True)
    path.write_text("\n" + line + "\n", encoding="utf-8")

    with pytest.raises(ValueError, match=r"llm\.jsonl:2"):
        RecordingStore(path).get("x")


def test_concurrent_recording_keeps_every_line_intact(path: Path) -> None:
    store = RecordingStore(path)
    client = RecordingClient(CountingClient(), store)
    texts = [f"item {index}" for index in range(200)]

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda text: client.complete(_request(text)), texts + texts))

    lines = path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == len(texts)
    assert len(RecordingStore(path)) == len(texts)
