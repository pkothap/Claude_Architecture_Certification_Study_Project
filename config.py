import os
from dotenv import load_dotenv

load_dotenv()

# --- Models ---
ORCHESTRATOR_MODEL = "claude-opus-4-7"
SUBAGENT_MODEL = "claude-haiku-4-5"
DEFAULT_MODEL = "claude-opus-4-7"

# --- Mock mode: set to False to make real API calls ---
MOCK_MODE = os.getenv("MOCK_MODE", "true").lower() != "false"

# --- API Key (only needed when MOCK_MODE=False) ---
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

# --- Context / caching ---
CACHE_BREAKPOINT = {"type": "ephemeral"}
MAX_TOKENS = 4096
COMPACTION_BETA_HEADER = "compact-2026-01-12"
