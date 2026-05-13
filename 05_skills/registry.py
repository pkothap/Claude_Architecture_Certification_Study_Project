"""
SkillRegistry — discover and invoke skills by name.

Certification concepts:
  - Skills are reusable capability modules (mirrors SKILL.md)
  - Each skill has a name, description, and execute() method
  - Registry pattern allows dynamic skill discovery
"""
from __future__ import annotations

from typing import Any, Protocol

from rich.console import Console
from rich.table import Table

console = Console()


class Skill(Protocol):
    """A skill must provide name, description, and execute()."""
    name: str
    description: str

    def execute(self, input_data: Any, context: dict | None = None) -> Any: ...


class SkillRegistry:
    def __init__(self):
        self._skills: dict[str, Skill] = {}

    def register(self, skill: Skill):
        self._skills[skill.name] = skill
        console.print(f"[dim][SkillRegistry] Registered: [cyan]{skill.name}[/cyan][/dim]")

    def get(self, name: str) -> Skill:
        if name not in self._skills:
            raise KeyError(f"Skill '{name}' not found. Available: {list(self._skills)}")
        return self._skills[name]

    def invoke(self, name: str, input_data: Any, context: dict | None = None) -> Any:
        skill = self.get(name)
        return skill.execute(input_data, context)

    def list_skills(self):
        table = Table("Skill", "Description", title="Registered Skills")
        for s in self._skills.values():
            table.add_row(s.name, s.description)
        console.print(table)


# Global registry
registry = SkillRegistry()
