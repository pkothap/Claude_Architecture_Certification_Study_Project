"""
CLAUDE.md — structure, inheritance, and best practices.

Certification concepts:
  - CLAUDE.md is the primary configuration file for Claude Code
  - Loaded automatically when Claude Code starts in that directory
  - Supports inheritance: global → project-root → sub-directory
  - Controls: persona, tool permissions, custom instructions, memory
  - Kept in version control; shared with the whole team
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
# Canonical CLAUDE.md sections with explanations
# ---------------------------------------------------------------------------

EXAMPLE_CLAUDE_MD = """\
# Project: claude_arch_lab

## Role & Persona
You are a senior Python engineer working on an AI architecture lab.
Be concise. Prefer editing existing files over creating new ones.

## Repository Structure
- `core/`         Shared client, types, loader utilities
- `01_tools/`     Tool definitions and agentic loop
- `02_agents/`    Agent hierarchy (Base, Orchestrator, Sub)
- `03_orchestration/` Sequential, parallel, routing patterns
- `04_hooks/`     Pre/post tool hook registry
- `05_skills/`    Skill modules and workflow engine
- `06_context/`   Token counting, caching, compaction
- `07_mcp/`       MCP protocol, server, client

## Coding Standards
- Python 3.11+, type hints on all public functions
- No comments unless the WHY is non-obvious
- 88-char line limit (Black-compatible)
- Tests live in `tests/` and use pytest

## Tool Permissions
Allowed without confirmation:
  - Read any file
  - Edit files in this repo
  - Run `python`, `pytest`, `pip install`

Always confirm before:
  - git push
  - Deleting files
  - Any network call outside localhost

## Common Commands
- `python main.py --all`          Run all demos
- `pytest tests/ -q`              Run test suite
- `pip install -r requirements.txt` Install deps

## Memory / Context
- Mock mode is ON by default (MOCK_MODE=true). Do not disable without asking.
- Models: orchestrator=claude-opus-4-7, subagents=claude-haiku-4-5
- All numeric module dirs (01_tools, 02_agents, …) use core/loader.py for imports.
"""

# ---------------------------------------------------------------------------
# Inheritance chain
# ---------------------------------------------------------------------------

INHERITANCE_DIAGRAM = """\
Load order (later overrides earlier):
  1. ~/.claude/CLAUDE.md          Global (personal defaults, API key hints)
  2. <project-root>/CLAUDE.md     Project (shared, in version control)
  3. <sub-dir>/CLAUDE.md          Local overrides for a subdirectory

Each file is fully merged — no "reset".
A sub-dir CLAUDE.md ADDS to the project CLAUDE.md, not replaces it.
"""

# ---------------------------------------------------------------------------
# Key rules for CLAUDE.md
# ---------------------------------------------------------------------------

RULES = [
    ("Persona section",    "Sets tone, expertise level, communication style"),
    ("Repo map",           "Brief description of top-level dirs — helps navigation"),
    ("Coding standards",   "Language version, lint rules, test conventions"),
    ("Tool permissions",   "What needs confirmation vs. runs automatically"),
    ("Common commands",    "Frequently used shell commands — reduces re-typing"),
    ("Memory / context",   "Persistent facts Claude should always know about this project"),
    ("Slash command refs", "Point to .claude/commands/ if you have custom commands"),
]


def demo():
    console.rule("[bold]08a · CLAUDE.md[/bold]")

    console.print(Panel(INHERITANCE_DIAGRAM, title="Inheritance Chain", expand=False))

    table = Table("Section", "Purpose", title="CLAUDE.md Anatomy", show_lines=True)
    for section, purpose in RULES:
        table.add_row(f"[cyan]{section}[/cyan]", purpose)
    console.print(table)

    console.print("\n[bold]Example CLAUDE.md:[/bold]")
    console.print(Syntax(EXAMPLE_CLAUDE_MD, "markdown", theme="monokai", line_numbers=True))

    console.print(Panel(
        "[bold]Exam tips:[/bold]\n"
        "  • CLAUDE.md is loaded automatically — no flag needed\n"
        "  • Sub-directory CLAUDE.md files are additive, not replacements\n"
        "  • Tool permissions here override the interactive prompt default\n"
        "  • Keep it in version control — it's a team contract, not personal config",
        expand=False,
    ))


if __name__ == "__main__":
    demo()
