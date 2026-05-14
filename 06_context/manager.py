"""
ContextManager — unified context management combining counting, caching,
and compaction into a single interface.
"""
from __future__ import annotations

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from rich.console import Console

import config
from core import client as api
from core.loader import load_module as _lm

_caching_mod    = _lm("06_context", "caching.py")
_compaction_mod = _lm("06_context", "compaction.py")
cache_tools          = _caching_mod.cache_tools
cached_system        = _caching_mod.cached_system
messages_with_cache  = _caching_mod.messages_with_cache
COMPACTION_HEADER    = _compaction_mod.COMPACTION_HEADER

console = Console()

COMPACTION_TRIGGER_PCT = 0.70    # compact when >70% of context used
TRIM_KEEP_LAST = 10              # fallback: keep last N turns if compaction unavailable


class ContextManager:
    """
    Manages a long-running conversation with:
      - token counting before each call
      - cache_control placement on stable history
      - automatic compaction header injection
    """

    def __init__(
        self,
        system: str = "",
        tools: list[dict] | None = None,
        model: str = config.DEFAULT_MODEL,
        use_compaction: bool = True,
    ):
        self.system_text = system
        self.tools = tools or []
        self.model = model
        self.use_compaction = use_compaction
        self.messages: list[dict] = []

        self._cached_system = cached_system(system) if system else []
        self._cached_tools = cache_tools(self.tools) if self.tools else []

    def _build_kwargs(self, messages: list[dict]) -> dict:
        kwargs: dict = dict(model=self.model)
        if self._cached_system:
            kwargs["extra_headers"] = COMPACTION_HEADER if self.use_compaction else {}
        if self._cached_tools:
            kwargs["tools"] = self._cached_tools
        return kwargs

    def send(self, user_message: str) -> str:
        # Build messages with cache breakpoint on last stable turn
        msgs = messages_with_cache(self.messages, user_message)

        # Token check
        token_count = api.count_tokens(msgs, system=self.system_text, tools=self.tools)
        model_limit = 1_000_000
        pct = token_count / model_limit

        console.print(
            f"[dim][ContextManager] tokens={token_count:,} ({pct*100:.1f}% of {model_limit:,})[/dim]"
        )

        if pct > COMPACTION_TRIGGER_PCT and not self.use_compaction:
            # Fallback trim: drop oldest turns
            self.messages = self.messages[-TRIM_KEEP_LAST * 2:]
            console.print(f"[yellow][ContextManager] Trimmed history to {len(self.messages)} messages[/yellow]")

        extra_headers = COMPACTION_HEADER if self.use_compaction else {}

        response = api.call(
            msgs,
            model=self.model,
            system=self.system_text,
            tools=self._cached_tools or None,
            extra_headers=extra_headers or None,
        )

        content = response.get("content", [])
        # CRITICAL: preserve full content for compaction
        self.messages.append({"role": "user", "content": user_message})
        self.messages.append({"role": "assistant", "content": content})

        return next((b["text"] for b in content if b.get("type") == "text"), "[MOCK]")


def demo():
    # First show the caching patterns in detail
    _caching_mod.demo()

    console.rule("[bold]06d · ContextManager (unified)[/bold]")

    from core.loader import load_module
    _defs = load_module("01_tools", "definitions.py")

    mgr = ContextManager(
        system="You are an expert on transformer architectures.",
        tools=_defs.TOOL_DEFINITIONS,
        model=config.DEFAULT_MODEL,
        use_compaction=True,
    )

    questions = [
        "What is self-attention?",
        "How does the encoder-decoder architecture work?",
        "What improvements did BERT introduce?",
    ]

    for q in questions:
        answer = mgr.send(q)
        console.print(f"Q: {q}")
        console.print(f"A: {answer[:100]}\n")


if __name__ == "__main__":
    demo()
