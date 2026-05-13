"""
Batch API — processing many requests asynchronously at ~50% cost.

Certification concepts:
  - Endpoint: POST /v1/messages/batches
  - Each item has a custom_id + params (same as messages.create)
  - Returns immediately with a batch object; poll for completion
  - Results available at: GET /v1/messages/batches/{id}/results
  - Max 10,000 requests per batch, 24-hour window
  - 50% cheaper than synchronous API; best for offline/bulk workloads
  - Not suitable for: real-time, user-facing, streaming needs
"""
from __future__ import annotations

import json
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

import config
from core import client as api

console = Console()

# ---------------------------------------------------------------------------
# Batch request structure
# ---------------------------------------------------------------------------

BATCH_REQUEST_EXAMPLE = [
    {
        "custom_id": "sentiment-001",
        "params": {
            "model": config.SUBAGENT_MODEL,
            "max_tokens": 64,
            "system": "Classify sentiment: POSITIVE, NEGATIVE, or NEUTRAL. Reply with one word.",
            "messages": [{"role": "user", "content": "This is the best tool I've ever used!"}],
        },
    },
    {
        "custom_id": "sentiment-002",
        "params": {
            "model": config.SUBAGENT_MODEL,
            "max_tokens": 64,
            "system": "Classify sentiment: POSITIVE, NEGATIVE, or NEUTRAL. Reply with one word.",
            "messages": [{"role": "user", "content": "The service went down for 3 hours."}],
        },
    },
    {
        "custom_id": "extraction-001",
        "params": {
            "model": config.SUBAGENT_MODEL,
            "max_tokens": 256,
            "system": "Extract all company names from the text. Return as JSON array.",
            "messages": [{"role": "user", "content": "Anthropic partnered with Amazon and Google."}],
        },
    },
]

# ---------------------------------------------------------------------------
# Mock batch processor (simulates the batch API lifecycle)
# ---------------------------------------------------------------------------

class MockBatchProcessor:
    """
    Simulates the Batch API lifecycle:
      create → processing → succeeded → results

    Real SDK usage:
      batch = client.messages.batches.create(requests=[...])
      # poll:
      while batch.processing_status != "ended":
          batch = client.messages.batches.retrieve(batch.id)
          time.sleep(60)
      # stream results:
      for result in client.messages.batches.results(batch.id):
          process(result.custom_id, result.result)
    """

    def create(self, requests: list[dict]) -> dict:
        return {
            "id": "msgbatch_mock_001",
            "type": "message_batch",
            "processing_status": "in_progress",
            "request_counts": {"processing": len(requests), "succeeded": 0, "errored": 0},
        }

    def retrieve(self, batch_id: str) -> dict:
        return {
            "id": batch_id,
            "processing_status": "ended",
            "request_counts": {"processing": 0, "succeeded": 3, "errored": 0},
        }

    def results(self, batch_id: str, requests: list[dict]) -> list[dict]:
        outputs = []
        for req in requests:
            # Call mock API for each
            params = req["params"]
            response = api.call(
                params["messages"],
                model=params.get("model", config.SUBAGENT_MODEL),
                system=params.get("system", ""),
                max_tokens=params.get("max_tokens", 256),
            )
            text = next((b["text"] for b in response.get("content", []) if b.get("type") == "text"), "[MOCK]")
            outputs.append({
                "custom_id": req["custom_id"],
                "result": {"type": "succeeded", "message": {"content": [{"type": "text", "text": text}]}},
            })
        return outputs


def demo():
    console.rule("[bold]09c · Batch API[/bold]")

    console.print(Panel(
        "[bold]Batch API facts:[/bold]\n"
        "  • Endpoint: [cyan]POST /v1/messages/batches[/cyan]\n"
        "  • Cost:     [green]50% cheaper[/green] than synchronous requests\n"
        "  • Limit:    10,000 requests per batch\n"
        "  • Window:   24-hour processing SLA\n"
        "  • Use for:  bulk classification, offline enrichment, dataset generation\n"
        "  • Avoid:    real-time, user-facing, or streaming use cases",
        expand=False,
    ))

    # Lifecycle table
    lifecycle = Table("Step", "Action", "SDK call", show_lines=True)
    lifecycle.add_row("1. Submit", "POST batch with request list",
                      "client.messages.batches.create(requests=[...])")
    lifecycle.add_row("2. Poll",   "Check processing_status == 'ended'",
                      "client.messages.batches.retrieve(batch.id)")
    lifecycle.add_row("3. Stream", "Iterate result objects",
                      "client.messages.batches.results(batch.id)")
    lifecycle.add_row("4. Handle", "Check result.result.type == 'succeeded'",
                      "if result.result.type == 'errored': handle error")
    console.print(lifecycle)

    # Simulate a batch run
    console.print(f"\n[bold]Submitting {len(BATCH_REQUEST_EXAMPLE)} requests:[/bold]")
    processor = MockBatchProcessor()

    batch = processor.create(BATCH_REQUEST_EXAMPLE)
    console.print(f"  Batch ID: {batch['id']}  Status: {batch['processing_status']}")

    batch = processor.retrieve(batch["id"])
    console.print(f"  Status after poll: {batch['processing_status']}  "
                  f"Succeeded: {batch['request_counts']['succeeded']}")

    results = processor.results(batch["id"], BATCH_REQUEST_EXAMPLE)
    result_table = Table("custom_id", "Result", show_lines=True)
    for r in results:
        text = r["result"]["message"]["content"][0]["text"]
        result_table.add_row(r["custom_id"], text[:70])
    console.print(result_table)

    console.print(Panel(
        "[bold]Exam tips:[/bold]\n"
        "  • Batch results are NOT in submission order — use custom_id to match\n"
        "  • result.result.type can be 'succeeded', 'errored', or 'canceled'\n"
        "  • Always handle errored results — partial batch failures are normal\n"
        "  • Batches expire after 29 days — download results before then",
        expand=False,
    ))


if __name__ == "__main__":
    demo()
