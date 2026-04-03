"""
LAYER 2 — BaseAgent ABC

S: Provides ONLY two things: constructor-injection scaffolding and
   a schema_hint() utility. No domain logic, no LLM calls.
O: Agents extend by overriding run(). This class is never modified.
I: Exposes exactly 2 methods — run() and schema_hint(). Nothing unused.
D: Depends on ILLMProvider abstraction — never on ChatOpenAI or any SDK.
"""
from __future__ import annotations
from abc import ABC, abstractmethod
from pydantic import BaseModel
from src.domain.interfaces.i_llm_provider import ILLMProvider


class BaseAgent(ABC):

    def __init__(self, llm: ILLMProvider) -> None:
        # D: ILLMProvider injected — never instantiated here
        self._llm = llm

    @abstractmethod
    def run(self, *args, **kwargs):
        """Execute this agent's single responsibility."""
        ...

    # Fields that are computed/assembled server-side — exclude from LLM prompts
    _COMPUTED_FIELDS: frozenset[str] = frozenset(
        {"full_email", "word_count", "read_time_seconds"}
    )

    def schema_hint(self, model_cls: type[BaseModel]) -> str:
        """S: One job — build a field-list string for LLM prompt injection."""
        lines = []
        for name, field in model_cls.model_fields.items():
            if name in self._COMPUTED_FIELDS:
                continue
            opt = "" if field.is_required() else " (optional)"
            lines.append(f"  {name}: {field.annotation}{opt}")
        return "\n".join(lines)
