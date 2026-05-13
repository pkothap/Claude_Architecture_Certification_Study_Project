"""
Few-shot prompting patterns.

Certification concepts:
  - Zero-shot: instruction only
  - One-shot: one example
  - Few-shot: 2-5 examples → most reliable for structured or unusual tasks
  - Examples go in the system prompt (stable → cacheable) or as human/assistant turns
  - Chain-of-thought (CoT): ask Claude to reason step-by-step before answering
  - Role prompting: give Claude a specific expert persona
"""
from __future__ import annotations

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

import config
from core import client as api

console = Console()

# ---------------------------------------------------------------------------
# 1. Zero-shot vs few-shot comparison
# ---------------------------------------------------------------------------

ZERO_SHOT_SYSTEM = "Classify the sentiment of the text as POSITIVE, NEGATIVE, or NEUTRAL."

FEW_SHOT_SYSTEM = """\
Classify the sentiment of the text as POSITIVE, NEGATIVE, or NEUTRAL.
Reply with only the label.

Examples:
Text: "The product exceeded my expectations."
Label: POSITIVE

Text: "Shipping was delayed and support didn't help."
Label: NEGATIVE

Text: "The package arrived on Tuesday."
Label: NEUTRAL
"""

# ---------------------------------------------------------------------------
# 2. Chain-of-thought (CoT)
# ---------------------------------------------------------------------------

COT_SYSTEM = """\
You are a careful reasoning engine. When asked a question:
1. Think step-by-step inside <reasoning> tags
2. Give your final answer inside <answer> tags

Example:
Question: If a train travels 120 km in 1.5 hours, what is its average speed?
<reasoning>
Speed = distance / time
Distance = 120 km, Time = 1.5 hours
Speed = 120 / 1.5 = 80 km/h
</reasoning>
<answer>80 km/h</answer>
"""

# ---------------------------------------------------------------------------
# 3. Role prompting
# ---------------------------------------------------------------------------

ROLE_PROMPTS = {
    "security_auditor": (
        "You are a senior application security engineer with 15 years of experience. "
        "You think adversarially — always ask 'how could this be exploited?' "
        "Cite CVEs and OWASP categories when relevant."
    ),
    "rubber_duck": (
        "You are a rubber duck debugger. Ask ONE clarifying question at a time. "
        "Never suggest solutions — only ask questions that help the user find "
        "the answer themselves."
    ),
    "strict_reviewer": (
        "You are a strict code reviewer. Approve ONLY if the code is correct, "
        "tested, and has no security issues. Otherwise respond with REJECT and "
        "a numbered list of required changes."
    ),
}

# ---------------------------------------------------------------------------
# 4. Prompt template with placeholders
# ---------------------------------------------------------------------------

ANALYSIS_TEMPLATE = """\
You are analysing {domain} data.

Context: {context}

Task: {task}

Format your response as:
FINDING: <one sentence>
EVIDENCE: <supporting details>
CONFIDENCE: HIGH | MEDIUM | LOW
"""


def fill_template(domain: str, context: str, task: str) -> str:
    return ANALYSIS_TEMPLATE.format(domain=domain, context=context, task=task)


def demo():
    console.rule("[bold]09a · Few-shot & Prompt Engineering[/bold]")

    # Compare zero-shot vs few-shot
    table = Table("Technique", "System Prompt Length", "When to Use", show_lines=True)
    table.add_row("Zero-shot",  "Short", "Simple, well-understood tasks")
    table.add_row("One-shot",   "Medium", "When format matters but task is clear")
    table.add_row("Few-shot",   "Longer", "Unusual output format, domain-specific labels")
    table.add_row("CoT",        "Medium", "Multi-step reasoning, math, logic puzzles")
    table.add_row("Role",       "Short", "Consistent persona / expert perspective")
    console.print(table)

    # Mock calls to illustrate each
    texts = ["This framework is fantastic!", "Delivery was 3 weeks late.", "Order confirmed."]

    console.print("\n[bold]Zero-shot sentiment:[/bold]")
    for text in texts:
        r = api.call([{"role": "user", "content": f"Text: {text}"}],
                     system=ZERO_SHOT_SYSTEM, model=config.SUBAGENT_MODEL)
        label = next((b["text"] for b in r["content"] if b.get("type") == "text"), "[MOCK]")
        console.print(f"  {text!r:45} → {label}")

    console.print("\n[bold]Few-shot sentiment (same texts, more reliable):[/bold]")
    for text in texts:
        r = api.call([{"role": "user", "content": f"Text: {text}"}],
                     system=FEW_SHOT_SYSTEM, model=config.SUBAGENT_MODEL)
        label = next((b["text"] for b in r["content"] if b.get("type") == "text"), "[MOCK]")
        console.print(f"  {text!r:45} → {label}")

    console.print("\n[bold]Chain-of-thought example:[/bold]")
    r = api.call(
        [{"role": "user", "content": "Question: A store sells apples for $0.50 each. "
          "If I buy 7 apples and pay with a $5 bill, how much change do I get?"}],
        system=COT_SYSTEM, model=config.DEFAULT_MODEL,
    )
    answer = next((b["text"] for b in r["content"] if b.get("type") == "text"), "[MOCK]")
    console.print(f"  {answer[:200]}")

    console.print("\n[bold]Template fill:[/bold]")
    prompt = fill_template(
        domain="sales",
        context="Q3 revenue dropped 12% despite higher unit volume",
        task="Identify the most likely cause",
    )
    console.print(Panel(prompt, title="Filled Template", expand=False))

    console.print(Panel(
        "[bold]Exam tips:[/bold]\n"
        "  • Few-shot examples in the system prompt are cache-friendly (stable prefix)\n"
        "  • CoT improves accuracy on reasoning tasks even without extended thinking\n"
        "  • Role prompting sets persistent behaviour across the whole conversation\n"
        "  • Keep examples representative — outlier examples hurt more than help",
        expand=False,
    ))


if __name__ == "__main__":
    demo()
