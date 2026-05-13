"""
Post-tool hooks: auditing, result sanitisation, metrics.

These run AFTER a tool executes and can transform the result.
"""
from __future__ import annotations

import re
from datetime import datetime

from rich.console import Console

from core.types import HookEvent

console = Console()

# ---------------------------------------------------------------------------
# Audit log (in-memory for demo; replace with persistent store)
# ---------------------------------------------------------------------------

AUDIT_LOG: list[dict] = []


def audit_logger(event: HookEvent) -> HookEvent:
    entry = {
        "ts": datetime.utcnow().isoformat(),
        "tool": event.tool_name,
        "input": event.tool_input,
        "result_excerpt": (event.tool_result or "")[:120],
    }
    AUDIT_LOG.append(entry)
    console.print(f"[dim][POST-HOOK audit] {entry['tool']} @ {entry['ts'][:19]}[/dim]")
    return event


# ---------------------------------------------------------------------------
# PII scrubber — removes emails, phone numbers from results
# ---------------------------------------------------------------------------

_EMAIL_RE = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z]{2,}")
_PHONE_RE = re.compile(r"\b\d{3}[-.\s]?\d{3}[-.\s]?\d{4}\b")

def scrub_pii(event: HookEvent) -> HookEvent:
    if event.tool_result is None:
        return event
    scrubbed = _EMAIL_RE.sub("[EMAIL REDACTED]", event.tool_result)
    scrubbed = _PHONE_RE.sub("[PHONE REDACTED]", scrubbed)
    if scrubbed != event.tool_result:
        console.print("[yellow][POST-HOOK] PII scrubbed from result[/yellow]")
    event.tool_result = scrubbed
    return event


# ---------------------------------------------------------------------------
# Error detector — logs a warning when a tool returns an error
# ---------------------------------------------------------------------------

def detect_errors(event: HookEvent) -> HookEvent:
    result = event.tool_result or ""
    if result.startswith("[ERROR]"):
        console.print(
            f"[red bold][POST-HOOK] Tool '{event.tool_name}' returned error: "
            f"{result[:80]}[/red bold]"
        )
    return event
