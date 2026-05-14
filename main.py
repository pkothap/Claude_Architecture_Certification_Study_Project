"""
main.py — Interactive CLI for the Claude Architecture Lab.

Usage:
    python main.py                    # interactive menu
    python main.py --all              # run all demos sequentially
    python main.py --topic tools      # run a single topic
"""
from __future__ import annotations

import argparse
import sys
import os

# Ensure UTF-8 output on Windows
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

sys.path.insert(0, os.path.dirname(__file__))

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

import config

console = Console()

TOPICS = {
    "tools":         ("01 · Tool Use & Agentic Loop",        "01_tools",         "runner"),
    "agents":        ("02 · Agents & SubAgents",             "02_agents",        "subagent"),
    "orchestration": ("03 · Orchestration Patterns",         "03_orchestration", "router"),
    "hooks":         ("04 · Hooks",                          "04_hooks",         "pre_tool"),
    "skills":        ("05 · Skills — Patterns (MD vs Python)", "05_skills",        "skill_patterns"),
    "skillrunner":   ("05 · Skill Runner — How Skills Execute","05_skills",        "skill_runner"),
    "context":       ("06 · Context Management",             "06_context",       "manager"),
    "mcp":           ("07 · MCP",                            "07_mcp",           "client"),
    "claudecode":    ("08 · Claude Code Config & Workflows", "08_claude_code",   "plan_mode"),
    "prompting":     ("09 · Prompt Eng & Structured Output", "09_prompt_eng",    "review_arch"),
    "reliability":   ("10 · Reliability & Error Handling",   "10_reliability",   "error_propagation"),
    "full":          ("Full Pipeline",                     "demos",            "run_full_pipeline"),
}


def print_menu():
    table = Table("Key", "Topic", title="Claude Architecture Lab", show_lines=True)
    for key, (title, *_) in TOPICS.items():
        table.add_row(f"[cyan]{key}[/cyan]", title)
    table.add_row("[yellow]all[/yellow]", "Run all demos")
    table.add_row("[red]q[/red]", "Quit")
    console.print(table)


def run_topic(key: str):
    from core.loader import load_module
    import importlib.util

    _, folder, filename = TOPICS[key]
    console.print(f"\n[bold cyan]Running: {TOPICS[key][0]}[/bold cyan]\n")

    if folder == "demos":
        path = os.path.join(os.path.dirname(__file__), folder, f"{filename}.py")
        spec = importlib.util.spec_from_file_location(f"demo_{key}", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mod.run()
        return

    if folder == "02_agents":
        agents_dir = os.path.join(os.path.dirname(__file__), "02_agents")
        if agents_dir not in sys.path:
            sys.path.insert(0, agents_dir)
        path = os.path.join(agents_dir, f"{filename}.py")
        spec = importlib.util.spec_from_file_location(f"demo_{key}", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    else:
        mod = load_module(folder, f"{filename}.py")

    if hasattr(mod, "demo"):
        mod.demo()
    else:
        console.print(f"[yellow]Module {folder}/{filename}.py has no demo() function.[/yellow]")


def run_all():
    for key in TOPICS:
        console.print()
        try:
            run_topic(key)
        except Exception as exc:
            console.print(f"[red]Error in '{key}': {exc}[/red]")


def interactive():
    console.print(Panel(
        f"[bold cyan]Claude Architecture Lab[/bold cyan]\n"
        f"Mock mode: [yellow]{config.MOCK_MODE}[/yellow]  "
        f"(set MOCK_MODE=false in .env to use real API)",
        expand=False,
    ))
    print_menu()

    while True:
        try:
            choice = console.input("\n[bold]Enter topic key[/bold] (or 'all'/'q'): ").strip().lower()
        except (KeyboardInterrupt, EOFError):
            break

        if choice == "q":
            break
        elif choice == "all":
            run_all()
        elif choice in TOPICS:
            try:
                run_topic(choice)
            except Exception as exc:
                console.print(f"[red]Error: {exc}[/red]")
                import traceback
                traceback.print_exc()
        else:
            console.print(f"[yellow]Unknown topic '{choice}'. Valid keys: {list(TOPICS)}[/yellow]")
            print_menu()


def main():
    parser = argparse.ArgumentParser(description="Claude Architecture Lab")
    parser.add_argument("--all", action="store_true", help="Run all demos")
    parser.add_argument("--topic", choices=list(TOPICS), help="Run a specific topic")
    args = parser.parse_args()

    if args.all:
        run_all()
    elif args.topic:
        run_topic(args.topic)
    else:
        interactive()


if __name__ == "__main__":
    main()
