"""
Skill patterns — two completely different concepts share the word "skill".

PATTERN A: Claude Code skills (.md files)
  - Markdown files that Claude Code reads as reusable prompt templates
  - Stored in a skills directory (e.g. 05_skills/*.md or ~/.claude/skills/)
  - Invoked with a slash command or referenced in CLAUDE.md
  - $ARGUMENTS is the only template variable
  - Claude Code discovers and executes them; no Python required

PATTERN B: Programmatic skills (Python classes)
  - Python objects you build when using the Anthropic API directly
  - Registered in a SkillRegistry, invoked by a WorkflowEngine
  - Used when you are building your OWN agent system (not Claude Code)
  - Full Python — arbitrary logic, tool calls, external APIs

Certification distinction:
  - "Skills" in Claude Code exam questions → Pattern A (.md files)
  - "Skills" in API/agent architecture questions → Pattern B (Python)
"""
from __future__ import annotations

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pathlib import Path
from rich.console import Console
from rich.panel import Panel
from rich.syntax import Syntax
from rich.table import Table

console = Console()

SKILLS_DIR = Path(__file__).parent

# ---------------------------------------------------------------------------
# Pattern A helpers — read and display .md skill files
# ---------------------------------------------------------------------------

def list_md_skills() -> list[Path]:
    """Return all .md skill files in this directory."""
    return sorted(SKILLS_DIR.glob("*.md"))


def parse_skill_md(path: Path) -> dict:
    """Extract name, usage, and first instruction block from a skill .md."""
    lines = path.read_text(encoding="utf-8").splitlines()
    name = lines[0].lstrip("# ").strip() if lines else path.stem
    description = ""
    usage = ""
    has_arguments = False

    for i, line in enumerate(lines):
        if line.startswith("## Usage"):
            usage = lines[i + 2].strip() if i + 2 < len(lines) else ""
        if not description and line and not line.startswith("#"):
            description = line.strip()
        if "$ARGUMENTS" in line:
            has_arguments = True

    return {
        "name":          name,
        "file":          path.name,
        "description":   description,
        "usage":         usage,
        "has_arguments": has_arguments,
    }


# ---------------------------------------------------------------------------
# Anatomy of a Claude Code .md skill
# ---------------------------------------------------------------------------

ANATOMY = """\
# <Skill Name>                    ← Title (shown in skill list)

<one-line description>            ← What it does

## Usage                          ← How to invoke it
Invoke with: /<command> <args>

## Instructions                   ← The actual prompt Claude will follow
Step 1 ...
Step 2 ...
Use $ARGUMENTS here               ← Replaced with user's input at runtime

## Constraints                    ← Hard rules Claude must not break
- Never fabricate ...

## Arguments                      ← Document what $ARGUMENTS expects
$ARGUMENTS — description of expected input
"""

# ---------------------------------------------------------------------------
# Comparison table
# ---------------------------------------------------------------------------

COMPARISON = [
    ("File type",      ".md (Markdown)",                   ".py (Python class)"),
    ("Where stored",   ".claude/skills/ or project dir",  "Anywhere in your codebase"),
    ("Invoked by",     "Claude Code (slash cmd / CLAUDE.md)", "Your WorkflowEngine / code"),
    ("Template var",   "$ARGUMENTS only",                  "Any Python arguments"),
    ("Logic support",  "Prompt instructions only",         "Full Python — loops, APIs, tools"),
    ("Who runs it",    "Claude Code runtime",              "Your application code"),
    ("Use case",       "Claude Code workflows & commands", "Custom API agent systems"),
]


def demo():
    console.rule("[bold]05 · Skill Patterns (MD vs Python)[/bold]")

    console.print(Panel(
        "[bold]Two meanings of 'skill' — know which one the exam question means:[/bold]\n\n"
        "  [cyan]Pattern A[/cyan] → Claude Code skills = [bold].md files[/bold]\n"
        "              Prompt templates. $ARGUMENTS. No Python needed.\n\n"
        "  [cyan]Pattern B[/cyan] → Programmatic skills = [bold]Python classes[/bold]\n"
        "              For building your own agent system via the API.",
        expand=False,
    ))

    # Comparison table
    table = Table("Property", "Claude Code (.md)", "Programmatic (.py)", show_lines=True)
    for prop, md_val, py_val in COMPARISON:
        table.add_row(f"[bold]{prop}[/bold]", md_val, py_val)
    console.print(table)

    # Show .md skill anatomy
    console.print("\n[bold]Anatomy of a Claude Code .md skill:[/bold]")
    console.print(Syntax(ANATOMY, "markdown", theme="monokai"))

    # Discover and display actual .md skill files in this directory
    md_skills = list_md_skills()
    if md_skills:
        console.print(f"\n[bold]Skill .md files in 05_skills/ ({len(md_skills)} found):[/bold]")
        skill_table = Table("File", "Skill Name", "Usage", "$ARGUMENTS?", show_lines=True)
        for path in md_skills:
            info = parse_skill_md(path)
            skill_table.add_row(
                info["file"],
                info["name"],
                info["usage"] or "(see file)",
                "[green]yes[/green]" if info["has_arguments"] else "[dim]no[/dim]",
            )
        console.print(skill_table)

        # Show one skill file in full
        console.print(f"\n[bold]Full content of {md_skills[0].name}:[/bold]")
        console.print(Syntax(md_skills[0].read_text(encoding="utf-8"),
                             "markdown", theme="monokai", line_numbers=True))

    console.print(Panel(
        "[bold]Exam tips:[/bold]\n"
        "  • Claude Code skill = .md file with $ARGUMENTS — no Python\n"
        "  • Skills live in a skills/ directory or alongside CLAUDE.md\n"
        "  • $ARGUMENTS is the ONLY template variable available in .md skills\n"
        "  • A skill .md is just a prompt template — Claude interprets it\n"
        "  • Programmatic skills (Python) are for the API agent pattern, not Claude Code",
        expand=False,
    ))


if __name__ == "__main__":
    demo()
