"""
Context compaction — using the compact-2026-01-12 beta header.

Certification concepts:
  - Compaction auto-summarises early context when approaching the limit
  - Requires beta header: "compact-2026-01-12"
  - You MUST append the full response.content (not just text) back to messages
  - Compaction blocks in the response replace the compacted history
  - Trigger threshold defaults to 150K tokens
"""
from __future__ import annotations

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from rich.console import Console
from rich.panel import Panel

import config
from core import client as api

console = Console()

COMPACTION_HEADER = {"anthropic-beta": config.COMPACTION_BETA_HEADER}


class CompactingConversation:
    """
    A multi-turn conversation that uses server-side compaction.

    The key rule: always append response.content (the full content list),
    not just the extracted text. Compaction blocks must be preserved.
    """

    def __init__(self, system: str = ""):
        self.system = system
        self.messages: list[dict] = []
        self.turn_count = 0

    def send(self, user_message: str) -> str:
        self.messages.append({"role": "user", "content": user_message})
        self.turn_count += 1

        response = api.call(
            self.messages,
            model=config.DEFAULT_MODEL,
            system=self.system,
            extra_headers=COMPACTION_HEADER,
        )

        content = response.get("content", [])

        # CRITICAL: append the full content list, not just the text string.
        # Compaction blocks live in content and must survive to the next request.
        self.messages.append({"role": "assistant", "content": content})

        text = next((b["text"] for b in content if b.get("type") == "text"), "[MOCK]")
        return text

    def token_pressure(self) -> str:
        tokens = api.count_tokens(self.messages, system=self.system)
        limit = 1_000_000
        pct = tokens / limit * 100
        return f"{tokens:,} / {limit:,} ({pct:.2f}%)"


def demo():
    console.rule("[bold]06c · Compaction[/bold]")

    console.print(Panel(
        "[bold]Compaction key facts:[/bold]\n"
        "  • Beta header: [cyan]compact-2026-01-12[/cyan]\n"
        "  • Trigger: context approaches limit (default ~150K tokens)\n"
        "  • Server auto-summarises early turns into a compaction block\n"
        "  • You MUST preserve full response.content (not just text) in messages\n"
        "  • Forgetting this silently loses compaction state\n"
        "  • Works with: Opus 4.7, Opus 4.6, Sonnet 4.6",
        title="Compaction Checklist",
        expand=False,
    ))

    convo = CompactingConversation(system="You are a helpful AI tutor.")

    topics = [
        "Explain attention mechanisms briefly.",
        "What is positional encoding?",
        "How does layer normalisation help training?",
    ]

    for topic in topics:
        reply = convo.send(topic)
        console.print(f"[dim]User:[/dim] {topic}")
        console.print(f"[green]Assistant:[/green] {reply[:100]}")
        console.print(f"[dim]Token pressure: {convo.token_pressure()}[/dim]\n")

    console.print(f"Total turns: {convo.turn_count} | Messages in history: {len(convo.messages)}")


if __name__ == "__main__":
    demo()
