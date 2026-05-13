"""
Plan mode — understanding and using Claude Code's plan-before-act workflow.

Certification concepts:
  - Plan mode shows Claude's intended actions BEFORE executing them
  - Activated with: /plan, Shift+Tab toggle, or --plan flag
  - Claude presents a numbered action list; you approve, edit, or reject
  - Critical for high-blast-radius operations (deletions, migrations, refactors)
  - ExitPlanMode tool: Claude calls this to signal plan is ready for approval
  - After approval Claude executes the plan as shown
"""
from __future__ import annotations

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

console = Console()

# ---------------------------------------------------------------------------
# Plan mode workflow diagram
# ---------------------------------------------------------------------------

PLAN_FLOW = """\
User request
     │
     ▼
[Claude thinks]
     │
     ▼
ExitPlanMode called → Plan displayed to user
     │
     ├── User approves  → Claude executes each step
     ├── User edits     → Claude revises and re-presents
     └── User rejects   → Nothing changes
"""

# ---------------------------------------------------------------------------
# When to use plan mode
# ---------------------------------------------------------------------------

USE_CASES = [
    ("Large refactors",       "Touching many files — verify scope before any edit"),
    ("Database migrations",   "Irreversible schema changes need human sign-off"),
    ("Bulk file operations",  "Deletes, renames, moves across many paths"),
    ("CI/CD changes",         "Pipeline modifications affect the whole team"),
    ("Security-sensitive",    "Auth, secrets, permission changes"),
    ("Unfamiliar codebase",   "First task in a new repo — understand the plan first"),
]

# ---------------------------------------------------------------------------
# settings.json — enabling plan mode and other preferences
# ---------------------------------------------------------------------------

SETTINGS_EXAMPLE = """\
// .claude/settings.json  (project-level)
{
  "planMode": false,           // default off; user toggles with /plan or Shift+Tab
  "autoApprove": [],           // tools auto-approved without prompting
  "autoApprovePatterns": [     // glob patterns for auto-approved file edits
    "tests/**",
    "*.md"
  ],
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash",
        "hooks": [{ "type": "command", "command": "echo '[hook] bash: $TOOL_INPUT'" }]
      }
    ],
    "PostToolUse": []
  }
}
"""

# ---------------------------------------------------------------------------
# CI/CD non-interactive mode
# ---------------------------------------------------------------------------

CI_EXAMPLES = [
    (
        "Print mode (no interactivity)",
        "claude --print 'Summarise the changes in this PR'",
        "Returns Claude's response to stdout. Exit code 0 = success.",
    ),
    (
        "Pipe input",
        "git diff HEAD~1 | claude --print 'Review these changes'",
        "Stdin is appended to the prompt. Perfect for CI hooks.",
    ),
    (
        "GitHub Actions step",
        'run: claude --print "Check for security issues in ${{ github.event.pull_request.diff_url }}"',
        "Use --print so the action doesn't block on stdin.",
    ),
    (
        "Output JSON",
        "claude --print --output-format json 'List all TODO comments in src/'",
        "--output-format json wraps response in {role, content} for parsing.",
    ),
    (
        "Max turns limit",
        "claude --print --max-turns 3 'Fix the failing test'",
        "Prevents runaway loops in CI. Exits after N agentic turns.",
    ),
]


def demo():
    console.rule("[bold]08c · Plan Mode & CI/CD[/bold]")

    console.print(Panel(PLAN_FLOW, title="Plan Mode Flow", expand=False))

    use_table = Table("Scenario", "Why Plan Mode Helps", title="When to Use Plan Mode", show_lines=True)
    for scenario, why in USE_CASES:
        use_table.add_row(f"[cyan]{scenario}[/cyan]", why)
    console.print(use_table)

    console.print("\n[bold]settings.json (project-level):[/bold]")
    from rich.syntax import Syntax
    console.print(Syntax(SETTINGS_EXAMPLE, "json", theme="monokai"))

    console.print("\n[bold]CI/CD non-interactive patterns:[/bold]")
    ci_table = Table("Pattern", "Command", "Notes", show_lines=True)
    for pattern, cmd, notes in CI_EXAMPLES:
        ci_table.add_row(f"[cyan]{pattern}[/cyan]", f"[dim]{cmd}[/dim]", notes)
    console.print(ci_table)

    console.print(Panel(
        "[bold]Exam tips:[/bold]\n"
        "  • [cyan]/plan[/cyan] or [cyan]Shift+Tab[/cyan] toggles plan mode interactively\n"
        "  • [cyan]--print[/cyan] flag is mandatory for CI (non-interactive)\n"
        "  • [cyan]--max-turns N[/cyan] prevents infinite loops in automated pipelines\n"
        "  • Plan mode calls ExitPlanMode tool — Claude cannot self-approve\n"
        "  • settings.json hooks use $TOOL_INPUT / $TOOL_RESPONSE env vars",
        expand=False,
    ))


if __name__ == "__main__":
    demo()
