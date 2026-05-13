"""
HookRegistry — register functions to run before/after tool execution.

Mirrors Claude Code's PreToolUse / PostToolUse hook events.

Certification concepts:
  - Hooks as an interception mechanism at tool boundaries
  - Pre-hooks can BLOCK execution (return HookEvent with blocked=True)
  - Post-hooks can transform or audit results
  - Hook chains: multiple hooks per event, run in registration order
"""
from __future__ import annotations

from collections import defaultdict
from typing import Callable

from rich.console import Console

from core.types import HookEvent

console = Console()

# Event type constants (mirrors Claude Code hook events)
PRE_TOOL_USE = "pre_tool"
POST_TOOL_USE = "post_tool"


class HookRegistry:
    """Central registry for pre- and post-tool hooks."""

    def __init__(self):
        self._hooks: dict[str, list[Callable[[HookEvent], HookEvent]]] = defaultdict(list)

    def register(
        self,
        event_type: str,
        fn: Callable[[HookEvent], HookEvent],
        *,
        tool_names: list[str] | None = None,
    ):
        """
        Register `fn` to run on `event_type`.

        If `tool_names` is provided, the hook only fires for those tools.
        """
        key = event_type if tool_names is None else f"{event_type}:{','.join(sorted(tool_names))}"
        self._hooks[event_type].append((fn, tool_names))

    def fire_pre(self, tool_name: str, tool_input: dict) -> HookEvent:
        """
        Fire all PRE_TOOL_USE hooks. Returns the (possibly modified) event.
        If any hook sets event.blocked=True, execution should be halted.
        """
        event = HookEvent(
            event_type=PRE_TOOL_USE,
            tool_name=tool_name,
            tool_input=tool_input,
        )
        for fn, tool_filter in self._hooks.get(PRE_TOOL_USE, []):
            if tool_filter is None or tool_name in tool_filter:
                event = fn(event)
                if event.blocked:
                    console.print(f"[red]🚫 Hook BLOCKED tool '{tool_name}': {event.reason}[/red]")
                    return event
        return event

    def fire_post(self, tool_name: str, tool_input: dict, tool_result: str) -> HookEvent:
        """Fire all POST_TOOL_USE hooks. Returns the (possibly modified) event."""
        event = HookEvent(
            event_type=POST_TOOL_USE,
            tool_name=tool_name,
            tool_input=tool_input,
            tool_result=tool_result,
        )
        for fn, tool_filter in self._hooks.get(POST_TOOL_USE, []):
            if tool_filter is None or tool_name in tool_filter:
                event = fn(event)
        return event

    def clear(self):
        self._hooks.clear()


# Global registry (shared across the app)
registry = HookRegistry()
