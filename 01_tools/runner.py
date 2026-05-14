"""
Manual agentic loop — the core pattern for tool use with Claude.

Certification concepts:
  - The stop_reason == "tool_use" loop
  - Building tool_result messages
  - Parallel tool calls (multiple tool_use blocks in one response)
  - @beta_tool decorator pattern (simulated for study)
  - Hooks are wired into hooked_dispatch() — every tool call goes through
    pre-hook → execute → post-hook before the result reaches Claude
"""
from __future__ import annotations

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

import config
from core import client as api
from core.loader import load_module
from core.types import ToolCall

_TOOLS_DIR = os.path.dirname(__file__)
if _TOOLS_DIR not in sys.path:
    sys.path.insert(0, _TOOLS_DIR)

from definitions import TOOL_DEFINITIONS, TOOL_CHOICE_AUTO
from implementations import dispatch

# Load hook registry lazily so the loop works even if hooks aren't configured
_hooks_mod = load_module("04_hooks", "registry.py")
hook_registry = _hooks_mod.registry   # shared HookRegistry instance

console = Console()


# ---------------------------------------------------------------------------
# hooked_dispatch — the SINGLE place where pre/post hooks are called
# ---------------------------------------------------------------------------

def hooked_dispatch(tool_name: str, tool_input: dict) -> tuple[str, bool]:
    """
    Execute a tool call through the full hook pipeline:

        1. fire_pre  → validate / rate-limit / log
                       if blocked → return error immediately, skip execution
        2. dispatch  → run the actual Python tool function
        3. fire_post → audit / scrub PII / detect errors

    Returns (result_text, is_error).
    The is_error flag is set to True when a pre-hook blocks the call,
    so Claude receives a proper tool_result with is_error=True and can
    adjust its strategy.
    """
    # ---- Step 1: PRE-HOOK ----
    pre_event = hook_registry.fire_pre(tool_name, tool_input)

    if pre_event.blocked:
        # Return an error result — Claude sees this and can change approach
        error_msg = f"[BLOCKED by pre-hook] {pre_event.reason}"
        console.print(f"[red]Pre-hook blocked '{tool_name}': {pre_event.reason}[/red]")
        return error_msg, True          # (result_text, is_error=True)

    # ---- Step 2: EXECUTE ----
    result_text = dispatch(tool_name, tool_input)

    # ---- Step 3: POST-HOOK ----
    post_event = hook_registry.fire_post(tool_name, tool_input, result_text)
    # post-hook may have transformed the result (e.g. PII scrubbing)
    final_result = post_event.tool_result if post_event.tool_result is not None else result_text

    is_error = final_result.startswith("[ERROR]")
    return final_result, is_error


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

    Every tool call is routed through hooked_dispatch() so pre/post hooks
    fire automatically — no manual wiring needed at the call site.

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

        # ---- Process tool calls through pre → execute → post hooks ----
        tool_results: list[dict] = []
        tool_table = Table("Tool", "Input", "Hook result", "is_error", show_lines=True)

        for block in content_blocks:
            if block.get("type") != "tool_use":
                continue

            tc = ToolCall(id=block["id"], name=block["name"], input=block["input"])

            # All hook logic is inside hooked_dispatch — loop stays clean
            result_text, is_error = hooked_dispatch(tc.name, tc.input)

            tool_results.append({
                "type": "tool_result",
                "tool_use_id": tc.id,
                "content": result_text,
                "is_error": is_error,   # tells Claude the tool failed
            })
            tool_table.add_row(
                tc.name,
                str(tc.input)[:55],
                result_text[:55],
                "[red]YES[/red]" if is_error else "[green]no[/green]",
            )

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
    console.rule("[bold]01 · Tool Use & Agentic Loop (with Hooks)[/bold]")

    # Register some hooks so the demo shows the full pipeline
    _pre = load_module("04_hooks", "pre_tool.py")
    _post = load_module("04_hooks", "post_tool.py")
    hook_registry.register("pre_tool",  _pre.log_tool_call)
    hook_registry.register("pre_tool",  _pre.rate_limit)
    hook_registry.register("post_tool", _post.audit_logger)
    hook_registry.register("post_tool", _post.detect_errors)

    console.print("\n[bold]Normal tool call (pre → execute → post):[/bold]")
    mock_seq = [
        [{"name": "web_search", "input": {"query": "Claude architecture best practices"}}],
    ]
    run_agentic_loop(
        "What are the best practices for Claude architecture?",
        _mock_sequence=mock_seq,
    )

    console.print("\n[bold]Blocked tool call (pre-hook fires, execution skipped):[/bold]")
    _pre2 = load_module("04_hooks", "pre_tool.py")
    hook_registry.register("pre_tool", _pre2.guard_file_writes)
    run_agentic_loop(
        "Write to C:\\Windows\\system32\\evil.txt",
        _mock_sequence=[[{"name": "write_file",
                          "input": {"path": "C:\\Windows\\system32\\evil.txt",
                                    "content": "bad"}}]],
    )

    console.print("\n[bold]Parallel tool calls (both go through hooks):[/bold]")
    run_agentic_loop(
        "Search for topic A and topic B simultaneously.",
        _mock_sequence=[[
            {"name": "web_search", "input": {"query": "topic A"}},
            {"name": "web_search", "input": {"query": "topic B"}},
        ]],
    )

    console.print("\n[bold]Beta tool registry:[/bold]")
    for tname, fn in BETA_TOOL_REGISTRY.items():
        console.print(f"  • [cyan]{tname}[/cyan]: {fn._tool_meta['description']}")


if __name__ == "__main__":
    demo()
