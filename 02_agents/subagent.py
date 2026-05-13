"""
SubAgent patterns — scoped, single-purpose agents.

Certification concepts:
  - SubAgents run on a cheaper model (Haiku 4.5)
  - Each has a narrow system prompt = narrow capability surface
  - Tool access is restricted to what the sub-task needs
"""
from __future__ import annotations

import sys, os

_ROOT = os.path.join(os.path.dirname(__file__), "..")
_AGENTS_DIR = os.path.dirname(__file__)
for _p in [_ROOT, _AGENTS_DIR]:
    if _p not in sys.path:
        sys.path.insert(0, _p)

import config
from base_agent import BaseAgent, TOOL_DEFINITIONS

# Narrow tool sets per subagent role
SEARCH_ONLY = [t for t in TOOL_DEFINITIONS if t["name"] == "web_search"]
EXEC_ONLY   = [t for t in TOOL_DEFINITIONS if t["name"] == "run_python"]
NOTIFY_ONLY = [t for t in TOOL_DEFINITIONS if t["name"] == "send_notification"]


class ResearchSubAgent(BaseAgent):
    name = "ResearchSubAgent"
    model = config.SUBAGENT_MODEL

    @property
    def system_prompt(self) -> str:
        return (
            "You are a focused research agent. Use web_search to gather facts. "
            "Return concise findings only. Do not analyse or write prose."
        )

    @property
    def tools(self) -> list[dict]:
        return SEARCH_ONLY


class AnalysisSubAgent(BaseAgent):
    name = "AnalysisSubAgent"
    model = config.SUBAGENT_MODEL

    @property
    def system_prompt(self) -> str:
        return (
            "You are a data analysis agent. Run Python to process data. "
            "Return structured findings. No web search or notifications."
        )

    @property
    def tools(self) -> list[dict]:
        return EXEC_ONLY


class WriterSubAgent(BaseAgent):
    name = "WriterSubAgent"
    model = config.SUBAGENT_MODEL

    @property
    def system_prompt(self) -> str:
        return "You are a technical writer. Produce clear, structured summaries. No tools needed."

    @property
    def tools(self) -> list[dict]:
        return []


class NotifierSubAgent(BaseAgent):
    name = "NotifierSubAgent"
    model = config.SUBAGENT_MODEL

    @property
    def system_prompt(self) -> str:
        return "You send notifications using send_notification. Nothing else."

    @property
    def tools(self) -> list[dict]:
        return NOTIFY_ONLY


def demo():
    from rich.console import Console
    from rich.table import Table

    console = Console()
    console.rule("[bold]02 · Agents & SubAgents[/bold]")

    agents = [ResearchSubAgent(), AnalysisSubAgent(), WriterSubAgent(), NotifierSubAgent()]
    table = Table("Agent", "Model", "Tools", "System (excerpt)", show_lines=True)
    for a in agents:
        table.add_row(
            a.name, a.model,
            ", ".join(t["name"] for t in a.tools) or "(none)",
            a.system_prompt[:55] + "...",
        )
    console.print(table)

    console.print("\n[bold]ResearchSubAgent task:[/bold]")
    result = ResearchSubAgent().run(
        "Find information about transformer architecture",
        _mock_sequence=[[{"name": "web_search", "input": {"query": "transformer arch"}}]],
    )
    console.print(f"  Output: {result.output}")
    console.print(f"  Tool calls: {[tc.name for tc in result.tool_calls]}")

    console.print("\n[bold]OrchestratorAgent:[/bold]")
    import importlib.util
    from pathlib import Path
    orch_path = Path(__file__).parent / "orchestrator.py"
    spec = importlib.util.spec_from_file_location("_orch", orch_path)
    orch_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(orch_mod)
    orch = orch_mod.OrchestratorAgent()
    orch_result = orch.orchestrate("Explain how attention mechanisms work")
    console.print(f"  Final: {orch_result.output[:120]}")
