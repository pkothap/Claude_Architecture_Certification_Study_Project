"""
Anthropic client factory.

In MOCK_MODE the client object is a lightweight stub that never touches the
network — every module imports _call() / _call_stream() from here so mocking
is centralised in one place.
"""
from __future__ import annotations

import json
import time
import uuid
from typing import Any, Generator

import config

# ---------------------------------------------------------------------------
# Real client (only instantiated when not in mock mode)
# ---------------------------------------------------------------------------
_real_client = None

def get_client():
    global _real_client
    if _real_client is None:
        import anthropic
        _real_client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    return _real_client


# ---------------------------------------------------------------------------
# Mock helpers
# ---------------------------------------------------------------------------

def _mock_text_response(prompt_summary: str, tool_calls: list[dict] | None = None) -> dict:
    """Return a dict that looks like an anthropic.Message."""
    content = []
    if tool_calls:
        for tc in tool_calls:
            content.append({
                "type": "tool_use",
                "id": f"toolu_{uuid.uuid4().hex[:8]}",
                "name": tc["name"],
                "input": tc["input"],
            })
    else:
        content.append({
            "type": "text",
            "text": f"[MOCK] Response for: {prompt_summary[:80]}",
        })
    return {
        "id": f"msg_{uuid.uuid4().hex[:8]}",
        "type": "message",
        "role": "assistant",
        "content": content,
        "model": config.DEFAULT_MODEL,
        "stop_reason": "tool_use" if tool_calls else "end_turn",
        "usage": {"input_tokens": 150, "output_tokens": 50},
    }


# ---------------------------------------------------------------------------
# Unified call interface (mock or real)
# ---------------------------------------------------------------------------

def call(
    messages: list[dict],
    *,
    model: str = config.DEFAULT_MODEL,
    system: str = "",
    tools: list[dict] | None = None,
    tool_choice: dict | None = None,
    max_tokens: int = config.MAX_TOKENS,
    thinking: dict | None = None,
    extra_headers: dict | None = None,
    # For mock: optional hint about which tool to pretend to call
    _mock_tool_calls: list[dict] | None = None,
) -> dict:
    if config.MOCK_MODE:
        time.sleep(0.05)   # simulate latency
        last_user = next(
            (m["content"] for m in reversed(messages) if m["role"] == "user"), ""
        )
        summary = last_user if isinstance(last_user, str) else json.dumps(last_user)[:80]
        return _mock_text_response(summary, _mock_tool_calls)

    client = get_client()
    kwargs: dict[str, Any] = dict(
        model=model,
        max_tokens=max_tokens,
        messages=messages,
    )
    if system:
        kwargs["system"] = system
    if tools:
        kwargs["tools"] = tools
    if tool_choice:
        kwargs["tool_choice"] = tool_choice
    if thinking:
        kwargs["thinking"] = thinking
    if extra_headers:
        kwargs["extra_headers"] = extra_headers

    response = client.messages.create(**kwargs)
    return response.model_dump()


def count_tokens(messages: list[dict], system: str = "", tools: list[dict] | None = None) -> int:
    """Return token count (mock returns a plausible estimate)."""
    if config.MOCK_MODE:
        total_chars = sum(
            len(m["content"]) if isinstance(m["content"], str) else len(json.dumps(m["content"]))
            for m in messages
        )
        return total_chars // 4 + 50

    client = get_client()
    kwargs: dict[str, Any] = dict(model=config.DEFAULT_MODEL, messages=messages)
    if system:
        kwargs["system"] = system
    if tools:
        kwargs["tools"] = tools
    resp = client.messages.count_tokens(**kwargs)
    return resp.input_tokens
