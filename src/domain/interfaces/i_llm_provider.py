"""
LAYER 1 — ILLMProvider Port

I: Exactly 2 methods — only what any agent actually needs.
   No streaming, no batching, no token-counting here.
O: New providers implement this contract without changing it.
   This file will NEVER be modified when a new provider is added.
D: Every agent in use_cases/ depends on this abstraction.
   No agent ever imports ChatOpenAI or any SDK class directly.

To add a new provider:
  1. Create infrastructure/llm/your_provider.py
  2. Implement complete() and complete_json()
  3. Wire in graph.py _build_router()
  That is all. This file does not change. Agents do not change.
"""
from __future__ import annotations
from abc import ABC, abstractmethod


class ILLMProvider(ABC):
    """Port — defines what the domain expects from any language model."""

    @abstractmethod
    def complete(self, system: str, user: str) -> str:
        """Send a system+user prompt pair. Return raw text response."""
        ...

    @abstractmethod
    def complete_json(self, system: str, user: str, schema_hint: str) -> dict:
        """
        Send a prompt pair expecting a structured JSON response.
        Implementations must handle fence-stripping and JSON parsing.
        Raises LLMProviderError on unrecoverable failure.
        """
        ...


class LLMProviderError(Exception):
    """Raised by any ILLMProvider implementation on unrecoverable failure."""
