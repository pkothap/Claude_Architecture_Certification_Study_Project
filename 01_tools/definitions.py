"""
Tool definitions as JSON schemas — exactly what you pass to the `tools` param
of client.messages.create().

Certification concepts illustrated:
  - input_schema with required / optional properties
  - enum-constrained parameters
  - nested object schemas
  - tool_choice variants (auto, any, specific tool)
"""

TOOL_DEFINITIONS = [
    {
        "name": "web_search",
        "description": "Search the web for up-to-date information on a topic.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Search query string",
                },
                "max_results": {
                    "type": "integer",
                    "description": "Maximum number of results to return (1-10)",
                    "default": 5,
                },
            },
            "required": ["query"],
        },
    },
    {
        "name": "read_file",
        "description": "Read the contents of a file from the local filesystem.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Absolute or relative path to the file",
                },
                "encoding": {
                    "type": "string",
                    "enum": ["utf-8", "latin-1", "ascii"],
                    "description": "File encoding",
                    "default": "utf-8",
                },
            },
            "required": ["path"],
        },
    },
    {
        "name": "write_file",
        "description": "Write content to a file on the local filesystem.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Destination file path"},
                "content": {"type": "string", "description": "Text content to write"},
                "mode": {
                    "type": "string",
                    "enum": ["overwrite", "append"],
                    "default": "overwrite",
                },
            },
            "required": ["path", "content"],
        },
    },
    {
        "name": "run_python",
        "description": "Execute a Python code snippet and return stdout/stderr.",
        "input_schema": {
            "type": "object",
            "properties": {
                "code": {"type": "string", "description": "Python source code to run"},
                "timeout_seconds": {
                    "type": "integer",
                    "description": "Execution timeout (max 30s)",
                    "default": 10,
                },
            },
            "required": ["code"],
        },
    },
    {
        "name": "send_notification",
        "description": "Send a notification to a channel (email, slack, sms).",
        "input_schema": {
            "type": "object",
            "properties": {
                "channel": {
                    "type": "string",
                    "enum": ["email", "slack", "sms"],
                    "description": "Delivery channel",
                },
                "recipient": {"type": "string", "description": "Address / user handle"},
                "message": {"type": "string", "description": "Notification body"},
                "priority": {
                    "type": "string",
                    "enum": ["low", "normal", "high", "urgent"],
                    "default": "normal",
                },
            },
            "required": ["channel", "recipient", "message"],
        },
    },
]

# --- tool_choice variants ---
TOOL_CHOICE_AUTO = {"type": "auto"}                          # Claude decides
TOOL_CHOICE_ANY = {"type": "any"}                            # must use a tool
TOOL_CHOICE_SPECIFIC = {"type": "tool", "name": "web_search"}  # force one tool
