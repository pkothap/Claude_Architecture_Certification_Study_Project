"""
Model-driven dynamic routing.

The router asks Claude to classify a request, then dispatches to the
appropriate specialist agent based on Claude's classification.

Certification concepts:
  - Using Claude as a planner/classifier (not just a responder)
  - Dynamic dispatch based on model output
  - Structured output / constrained routing
"""
from __future__ import annotations

import json
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from rich.console import Console
from rich.panel import Panel

import config
from core import client as api

console = Console()

ROUTE_OPTIONS = ["research", "analysis", "writing", "notification", "general"]

ROUTER_SYSTEM = f"""You are a request classifier.
Given a user request, classify it into EXACTLY ONE of: {ROUTE_OPTIONS}.
Respond with ONLY a JSON object: {{"route": "<category>", "reason": "<one sentence>"}}
Do not add any other text."""


def classify_request(request: str) -> dict:
    """Ask Claude to classify the request and return {route, reason}."""
    if config.MOCK_MODE:
        # Mock: simple keyword-based routing
        lower = request.lower()
        if any(w in lower for w in ["research", "find", "search", "look up"]):
            return {"route": "research", "reason": "Request involves information gathering."}
        if any(w in lower for w in ["analyse", "analyze", "data", "calculate"]):
            return {"route": "analysis", "reason": "Request involves data processing."}
        if any(w in lower for w in ["write", "draft", "summarise", "report"]):
            return {"route": "writing", "reason": "Request involves content creation."}
        if any(w in lower for w in ["notify", "send", "alert", "message"]):
            return {"route": "notification", "reason": "Request involves sending a message."}
        return {"route": "general", "reason": "No specific category matched."}

    response = api.call(
        [{"role": "user", "content": request}],
        model=config.SUBAGENT_MODEL,
        system=ROUTER_SYSTEM,
    )
    content = response.get("content", [])
    text = next((b["text"] for b in content if b.get("type") == "text"), "{}")
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {"route": "general", "reason": "Could not parse classification."}


# --- Route handlers ---

def handle_research(request: str) -> str:
    return f"[ResearchAgent] Searching for: {request}"

def handle_analysis(request: str) -> str:
    return f"[AnalysisAgent] Analysing: {request}"

def handle_writing(request: str) -> str:
    return f"[WriterAgent] Writing about: {request}"

def handle_notification(request: str) -> str:
    return f"[NotifyAgent] Sending: {request}"

def handle_general(request: str) -> str:
    return f"[GeneralAgent] Handling: {request}"

ROUTE_HANDLERS = {
    "research": handle_research,
    "analysis": handle_analysis,
    "writing": handle_writing,
    "notification": handle_notification,
    "general": handle_general,
}


def route(request: str) -> str:
    """Classify and dispatch a request, return the handler's response."""
    classification = classify_request(request)
    route_name = classification.get("route", "general")
    reason = classification.get("reason", "")

    handler = ROUTE_HANDLERS.get(route_name, handle_general)
    result = handler(request)

    console.print(
        Panel(
            f"[bold]Request:[/bold] {request}\n"
            f"[bold]Route:[/bold] [cyan]{route_name}[/cyan]\n"
            f"[bold]Reason:[/bold] {reason}\n"
            f"[bold]Result:[/bold] {result}",
            title="Dynamic Router",
            expand=False,
        )
    )
    return result


def demo():
    console.rule("[bold]03c · Dynamic Router[/bold]")

    test_requests = [
        "Research the history of attention mechanisms",
        "Analyse the sales data and find trends",
        "Write a blog post about prompt engineering",
        "Send an alert to the on-call engineer",
        "What time is it?",
    ]

    for req in test_requests:
        route(req)
        console.print()


if __name__ == "__main__":
    demo()
