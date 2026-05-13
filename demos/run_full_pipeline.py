"""
Full pipeline demo — all concepts woven together.
Run from the project root: python demos/run_full_pipeline.py
"""
from __future__ import annotations

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from rich.console import Console
from rich.panel import Panel
from rich.rule import Rule

import config
import lab

console = Console()


def run():
    console.print(Panel(
        "[bold cyan]Full Pipeline Demo[/bold cyan]\n"
        f"Mock mode: [yellow]{config.MOCK_MODE}[/yellow]\n"
        "Goal: Research, analyse, and report on 'Claude 4 architecture'",
        expand=False,
    ))

    # 1. Hooks setup
    console.print(Rule("1 · Hooks"))
    hr = lab.hooks_registry
    hr.register("pre_tool", lab.hooks_pre_mod.log_tool_call)
    hr.register("pre_tool", lab.hooks_pre_mod.validate_inputs)
    hr.register("pre_tool", lab.hooks_pre_mod.rate_limit)
    hr.register("pre_tool", lab.hooks_pre_mod.guard_file_writes)
    hr.register("post_tool", lab.hooks_post_mod.audit_logger)
    hr.register("post_tool", lab.hooks_post_mod.scrub_pii)
    hr.register("post_tool", lab.hooks_post_mod.detect_errors)
    console.print("[green]✓ 7 hooks registered[/green]")

    def hooked_dispatch(tool_name: str, tool_input: dict) -> str:
        event = hr.fire_pre(tool_name, tool_input)
        if event.blocked:
            return f"[BLOCKED] {event.reason}"
        result = lab.tools_impls.dispatch(tool_name, tool_input)
        post = hr.fire_post(tool_name, tool_input, result)
        return post.tool_result

    result = hooked_dispatch("web_search", {"query": "Claude 4 architecture"})
    console.print(f"Hooked search: {result[:80]}")

    # 2. Skills & Workflow
    console.print(Rule("2 · Skills & Workflow"))
    skill_reg = lab.SkillRegistry()
    skill_reg.register(lab.skills_research.ResearchSkill())
    skill_reg.register(lab.skills_analysis.AnalysisSkill())
    engine = lab.skills_workflow.WorkflowEngine(skill_reg)
    wf_ctx = engine.run(lab.skills_workflow.make_research_workflow(), "Claude 4 architecture")
    console.print(f"Workflow keys: {list(wf_ctx.keys())}")

    # 3. Agent Orchestration
    console.print(Rule("3 · Agent Orchestration"))
    orch = lab.agents_orch.OrchestratorAgent()
    orch_result = orch.orchestrate("Claude 4 architecture and capabilities")
    console.print(f"Orchestrator: {orch_result.output[:120]}")

    # 4. Parallel fan-out
    console.print(Rule("4 · Parallel Fan-out"))
    tasks = [
        lab.orch_par.ParallelTask("A", "Key innovations in Claude 4"),
        lab.orch_par.ParallelTask("B", "Context window improvements"),
        lab.orch_par.ParallelTask("C", "Tool use improvements"),
    ]
    par_results = lab.orch_par.run_parallel(tasks)
    for r in par_results:
        console.print(f"  [{r.agent_name}] {r.output[:60]}")

    # 5. Sequential pipeline
    console.print(Rule("5 · Sequential Pipeline"))
    seq_results = lab.orch_seq.RESEARCH_PIPELINE.run("Claude 4 architecture")
    console.print(f"Pipeline final: {seq_results['__final__'][:80]}")

    # 6. Dynamic routing
    console.print(Rule("6 · Dynamic Router"))
    lab.orch_router.route("Research the latest Claude 4 features")
    lab.orch_router.route("Write a summary of our findings")

    # 7. Context management
    console.print(Rule("7 · Context Management"))
    mgr = lab.ctx_manager.ContextManager(system="You are an AI expert.")
    reply = mgr.send("Summarise Claude 4 architecture")
    console.print(f"ContextManager: {reply[:100]}")
    lab.ctx_counter.count_and_report(mgr.messages)

    # 8. MCP
    console.print(Rule("8 · MCP"))
    server = lab.mcp_server_mod.MockMCPServer()
    mcp_client = lab.mcp_client_mod.MCPClient(server)
    mcp_reply = mcp_client.run(
        "What's the weather in London?",
        _mock_tool_call={"name": "get_weather", "input": {"city": "London"}},
    )
    console.print(f"MCP: {mcp_reply[:100]}")

    # Summary
    console.print(Panel(
        "[bold green]✓ Full pipeline complete![/bold green]\n\n"
        "  Tools + agentic loop  |  Pre/post hooks  |  Skills + workflow\n"
        "  Agent hierarchy       |  Parallel fan-out |  Sequential pipeline\n"
        "  Dynamic routing       |  Context management (count/cache/compact)\n"
        "  MCP protocol (server/client/discovery)",
        expand=False,
    ))


if __name__ == "__main__":
    run()
