"""
Manual agentic loop — the core pattern for tool use with Claude.

Certification concepts:
  - The stop_reason == "tool_use" loop
  - Building tool_result messages
  - Parallel tool calls (multiple tool_use blocks in one response)
  - @beta_tool decorator pattern (simulated for study)
"""
from __future__ import annotations

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

import config
from core import client as api
from core.types import ToolCall

_TOOLS_DIR = os.path.dirname(__file__)
if _TOOLS_DIR not in sys.path:
    sys.path.insert(0, _TOOLS_DIR)

from definitions import TOOL_DEFINITIONS, TOOL_CHOICE_AUTO
from implementations import dispatch

console = Console()

# ---------------------------------------------------------------------------
# The agentic loop
# ---------------------------------------------------------------------------

def run_agentic_loop(
    task: str,
    *,
    model: str = config.DEFAULT_MODEL,
    max_iterations: int = 5,
    tool_choice: dict = TOOL_CHOICE_AUTO,
    _mock_sequence: list[list[dict]] | None = None,
) -> str:
    """
    Run a tool-use loop until Claude stops with end_turn or iteration limit.
    Returns the final text response.
    """
    messages: list[dict] = [{"role": "user", "content": task}]
    mock_seq = list(_mock_sequence or [])

    console.print(Panel(f"[bold cyan]Agentic Loop[/bold cyan]\nTask: {task}", expand=False))

    for iteration in range(1, max_iterations + 1):
        console.print(f"\n[dim]-- Iteration {iteration} --[/dim]")

        mock_calls = mock_seq.pop(0) if mock_seq else None
        response = api.call(
            messages,
            model=model,
            tools=TOOL_DEFINITIONS,
            tool_choice=tool_choice,
            _mock_tool_calls=mock_calls,
        )

        stop_reason = response.get("stop_reason", "end_turn")
        content_blocks = response.get("content", [])
        messages.append({"role": "assistant", "content": content_blocks})

        if stop_reason == "end_turn":
            text = next(
                (b["text"] for b in content_blocks if b.get("type") == "text"), "[done]"
            )
            console.print(f"[green]Final answer:[/green] {text}")
            return text

        if stop_reason != "tool_use":
            console.print(f"[yellow]Unexpected stop_reason: {stop_reason}[/yellow]")
            break

        # --- Process tool calls ---
        tool_results: list[dict] = []
        tool_table = Table("Tool", "Input", "Result", show_lines=True)

        for block in content_blocks:
            if block.get("type") != "tool_use":
                continue
            tc = ToolCall(id=block["id"], name=block["name"], input=block["input"])
            result_text = dispatch(tc.name, tc.input)
            tool_results.append(
                {"type": "tool_result", "tool_use_id": tc.id, "content": result_text}
            )
            tool_table.add_row(tc.name, str(tc.input)[:60], result_text[:60])

        console.print(tool_table)
        messages.append({"role": "user", "content": tool_results})

    return "[max iterations reached]"


# ---------------------------------------------------------------------------
# Beta tool decorator pattern
# ---------------------------------------------------------------------------

BETA_TOOL_REGISTRY: dict[str, callable] = {}


def beta_tool(name: str, description: str, schema: dict):
    """
    Simulates the @beta_tool decorator from the Anthropic SDK.

    Real SDK: @client.beta.tools.beta_tool(...)
    Here: registers function metadata for study purposes.
    """
    def decorator(fn):
        fn._tool_meta = {"name": name, "description": description, "input_schema": schema}
        BETA_TOOL_REGISTRY[name] = fn
        return fn
    return decorator


@beta_tool(
    name="summarise",
    description="Summarise a block of text in N sentences.",
    schema={
        "type": "object",
        "properties": {
            "text": {"type": "string"},
            "sentences": {"type": "integer", "default": 3},
        },
        "required": ["text"],
    },
)
def summarise(text: str, sentences: int = 3) -> str:
    words = text.split()
    excerpt = " ".join(words[:20]) + ("..." if len(words) > 20 else "")
    return f"[MOCK summary in {sentences} sentences] {excerpt}"


# ---------------------------------------------------------------------------
# Demo
# ---------------------------------------------------------------------------

def demo():
    console.rule("[bold]01 · Tool Use & Agentic Loop[/bold]")

    # Iteration 1: Claude calls web_search; Iteration 2: end_turn
    mock_seq = [
        [{"name": "web_search", "input": {"query": "Claude architecture best practices"}}],
    ]
    run_agentic_loop(
        "What are the best practices for Claude architecture?",
        _mock_sequence=mock_seq,
    )

    console.print("\n[bold]Beta tool registry:[/bold]")
    for tname, fn in BETA_TOOL_REGISTRY.items():
        console.print(f"  • [cyan]{tname}[/cyan]: {fn._tool_meta['description']}")

    console.print("\n[bold]Parallel tool calls demo:[/bold]")
    run_agentic_loop(
        "Search for both topic A and topic B simultaneously.",
        _mock_sequence=[
            [
                {"name": "web_search", "input": {"query": "topic A"}},
                {"name": "web_search", "input": {"query": "topic B"}},
            ]
        ],
    )


if __name__ == "__main__":
    demo()
