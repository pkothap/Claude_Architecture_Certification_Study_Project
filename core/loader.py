"""
Utility to import modules from directories with numeric prefixes (e.g. 01_tools/)
since Python identifiers cannot start with a digit.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).parent.parent


def load_module(folder: str, filename: str) -> ModuleType:
    """
    Load a .py file from a numeric-prefixed directory.

    Example:
        defs = load_module("01_tools", "definitions.py")
        TOOL_DEFINITIONS = defs.TOOL_DEFINITIONS
    """
    path = ROOT / folder / filename
    module_name = f"_nummod_{folder.replace('-', '_')}_{filename[:-3]}"
    spec = importlib.util.spec_from_file_location(module_name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod
