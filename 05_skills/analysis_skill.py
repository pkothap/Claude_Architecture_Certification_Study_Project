"""
AnalysisSkill — runs Python to analyse data and extract insights.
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


class AnalysisSkill:
    name = "analysis"
    description = "Analyse data or findings and extract structured insights."

    def execute(self, input_data: str | dict, context: dict | None = None) -> dict:
        """
        input_data: raw data or research findings dict
        Returns: {"insights": [...], "metrics": {...}, "recommendation": ...}
        """
        if isinstance(input_data, dict):
            raw = str(input_data.get("findings", input_data))
            topic = input_data.get("topic", "unknown")
        else:
            raw = str(input_data)
            topic = "unknown"

        console.print(f"[cyan][AnalysisSkill][/cyan] Analysing: {topic}")

        # Run a simple Python analysis (mock)
        code = f"""
data = {repr(raw[:200])}
word_count = len(data.split())
print(f"Word count: {{word_count}}")
print(f"Topics detected: {{['AI', 'model', 'architecture'] if 'model' in data.lower() else ['general']}}")
"""
        code_output = _impls.run_python(code)

        # Ask Claude for insights
        response = api.call(
            [{"role": "user", "content": f"Extract 3 key insights from: {raw[:300]}"}],
            model=config.SUBAGENT_MODEL,
            system="Return insights as a numbered list. Be concise.",
        )
        content = response.get("content", [])
        insights_text = next((b["text"] for b in content if b.get("type") == "text"), "[MOCK]")

        return {
            "topic": topic,
            "insights": insights_text,
            "metrics": {"code_output": code_output},
            "recommendation": f"[MOCK recommendation for {topic}]",
        }
