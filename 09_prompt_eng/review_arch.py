"""
Review architectures — generator + critic + reviser patterns.

Certification concepts:
  - Generator → Critic → Reviser is the core review loop
  - Self-critique: same model, different prompt/temperature
  - Cross-model critique: fast generator + powerful critic
  - Gating: critic decides PASS / FAIL, not just "suggest improvements"
  - Iterative refinement: loop until critic passes or max iterations reached
  - Ensemble review: multiple critics, majority vote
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
# Prompts
# ---------------------------------------------------------------------------

GENERATOR_SYSTEM = "You are a technical writer. Write clear, accurate technical documentation."

CRITIC_SYSTEM = """\
You are a strict technical editor. Review the given text and respond with:
VERDICT: PASS or FAIL
ISSUES: numbered list of specific problems (or "none" if PASS)
Be harsh — only PASS if the text is genuinely correct and clear."""

REVISER_SYSTEM = """\
You are a technical writer. Revise the given text to fix the listed issues.
Return ONLY the revised text, no commentary."""


# ---------------------------------------------------------------------------
# Generator → Critic → Reviser pipeline
# ---------------------------------------------------------------------------

def generate(prompt: str, model: str = config.SUBAGENT_MODEL) -> str:
    r = api.call(
        [{"role": "user", "content": prompt}],
        model=model, system=GENERATOR_SYSTEM,
    )
    return next((b["text"] for b in r.get("content", []) if b.get("type") == "text"), "[MOCK]")


def critique(text: str, model: str = config.DEFAULT_MODEL) -> dict:
    """Returns {verdict: 'PASS'|'FAIL', issues: str}."""
    if config.MOCK_MODE:
        # Alternate PASS/FAIL for demo variety
        import hashlib
        h = int(hashlib.md5(text.encode()).hexdigest(), 16)
        if h % 2 == 0:
            return {"verdict": "PASS", "issues": "none"}
        return {"verdict": "FAIL", "issues": "1. Missing edge case handling\n2. No example provided"}

    r = api.call(
        [{"role": "user", "content": f"Review this text:\n\n{text}"}],
        model=model, system=CRITIC_SYSTEM,
    )
    raw = next((b["text"] for b in r.get("content", []) if b.get("type") == "text"), "VERDICT: FAIL\nISSUES: unknown")
    lines = raw.strip().splitlines()
    verdict = "PASS" if any("PASS" in l for l in lines) else "FAIL"
    issues = "\n".join(l for l in lines if "ISSUES:" in l or (verdict == "FAIL" and l.strip().startswith(tuple("123456789"))))
    return {"verdict": verdict, "issues": issues or "none"}


def revise(original: str, issues: str, model: str = config.SUBAGENT_MODEL) -> str:
    r = api.call(
        [{"role": "user", "content": f"Original:\n{original}\n\nIssues to fix:\n{issues}"}],
        model=model, system=REVISER_SYSTEM,
    )
    return next((b["text"] for b in r.get("content", []) if b.get("type") == "text"), original)


def review_loop(
    task: str,
    *,
    max_iterations: int = 3,
    generator_model: str = config.SUBAGENT_MODEL,
    critic_model: str = config.DEFAULT_MODEL,
) -> str:
    """Run generate → critique → revise until PASS or max_iterations."""
    table = Table("Iteration", "Action", "Verdict", "Output (excerpt)", show_lines=True)

    draft = generate(task, model=generator_model)
    table.add_row("0", "Generate", "—", draft[:60])

    for i in range(1, max_iterations + 1):
        result = critique(draft, model=critic_model)
        verdict = result["verdict"]
        table.add_row(str(i), "Critique", f"[green]{verdict}[/green]" if verdict == "PASS" else f"[red]{verdict}[/red]", result["issues"][:60])

        if verdict == "PASS":
            break
        draft = revise(draft, result["issues"], model=generator_model)
        table.add_row(str(i), "Revise", "—", draft[:60])

    console.print(table)
    return draft


# ---------------------------------------------------------------------------
# Ensemble review (multiple critics, majority vote)
# ---------------------------------------------------------------------------

CRITIC_PERSONAS = [
    ("security",    "You are a security expert. Look only for security vulnerabilities."),
    ("performance", "You are a performance engineer. Look only for efficiency issues."),
    ("clarity",     "You are a tech writer. Look only for clarity and documentation issues."),
]


def ensemble_review(text: str) -> dict:
    """Run N critics and aggregate their verdicts."""
    votes = []
    for name, system in CRITIC_PERSONAS:
        if config.MOCK_MODE:
            import random, hashlib
            seed = int(hashlib.md5((name + text).encode()).hexdigest(), 16) % 100
            verdict = "PASS" if seed > 40 else "FAIL"
        else:
            r = api.call(
                [{"role": "user", "content": text}],
                model=config.SUBAGENT_MODEL, system=system,
            )
            raw = next((b["text"] for b in r.get("content", []) if b.get("type") == "text"), "FAIL")
            verdict = "PASS" if "PASS" in raw.upper() else "FAIL"
        votes.append({"critic": name, "verdict": verdict})

    passes = sum(1 for v in votes if v["verdict"] == "PASS")
    overall = "PASS" if passes >= len(votes) // 2 + 1 else "FAIL"
    return {"votes": votes, "overall": overall, "pass_count": passes, "total": len(votes)}


def demo():
    console.rule("[bold]09d · Review Architectures[/bold]")

    arch_table = Table("Pattern", "Structure", "Best for", show_lines=True)
    arch_table.add_row("Generator→Critic",           "1 generator + 1 critic",                "Simple quality gate")
    arch_table.add_row("Generator→Critic→Reviser",   "Loop until PASS or max iterations",     "Iterative refinement")
    arch_table.add_row("Ensemble",                   "N critics, majority vote",              "High-stakes decisions")
    arch_table.add_row("Cross-model",                "Fast model generates, smart one reviews", "Cost-quality balance")
    console.print(arch_table)

    console.print("\n[bold]Generator → Critic → Reviser loop:[/bold]")
    final = review_loop(
        "Write a one-paragraph explanation of prompt caching for a junior developer.",
        max_iterations=3,
    )
    console.print(f"\n[green]Final accepted draft:[/green] {final[:150]}")

    console.print("\n[bold]Ensemble review (3 specialist critics):[/bold]")
    sample_code = "def get_user(id): return db.execute(f'SELECT * FROM users WHERE id={id}')"
    ensemble = ensemble_review(sample_code)
    vote_table = Table("Critic", "Verdict")
    for v in ensemble["votes"]:
        color = "green" if v["verdict"] == "PASS" else "red"
        vote_table.add_row(v["critic"], f"[{color}]{v['verdict']}[/{color}]")
    console.print(vote_table)
    overall_color = "green" if ensemble["overall"] == "PASS" else "red"
    console.print(f"Overall: [{overall_color}]{ensemble['overall']}[/{overall_color}] "
                  f"({ensemble['pass_count']}/{ensemble['total']} critics passed)")

    console.print(Panel(
        "[bold]Exam tips:[/bold]\n"
        "  • Critic must output a binary PASS/FAIL gate — not just suggestions\n"
        "  • Cap max_iterations (3 is usually enough) to avoid infinite loops\n"
        "  • Cross-model: cheap generator (Haiku) + powerful critic (Opus) saves cost\n"
        "  • Ensemble avoids single-critic bias for high-stakes content\n"
        "  • Self-critique with temperature=0 is most deterministic",
        expand=False,
    ))


if __name__ == "__main__":
    demo()
