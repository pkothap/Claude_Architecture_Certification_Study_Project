"""
Python implementations for each tool defined in definitions.py.

In mock mode these run normally (they're safe stubs).
In real mode the agentic loop calls them automatically.
"""
from __future__ import annotations

import io
import contextlib
import textwrap
from pathlib import Path


def web_search(query: str, max_results: int = 5) -> str:
    return (
        f"[MOCK search results for '{query}']\n"
        + "\n".join(
            f"{i+1}. Result {i+1}: Article about {query} — snippet #{i+1}"
            for i in range(min(max_results, 3))
        )
    )


def read_file(path: str, encoding: str = "utf-8") -> str:
    p = Path(path)
    if not p.exists():
        return f"[ERROR] File not found: {path}"
    try:
        return p.read_text(encoding=encoding)
    except Exception as exc:
        return f"[ERROR] {exc}"


def write_file(path: str, content: str, mode: str = "overwrite") -> str:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    flag = "w" if mode == "overwrite" else "a"
    try:
        p.write_text(content) if flag == "w" else p.open("a").write(content)
        return f"[OK] Written {len(content)} chars to {path}"
    except Exception as exc:
        return f"[ERROR] {exc}"


def run_python(code: str, timeout_seconds: int = 10) -> str:
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            exec(textwrap.dedent(code), {})  # noqa: S102
        return buf.getvalue() or "[OK] (no output)"
    except Exception as exc:
        return f"[ERROR] {exc}"


def send_notification(
    channel: str, recipient: str, message: str, priority: str = "normal"
) -> str:
    return (
        f"[MOCK] Notification sent via {channel} to {recipient} "
        f"(priority={priority}): {message[:60]}"
    )


# --- Dispatch table (name → callable) ---
TOOL_REGISTRY: dict[str, callable] = {
    "web_search": web_search,
    "read_file": read_file,
    "write_file": write_file,
    "run_python": run_python,
    "send_notification": send_notification,
}


def dispatch(tool_name: str, tool_input: dict) -> str:
    fn = TOOL_REGISTRY.get(tool_name)
    if fn is None:
        return f"[ERROR] Unknown tool: {tool_name}"
    try:
        return fn(**tool_input)
    except Exception as exc:
        return f"[ERROR] Tool '{tool_name}' raised: {exc}"
