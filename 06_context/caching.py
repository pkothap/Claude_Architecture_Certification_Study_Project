"""
Prompt caching — cache_control breakpoint placement.

Certification concepts:
  - Render order: tools → system → messages
  - cache_control goes on the LAST item in each stable prefix
  - Volatile content (timestamps, user queries) goes AFTER the last breakpoint
  - Prefix invalidation: any change before a breakpoint busts the cache
"""
from __future__ import annotations

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from copy import deepcopy

from rich.console import Console
from rich.panel import Panel
from rich.syntax import Syntax

import config
from core.loader import load_module

_defs = load_module("01_tools", "definitions.py")

console = Console()

CACHE_BREAKPOINT = {"type": "ephemeral"}

# ---------------------------------------------------------------------------
# Helper: attach cache_control to the last tool in a list
# ---------------------------------------------------------------------------

def cache_tools(tool_defs: list[dict]) -> list[dict]:
    """Return a copy of tool_defs with cache_control on the last tool."""
    tools = deepcopy(tool_defs)
    if tools:
        tools[-1]["cache_control"] = CACHE_BREAKPOINT
    return tools


# ---------------------------------------------------------------------------
# Helper: build a cached system prompt
# ---------------------------------------------------------------------------

def cached_system(prompt: str) -> list[dict]:
    """Return system as a list with cache_control on the last block."""
    return [{"type": "text", "text": prompt, "cache_control": CACHE_BREAKPOINT}]


# ---------------------------------------------------------------------------
# Helper: build messages with cache_control on the last stable turn
# ---------------------------------------------------------------------------

def messages_with_cache(
    history: list[dict],
    new_user_message: str,
    *,
    cache_last_n: int = 1,
) -> list[dict]:
    """
    Add cache_control to the last `cache_last_n` turns in history,
    then append the new (volatile) user message without cache_control.
    """
    msgs = deepcopy(history)
    # Mark the last stable turns
    cached_count = 0
    for msg in reversed(msgs):
        if cached_count >= cache_last_n:
            break
        content = msg.get("content")
        if isinstance(content, str):
            msg["content"] = [
                {"type": "text", "text": content, "cache_control": CACHE_BREAKPOINT}
            ]
        elif isinstance(content, list) and content:
            content[-1]["cache_control"] = CACHE_BREAKPOINT
        cached_count += 1

    msgs.append({"role": "user", "content": new_user_message})
    return msgs


def demo():
    console.rule("[bold]06b · Prompt Caching[/bold]")

    console.print(Panel(
        "[bold]Cache placement rule:[/bold]\n"
        "  Render order → [cyan]tools[/cyan] → [cyan]system[/cyan] → [cyan]messages[/cyan]\n"
        "  Put cache_control on the LAST item of each STABLE prefix.\n"
        "  Volatile content (dynamic user queries) comes AFTER the last breakpoint.\n"
        "\n"
        "[bold]Why:[/bold] Any byte change before a breakpoint invalidates everything after it.\n"
        "  Keep frozen content first, volatile content last.",
        title="Cache Strategy",
        expand=False,
    ))

    # Show what cached tools look like
    cached = cache_tools(_defs.TOOL_DEFINITIONS)
    last_tool = cached[-1]
    console.print(f"\n[bold]Last tool after caching:[/bold] {last_tool['name']}")
    console.print(f"  cache_control: {last_tool.get('cache_control')}")

    # Show what cached system looks like
    sys_blocks = cached_system("You are a helpful AI assistant with deep knowledge of ML.")
    console.print(f"\n[bold]Cached system block:[/bold] {sys_blocks[-1]}")

    # Show messages with cache breakpoint
    history = [
        {"role": "user", "content": "What is attention?"},
        {"role": "assistant", "content": "Attention is a mechanism that..."},
    ]
    msgs = messages_with_cache(history, "Now explain multi-head attention.")
    console.print(f"\n[bold]Messages ({len(msgs)} total):[/bold]")
    for m in msgs:
        c = m["content"]
        has_cache = (
            isinstance(c, list) and any("cache_control" in b for b in c)
        ) or (isinstance(c, dict) and "cache_control" in c)
        console.print(
            f"  role={m['role']} cached={'[green]YES[/green]' if has_cache else '[dim]no[/dim]'}"
        )


if __name__ == "__main__":
    demo()
