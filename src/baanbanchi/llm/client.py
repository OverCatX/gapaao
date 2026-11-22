import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Literal, Protocol

from baanbanchi.pipeline.stage import StageError

Role = Literal["system", "user", "assistant"]


class LLMError(StageError):
    pass


@dataclass(frozen=True, slots=True)
class ChatMessage:
    role: Role
    content: str


@dataclass(frozen=True, slots=True)
class LLMRequest:
    model: str
    messages: tuple[ChatMessage, ...]
    temperature: float
    response_format: Mapping[str, Any] | None

    def to_payload(self) -> dict[str, Any]:
        return {
            "model": self.model,
            "messages": [
                {"role": message.role, "content": message.content} for message in self.messages
            ],
            "temperature": self.temperature,
            "response_format": (
                None if self.response_format is None else dict(self.response_format)
            ),
        }

    def fingerprint(self) -> str:
        canonical = json.dumps(
            self.to_payload(), sort_keys=True, ensure_ascii=False, separators=(",", ":")
        )
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class LLMResponse:
    content: str
    input_tokens: int
    output_tokens: int
    latency_ms: float = 0.0


class LLMClient(Protocol):
    def complete(self, request: LLMRequest) -> LLMResponse: ...
