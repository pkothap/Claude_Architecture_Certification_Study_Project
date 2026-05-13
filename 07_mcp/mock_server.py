"""
In-process mock MCP server.
"""
from __future__ import annotations

import json
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_MCP_DIR = os.path.dirname(__file__)
if _MCP_DIR not in sys.path:
    sys.path.insert(0, _MCP_DIR)

from protocol import MCPTool, MCPToolList


def _get_weather(city: str, unit: str = "celsius") -> dict:
    return {
        "city": city,
        "temperature": 22 if unit == "celsius" else 72,
        "unit": unit,
        "condition": "Partly cloudy",
        "source": "MockWeatherAPI",
    }


def _get_stock_price(ticker: str) -> dict:
    prices = {"AAPL": 189.50, "GOOGL": 175.20, "MSFT": 415.80}
    return {"ticker": ticker.upper(), "price": prices.get(ticker.upper(), 100.0),
            "currency": "USD", "source": "MockStockAPI"}


def _translate(text: str, target_language: str) -> dict:
    return {
        "original": text,
        "translated": f"[MOCK translation of '{text}' to {target_language}]",
        "target_language": target_language,
    }


class MockMCPServer:
    def __init__(self, name: str = "mock-mcp-server"):
        self.name = name
        self._tools: dict[str, MCPTool] = {}
        self._register_defaults()

    def _register_defaults(self):
        self.register(MCPTool(
            name="get_weather",
            description="Get current weather for a city.",
            input_schema={
                "type": "object",
                "properties": {
                    "city": {"type": "string"},
                    "unit": {"type": "string", "enum": ["celsius", "fahrenheit"], "default": "celsius"},
                },
                "required": ["city"],
            },
            handler=_get_weather,
        ))
        self.register(MCPTool(
            name="get_stock_price",
            description="Get current stock price for a ticker symbol.",
            input_schema={
                "type": "object",
                "properties": {"ticker": {"type": "string"}},
                "required": ["ticker"],
            },
            handler=_get_stock_price,
        ))
        self.register(MCPTool(
            name="translate",
            description="Translate text to a target language.",
            input_schema={
                "type": "object",
                "properties": {
                    "text": {"type": "string"},
                    "target_language": {"type": "string"},
                },
                "required": ["text", "target_language"],
            },
            handler=_translate,
        ))

    def register(self, tool: MCPTool):
        self._tools[tool.name] = tool

    def tools_list(self) -> dict:
        return MCPToolList(tools=list(self._tools.values())).to_dict()

    def tools_call(self, name: str, arguments: dict) -> dict:
        if name not in self._tools:
            return {"error": {"code": -32601, "message": f"Tool '{name}' not found"}}
        try:
            result = self._tools[name].call(**arguments)
            return {"content": [{"type": "text", "text": json.dumps(result, indent=2)}]}
        except Exception as exc:
            return {"error": {"code": -32603, "message": str(exc)}}

    def get_anthropic_tool_schemas(self) -> list[dict]:
        return [t.to_anthropic_schema() for t in self._tools.values()]
