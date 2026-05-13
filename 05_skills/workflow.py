"""
WorkflowEngine — named steps with conditional branching.

Certification concepts:
  - Workflow = ordered steps referencing registered skills
  - Context dict flows between steps (output_key → next input_key)
  - Condition expressions skip steps dynamically
"""
from __future__ import annotations

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from core.types import WorkflowStep

console = Console()


class WorkflowEngine:
    def __init__(self, skill_registry):
        self.registry = skill_registry

    def run(self, steps: list[WorkflowStep], initial_input: str) -> dict:
        context: dict = {"input": initial_input}
        table = Table("Step", "Skill", "Status", "Output (excerpt)", show_lines=True)

        console.print(Panel(
            f"[bold]Workflow[/bold]: {initial_input[:60]}\nSteps: {len(steps)}",
            expand=False,
        ))

        for step in steps:
            should_run = True
            if step.condition:
                try:
                    should_run = bool(eval(step.condition, {}, context))  # noqa: S307
                except Exception as exc:
                    console.print(f"[yellow]Condition error for '{step.name}': {exc}[/yellow]")

            if not should_run:
                table.add_row(step.name, step.skill, "[yellow]SKIPPED[/yellow]", "—")
                continue

            input_val = context.get(step.input_key, initial_input)
            try:
                output = self.registry.invoke(step.skill, input_val, context)
                context[step.output_key] = output
                excerpt = str(output.get("summary", output))[:60] if isinstance(output, dict) else str(output)[:60]
                table.add_row(step.name, step.skill, "[green]OK[/green]", excerpt)
            except Exception as exc:
                context[step.output_key] = {"error": str(exc)}
                table.add_row(step.name, step.skill, "[red]ERROR[/red]", str(exc)[:60])

        console.print(table)
        return context


def make_research_workflow() -> list[WorkflowStep]:
    return [
        WorkflowStep(
            name="Step-1 Research",
            skill="research",
            input_key="input",
            output_key="research_output",
        ),
        WorkflowStep(
            name="Step-2 Analyse",
            skill="analysis",
            input_key="research_output",
            output_key="analysis_output",
            condition="isinstance(research_output, dict) and 'error' not in research_output",
        ),
    ]


def demo():
    console.rule("[bold]05 · Skills & Workflows[/bold]")

    _skills_dir = os.path.dirname(__file__)
    if _skills_dir not in sys.path:
        sys.path.insert(0, _skills_dir)

    from core.loader import load_module
    _reg_mod  = load_module("05_skills", "registry.py")
    _res_mod  = load_module("05_skills", "research_skill.py")
    _anal_mod = load_module("05_skills", "analysis_skill.py")
    SkillRegistry = _reg_mod.SkillRegistry
    ResearchSkill = _res_mod.ResearchSkill
    AnalysisSkill = _anal_mod.AnalysisSkill

    skill_reg = SkillRegistry()
    skill_reg.register(ResearchSkill())
    skill_reg.register(AnalysisSkill())
    skill_reg.list_skills()

    engine = WorkflowEngine(skill_reg)
    context = engine.run(make_research_workflow(), "Claude 4 architecture")
    console.print("\nFinal context keys:", list(context.keys()))


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(__file__))
    demo()
