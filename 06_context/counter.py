"""
Token counting — using client.messages.count_tokens().

Certification concepts:
  - Count tokens BEFORE sending to avoid hitting context limits
  - count_tokens includes tools + system + messages in the count
  - Use this to decide when to truncate history or trigger compaction
"""
from __future__ import annotations

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from rich.console import Console
from rich.table import Table

from core import client as api
from core.loader import load_module

_defs = load_module("01_tools", "definitions.py")
TOOL_DEFINITIONS = _defs.TOOL_DEFINITIONS

console = Console()

MODEL_CONTEXT_WINDOWS = {
    "claude-opus-4-7": 1_000_000,
    "claude-opus-4-6": 1_000_000,
    "claude-sonnet-4-6": 1_000_000,
    "claude-haiku-4-5": 200_000,
}


def count_and_report(
    messages: list[dict],
    system: str = "",
    tools: list[dict] | None = None,
    model: str = "claude-opus-4-7",
) -> int:
    tokens = api.count_tokens(messages, system=system, tools=tools)
    limit = MODEL_CONTEXT_WINDOWS.get(model, 200_000)
    pct = tokens / limit * 100

    bar_width = 30
    filled = int(bar_width * pct / 100)
    bar = "█" * filled + "░" * (bar_width - filled)

    color = "green" if pct < 50 else "yellow" if pct < 80 else "red"
    console.print(
        f"[bold]Token count:[/bold] [{color}]{tokens:,}[/{color}] / {limit:,} "
        f"({pct:.1f}%)  [{color}]{bar}[/{color}]"
    )
    return tokens


def demo():
    console.rule("[bold]06a · Token Counting[/bold]")

    system = "You are a helpful assistant specialised in AI architecture."
    messages = [
        {"role": "user", "content": "Explain transformer attention mechanisms."},
        {"role": "assistant", "content": "Attention allows the model to weigh token relevance..."},
        {"role": "user", "content": "How does multi-head attention differ from single-head?"},
    ]

    table = Table("Scenario", "Tokens", show_lines=True)

    t1 = api.count_tokens(messages)
    table.add_row("Messages only", str(t1))

    t2 = api.count_tokens(messages, system=system)
    table.add_row("Messages + system", str(t2))

    t3 = api.count_tokens(messages, system=system, tools=TOOL_DEFINITIONS)
    table.add_row("Messages + system + tools", str(t3))

    console.print(table)
    count_and_report(messages, system=system, tools=TOOL_DEFINITIONS)


if __name__ == "__main__":
    demo()
