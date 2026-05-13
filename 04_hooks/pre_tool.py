"""
Pre-tool hooks: validation, rate-limiting, logging.

These run BEFORE a tool executes and can block execution.
"""
from __future__ import annotations

import time
from collections import defaultdict

from rich.console import Console

from core.types import HookEvent

console = Console()

# ---------------------------------------------------------------------------
# 1. Logger hook — always runs, never blocks
# ---------------------------------------------------------------------------

def log_tool_call(event: HookEvent) -> HookEvent:
    console.print(
        f"[dim][PRE-HOOK log] Tool=[bold]{event.tool_name}[/bold] "
        f"input={str(event.tool_input)[:80]}[/dim]"
    )
    return event


# ---------------------------------------------------------------------------
# 2. Input validator — blocks if required fields are missing or invalid
# ---------------------------------------------------------------------------

REQUIRED_FIELDS: dict[str, list[str]] = {
    "send_notification": ["channel", "recipient", "message"],
    "write_file": ["path", "content"],
}

def validate_inputs(event: HookEvent) -> HookEvent:
    required = REQUIRED_FIELDS.get(event.tool_name, [])
    for field in required:
        if field not in event.tool_input or not event.tool_input[field]:
            event.blocked = True
            event.reason = f"Missing required field: '{field}'"
            return event
    return event


# ---------------------------------------------------------------------------
# 3. Rate limiter — blocks if a tool is called too frequently
# ---------------------------------------------------------------------------

_call_times: dict[str, list[float]] = defaultdict(list)
RATE_LIMITS: dict[str, tuple[int, float]] = {
    # tool_name: (max_calls, window_seconds)
    "web_search": (5, 60.0),
    "send_notification": (2, 60.0),
}

def rate_limit(event: HookEvent) -> HookEvent:
    limit = RATE_LIMITS.get(event.tool_name)
    if limit is None:
        return event
    max_calls, window = limit
    now = time.time()
    times = _call_times[event.tool_name]
    # Evict old entries
    _call_times[event.tool_name] = [t for t in times if now - t < window]
    if len(_call_times[event.tool_name]) >= max_calls:
        event.blocked = True
        event.reason = (
            f"Rate limit exceeded: {max_calls} calls per {window:.0f}s "
            f"for tool '{event.tool_name}'"
        )
        return event
    _call_times[event.tool_name].append(now)
    return event


# ---------------------------------------------------------------------------
# 4. Sensitive path guard — blocks writes to protected directories
# ---------------------------------------------------------------------------

PROTECTED_PATHS = ["/etc/", "/sys/", "C:\\Windows\\", "~/.ssh/"]

def guard_file_writes(event: HookEvent) -> HookEvent:
    if event.tool_name != "write_file":
        return event
    path = event.tool_input.get("path", "")
    for protected in PROTECTED_PATHS:
        if path.startswith(protected):
            event.blocked = True
            event.reason = f"Write to protected path denied: {path}"
            return event
    return event


# ---------------------------------------------------------------------------
# Demo
# ---------------------------------------------------------------------------

def demo():
    import sys, os
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

    from rich.console import Console
    from rich.table import Table
    from core.types import HookEvent
    from core.loader import load_module

    _post = load_module("04_hooks", "post_tool.py")
    _reg  = load_module("04_hooks", "registry.py")

    console = Console()
    console.rule("[bold]04 · Hooks (Pre-tool + Post-tool)[/bold]")

    reg = _reg.HookRegistry()
    reg.register("pre_tool",  log_tool_call)
    reg.register("pre_tool",  validate_inputs)
    reg.register("pre_tool",  rate_limit)
    reg.register("pre_tool",  guard_file_writes)
    reg.register("post_tool", _post.audit_logger)
    reg.register("post_tool", _post.scrub_pii)
    reg.register("post_tool", _post.detect_errors)

    _impls = load_module("01_tools", "implementations.py")

    def hooked_call(name, inp):
        pre = reg.fire_pre(name, inp)
        if pre.blocked:
            console.print(f"  [red]BLOCKED:[/red] {pre.reason}")
            return
        result = _impls.dispatch(name, inp)
        post = reg.fire_post(name, inp, result)
        console.print(f"  [green]OK:[/green] {post.tool_result[:70]}")

    table = Table("Scenario", "Tool", "Input", show_lines=True)
    table.add_row("Normal search",    "web_search",        "query=Claude hooks")
    table.add_row("Blocked write",    "write_file",        "path=C:\\Windows\\evil.txt")
    table.add_row("Missing field",    "send_notification", "channel=email (no recipient)")
    console.print(table)

    console.print("\n[bold]Running hooked calls:[/bold]")
    hooked_call("web_search", {"query": "Claude hooks"})
    hooked_call("write_file", {"path": "C:\\Windows\\evil.txt", "content": "x"})
    hooked_call("send_notification", {"channel": "email", "message": "hello"})

    console.print(f"\n[bold]Audit log entries:[/bold] {len(_post.AUDIT_LOG)}")
    for entry in _post.AUDIT_LOG:
        console.print(f"  {entry['ts'][:19]} | {entry['tool']}")

