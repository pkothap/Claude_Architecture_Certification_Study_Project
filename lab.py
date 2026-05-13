"""
lab.py — central import bridge.

All numeric-prefixed module contents are accessible from here:
    from lab import tools_runner, hooks_registry, ...
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).parent


def _load(folder: str, filename: str):
    """Load a module from a numeric-prefixed directory."""
    path = ROOT / folder / filename
    key = f"_lab_{folder.replace('-','_')}_{filename[:-3]}"
    if key in sys.modules:
        return sys.modules[key]
    spec = importlib.util.spec_from_file_location(key, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[key] = mod  # register before exec to handle circular refs
    spec.loader.exec_module(mod)
    return mod


def _load_agent(name: str):
    """Load an agent module (agents dir is added to sys.path)."""
    agents_dir = str(ROOT / "02_agents")
    if agents_dir not in sys.path:
        sys.path.insert(0, agents_dir)
    path = ROOT / "02_agents" / f"{name}.py"
    key = f"_lab_agents_{name}"
    if key in sys.modules:
        return sys.modules[key]
    spec = importlib.util.spec_from_file_location(key, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[key] = mod
    spec.loader.exec_module(mod)
    return mod


# ---- 01_tools ----
tools_defs   = _load("01_tools", "definitions.py")
tools_impls  = _load("01_tools", "implementations.py")
tools_runner = _load("01_tools", "runner.py")

# ---- 02_agents ----
agents_base = _load_agent("base_agent")
agents_sub  = _load_agent("subagent")
agents_orch = _load_agent("orchestrator")

# ---- 03_orchestration ----
orch_seq    = _load("03_orchestration", "sequential.py")
orch_par    = _load("03_orchestration", "parallel.py")
orch_router = _load("03_orchestration", "router.py")

# ---- 04_hooks ----
hooks_reg_mod  = _load("04_hooks", "registry.py")
hooks_pre_mod  = _load("04_hooks", "pre_tool.py")
hooks_post_mod = _load("04_hooks", "post_tool.py")
hooks_registry = hooks_reg_mod.registry
HookRegistry   = hooks_reg_mod.HookRegistry

# ---- 05_skills ----
skills_reg_mod  = _load("05_skills", "registry.py")
skills_research = _load("05_skills", "research_skill.py")
skills_analysis = _load("05_skills", "analysis_skill.py")
skills_workflow = _load("05_skills", "workflow.py")
SkillRegistry   = skills_reg_mod.SkillRegistry

# ---- 06_context ----
ctx_counter    = _load("06_context", "counter.py")
ctx_caching    = _load("06_context", "caching.py")
ctx_compaction = _load("06_context", "compaction.py")
ctx_manager    = _load("06_context", "manager.py")

# ---- 07_mcp ----
mcp_protocol   = _load("07_mcp", "protocol.py")
mcp_server_mod = _load("07_mcp", "mock_server.py")
mcp_client_mod = _load("07_mcp", "client.py")

# ---- 08_claude_code ----
cc_claude_md     = _load("08_claude_code", "claude_md.py")
cc_slash_cmds    = _load("08_claude_code", "slash_commands.py")
cc_plan_mode     = _load("08_claude_code", "plan_mode.py")

# ---- 09_prompt_eng ----
pe_few_shot      = _load("09_prompt_eng", "few_shot.py")
pe_structured    = _load("09_prompt_eng", "structured_output.py")
pe_batch         = _load("09_prompt_eng", "batch.py")
pe_review        = _load("09_prompt_eng", "review_arch.py")

# ---- 10_reliability ----
rel_human_review = _load("10_reliability", "human_review.py")
rel_escalation   = _load("10_reliability", "escalation.py")
rel_error_prop   = _load("10_reliability", "error_propagation.py")
