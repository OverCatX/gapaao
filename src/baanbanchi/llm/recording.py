import json
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from baanbanchi.llm.client import LLMClient, LLMRequest, LLMResponse

MILLISECONDS_PER_SECOND = 1000

Sleep = Callable[[float], None]


class MissingRecordingError(LookupError):
    """Fatal in replay: the run cannot be scored without every recorded response."""

    def __init__(self, fingerprint: str) -> None:
        super().__init__(
            f"no recorded response for request {fingerprint}; re-run with --llm record to record it"
        )
        self.fingerprint = fingerprint


class RecordingStore:
    """Append-only JSONL of request/response pairs; the first recording of a fingerprint wins."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._lock = threading.Lock()
        self._responses: dict[str, LLMResponse] | None = None

    @property
    def path(self) -> Path:
        return self._path

    def load(self) -> None:
        """Reads the file now, so a malformed one fails before a run starts rather than midway."""
        with self._lock:
            self._loaded()

    def get(self, fingerprint: str) -> LLMResponse | None:
        with self._lock:
            return self._loaded().get(fingerprint)

    def put(self, request: LLMRequest, response: LLMResponse) -> LLMResponse:
        """Returns the response now on record, which is the earlier one if there was one."""
        fingerprint = request.fingerprint()
        with self._lock:
            responses = self._loaded()
            if (recorded := responses.get(fingerprint)) is not None:
                return recorded
            line = {
                "fingerprint": fingerprint,
                "request": request.to_payload(),
                "response": _response_to_payload(response),
            }
            self._append(json.dumps(line, ensure_ascii=False, sort_keys=True))
            responses[fingerprint] = response
            return response

    def __len__(self) -> int:
        with self._lock:
            return len(self._loaded())

    def _loaded(self) -> dict[str, LLMResponse]:
        if self._responses is None:
            self._responses = self._read()
        return self._responses

    def _read(self) -> dict[str, LLMResponse]:
        responses: dict[str, LLMResponse] = {}
        if not self._path.exists():
            return responses
        with self._path.open(encoding="utf-8") as handle:
            for number, line in enumerate(handle, start=1):
                if not line.strip():
                    continue
                try:
                    record = json.loads(line)
                    response = _response_from_payload(record["response"])
                    responses.setdefault(str(record["fingerprint"]), response)
                except (ValueError, KeyError, TypeError) as error:
                    raise ValueError(f"{self._path}:{number}: malformed recording") from error
        return responses

    def _append(self, line: str) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._path.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")


class RecordingClient:
    """Read-through: serves recorded responses and calls the inner client only on a miss."""

    def __init__(self, inner: LLMClient, store: RecordingStore) -> None:
        self._inner = inner
        self._store = store

    def complete(self, request: LLMRequest) -> LLMResponse:
        if (recorded := self._store.get(request.fingerprint())) is not None:
            return recorded
        return self._store.put(request, self._inner.complete(request))


class ReplayClient:
    def __init__(
        self,
        store: RecordingStore,
        *,
        simulate_latency: bool = False,
        sleep: Sleep = time.sleep,
    ) -> None:
        self._store = store
        self._simulate_latency = simulate_latency
        self._sleep = sleep

    def complete(self, request: LLMRequest) -> LLMResponse:
        fingerprint = request.fingerprint()
        response = self._store.get(fingerprint)
        if response is None:
            raise MissingRecordingError(fingerprint)
        if self._simulate_latency:
            self._sleep(response.latency_ms / MILLISECONDS_PER_SECOND)
        return response


def _response_to_payload(response: LLMResponse) -> dict[str, Any]:
    return {
        "content": response.content,
        "input_tokens": response.input_tokens,
        "output_tokens": response.output_tokens,
        "latency_ms": response.latency_ms,
    }


def _response_from_payload(payload: Any) -> LLMResponse:
    content, input_tokens, output_tokens = (
        payload["content"],
        payload["input_tokens"],
        payload["output_tokens"],
    )
    latency_ms = payload.get("latency_ms", 0.0)
    if not (
        isinstance(content, str)
        and _is_int(input_tokens)
        and _is_int(output_tokens)
        and _is_number(latency_ms)
    ):
        raise TypeError("response fields have unexpected types")
    return LLMResponse(content, input_tokens, output_tokens, float(latency_ms))


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: object) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)
