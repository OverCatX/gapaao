import time
from collections.abc import Callable
from typing import TYPE_CHECKING, cast

import openai

from baanbanchi.llm.client import ChatMessage, LLMError, LLMRequest, LLMResponse

if TYPE_CHECKING:
    from openai.types.chat import ChatCompletionMessageParam
    from openai.types.chat.completion_create_params import ResponseFormat

REQUEST_TIMEOUT_SECONDS = 30.0
SDK_MAX_RETRIES = 2
MILLISECONDS_PER_SECOND = 1000

Clock = Callable[[], float]


def create_sdk() -> openai.OpenAI:
    return openai.OpenAI(timeout=REQUEST_TIMEOUT_SECONDS, max_retries=SDK_MAX_RETRIES)


class OpenAIClient:
    def __init__(self, sdk: openai.OpenAI, clock: Clock = time.perf_counter) -> None:
        self._sdk = sdk
        self._clock = clock

    def complete(self, request: LLMRequest) -> LLMResponse:
        response_format = (
            openai.omit
            if request.response_format is None
            else cast("ResponseFormat", dict(request.response_format))
        )
        started = self._clock()
        try:
            completion = self._sdk.chat.completions.create(
                model=request.model,
                messages=[_to_sdk_message(message) for message in request.messages],
                temperature=request.temperature,
                response_format=response_format,
            )
        except openai.OpenAIError as error:
            raise LLMError(f"{type(error).__name__}: {error}") from error
        latency_ms = (self._clock() - started) * MILLISECONDS_PER_SECOND

        if not completion.choices:
            raise LLMError("completion returned no choices")
        message = completion.choices[0].message
        if message.content is None:
            raise LLMError(f"completion has no content (refusal: {message.refusal!r})")
        usage = completion.usage
        return LLMResponse(
            content=message.content,
            input_tokens=usage.prompt_tokens if usage else 0,
            output_tokens=usage.completion_tokens if usage else 0,
            latency_ms=latency_ms,
        )


def _to_sdk_message(message: ChatMessage) -> "ChatCompletionMessageParam":
    match message.role:
        case "system":
            return {"role": "system", "content": message.content}
        case "user":
            return {"role": "user", "content": message.content}
        case "assistant":
            return {"role": "assistant", "content": message.content}
