"""
BaseAgent — foundational pattern for all agents.

Certification concepts:
  - Agent = model + tools + system prompt + memory (conversation history)
  - Agents are stateful: maintain message history across turns
  - run() executes a single task; chat() is multi-turn
  - Every tool call goes through hooked_dispatch():
        pre-hook → execute → post-hook → result back to Claude

Prompt caching:
  - system_prompt (str) is converted to a cached list[dict] via cached_system()
  - This adds cache_control: {type: "ephemeral"} to the last content block
  - The API caches everything up to and including that block
  - On repeated calls with the same system prompt, the prefix is read from
    cache instead of being re-processed — saves tokens and latency
  - Render order the API uses: tools → system → messages
    Keep stable content (system prompt) before the marker; volatile content
    (dynamic user messages) comes after and is never cached
"""
from __future__ import annotations

import sys
import os

_ROOT = os.path.join(os.path.dirname(__file__), "..")
_AGENTS_DIR = os.path.dirname(__file__)
for _p in [_ROOT, _AGENTS_DIR]:
    if _p not in sys.path:
        sys.path.insert(0, _p)

from abc import ABC, abstractmethod
from rich.console import Console

import config
from core import client as api
from core.loader import load_module
from core.types import AgentResult, ToolCall

_defs    = load_module("01_tools",   "definitions.py")
_impls   = load_module("01_tools",   "implementations.py")
_hooks   = load_module("04_hooks",   "registry.py")
_caching = load_module("06_context", "caching.py")

TOOL_DEFINITIONS = _defs.TOOL_DEFINITIONS
dispatch         = _impls.dispatch
hook_registry    = _hooks.registry    # shared HookRegistry instance
cached_system    = _caching.cached_system  # wraps str → list[dict] with cache_control

console = Console()


def hooked_dispatch(tool_name: str, tool_input: dict) -> tuple[str, bool]:
    """
    Single dispatch point used by every agent's tool loop:

        pre_hook  → validate / rate-limit / log
                    → if blocked: return error result (is_error=True)
        execute   → call the real Python tool function
        post_hook → audit / scrub PII / detect errors

    Returns (result_text, is_error).
    is_error=True tells Claude the tool failed so it can adjust strategy.
    """
    # 1. PRE-HOOK
    pre = hook_registry.fire_pre(tool_name, tool_input)
    if pre.blocked:
        error_msg = f"[BLOCKED by pre-hook] {pre.reason}"
        console.print(f"[red][hook] Blocked '{tool_name}': {pre.reason}[/red]")
        return error_msg, True

    # 2. EXECUTE
    result = dispatch(tool_name, tool_input)

    # 3. POST-HOOK  (may transform the result, e.g. PII scrubbing)
    post = hook_registry.fire_post(tool_name, tool_input, result)
    final = post.tool_result if post.tool_result is not None else result
    is_error = final.startswith("[ERROR]")
    return final, is_error


class BaseAgent(ABC):
    name: str  = "BaseAgent"
    model: str = config.DEFAULT_MODEL

    def __init__(self):
        self._history: list[dict] = []

    @property
    @abstractmethod
    def system_prompt(self) -> str: ...

    @property
    def tools(self) -> list[dict]:
        return TOOL_DEFINITIONS

    def run(self, task: str, *, max_iterations: int = 5,
            _mock_sequence: list[list[dict]] | None = None) -> AgentResult:
        """
        Execute a task through the agentic tool loop.

        Tool calls are routed through hooked_dispatch() so pre/post hooks
        fire automatically on every iteration.
        """
        messages: list[dict] = [{"role": "user", "content": task}]
        mock_seq = list(_mock_sequence or [])
        all_tool_calls: list[ToolCall] = []

        for _ in range(max_iterations):
            mock_calls = mock_seq.pop(0) if mock_seq else None
            response = api.call(
                messages,
                model=self.model,
                system=cached_system(self.system_prompt),  # cached list[dict]
                tools=self.tools,
                _mock_tool_calls=mock_calls,
            )

            stop_reason = response.get("stop_reason", "end_turn")
            content     = response.get("content", [])
            messages.append({"role": "assistant", "content": content})

            if stop_reason == "end_turn":
                text = next((b["text"] for b in content if b.get("type") == "text"), "")
                return AgentResult(
                    agent_name=self.name, model=self.model, task=task,
                    output=text or "[MOCK done]", tool_calls=all_tool_calls,
                )

            # ---- Tool calls go through pre → execute → post ----
            results: list[dict] = []
            for block in content:
                if block.get("type") != "tool_use":
                    continue
                tc = ToolCall(id=block["id"], name=block["name"], input=block["input"])
                all_tool_calls.append(tc)

                result_text, is_error = hooked_dispatch(tc.name, tc.input)

                results.append({
                    "type":        "tool_result",
                    "tool_use_id": tc.id,
                    "content":     result_text,
                    "is_error":    is_error,   # Claude sees this and adjusts strategy
                })

            messages.append({"role": "user", "content": results})

        return AgentResult(agent_name=self.name, model=self.model, task=task,
                           output="[max iterations reached]", tool_calls=all_tool_calls)

    def chat(self, user_message: str) -> str:
        """Multi-turn conversation — no tool loop, no hooks."""
        self._history.append({"role": "user", "content": user_message})
        response = api.call(self._history, model=self.model, system=cached_system(self.system_prompt))
        content = response.get("content", [])
        text = next((b["text"] for b in content if b.get("type") == "text"), "[MOCK]")
        self._history.append({"role": "assistant", "content": content})
        return text

    def reset(self):
        self._history.clear()
