"""
Slash commands — creating and using custom /commands in Claude Code.

Certification concepts:
  - Slash commands live in .claude/commands/<name>.md
  - Invoked as /<name> in the Claude Code chat
  - The file content becomes the system prompt for that command
  - $ARGUMENTS placeholder receives whatever the user types after /<name>
  - Project commands (.claude/commands/) override global (~/.claude/commands/)
  - Built-in commands: /help, /clear, /compact, /review, /test, /cost, /doctor
"""
from __future__ import annotations

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from rich.console import Console
from rich.panel import Panel
from rich.syntax import Syntax
from rich.table import Table

console = Console()

# ---------------------------------------------------------------------------
# Example custom slash command files
# ---------------------------------------------------------------------------

COMMANDS = {
    "/review": {
        "path": ".claude/commands/review.md",
        "content": """\
You are a senior code reviewer. Review the following code changes for:
1. Correctness and logic errors
2. Security vulnerabilities (OWASP top 10)
3. Performance concerns
4. Test coverage gaps

Be specific: cite file names and line numbers.
Format your review as: **Issue** | **Severity** | **Suggestion**

Code to review:
$ARGUMENTS
""",
        "example_invocation": "/review $(git diff HEAD~1)",
    },
    "/add-tests": {
        "path": ".claude/commands/add-tests.md",
        "content": """\
You are a test engineer. Write comprehensive pytest tests for the given
function or module. Include:
- Happy path
- Edge cases and boundary conditions
- Error/exception cases
- Use parametrize for data-driven cases

Target: $ARGUMENTS
""",
        "example_invocation": "/add-tests core/client.py",
    },
    "/explain": {
        "path": ".claude/commands/explain.md",
        "content": """\
Explain the following code to an intermediate Python developer.
Focus on the WHY, not just the WHAT.
Highlight any non-obvious design decisions.

$ARGUMENTS
""",
        "example_invocation": "/explain core/loader.py",
    },
}

BUILTIN_COMMANDS = [
    ("/help",    "Show available commands and keyboard shortcuts"),
    ("/clear",   "Clear conversation history"),
    ("/compact", "Manually trigger context compaction"),
    ("/review",  "Built-in: review staged changes (no custom file needed)"),
    ("/test",    "Built-in: run the project's test suite"),
    ("/cost",    "Show token usage and estimated cost for this session"),
    ("/doctor",  "Diagnose Claude Code installation issues"),
    ("/plan",    "Enter plan mode (show plan before executing)"),
]


def demo():
    console.rule("[bold]08b · Slash Commands[/bold]")

    console.print(Panel(
        "[bold]How slash commands work:[/bold]\n\n"
        "  File: [cyan].claude/commands/<name>.md[/cyan]\n"
        "  Use:  [cyan]/<name> <optional arguments>[/cyan]\n\n"
        "  The file content becomes the prompt.\n"
        "  [yellow]$ARGUMENTS[/yellow] is replaced with whatever you type after the command name.\n\n"
        "  Scope: project (.claude/commands/) overrides global (~/.claude/commands/)",
        expand=False,
    ))

    # Built-in commands
    bi_table = Table("Command", "Purpose", title="Built-in Commands", show_lines=True)
    for cmd, desc in BUILTIN_COMMANDS:
        bi_table.add_row(f"[cyan]{cmd}[/cyan]", desc)
    console.print(bi_table)

    # Custom commands
    console.print("\n[bold]Custom command examples:[/bold]")
    for cmd_name, info in COMMANDS.items():
        console.print(f"\n[cyan]{cmd_name}[/cyan]  →  {info['path']}")
        console.print(f"  Invoke: [dim]{info['example_invocation']}[/dim]")
        console.print(Syntax(info["content"], "markdown", theme="monokai"))

    console.print(Panel(
        "[bold]Exam tips:[/bold]\n"
        "  • $ARGUMENTS is the only template variable available\n"
        "  • Command files are Markdown — use headers to structure the prompt\n"
        "  • Project commands take precedence over global commands of the same name\n"
        "  • /plan is a built-in, not a custom command file",
        expand=False,
    ))


if __name__ == "__main__":
    demo()
