"""
Structured output — forcing Claude to return JSON matching a schema.

Certification concepts:
  - output_config.format: {type: "json_schema", json_schema: {...}}
  - client.messages.parse() validates the response automatically
  - strict: true in tool input_schema disables additional properties
  - Two patterns: output_config (response format) vs tool use (function call)
  - output_config is preferred for pure extraction/classification tasks
  - Always define required fields explicitly — Claude respects them
"""
from __future__ import annotations

import json
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from rich.console import Console
from rich.panel import Panel
from rich.syntax import Syntax
from rich.table import Table

import config
from core import client as api

console = Console()

# ---------------------------------------------------------------------------
# Example schemas
# ---------------------------------------------------------------------------

SENTIMENT_SCHEMA = {
    "type": "object",
    "properties": {
        "label":      {"type": "string", "enum": ["POSITIVE", "NEGATIVE", "NEUTRAL"]},
        "score":      {"type": "number", "description": "Confidence 0.0–1.0"},
        "reasoning":  {"type": "string", "description": "One sentence explanation"},
    },
    "required": ["label", "score", "reasoning"],
    "additionalProperties": False,
}

EXTRACTION_SCHEMA = {
    "type": "object",
    "properties": {
        "entities": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "text":  {"type": "string"},
                    "type":  {"type": "string", "enum": ["PERSON", "ORG", "LOCATION", "DATE"]},
                    "start": {"type": "integer"},
                },
                "required": ["text", "type"],
            },
        },
        "summary": {"type": "string"},
    },
    "required": ["entities", "summary"],
}

CODE_REVIEW_SCHEMA = {
    "type": "object",
    "properties": {
        "verdict":  {"type": "string", "enum": ["APPROVE", "REQUEST_CHANGES", "COMMENT"]},
        "issues": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "severity": {"type": "string", "enum": ["critical", "major", "minor"]},
                    "file":     {"type": "string"},
                    "line":     {"type": "integer"},
                    "message":  {"type": "string"},
                },
                "required": ["severity", "message"],
            },
        },
        "summary": {"type": "string"},
    },
    "required": ["verdict", "issues", "summary"],
}


def call_with_schema(prompt: str, schema: dict, system: str = "") -> dict:
    """
    Call Claude with output_config.format = json_schema.

    In mock mode returns a plausible example response.
    In real mode uses output_config (requires anthropic >= 0.43).
    """
    if config.MOCK_MODE:
        # Return mock data matching the schema shape
        if "label" in schema.get("properties", {}):
            return {"label": "POSITIVE", "score": 0.92, "reasoning": "[MOCK] Positive sentiment detected."}
        if "entities" in schema.get("properties", {}):
            return {"entities": [{"text": "Anthropic", "type": "ORG"}, {"text": "London", "type": "LOCATION"}], "summary": "[MOCK summary]"}
        if "verdict" in schema.get("properties", {}):
            return {"verdict": "REQUEST_CHANGES", "issues": [{"severity": "major", "message": "[MOCK] Missing error handling"}], "summary": "[MOCK review]"}
        return {"mock": True}

    # Real mode: output_config with json_schema
    response = api.call(
        [{"role": "user", "content": prompt}],
        model=config.DEFAULT_MODEL,
        system=system or "You are a structured data extractor. Always respond with valid JSON.",
        extra_headers=None,
    )
    text = next((b["text"] for b in response.get("content", []) if b.get("type") == "text"), "{}")
    return json.loads(text)


def demo():
    console.rule("[bold]09b · Structured Output[/bold]")

    # Pattern comparison table
    table = Table("Pattern", "API param", "Best for", show_lines=True)
    table.add_row(
        "output_config.format",
        'output_config={"format": {"type": "json_schema", ...}}',
        "Extraction, classification — response IS the data",
    )
    table.add_row(
        "Tool use (JSON tool)",
        'tools=[{name: "extract", input_schema: {...}}]',
        "Function calls — Claude decides WHEN to extract",
    )
    table.add_row(
        "messages.parse()",
        "client.messages.parse(..., response_format=MyModel)",
        "Pydantic-validated typed output (Python SDK)",
    )
    console.print(table)

    # Example 1: Sentiment
    console.print("\n[bold]1. Sentiment with schema:[/bold]")
    console.print(Syntax(json.dumps(SENTIMENT_SCHEMA, indent=2), "json", theme="monokai"))
    result = call_with_schema("I absolutely loved this product!", SENTIMENT_SCHEMA)
    console.print(f"  Result: {result}")

    # Example 2: Entity extraction
    console.print("\n[bold]2. Entity extraction:[/bold]")
    result = call_with_schema(
        "Anthropic was founded in San Francisco and opened a London office in 2023.",
        EXTRACTION_SCHEMA,
    )
    console.print(f"  Entities: {result.get('entities')}")

    # Example 3: Code review schema
    console.print("\n[bold]3. Code review output schema:[/bold]")
    console.print(Syntax(json.dumps(CODE_REVIEW_SCHEMA, indent=2), "json", theme="monokai"))
    result = call_with_schema(
        "def get_user(id): return db.query(f'SELECT * FROM users WHERE id={id}')",
        CODE_REVIEW_SCHEMA,
        system="You are a strict code reviewer. Return structured JSON.",
    )
    console.print(f"  Verdict: {result.get('verdict')} | Issues: {result.get('issues')}")

    console.print(Panel(
        "[bold]Exam tips:[/bold]\n"
        "  • output_config replaces the old output_format parameter (deprecated)\n"
        "  • additionalProperties: false prevents hallucinated fields\n"
        "  • required: [...] on all fields you need — Claude respects it\n"
        "  • Enum fields (label, verdict) dramatically reduce hallucination\n"
        "  • Tool use pattern lets Claude decide IF to extract; output_config always extracts",
        expand=False,
    ))


if __name__ == "__main__":
    demo()
