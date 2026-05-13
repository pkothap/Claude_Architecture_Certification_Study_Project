"""
Error propagation across agent boundaries.

Certification concepts:
  - Errors must be typed, not swallowed — a bare "error occurred" is useless
  - Structured errors carry: error_type, message, source_agent, recoverable flag
  - Propagation policy: HALT, RETRY, FALLBACK, or SKIP
  - Retry with backoff: transient errors (rate limit, timeout) should retry
  - Fallback: if primary agent fails, try a simpler approach
  - Error budget: stop the pipeline after N errors to prevent runaway costs
  - Tool errors (stop_reason=tool_use with error content) must be returned to Claude
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import time
import random
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

console = Console()


class ErrorType(Enum):
    TOOL_FAILURE       = "tool_failure"
    AGENT_TIMEOUT      = "agent_timeout"
    VALIDATION_FAILED  = "validation_failed"
    PERMISSION_DENIED  = "permission_denied"
    RATE_LIMITED       = "rate_limited"
    CONTEXT_OVERFLOW   = "context_overflow"
    UNEXPECTED         = "unexpected"


class PropagationPolicy(Enum):
    HALT     = "halt"       # stop the pipeline
    RETRY    = "retry"      # retry the same step
    FALLBACK = "fallback"   # try an alternative
    SKIP     = "skip"       # log and continue


@dataclass
class AgentError:
    error_type: ErrorType
    message: str
    source_agent: str
    recoverable: bool
    policy: PropagationPolicy
    context: dict = field(default_factory=dict)

    def to_tool_result(self, tool_use_id: str) -> dict:
        """Convert to a tool_result block that Claude can receive."""
        return {
            "type": "tool_result",
            "tool_use_id": tool_use_id,
            "content": f"[ERROR:{self.error_type.value}] {self.message}",
            "is_error": True,
        }


# ---------------------------------------------------------------------------
# Policy table — maps error types to propagation policies
# ---------------------------------------------------------------------------

ERROR_POLICIES: dict[ErrorType, PropagationPolicy] = {
    ErrorType.TOOL_FAILURE:      PropagationPolicy.RETRY,
    ErrorType.AGENT_TIMEOUT:     PropagationPolicy.RETRY,
    ErrorType.RATE_LIMITED:      PropagationPolicy.RETRY,
    ErrorType.VALIDATION_FAILED: PropagationPolicy.FALLBACK,
    ErrorType.PERMISSION_DENIED: PropagationPolicy.HALT,
    ErrorType.CONTEXT_OVERFLOW:  PropagationPolicy.FALLBACK,
    ErrorType.UNEXPECTED:        PropagationPolicy.HALT,
}


def classify_error(exc: Exception, source: str) -> AgentError:
    """Turn a raw exception into a typed AgentError."""
    msg = str(exc)
    if "rate limit" in msg.lower() or "429" in msg:
        etype = ErrorType.RATE_LIMITED
    elif "timeout" in msg.lower():
        etype = ErrorType.AGENT_TIMEOUT
    elif "permission" in msg.lower() or "403" in msg:
        etype = ErrorType.PERMISSION_DENIED
    elif "context" in msg.lower() or "token" in msg.lower():
        etype = ErrorType.CONTEXT_OVERFLOW
    else:
        etype = ErrorType.UNEXPECTED

    policy = ERROR_POLICIES[etype]
    return AgentError(
        error_type=etype,
        message=msg,
        source_agent=source,
        recoverable=policy in (PropagationPolicy.RETRY, PropagationPolicy.FALLBACK, PropagationPolicy.SKIP),
        policy=policy,
    )


# ---------------------------------------------------------------------------
# Retry with exponential backoff
# ---------------------------------------------------------------------------

def with_retry(
    fn: Callable[[], Any],
    *,
    max_attempts: int = 3,
    base_delay: float = 0.1,
    agent_name: str = "unknown",
) -> Any:
    """Run fn with exponential backoff on retryable errors."""
    for attempt in range(1, max_attempts + 1):
        try:
            return fn()
        except Exception as exc:
            err = classify_error(exc, agent_name)
            if err.policy != PropagationPolicy.RETRY or attempt == max_attempts:
                raise
            delay = base_delay * (2 ** (attempt - 1)) + random.uniform(0, 0.05)
            console.print(
                f"[yellow][retry {attempt}/{max_attempts}] {agent_name}: "
                f"{err.error_type.value} — retrying in {delay:.2f}s[/yellow]"
            )
            time.sleep(delay)
    raise RuntimeError(f"All {max_attempts} retries exhausted")


# ---------------------------------------------------------------------------
# Error-budget pipeline
# ---------------------------------------------------------------------------

class ErrorBudgetPipeline:
    """
    Runs a sequence of steps. Stops if errors exceed the budget.
    Applies per-step policies: halt, retry, fallback, skip.
    """

    def __init__(self, error_budget: int = 2):
        self.error_budget = error_budget
        self._errors: list[AgentError] = []
        self._results: dict[str, Any] = {}

    def run(self, steps: list[dict]) -> dict:
        """
        Each step: {name, fn, fallback_fn (optional), agent_name}
        """
        table = Table("Step", "Status", "Policy", "Error/Result", show_lines=True)

        for step in steps:
            name = step["name"]
            fn = step["fn"]
            fallback = step.get("fallback_fn")
            agent_name = step.get("agent_name", name)

            if len(self._errors) >= self.error_budget:
                table.add_row(name, "[red]SKIPPED[/red]", "budget_exceeded", "Error budget exhausted")
                continue

            try:
                result = fn()
                self._results[name] = result
                table.add_row(name, "[green]OK[/green]", "—", str(result)[:60])

            except Exception as exc:
                err = classify_error(exc, agent_name)
                self._errors.append(err)

                if err.policy == PropagationPolicy.HALT:
                    table.add_row(name, "[red]HALT[/red]", "halt", err.message[:60])
                    console.print(table)
                    console.print(f"[red bold]Pipeline halted at '{name}': {err.message}[/red bold]")
                    return {"status": "halted", "results": self._results, "errors": self._errors}

                elif err.policy == PropagationPolicy.FALLBACK and fallback:
                    try:
                        result = fallback()
                        self._results[name] = result
                        table.add_row(name, "[yellow]FALLBACK[/yellow]", "fallback", str(result)[:60])
                    except Exception as exc2:
                        table.add_row(name, "[red]FALLBACK FAILED[/red]", "fallback", str(exc2)[:60])

                elif err.policy == PropagationPolicy.SKIP:
                    table.add_row(name, "[yellow]SKIPPED[/yellow]", "skip", err.message[:60])

                else:
                    table.add_row(name, "[red]ERROR[/red]", err.policy.value, err.message[:60])

        console.print(table)
        status = "completed" if len(self._errors) < self.error_budget else "degraded"
        return {"status": status, "results": self._results, "errors": self._errors}


def demo():
    console.rule("[bold]10c · Error Propagation[/bold]")

    # Show policy table
    ptable = Table("Error Type", "Default Policy", "Rationale", show_lines=True)
    for etype, policy in ERROR_POLICIES.items():
        color = {"halt": "red", "retry": "yellow", "fallback": "cyan", "skip": "dim"}[policy.value]
        ptable.add_row(etype.value, f"[{color}]{policy.value}[/{color}]",
                       {"halt": "Unrecoverable — stop immediately",
                        "retry": "Transient — will resolve on retry",
                        "fallback": "Try alternative approach",
                        "skip": "Non-critical — log and continue"}[policy.value])
    console.print(ptable)

    # Error budget pipeline demo
    console.print("\n[bold]Error-budget pipeline (budget=2):[/bold]")
    call_count = [0]

    def step_ok():
        return "result_A"

    def step_flaky():
        call_count[0] += 1
        if call_count[0] < 2:
            raise TimeoutError("agent timeout after 30s")
        return "result_B (recovered)"

    def step_permission_fail():
        raise PermissionError("permission denied: read /etc/secrets")

    def step_fallback_ok():
        return "result_C (fallback)"

    def step_fallback_primary():
        raise ValueError("primary method failed: context overflow")

    pipeline = ErrorBudgetPipeline(error_budget=2)
    outcome = pipeline.run([
        {"name": "step-A", "fn": step_ok,              "agent_name": "Researcher"},
        {"name": "step-B", "fn": step_flaky,           "agent_name": "Analyser",
         "fallback_fn": lambda: "step_B fallback result"},
        {"name": "step-C", "fn": step_fallback_primary, "agent_name": "Writer",
         "fallback_fn": step_fallback_ok},
        {"name": "step-D", "fn": step_ok,              "agent_name": "Notifier"},
    ])

    console.print(f"\nOutcome: [bold]{outcome['status']}[/bold]  "
                  f"Results: {list(outcome['results'].keys())}  "
                  f"Errors: {len(outcome['errors'])}")

    console.print(Panel(
        "[bold]Exam tips:[/bold]\n"
        "  • Tool errors must be returned as tool_result with is_error=True — not swallowed\n"
        "  • is_error=True tells Claude the tool failed so it can change strategy\n"
        "  • HALT on permission denied — retrying will just fail again\n"
        "  • RETRY with backoff on rate limits — 429s are always transient\n"
        "  • Error budget prevents runaway pipelines from burning tokens on hopeless tasks\n"
        "  • Fallback model: try Opus, fall back to Sonnet if context overflow",
        expand=False,
    ))


if __name__ == "__main__":
    demo()
