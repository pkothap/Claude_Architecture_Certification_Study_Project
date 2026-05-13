# Claude Architecture Lab — Study Guide

## Quick start

```bash
pip install -r requirements.txt
$env:PYTHONUTF8="1"              # Windows — run once per terminal session
python main.py                   # interactive menu
python main.py --topic tools     # single topic
python main.py --all             # run every demo
```

To use the real API: copy `.env.example` to `.env`, add `ANTHROPIC_API_KEY`, set `MOCK_MODE=false`.

---

## Exam domain coverage

| Domain | Weight | Topics covered | Module(s) |
|--------|--------|----------------|-----------|
| Agentic Architecture & Orchestration | 27% | Agentic loop, stop_reason, multi-agent, hooks, task decomposition, escalation | `01_tools`, `02_agents`, `03_orchestration`, `04_hooks`, `10_reliability` |
| Claude Code Config & Workflows | 20% | CLAUDE.md structure+inheritance, slash commands, plan mode, settings.json, CI/CD (`--print`, `--max-turns`) | `08_claude_code` |
| Prompt Engineering & Structured Output | 20% | Few-shot, CoT, role prompting, output_config JSON schema, batch API, generator→critic→reviser | `09_prompt_eng` |
| Tool Design & MCP Integration | 18% | JSON schema design, tool_choice, parallel calls, MCP tools/list + tools/call, error responses | `01_tools`, `07_mcp` |
| Context Management & Reliability | 15% | Token counting, cache_control placement, compaction, human review gates, error propagation, retry/fallback | `06_context`, `10_reliability` |

---

## Key exam facts

### Agentic loop
```
stop_reason == "end_turn"   → extract text, done
stop_reason == "tool_use"   → execute tool_use blocks → append tool_result → loop
```

### Prompt caching render order
```
tools → system → messages   (stable content first, volatile last)
cache_control on LAST item of each stable prefix
```

### Compaction (beta header: compact-2026-01-12)
Append **`response.content`** (full list), not just the text string.
Compaction blocks in content replace history on the next request.

### Models
- Orchestrator / complex reasoning → `claude-opus-4-7` + `thinking: {type: "adaptive"}`  
- SubAgents / fast focused tasks → `claude-haiku-4-5`

### Tool errors
Return `is_error: true` in the `tool_result` block — never swallow them.
`is_error: true` tells Claude the tool failed so it can change strategy.

### Hooks
- `pre_tool` → can block (set `event.blocked = True`)
- `post_tool` → can transform result, cannot block

### MCP protocol
1. `tools/list` → discover schemas  
2. Pass schemas to Claude as normal `tools=`  
3. Claude calls tool → `tools/call` on server → `tool_result` back to Claude

### CLAUDE.md
- Loaded automatically (no flag needed)  
- Sub-directory files are **additive**, not replacements  
- Global → project-root → sub-dir (later overrides earlier)

### Slash commands
- File: `.claude/commands/<name>.md`  
- `$ARGUMENTS` receives text typed after `/<name>`  
- Project commands override global commands of the same name

### Plan mode
- Triggered by `/plan`, `Shift+Tab`, or `--plan`  
- Claude calls `ExitPlanMode` tool → shows plan → user approves/rejects/edits  
- Claude **cannot self-approve**

### CI/CD
```bash
claude --print 'task'               # non-interactive, stdout output
git diff | claude --print 'review'  # pipe input
claude --print --max-turns 3 'fix'  # prevent runaway loops
```

### Batch API
- 50% cheaper, async, up to 10,000 requests  
- Results NOT in order — use `custom_id` to match  
- `result.result.type`: `succeeded` | `errored` | `canceled`

### Structured output
```python
output_config={"format": {"type": "json_schema", "json_schema": {...}}}
```
- `additionalProperties: false` prevents hallucinated fields  
- `required: [...]` on every field you need

### Escalation
Hard stop vs. soft: hard raises an exception; soft flags and continues.  
Always include: what was attempted, what blocked it, what is needed.

### Error propagation
| Error type | Policy |
|------------|--------|
| rate_limited, timeout | RETRY with backoff |
| permission_denied | HALT |
| validation_failed, context_overflow | FALLBACK |

---

## Project structure

```
claude_arch_lab/
├── main.py               Interactive CLI (--topic / --all)
├── config.py             Models, MOCK_MODE flag
├── lab.py                Central import bridge
├── core/                 client.py, types.py, loader.py
├── 01_tools/             Tool definitions, implementations, agentic loop
├── 02_agents/            BaseAgent, OrchestratorAgent, SubAgents
├── 03_orchestration/     Sequential pipeline, parallel fan-out, dynamic router
├── 04_hooks/             HookRegistry, pre/post hooks
├── 05_skills/            SkillRegistry, ResearchSkill, AnalysisSkill, WorkflowEngine
├── 06_context/           Token counter, caching, compaction, ContextManager
├── 07_mcp/               Protocol overview, MockMCPServer, MCPClient
├── 08_claude_code/       CLAUDE.md, slash commands, plan mode, CI/CD
├── 09_prompt_eng/        Few-shot, structured output, batch API, review architectures
├── 10_reliability/       Human review gates, escalation, error propagation
└── demos/                run_full_pipeline.py
```
