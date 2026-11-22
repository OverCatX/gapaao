import dataclasses

import pytest

from baanbanchi.llm import ChatMessage, LLMRequest

REQUEST = LLMRequest(
    model="gpt-4o-mini",
    messages=(ChatMessage("system", "sys"), ChatMessage("user", "ค่าข้าว 50")),
    temperature=0.0,
    response_format={"type": "json_object"},
)
REQUEST_FINGERPRINT = "bb599982a9900544c310289729162872b6ba0e67e31b0f3b00bbc25fb0f012dc"


def test_fingerprint_is_stable_across_runs() -> None:
    assert REQUEST.fingerprint() == REQUEST_FINGERPRINT


def test_equal_requests_share_a_fingerprint() -> None:
    twin = LLMRequest(
        model="gpt-4o-mini",
        messages=(ChatMessage("system", "sys"), ChatMessage("user", "ค่าข้าว 50")),
        temperature=0.0,
        response_format={"type": "json_object"},
    )
    assert twin.fingerprint() == REQUEST.fingerprint()


@pytest.mark.parametrize(
    "changes",
    [
        {"model": "gpt-4o"},
        {"messages": (ChatMessage("user", "ค่าข้าว 50"),)},
        {"messages": (ChatMessage("system", "sys"), ChatMessage("assistant", "ค่าข้าว 50"))},
        {"temperature": 0.5},
        {"response_format": None},
        {"response_format": {"type": "json_schema"}},
    ],
)
def test_any_change_alters_the_fingerprint(changes: dict[str, object]) -> None:
    changed = dataclasses.replace(REQUEST, **changes)  # type: ignore[arg-type]
    assert changed.fingerprint() != REQUEST.fingerprint()


def test_payload_lists_messages_in_order() -> None:
    assert REQUEST.to_payload() == {
        "model": "gpt-4o-mini",
        "messages": [
            {"role": "system", "content": "sys"},
            {"role": "user", "content": "ค่าข้าว 50"},
        ],
        "temperature": 0.0,
        "response_format": {"type": "json_object"},
    }
