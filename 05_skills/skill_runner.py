"""
SkillRunner — simulates how Claude Code loads and executes .md skill files.

The flow Claude Code follows internally when you type /research quantum computing:

  Step 1  DISCOVER  → find research.md in the skills directory
  Step 2  LOAD      → read the .md file content
  Step 3  SUBSTITUTE → replace $ARGUMENTS with "quantum computing"
  Step 4  INSTRUCT  → send rendered content to Claude as the system prompt
  Step 5  LOOP      → Claude reads instructions, calls tools (web_search etc.)
                      each tool call goes through pre-hook → execute → post-hook
  Step 6  RESPOND   → Claude synthesises tool results into a final answer

The .md file itself never "runs" — it is just a prompt template.
Claude is the one that reads the instructions and decides which tools to call.
"""
from __future__ import annotations

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pathlib import Path
from rich.console import Console
from rich.panel import Panel
from rich.rule import Rule
from rich.syntax import Syntax
from rich.table import Table

import config
from core import client as api
from core.loader import load_module
from core.types import ToolCall

_defs    = load_module("01_tools",   "definitions.py")
_impls   = load_module("01_tools",   "implementations.py")
_hreg    = load_module("04_hooks",   "registry.py")
_pre     = load_module("04_hooks",   "pre_tool.py")
_post    = load_module("04_hooks",   "post_tool.py")
_caching = load_module("06_context", "caching.py")

TOOL_DEFINITIONS = _defs.TOOL_DEFINITIONS
dispatch         = _impls.dispatch
hook_registry    = _hreg.registry
cached_system    = _caching.cached_system

console = Console()

SKILLS_DIR = Path(__file__).parent   # 05_skills/


# ---------------------------------------------------------------------------
# Step 1 + 2 — DISCOVER & LOAD
# ---------------------------------------------------------------------------

def find_skill(name: str) -> Path:
    """
    Locate <name>.md in the skills directory.
    Mimics how Claude Code resolves a slash command to a skill file.

    Search order (Claude Code does the same):
      1. <project>/05_skills/<name>.md
      2. ~/.claude/skills/<name>.md   (global skills)
    """
    local = SKILLS_DIR / f"{name}.md"
    if local.exists():
        return local

    global_dir = Path.home() / ".claude" / "skills" / f"{name}.md"
    if global_dir.exists():
        return global_dir

    raise FileNotFoundError(
        f"Skill '{name}' not found.\n"
        f"Looked in:\n  {local}\n  {global_dir}"
    )


def load_skill(path: Path) -> str:
    """Read the raw .md content."""
    return path.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# Step 3 — SUBSTITUTE $ARGUMENTS
# ---------------------------------------------------------------------------

def render_skill(raw_content: str, arguments: str) -> str:
    """
    Replace every occurrence of $ARGUMENTS with the user's input.
    This is the ONLY template substitution Claude Code performs.
    """
    return raw_content.replace("$ARGUMENTS", arguments)


# ---------------------------------------------------------------------------
# Step 4 + 5 + 6 — INSTRUCT → LOOP → RESPOND
# ---------------------------------------------------------------------------

def _hooked_dispatch(tool_name: str, tool_input: dict) -> tuple[str, bool]:
    """pre-hook → execute → post-hook (same as runner.py)."""
    pre = hook_registry.fire_pre(tool_name, tool_input)
    if pre.blocked:
        return f"[BLOCKED] {pre.reason}", True
    result = dispatch(tool_name, tool_input)
    post   = hook_registry.fire_post(tool_name, tool_input, result)
    final  = post.tool_result if post.tool_result is not None else result
    return final, final.startswith("[ERROR]")


def run_skill(
    rendered_instructions: str,
    user_task: str,
    *,
    model: str = config.DEFAULT_MODEL,
    max_iterations: int = 6,
    _mock_sequence: list[list[dict]] | None = None,
) -> str:
    """
    Execute the rendered skill instructions against a user task.

    rendered_instructions → becomes the system prompt
    user_task             → becomes the first user message
    Claude then calls tools (web_search, run_python, etc.) as instructed.
    """
    messages: list[dict] = [{"role": "user", "content": user_task}]
    mock_seq = list(_mock_sequence or [])

    for iteration in range(1, max_iterations + 1):
        mock_calls = mock_seq.pop(0) if mock_seq else None

        response = api.call(
            messages,
            model=model,
            system=cached_system(rendered_instructions),  # cached list[dict]
            tools=TOOL_DEFINITIONS,
            _mock_tool_calls=mock_calls,
        )

        stop_reason    = response.get("stop_reason", "end_turn")
        content_blocks = response.get("content", [])
        messages.append({"role": "assistant", "content": content_blocks})

        if stop_reason == "end_turn":
            return next(
                (b["text"] for b in content_blocks if b.get("type") == "text"),
                "[done]",
            )

        # Claude decided to call tools — run them through hooks
        tool_results: list[dict] = []
        for block in content_blocks:
            if block.get("type") != "tool_use":
                continue
            tc = ToolCall(id=block["id"], name=block["name"], input=block["input"])
            console.print(f"  [cyan][skill tool call][/cyan] {tc.name}({tc.input})")

            result_text, is_error = _hooked_dispatch(tc.name, tc.input)
            console.print(f"  [dim]  → {result_text[:80]}[/dim]")

            tool_results.append({
                "type":        "tool_result",
                "tool_use_id": tc.id,
                "content":     result_text,
                "is_error":    is_error,
            })

        messages.append({"role": "user", "content": tool_results})

    return "[max iterations reached]"


# ---------------------------------------------------------------------------
# Public API — the entry point that ties everything together
# ---------------------------------------------------------------------------

def invoke_skill(
    skill_name: str,
    arguments: str,
    *,
    model: str = config.DEFAULT_MODEL,
    _mock_sequence: list[list[dict]] | None = None,
) -> str:
    """
    Invoke a skill by name with arguments.

    This is exactly what Claude Code does when you type:
        /research quantum computing

    Equivalent call:
        invoke_skill("research", "quantum computing")
    """
    console.print(Rule(f"[bold cyan]Skill: /{skill_name}[/bold cyan]"))
    console.print(f"[dim]Arguments: {arguments}[/dim]\n")

    # Step 1 + 2: DISCOVER & LOAD
    path        = find_skill(skill_name)
    raw_content = load_skill(path)
    console.print(f"[dim]Loaded skill from: {path}[/dim]")

    # Step 3: SUBSTITUTE
    rendered = render_skill(raw_content, arguments)
    console.print(Panel(
        f"[bold]Rendered system prompt (first 300 chars):[/bold]\n{rendered[:300]}...",
        expand=False,
    ))

    # Step 4 + 5 + 6: INSTRUCT → LOOP → RESPOND
    result = run_skill(
        rendered,
        user_task=f"Execute the skill instructions for: {arguments}",
        model=model,
        _mock_sequence=_mock_sequence,
    )

    console.print(f"\n[green bold]Skill result:[/green bold]\n{result[:300]}")
    return result


# ---------------------------------------------------------------------------
# Demo
# ---------------------------------------------------------------------------

def demo():
    console.rule("[bold]05 · Skill Runner — How Skills Are Actually Called[/bold]")

    # Register a couple of hooks so the tool calls are visible end-to-end
    hook_registry.register("pre_tool",  _pre.log_tool_call)
    hook_registry.register("post_tool", _post.audit_logger)

    # ------------------------------------------------------------------
    # Show the full substitution step explicitly
    # ------------------------------------------------------------------
    console.print("\n[bold]Step 3 in detail — $ARGUMENTS substitution:[/bold]")
    raw = "You are researching: $ARGUMENTS\nSearch for $ARGUMENTS on the web."
    rendered = render_skill(raw, "transformer attention mechanisms")
    before_after = Table("Before ($ARGUMENTS)", "After (substituted)", show_lines=True)
    before_after.add_row(raw, rendered)
    console.print(before_after)

    # ------------------------------------------------------------------
    # Full pipeline: /research
    # ------------------------------------------------------------------
    console.print()
    invoke_skill(
        "research",
        "Claude 4 context window improvements",
        _mock_sequence=[
            # Iteration 1: Claude calls web_search (as instructed by the skill)
            [{"name": "web_search",
              "input": {"query": "Claude 4 context window improvements"}}],
            # Iteration 2: Claude calls web_search again (second angle)
            [{"name": "web_search",
              "input": {"query": "Claude 4 context window 2025 latest"}}],
            # Iteration 3: end_turn — Claude writes the structured response
        ],
    )

    # ------------------------------------------------------------------
    # Full pipeline: /summarise
    # ------------------------------------------------------------------
    console.print()
    invoke_skill(
        "summarise",
        "Transformers use self-attention to weigh token relevance. "
        "BERT introduced bidirectional pre-training. GPT uses causal masking.",
        # No tools needed for short text — Claude goes straight to end_turn
    )

    # ------------------------------------------------------------------
    # Blocked by pre-hook (file write to protected path)
    # ------------------------------------------------------------------
    console.print()
    hook_registry.register("pre_tool", _pre.guard_file_writes)
    invoke_skill(
        "code-review",
        "C:\\Windows\\system32\\config.sys",
        _mock_sequence=[
            [{"name": "read_file",
              "input": {"path": "C:\\Windows\\system32\\config.sys"}}],
        ],
    )

    # ------------------------------------------------------------------
    # Summary diagram
    # ------------------------------------------------------------------
    console.print(Panel(
        "[bold]Full execution chain:[/bold]\n\n"
        "  User types [cyan]/research quantum computing[/cyan]\n"
        "       │\n"
        "       ▼\n"
        "  [1] DISCOVER  find_skill('research') → 05_skills/research.md\n"
        "       │\n"
        "       ▼\n"
        "  [2] LOAD      read_text() → raw .md content\n"
        "       │\n"
        "       ▼\n"
        "  [3] SUBSTITUTE $ARGUMENTS → 'quantum computing'\n"
        "       │         (only substitution Claude Code performs)\n"
        "       ▼\n"
        "  [4] INSTRUCT   rendered text → system prompt for Claude\n"
        "       │\n"
        "       ▼\n"
        "  [5] LOOP       Claude reads instructions → calls web_search\n"
        "       │         each call: pre-hook → execute → post-hook\n"
        "       ▼\n"
        "  [6] RESPOND    Claude synthesises tool results → final answer\n\n"
        "[bold]Key point:[/bold] the .md file never 'runs' Python.\n"
        "Claude reads it as instructions and decides which tools to call.",
        title="Skill Integration Chain",
        expand=False,
    ))


if __name__ == "__main__":
    demo()
