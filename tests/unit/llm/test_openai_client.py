from typing import Any
from unittest.mock import MagicMock

import openai
import pytest
from openai.types.chat import ChatCompletion

from baanbanchi.llm import ChatMessage, LLMError, LLMRequest, LLMResponse, OpenAIClient

REQUEST = LLMRequest(
    model="gpt-4o-mini",
    messages=(
        ChatMessage("system", "rules"),
        ChatMessage("user", "ค่าข้าว 50"),
        ChatMessage("assistant", "{}"),
    ),
    temperature=0.0,
    response_format={"type": "json_object"},
)


def _completion(
    content: str | None = '{"transactions": []}',
    usage: dict[str, int] | None = None,
    choices: bool = True,
) -> ChatCompletion:
    message: dict[str, Any] = {"role": "assistant", "content": content, "refusal": None}
    payload: dict[str, Any] = {
        "id": "chatcmpl-1",
        "object": "chat.completion",
        "created": 0,
        "model": "gpt-4o-mini",
        "choices": ([{"index": 0, "finish_reason": "stop", "message": message}] if choices else []),
    }
    if usage is not None:
        payload["usage"] = usage
    return ChatCompletion.model_validate(payload)


def _sdk(returns: ChatCompletion | None = None, raises: Exception | None = None) -> MagicMock:
    sdk = MagicMock()
    sdk.chat.completions.create.return_value = returns
    sdk.chat.completions.create.side_effect = raises
    return sdk


class FakeClock:
    def __init__(self, *readings: float) -> None:
        self._readings = list(readings)

    def __call__(self) -> float:
        return self._readings.pop(0)


def test_maps_request_and_reads_usage_and_latency() -> None:
    usage = {"prompt_tokens": 120, "completion_tokens": 30, "total_tokens": 150}
    sdk = _sdk(_completion(usage=usage))

    response = OpenAIClient(sdk, clock=FakeClock(10.0, 10.25)).complete(REQUEST)

    assert response == LLMResponse(
        '{"transactions": []}', input_tokens=120, output_tokens=30, latency_ms=250.0
    )
    sdk.chat.completions.create.assert_called_once_with(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": "rules"},
            {"role": "user", "content": "ค่าข้าว 50"},
            {"role": "assistant", "content": "{}"},
        ],
        temperature=0.0,
        response_format={"type": "json_object"},
    )


def test_omits_response_format_when_absent() -> None:
    sdk = _sdk(_completion())
    request = LLMRequest("gpt-4o-mini", (ChatMessage("user", "hi"),), 0.0, None)

    OpenAIClient(sdk).complete(request)

    assert sdk.chat.completions.create.call_args.kwargs["response_format"] is openai.omit


def test_missing_usage_counts_as_zero_tokens() -> None:
    response = OpenAIClient(_sdk(_completion())).complete(REQUEST)

    assert (response.input_tokens, response.output_tokens) == (0, 0)


@pytest.mark.parametrize(
    "error",
    [
        openai.APIConnectionError(request=MagicMock()),
        openai.APITimeoutError(request=MagicMock()),
        openai.RateLimitError("slow down", response=MagicMock(), body=None),
        openai.AuthenticationError("bad key", response=MagicMock(), body=None),
    ],
    ids=["connection", "timeout", "rate-limit", "auth"],
)
def test_sdk_errors_become_llm_errors(error: openai.OpenAIError) -> None:
    with pytest.raises(LLMError, match=type(error).__name__) as raised:
        OpenAIClient(_sdk(raises=error)).complete(REQUEST)

    assert raised.value.__cause__ is error


@pytest.mark.parametrize(
    ("completion", "message"),
    [
        (_completion(choices=False), "no choices"),
        (_completion(content=None), "no content"),
    ],
)
def test_unusable_completions_become_llm_errors(completion: ChatCompletion, message: str) -> None:
    with pytest.raises(LLMError, match=message):
        OpenAIClient(_sdk(completion)).complete(REQUEST)
