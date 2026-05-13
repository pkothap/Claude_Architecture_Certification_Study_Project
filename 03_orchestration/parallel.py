"""
Parallel fan-out using asyncio.gather().

Multiple subagents run concurrently; their results are collected and
merged by the orchestrator.

Certification concepts:
  - asyncio.gather for fan-out
  - Independent tasks are cheaper to parallelize than sequential
  - Result merging strategy
"""
from __future__ import annotations

import asyncio
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from dataclasses import dataclass
from typing import Any

from rich.console import Console
from rich.table import Table

import config
from core import client as api
from core.types import AgentResult

console = Console()


@dataclass
class ParallelTask:
    name: str
    prompt: str
    system: str = "You are a helpful assistant."
    model: str = config.SUBAGENT_MODEL


async def _run_task_async(task: ParallelTask) -> AgentResult:
    """Async wrapper — in mock mode this is instant; real mode uses asyncio."""
    loop = asyncio.get_event_loop()
    # run_in_executor keeps the sync `api.call` off the event loop thread
    response = await loop.run_in_executor(
        None,
        lambda: api.call(
            [{"role": "user", "content": task.prompt}],
            model=task.model,
            system=task.system,
        ),
    )
    content = response.get("content", [])
    text = next((b["text"] for b in content if b.get("type") == "text"), "[MOCK]")
    return AgentResult(agent_name=task.name, model=task.model, task=task.prompt, output=text)


async def fan_out(tasks: list[ParallelTask]) -> list[AgentResult]:
    """Run all tasks concurrently and return results in order."""
    return await asyncio.gather(*[_run_task_async(t) for t in tasks])


def run_parallel(tasks: list[ParallelTask]) -> list[AgentResult]:
    """Sync entry-point: runs the async fan-out and returns results."""
    return asyncio.run(fan_out(tasks))


def demo():
    console.rule("[bold]03b · Parallel Fan-out[/bold]")

    tasks = [
        ParallelTask(
            name="Researcher-A",
            prompt="Summarise the history of transformer models.",
            system="You are a concise AI historian.",
        ),
        ParallelTask(
            name="Researcher-B",
            prompt="List the top 5 challenges in scaling LLMs.",
            system="You are a concise AI researcher.",
        ),
        ParallelTask(
            name="Researcher-C",
            prompt="Explain prompt caching and its cost benefits.",
            system="You are a concise AI engineer.",
        ),
    ]

    console.print(f"Launching {len(tasks)} parallel tasks...")
    results = run_parallel(tasks)

    table = Table("Agent", "Output (excerpt)", show_lines=True)
    for r in results:
        table.add_row(r.agent_name, r.output[:80])
    console.print(table)

    # Merge into a synthesis prompt (would be passed to orchestrator)
    merged = "\n".join(f"[{r.agent_name}] {r.output}" for r in results)
    console.print(f"\n[dim]Merged context for orchestrator ({len(merged)} chars)[/dim]")


if __name__ == "__main__":
    demo()
