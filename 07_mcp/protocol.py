"""
MCP (Model Context Protocol) — tool protocol structure.

Certification concepts:
  - MCP standardises how tools are described and invoked
  - A tool has: name, description, inputSchema (JSON Schema)
  - An MCP server exposes a list of tools and a call interface
  - Claude uses MCP tools the same way as API-level tools
  - The protocol runs over JSON-RPC (stdio or HTTP SSE)
"""
from __future__ import annotations

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from dataclasses import dataclass, field
from typing import Any, Callable

from rich.console import Console
from rich.table import Table

console = Console()


@dataclass
class MCPTool:
    """
    Represents a single MCP tool definition.
    Maps directly to the Anthropic tool schema format.
    """
    name: str
    description: str
    input_schema: dict[str, Any]
    handler: Callable[..., Any]

    def to_anthropic_schema(self) -> dict:
        """Convert to the format expected by client.messages.create(tools=[...])."""
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
        }

    def call(self, **kwargs) -> Any:
        return self.handler(**kwargs)


@dataclass
class MCPToolList:
    """Simulates the tools/list JSON-RPC response."""
    tools: list[MCPTool] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "tools": [
                {
                    "name": t.name,
                    "description": t.description,
                    "inputSchema": t.input_schema,
                }
                for t in self.tools
            ]
        }


def print_protocol_overview():
    console.print("""
[bold cyan]MCP Protocol Overview[/bold cyan]

  [bold]Transport:[/bold]  stdio (local) or HTTP+SSE (remote)
  [bold]Protocol:[/bold]   JSON-RPC 2.0

  [bold]Key RPC methods:[/bold]
  ┌─────────────────┬────────────────────────────────────────────┐
  │ Method          │ Purpose                                    │
  ├─────────────────┼────────────────────────────────────────────┤
  │ tools/list      │ Discover available tools                   │
  │ tools/call      │ Execute a tool by name + arguments         │
  │ resources/list  │ List readable resources (files, DB, etc.)  │
  │ prompts/list    │ List server-provided prompt templates      │
  └─────────────────┴────────────────────────────────────────────┘

  [bold]Flow:[/bold]
    1. Claude Code / API connects to MCP server (stdio/SSE)
    2. Client calls tools/list → receives tool schemas
    3. Client passes schemas to Claude as normal tool definitions
    4. Claude calls a tool → client dispatches to tools/call
    5. Result returned to Claude as tool_result
""")
