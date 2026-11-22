from pydantic import ValidationError

from baanbanchi.config import OutputMode
from baanbanchi.llm.client import ChatMessage, LLMClient, LLMError, LLMRequest, LLMResponse
from baanbanchi.llm.prompts import PromptBuilder
from baanbanchi.llm.schema import LLMOutput, response_format
from baanbanchi.pipeline.stage import StageOutput, Usage

LLM_CONFIDENCE = 1.0
MAX_REPORTED_ERRORS = 3


class InvalidLLMOutputError(LLMError):
    pass


class LLMStage:
    def __init__(
        self,
        client: LLMClient,
        prompt: PromptBuilder,
        model: str,
        output: OutputMode,
        *,
        temperature: float = 0.0,
        max_retries: int = 1,
        name: str = "llm",
    ) -> None:
        if max_retries < 0:
            raise ValueError(f"max_retries must not be negative, got {max_retries}")
        self._client = client
        self._prompt = prompt
        self._model = model
        self._response_format = response_format(output)
        self._temperature = temperature
        self._max_retries = max_retries
        self._name = name

    @property
    def name(self) -> str:
        return self._name

    def run(self, text: str) -> StageOutput:
        messages = self._prompt.build(text)
        usage = Usage()
        attempts = self._max_retries + 1
        problem = ""
        for _ in range(attempts):
            try:
                response = self._client.complete(self._request(messages))
            except LLMError as error:
                error.usage = usage + error.usage
                raise
            usage += _usage_of(response)
            try:
                parsed = LLMOutput.model_validate_json(response.content)
            except ValidationError as error:
                problem = _describe(error)
                messages = (*messages, *_correction(response.content, problem))
                continue
            return StageOutput(parsed.to_domain(), LLM_CONFIDENCE, usage)
        raise InvalidLLMOutputError(f"invalid output after {attempts} attempt(s): {problem}", usage)

    def _request(self, messages: tuple[ChatMessage, ...]) -> LLMRequest:
        return LLMRequest(
            model=self._model,
            messages=messages,
            temperature=self._temperature,
            response_format=self._response_format,
        )


def _usage_of(response: LLMResponse) -> Usage:
    return Usage(
        llm_calls=1, input_tokens=response.input_tokens, output_tokens=response.output_tokens
    )


def _describe(error: ValidationError) -> str:
    details = error.errors(include_url=False)
    described = [
        f"{'.'.join(str(part) for part in detail['loc']) or '<root>'}: {detail['msg']}"
        for detail in details[:MAX_REPORTED_ERRORS]
    ]
    remaining = len(details) - len(described)
    if remaining > 0:
        described.append(f"and {remaining} more")
    return "; ".join(described)


def _correction(bad_reply: str, problem: str) -> tuple[ChatMessage, ChatMessage]:
    instruction = (
        f"Your reply did not match the required format: {problem}. "
        "Reply again with only the corrected JSON object."
    )
    return ChatMessage("assistant", bad_reply), ChatMessage("user", instruction)
