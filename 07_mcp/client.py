"""
MCP Client — discovers tools from the server and calls them via Claude.
"""
from __future__ import annotations

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_MCP_DIR = os.path.dirname(__file__)
if _MCP_DIR not in sys.path:
    sys.path.insert(0, _MCP_DIR)

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

import config
from core import client as api
from core.types import ToolCall
from mock_server import MockMCPServer
from protocol import print_protocol_overview

console = Console()


class MCPClient:
    def __init__(self, server: MockMCPServer):
        self.server = server
        self._tool_schemas: list[dict] = []
        self._discover()

    def _discover(self):
        listing = self.server.tools_list()
        self._tool_schemas = [
            {
                "name": t["name"],
                "description": t["description"],
                "input_schema": t["inputSchema"],
            }
            for t in listing.get("tools", [])
        ]
        console.print(f"[dim][MCPClient] Discovered {len(self._tool_schemas)} tools[/dim]")

    def run(self, user_request: str, max_iterations: int = 5,
            _mock_tool_call: dict | None = None) -> str:
        messages: list[dict] = [{"role": "user", "content": user_request}]

        for iteration in range(1, max_iterations + 1):
            mock_calls = [_mock_tool_call] if _mock_tool_call and iteration == 1 else None
            response = api.call(
                messages,
                model=config.DEFAULT_MODEL,
                tools=self._tool_schemas,
                _mock_tool_calls=mock_calls,
            )

            stop_reason = response.get("stop_reason", "end_turn")
            content = response.get("content", [])
            messages.append({"role": "assistant", "content": content})

            if stop_reason == "end_turn":
                return next((b["text"] for b in content if b.get("type") == "text"), "[done]")

            results = []
            for block in content:
                if block.get("type") != "tool_use":
                    continue
                tc = ToolCall(id=block["id"], name=block["name"], input=block["input"])
                console.print(f"[cyan][MCP] Calling:[/cyan] {tc.name}({tc.input})")
                resp = self.server.tools_call(tc.name, tc.input)
                result_text = (
                    resp["content"][0]["text"] if "content" in resp
                    else f"[ERROR] {resp['error']['message']}"
                )
                console.print(f"[dim]  Result: {result_text[:80]}[/dim]")
                results.append({"type": "tool_result", "tool_use_id": tc.id, "content": result_text})

            messages.append({"role": "user", "content": results})

        return "[max iterations reached]"


def demo():
    console.rule("[bold]07 · MCP (Model Context Protocol)[/bold]")
    print_protocol_overview()

    server = MockMCPServer()
    listing = server.tools_list()
    table = Table("Tool", "Description", title="MCP Server Tools")
    for t in listing["tools"]:
        table.add_row(t["name"], t["description"])
    console.print(table)

    console.print("\n[bold]Direct server calls:[/bold]")
    weather = server.tools_call("get_weather", {"city": "London"})
    console.print(f"  Weather: {weather['content'][0]['text']}")
    stock = server.tools_call("get_stock_price", {"ticker": "AAPL"})
    console.print(f"  Stock: {stock['content'][0]['text']}")

    console.print("\n[bold]Claude via MCP client:[/bold]")
    client = MCPClient(server)
    result = client.run(
        "What's the weather in Paris?",
        _mock_tool_call={"name": "get_weather", "input": {"city": "Paris"}},
    )
    console.print(f"[green]Final:[/green] {result[:150]}")


if __name__ == "__main__":
    demo()
