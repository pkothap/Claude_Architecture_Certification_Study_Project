"""
Human-in-the-loop checkpoints.

Certification concepts:
  - Agents must pause for human approval before irreversible/risky actions
  - Checkpoint = explicit pause + approval gate before proceeding
  - Hard gates: always require approval (delete, push, deploy)
  - Soft gates: require approval only when confidence is low
  - Approval response: APPROVE, REJECT, or MODIFY (with revised instructions)
  - In Claude Code: implemented via tool confirmation prompts
  - In API: implemented by the application layer, not Claude itself
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

console = Console()


class ApprovalStatus(Enum):
    APPROVED = "approved"
    REJECTED  = "rejected"
    MODIFIED  = "modified"


@dataclass
class CheckpointResult:
    status: ApprovalStatus
    action: str
    payload: Any
    reviewer_note: str = ""
    modified_payload: Any = None


# ---------------------------------------------------------------------------
# Risk classifier — decides if an action needs human review
# ---------------------------------------------------------------------------

HARD_GATE_ACTIONS = {
    "delete_file", "drop_table", "git_push", "deploy", "send_email",
    "modify_permissions", "write_to_production",
}

SOFT_GATE_THRESHOLD = 0.75  # require review if confidence < this


def requires_review(action: str, confidence: float = 1.0) -> bool:
    """Return True if this action needs a human checkpoint."""
    if action in HARD_GATE_ACTIONS:
        return True
    if confidence < SOFT_GATE_THRESHOLD:
        return True
    return False


# ---------------------------------------------------------------------------
# Mock approval gate (simulates the human's decision)
# ---------------------------------------------------------------------------

class ApprovalGate:
    """
    In production this would show the action to a human and wait.
    In this demo we simulate approval decisions for study purposes.
    """

    def __init__(self, auto_approve_pattern: list[str] | None = None):
        self._auto_approve = set(auto_approve_pattern or [])
        self._review_log: list[CheckpointResult] = []

    def request_approval(
        self,
        action: str,
        payload: Any,
        *,
        description: str = "",
        confidence: float = 1.0,
    ) -> CheckpointResult:
        is_hard = action in HARD_GATE_ACTIONS
        is_low_confidence = confidence < SOFT_GATE_THRESHOLD

        console.print(Panel(
            f"[bold yellow]CHECKPOINT[/bold yellow]\n"
            f"  Action:      [cyan]{action}[/cyan]\n"
            f"  Payload:     {str(payload)[:80]}\n"
            f"  Confidence:  {confidence:.0%}\n"
            f"  Gate type:   {'[red]HARD[/red]' if is_hard else '[yellow]SOFT[/yellow]'}\n"
            f"  Description: {description}",
            expand=False,
        ))

        # Simulation logic for demo
        if action in self._auto_approve:
            status = ApprovalStatus.APPROVED
            note = "auto-approved (in auto_approve list)"
        elif action == "delete_file" and "test" in str(payload).lower():
            status = ApprovalStatus.APPROVED
            note = "approved: test file deletion is safe"
        elif action == "delete_file":
            status = ApprovalStatus.REJECTED
            note = "rejected: production file deletion requires manual review"
        elif is_low_confidence:
            status = ApprovalStatus.MODIFIED
            note = f"modified: low confidence ({confidence:.0%}), proceeding with caution"
        else:
            status = ApprovalStatus.APPROVED
            note = "approved"

        color = {"approved": "green", "rejected": "red", "modified": "yellow"}[status.value]
        console.print(f"  Decision: [{color}]{status.value.upper()}[/{color}]  — {note}\n")

        result = CheckpointResult(
            status=status,
            action=action,
            payload=payload,
            reviewer_note=note,
            modified_payload=payload if status == ApprovalStatus.MODIFIED else None,
        )
        self._review_log.append(result)
        return result

    @property
    def review_log(self) -> list[CheckpointResult]:
        return self._review_log


# ---------------------------------------------------------------------------
# Agent wrapper with checkpoint integration
# ---------------------------------------------------------------------------

class CheckpointedAgent:
    """Wraps an action-executor with pre-action approval gates."""

    def __init__(self, gate: ApprovalGate):
        self.gate = gate

    def execute(self, action: str, payload: Any,
                confidence: float = 1.0, description: str = "") -> str:
        if requires_review(action, confidence):
            result = self.gate.request_approval(
                action, payload, confidence=confidence, description=description
            )
            if result.status == ApprovalStatus.REJECTED:
                return f"[BLOCKED] Action '{action}' was rejected: {result.reviewer_note}"
            if result.status == ApprovalStatus.MODIFIED:
                payload = result.modified_payload or payload
        return f"[EXECUTED] {action}({payload})"


def demo():
    console.rule("[bold]10a · Human-in-the-Loop Checkpoints[/bold]")

    table = Table("Gate Type", "Trigger", "Example actions", show_lines=True)
    table.add_row("[red]Hard gate[/red]",   "Always — regardless of confidence", "delete, push, deploy, drop_table")
    table.add_row("[yellow]Soft gate[/yellow]", f"confidence < {SOFT_GATE_THRESHOLD:.0%}", "Any action when agent is uncertain")
    table.add_row("[green]No gate[/green]",  "High confidence + not in hard list",  "read_file, search, analyse")
    console.print(table)

    gate = ApprovalGate(auto_approve_pattern=["read_file", "web_search"])
    agent = CheckpointedAgent(gate)

    scenarios = [
        ("read_file",         "/src/config.py",          1.0,  "Read config for analysis"),
        ("delete_file",       "/tests/test_utils.py",    1.0,  "Remove obsolete test"),
        ("delete_file",       "/src/auth/middleware.py", 1.0,  "Remove legacy auth"),
        ("git_push",          "origin/main",             0.95, "Push reviewed changes"),
        ("write_to_production", "config.json",           0.6,  "Low-confidence config update"),
    ]

    for action, payload, confidence, desc in scenarios:
        result = agent.execute(action, payload, confidence=confidence, description=desc)
        console.print(f"  {result}")

    console.print(f"\n[bold]Review log ({len(gate.review_log)} checkpoints):[/bold]")
    log_table = Table("Action", "Status", "Note", show_lines=True)
    for r in gate.review_log:
        color = {"approved": "green", "rejected": "red", "modified": "yellow"}[r.status.value]
        log_table.add_row(r.action, f"[{color}]{r.status.value}[/{color}]", r.reviewer_note[:60])
    console.print(log_table)

    console.print(Panel(
        "[bold]Exam tips:[/bold]\n"
        "  • Hard gates block unconditionally — no override by confidence\n"
        "  • Soft gates trigger on low confidence OR unusual payload patterns\n"
        "  • Approval gate is application-layer logic, not Claude's — Claude proposes, you decide\n"
        "  • In Claude Code: tool confirmation prompts ARE the approval gate\n"
        "  • MODIFY response lets the human redirect mid-task without full rejection",
        expand=False,
    ))


if __name__ == "__main__":
    demo()
