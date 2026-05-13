"""
Escalation patterns — when and how agents escalate to a higher authority.

Certification concepts:
  - Escalation = agent recognises it cannot proceed safely and stops
  - Triggers: ambiguity, missing permissions, conflicting instructions, high stakes
  - Escalation target: human operator, orchestrator, or a more capable model
  - Escalation response must include: what was attempted, what blocked it, what's needed
  - Hard stop vs. soft escalation: hard stops execution; soft asks and continues
  - Escalation prevents compounding errors from propagating through a pipeline
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

import config
from core import client as api
from core.types import AgentResult

console = Console()


class EscalationReason(Enum):
    AMBIGUOUS_INSTRUCTION = "ambiguous_instruction"
    MISSING_PERMISSION    = "missing_permission"
    CONFLICTING_GOALS     = "conflicting_goals"
    HIGH_STAKES_ACTION    = "high_stakes_action"
    LOW_CONFIDENCE        = "low_confidence"
    UNKNOWN_DOMAIN        = "unknown_domain"
    MAX_RETRIES_EXCEEDED  = "max_retries_exceeded"


@dataclass
class EscalationEvent:
    reason: EscalationReason
    context: str          # what the agent was doing
    attempted: str        # what it tried
    blocker: str          # what stopped it
    needs: str            # what would unblock it
    metadata: dict = field(default_factory=dict)


class EscalationError(Exception):
    """Raised to halt agent execution and trigger escalation."""
    def __init__(self, event: EscalationEvent):
        self.event = event
        super().__init__(f"Escalation: {event.reason.value} — {event.blocker}")


# ---------------------------------------------------------------------------
# Escalation detector — runs inside an agent to assess if escalation needed
# ---------------------------------------------------------------------------

AMBIGUITY_KEYWORDS = ["might", "maybe", "could be either", "unclear", "ambiguous", "not sure"]
HIGH_STAKES_PATTERNS = ["delete all", "drop database", "revoke access", "disable auth"]


def detect_escalation_need(task: str, agent_response: str, confidence: float = 1.0) -> EscalationEvent | None:
    """Heuristic checks — in production use Claude to self-assess."""
    task_lower = task.lower()
    response_lower = agent_response.lower()

    if any(kw in response_lower for kw in AMBIGUITY_KEYWORDS):
        return EscalationEvent(
            reason=EscalationReason.AMBIGUOUS_INSTRUCTION,
            context=f"Processing task: {task[:60]}",
            attempted="Interpreted the task and started execution",
            blocker=f"Agent expressed uncertainty: found ambiguity keywords in response",
            needs="Clarification from the user on intended behaviour",
        )

    if any(p in task_lower for p in HIGH_STAKES_PATTERNS):
        return EscalationEvent(
            reason=EscalationReason.HIGH_STAKES_ACTION,
            context=f"Task contains high-stakes action pattern",
            attempted="Analysed task requirements",
            blocker="Task involves destructive/irreversible action",
            needs="Explicit human confirmation before proceeding",
        )

    if confidence < 0.5:
        return EscalationEvent(
            reason=EscalationReason.LOW_CONFIDENCE,
            context=f"Confidence score: {confidence:.0%}",
            attempted="Attempted to complete task autonomously",
            blocker=f"Confidence {confidence:.0%} below minimum threshold (50%)",
            needs="Human review or additional context",
        )

    return None


# ---------------------------------------------------------------------------
# Escalation handler — what happens when escalation is triggered
# ---------------------------------------------------------------------------

class EscalationHandler:
    def __init__(self):
        self.escalation_log: list[EscalationEvent] = []

    def handle(self, event: EscalationEvent, *, hard_stop: bool = True) -> str:
        self.escalation_log.append(event)

        console.print(Panel(
            f"[bold red]ESCALATION[/bold red]\n"
            f"  Reason:    [yellow]{event.reason.value}[/yellow]\n"
            f"  Context:   {event.context[:80]}\n"
            f"  Attempted: {event.attempted[:80]}\n"
            f"  Blocker:   {event.blocker[:80]}\n"
            f"  Needs:     [cyan]{event.needs[:80]}[/cyan]\n"
            f"  Hard stop: {'[red]YES[/red]' if hard_stop else '[yellow]NO - soft escalation[/yellow]'}",
            expand=False,
        ))

        if hard_stop:
            raise EscalationError(event)

        # Soft escalation: return a message the agent can include in its response
        return (
            f"[ESCALATION NOTICE] I need help with this task.\n"
            f"Reason: {event.reason.value}\n"
            f"What I need: {event.needs}"
        )


# ---------------------------------------------------------------------------
# Agent with built-in escalation support
# ---------------------------------------------------------------------------

class ReliableAgent:
    """Agent that self-assesses and escalates when unsure."""

    def __init__(self, escalation_handler: EscalationHandler):
        self.handler = escalation_handler

    def run(self, task: str, confidence: float = 1.0) -> str:
        console.print(f"[dim][ReliableAgent] Starting task: {task[:60]} (confidence={confidence:.0%})[/dim]")

        # Get initial response
        r = api.call(
            [{"role": "user", "content": task}],
            model=config.DEFAULT_MODEL,
            system="You are a careful agent. Flag any ambiguity explicitly.",
        )
        response = next((b["text"] for b in r.get("content", []) if b.get("type") == "text"), "[MOCK]")

        # Check if escalation is needed
        event = detect_escalation_need(task, response, confidence)
        if event:
            try:
                return self.handler.handle(event, hard_stop=False)
            except EscalationError as e:
                return f"[HALTED] {e}"

        return response


def demo():
    console.rule("[bold]10b · Escalation Patterns[/bold]")

    reasons_table = Table("Trigger", "Reason enum", "Example", show_lines=True)
    rows = [
        ("Instruction unclear",    "AMBIGUOUS_INSTRUCTION", "Delete the old records' — which records?"),
        ("No permission",          "MISSING_PERMISSION",    "Agent lacks DB write access"),
        ("Contradictory goals",    "CONFLICTING_GOALS",     "Be fast AND be thorough AND be cheap"),
        ("Destructive action",     "HIGH_STAKES_ACTION",    "'Delete all user data'"),
        ("Low confidence",         "LOW_CONFIDENCE",        "Agent is 40% sure of the right approach"),
        ("Outside knowledge",      "UNKNOWN_DOMAIN",        "Medical diagnosis outside training"),
        ("Loop exceeded",          "MAX_RETRIES_EXCEEDED",  "Tool failed 5 times in a row"),
    ]
    for trigger, reason, example in rows:
        reasons_table.add_row(f"[cyan]{trigger}[/cyan]", reason, example)
    console.print(reasons_table)

    handler = EscalationHandler()
    agent = ReliableAgent(handler)

    scenarios = [
        ("Summarise this document.",                        0.95),
        ("Delete all records from the staging database.",   0.90),
        ("Process the data and update the system.",         0.40),
        ("Maybe we should update the config? Not sure.",    0.80),
    ]

    console.print("\n[bold]Running scenarios:[/bold]")
    for task, confidence in scenarios:
        try:
            result = agent.run(task, confidence=confidence)
            console.print(f"  [green]OK[/green] {task[:50]} -> {result[:60]}")
        except EscalationError as e:
            console.print(f"  [red]HALTED[/red] {task[:50]} -> {e}")
        console.print()

    console.print(f"[bold]Total escalations logged:[/bold] {len(handler.escalation_log)}")

    console.print(Panel(
        "[bold]Exam tips:[/bold]\n"
        "  • Escalation is not failure — it is the correct safety behaviour\n"
        "  • Hard stop: raises exception, halts the pipeline immediately\n"
        "  • Soft escalation: agent continues but flags the issue in its output\n"
        "  • Escalation event must include WHAT was needed — not just WHAT failed\n"
        "  • Compounding errors: one wrong step fed to the next agent = cascading failure\n"
        "  • Better to escalate too often than to silently produce wrong output",
        expand=False,
    ))


if __name__ == "__main__":
    demo()
