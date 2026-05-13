from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class ToolCall:
    id: str
    name: str
    input: dict[str, Any]


@dataclass
class ToolResult:
    tool_use_id: str
    content: str
    is_error: bool = False


@dataclass
class AgentResult:
    agent_name: str
    model: str
    task: str
    output: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class HookEvent:
    event_type: str          # "pre_tool" | "post_tool"
    tool_name: str
    tool_input: dict[str, Any]
    tool_result: Optional[str] = None
    blocked: bool = False
    reason: str = ""


@dataclass
class WorkflowStep:
    name: str
    skill: str
    input_key: str
    output_key: str
    condition: Optional[str] = None    # Python expression evaluated against context


@dataclass
class MCPToolDefinition:
    name: str
    description: str
    input_schema: dict[str, Any]
    handler: Any    # callable
