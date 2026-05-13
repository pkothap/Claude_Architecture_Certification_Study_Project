"""
BaseAgent — foundational pattern for all agents.

Certification concepts:
  - Agent = model + tools + system prompt + memory (conversation history)
  - Agents are stateful: maintain message history across turns
  - run() executes a single task; chat() is multi-turn
"""
from __future__ import annotations

import sys
import os

# Allow imports from project root and from 02_agents/ directory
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

_defs = load_module("01_tools", "definitions.py")
_impls = load_module("01_tools", "implementations.py")
TOOL_DEFINITIONS = _defs.TOOL_DEFINITIONS
dispatch = _impls.dispatch

console = Console()


class BaseAgent(ABC):
    name: str = "BaseAgent"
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
        messages: list[dict] = [{"role": "user", "content": task}]
        mock_seq = list(_mock_sequence or [])
        all_tool_calls: list[ToolCall] = []

        for _ in range(max_iterations):
            mock_calls = mock_seq.pop(0) if mock_seq else None
            response = api.call(
                messages,
                model=self.model,
                system=self.system_prompt,
                tools=self.tools,
                _mock_tool_calls=mock_calls,
            )

            stop_reason = response.get("stop_reason", "end_turn")
            content = response.get("content", [])
            messages.append({"role": "assistant", "content": content})

            if stop_reason == "end_turn":
                text = next((b["text"] for b in content if b.get("type") == "text"), "")
                return AgentResult(
                    agent_name=self.name, model=self.model, task=task,
                    output=text or "[MOCK done]", tool_calls=all_tool_calls,
                )

            results = []
            for block in content:
                if block.get("type") != "tool_use":
                    continue
                tc = ToolCall(id=block["id"], name=block["name"], input=block["input"])
                all_tool_calls.append(tc)
                results.append({
                    "type": "tool_result",
                    "tool_use_id": tc.id,
                    "content": dispatch(tc.name, tc.input),
                })
            messages.append({"role": "user", "content": results})

        return AgentResult(agent_name=self.name, model=self.model, task=task,
                          output="[max iterations reached]", tool_calls=all_tool_calls)

    def chat(self, user_message: str) -> str:
        self._history.append({"role": "user", "content": user_message})
        response = api.call(self._history, model=self.model, system=self.system_prompt)
        content = response.get("content", [])
        text = next((b["text"] for b in content if b.get("type") == "text"), "[MOCK]")
        self._history.append({"role": "assistant", "content": content})
        return text

    def reset(self):
        self._history.clear()
