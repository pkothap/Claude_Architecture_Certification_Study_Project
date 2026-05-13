"""
OrchestratorAgent — delegates tasks to SubAgents and synthesises results.

Certification concepts:
  - Orchestrator uses powerful model (Opus 4.7 + adaptive thinking)
  - Subagents use cheaper model (Haiku 4.5) for scoped tasks
  - Orchestrator maintains full context; subagents see only their slice
"""
from __future__ import annotations

import sys, os

_ROOT = os.path.join(os.path.dirname(__file__), "..")
_AGENTS_DIR = os.path.dirname(__file__)
for _p in [_ROOT, _AGENTS_DIR]:
    if _p not in sys.path:
        sys.path.insert(0, _p)

from rich.console import Console
from rich.panel import Panel

import config
from core.types import AgentResult
from base_agent import BaseAgent
from subagent import ResearchSubAgent, AnalysisSubAgent, WriterSubAgent

console = Console()


class OrchestratorAgent(BaseAgent):
    name = "Orchestrator"
    model = config.ORCHESTRATOR_MODEL

    @property
    def system_prompt(self) -> str:
        return (
            "You are a master orchestrator. Break complex tasks into sub-tasks, "
            "delegate to specialist sub-agents, then synthesise their results "
            "into a coherent final answer."
        )

    def orchestrate(self, goal: str) -> AgentResult:
        console.print(Panel(
            f"[bold magenta]Orchestrator[/bold magenta]\nGoal: {goal}",
            expand=False,
        ))

        # Planning turn
        plan = self.chat(
            f"I need to accomplish: '{goal}'. "
            "List 3 sub-tasks to delegate to specialist agents."
        )
        console.print(f"[dim]Plan:[/dim] {plan[:100]}...")

        # Dispatch sub-agents
        research = ResearchSubAgent().run(f"Research: {goal}")
        analysis = AnalysisSubAgent().run(f"Analyse findings about: {goal}")
        writing  = WriterSubAgent().run(f"Write a summary about: {goal}")

        # Synthesise
        synthesis = self.chat(
            f"Synthesise for: '{goal}'\n"
            f"Research: {research.output}\n"
            f"Analysis: {analysis.output}\n"
            f"Report: {writing.output}"
        )
        console.print(f"[green]Synthesis:[/green] {synthesis[:160]}")

        return AgentResult(
            agent_name=self.name,
            model=self.model,
            task=goal,
            output=synthesis,
            metadata={
                "sub_agents": ["ResearchSubAgent", "AnalysisSubAgent", "WriterSubAgent"],
                "research": research.output,
                "analysis": analysis.output,
                "writing": writing.output,
            },
        )
