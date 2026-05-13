"""
ResearchSkill — gathers information using web_search.
"""
from __future__ import annotations

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from rich.console import Console

import config
from core import client as api
from core.loader import load_module

_impls = load_module("01_tools", "implementations.py")

console = Console()


class ResearchSkill:
    name = "research"
    description = "Search the web and compile research findings on a topic."

    def execute(self, input_data: str, context: dict | None = None) -> dict:
        """
        input_data: topic string
        Returns: {"topic": ..., "findings": [...], "summary": ...}
        """
        topic = str(input_data)
        console.print(f"[cyan][ResearchSkill][/cyan] Researching: {topic}")

        # In a real implementation these would be real web_search calls via the agentic loop
        findings = [
            _impls.web_search(topic, max_results=3),
            _impls.web_search(f"{topic} recent developments", max_results=2),
        ]

        # Ask Claude to summarise (mock)
        response = api.call(
            [{"role": "user", "content": f"Summarise these findings about {topic}: {findings}"}],
            model=config.SUBAGENT_MODEL,
            system="You are a concise research assistant. Summarise in 2 sentences.",
        )
        content = response.get("content", [])
        summary = next((b["text"] for b in content if b.get("type") == "text"), "[MOCK]")

        return {"topic": topic, "findings": findings, "summary": summary}
