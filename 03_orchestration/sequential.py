"""
Sequential pipeline: A → B → C

Each stage receives the previous stage's output as its input.
This is the simplest orchestration pattern — good for ETL-style workflows.

Certification concepts:
  - Pipeline composition
  - Passing context between stages
  - Stage-specific models and system prompts
"""
from __future__ import annotations

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from dataclasses import dataclass
from typing import Callable

from rich.console import Console
from rich.table import Table

import config
from core import client as api

console = Console()


@dataclass
class PipelineStage:
    name: str
    system_prompt: str
    model: str = config.SUBAGENT_MODEL
    transform: Callable[[str], str] | None = None  # optional post-processing


class SequentialPipeline:
    """
    Runs a list of PipelineStages in order.
    Each stage's output becomes the next stage's input.
    """

    def __init__(self, stages: list[PipelineStage]):
        self.stages = stages

    def run(self, initial_input: str) -> dict[str, str]:
        """Returns a dict of {stage_name: output}."""
        results: dict[str, str] = {"__input__": initial_input}
        current = initial_input

        table = Table("Stage", "Model", "Input (excerpt)", "Output (excerpt)", show_lines=True)

        for stage in self.stages:
            console.print(f"[dim]→ Running stage: [bold]{stage.name}[/bold][/dim]")
            response = api.call(
                [{"role": "user", "content": current}],
                model=stage.model,
                system=stage.system_prompt,
            )
            content = response.get("content", [])
            text = next((b["text"] for b in content if b.get("type") == "text"), "[MOCK]")

            if stage.transform:
                text = stage.transform(text)

            results[stage.name] = text
            table.add_row(stage.name, stage.model, current[:50], text[:50])
            current = text

        console.print(table)
        results["__final__"] = current
        return results


# --- Pre-built research pipeline ---

RESEARCH_PIPELINE = SequentialPipeline([
    PipelineStage(
        name="Gather",
        system_prompt="You are a researcher. Gather key facts about the topic provided.",
        model=config.SUBAGENT_MODEL,
    ),
    PipelineStage(
        name="Analyse",
        system_prompt="You are an analyst. Given raw research facts, identify the 3 key insights.",
        model=config.SUBAGENT_MODEL,
    ),
    PipelineStage(
        name="Write",
        system_prompt="You are a writer. Given insights, produce a clear 2-paragraph summary.",
        model=config.ORCHESTRATOR_MODEL,
    ),
])


def demo():
    console.rule("[bold]03a · Sequential Pipeline[/bold]")
    results = RESEARCH_PIPELINE.run("Large language model context windows")
    console.print(f"\n[green]Final output:[/green] {results['__final__'][:200]}")


if __name__ == "__main__":
    demo()
