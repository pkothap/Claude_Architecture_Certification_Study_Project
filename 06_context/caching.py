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
# Helper: build a single cached user message (document Q&A pattern)
# ---------------------------------------------------------------------------

def cached_message(role: str, stable_text: str, volatile_text: str | None = None) -> dict:
    """
    Build one message where stable_text is cached and volatile_text is not.

    Use this when a message contains a large stable block (e.g. a document)
    followed by a volatile question that changes each turn.

    Example:
        cached_message("user",
            stable_text=long_document,
            volatile_text="What is the main argument?")

    Produces:
        {
            "role": "user",
            "content": [
                {"type": "text", "text": <document>,
                 "cache_control": {"type": "ephemeral"}},  ← cached
                {"type": "text", "text": "What is the main argument?"}  ← NOT cached
            ]
        }

    On the next call with the same document but a different question,
    the document block is a cache HIT; only the question is re-processed.
    """
    content: list[dict] = [
        {"type": "text", "text": stable_text, "cache_control": CACHE_BREAKPOINT}
    ]
    if volatile_text:
        content.append({"type": "text", "text": volatile_text})
    return {"role": role, "content": content}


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

    Use this for multi-turn conversations where you want to cache
    the accumulated history and only re-process the latest message.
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


def _has_cache(content) -> bool:
    """Return True if any block in the message content has cache_control."""
    if isinstance(content, list):
        return any("cache_control" in b for b in content)
    if isinstance(content, dict):
        return "cache_control" in content
    return False


def demo():
    console.rule("[bold]06b · Prompt Caching[/bold]")

    console.print(Panel(
        "[bold]Cache placement rule:[/bold]\n"
        "  Render order: [cyan]tools[/cyan] -> [cyan]system[/cyan] -> [cyan]messages[/cyan]\n"
        "  Put cache_control on the LAST item of each STABLE prefix.\n"
        "  Volatile content (dynamic user queries) comes AFTER the last breakpoint.\n"
        "\n"
        "[bold]Why:[/bold] Any byte change before a breakpoint invalidates everything after it.\n"
        "  Keep frozen content first, volatile content last.",
        title="Cache Strategy",
        expand=False,
    ))

    # ------------------------------------------------------------------
    # Pattern 1: cache_tools() — stable tool list
    # ------------------------------------------------------------------
    console.print("\n[bold cyan]Pattern 1 — cache_tools()[/bold cyan]")
    console.print("  Attaches cache_control to the LAST tool in the list.")
    console.print("  All tools before it are also cached (prefix rule).")
    cached = cache_tools(_defs.TOOL_DEFINITIONS)
    last_tool = cached[-1]
    console.print(f"  Last tool: [green]{last_tool['name']}[/green]  "
                  f"cache_control: {last_tool.get('cache_control')}")

    # ------------------------------------------------------------------
    # Pattern 2: cached_system() — stable system prompt
    # ------------------------------------------------------------------
    console.print("\n[bold cyan]Pattern 2 — cached_system()[/bold cyan]")
    console.print("  Wraps a plain string into list[dict] with cache_control.")
    console.print("  Use instead of system='...' whenever the prompt is stable.")
    sys_blocks = cached_system("You are a helpful AI assistant with deep knowledge of ML.")
    console.print(f"  Result: {sys_blocks[-1]}")

    # ------------------------------------------------------------------
    # Pattern 3: cached_message() — large stable document + volatile question
    # ------------------------------------------------------------------
    console.print("\n[bold cyan]Pattern 3 — cached_message()[/bold cyan]")
    console.print("  Splits one message into a CACHED block (document) and a")
    console.print("  NOT-cached block (question). Same document → cache HIT each turn.")

    long_document = "Chapter 1: Transformers use self-attention..." * 10  # simulate long doc
    msg = cached_message(
        "user",
        stable_text=long_document,
        volatile_text="What is the main argument of chapter 1?",
    )
    for block in msg["content"]:
        cached_flag = "[green]CACHED[/green]" if "cache_control" in block else "[dim]not cached[/dim]"
        preview = block["text"][:60].replace("\n", " ")
        console.print(f"  block: {cached_flag}  preview: '{preview}...'")

    # ------------------------------------------------------------------
    # Pattern 4: messages_with_cache() — multi-turn conversation history
    # ------------------------------------------------------------------
    console.print("\n[bold cyan]Pattern 4 — messages_with_cache()[/bold cyan]")
    console.print("  Marks the last N turns of history as cached, appends the")
    console.print("  new volatile message without cache_control.")

    history = [
        {"role": "user",      "content": "What is attention?"},
        {"role": "assistant", "content": "Attention is a mechanism that weighs token relevance..."},
        {"role": "user",      "content": "How does multi-head attention differ?"},
        {"role": "assistant", "content": "Multi-head attention runs several attention heads in parallel..."},
    ]
    msgs = messages_with_cache(history, "Now explain the feed-forward layer.", cache_last_n=2)
    console.print(f"  {len(msgs)} messages total:")
    for m in msgs:
        cached_flag = "[green]CACHED[/green]" if _has_cache(m["content"]) else "[dim]not cached[/dim]"
        content_preview = (
            m["content"] if isinstance(m["content"], str) else m["content"][-1]["text"]
        )[:50]
        console.print(f"    role={m['role']:<10} {cached_flag}  '{content_preview}...'")

    # ------------------------------------------------------------------
    # Summary
    # ------------------------------------------------------------------
    console.print(Panel(
        "[bold]Which helper to use:[/bold]\n\n"
        "  [cyan]cache_tools(tools)[/cyan]\n"
        "      → your tool list never changes per-request\n\n"
        "  [cyan]cached_system(prompt)[/cyan]\n"
        "      → your system prompt is the same across many calls\n\n"
        "  [cyan]cached_message(role, stable, volatile)[/cyan]\n"
        "      → one message has a large document + a changing question\n"
        "        (document Q&A, code review, RAG over a fixed corpus)\n\n"
        "  [cyan]messages_with_cache(history, new_msg)[/cyan]\n"
        "      → multi-turn chat where you want to cache accumulated history\n\n"
        "[bold]Key rule:[/bold] stable content -> before the marker  |  volatile -> after",
        title="Cache Helper Summary",
        expand=False,
    ))


if __name__ == "__main__":
    demo()
