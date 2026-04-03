"""
LAYER 3 — LLMRouter

S: ONE job — route calls to the configured provider, manage fallback.
O: New routing strategy → subclass LLMRouter; existing logic is closed.
D: Receives primary and fallback as ILLMProvider — both injected.
   Is itself an ILLMProvider, so agents receive it transparently.
   (Agents never know they're talking to a router vs a direct provider.)
"""
from __future__ import annotations
import logging
import httpx
from src.domain.interfaces.i_llm_provider import ILLMProvider, LLMProviderError
from src.config import settings   # cross-cutting — allowed in infrastructure

log = logging.getLogger(__name__)


class LLMRouter(ILLMProvider):
    """
    Routes calls to primary provider; falls back to secondary on failure.
    Exposes fallback_triggered so the UI can show an informational warning.
    """

    def __init__(self,
                 primary        : ILLMProvider,
                 fallback       : ILLMProvider,
                 active_provider: str) -> None:
        # D: both providers injected — never instantiated here
        self._primary          = primary
        self._fallback         = fallback
        self.active_provider   = active_provider
        self.fallback_triggered: bool = False

    def is_lmstudio_available(self) -> bool:
        """Cheap health-check ping — safe to call from UI at any time."""
        try:
            resp = httpx.get(
                f"{settings.lms_base_url()}/models",
                headers={"Authorization": f"Bearer {settings.LMS_API_KEY}"},
                timeout=5,
            )
            return resp.status_code == 200
        except Exception:
            return False

    def complete(self, system: str, user: str) -> str:
        self.fallback_triggered = False
        if self.active_provider == "lmstudio":
            try:
                return self._primary.complete(system, user)
            except LLMProviderError as exc:
                log.error(
                    "LM Studio failed (%s) — falling back to OpenAI.", exc)
                self.fallback_triggered = True
        return self._fallback.complete(system, user)

    def complete_json(self, system: str, user: str, schema_hint: str) -> dict:
        self.fallback_triggered = False
        if self.active_provider == "lmstudio":
            try:
                return self._primary.complete_json(system, user, schema_hint)
            except LLMProviderError as exc:
                log.error(
                    "LM Studio failed (%s) — falling back to OpenAI.", exc)
                self.fallback_triggered = True
        return self._fallback.complete_json(system, user, schema_hint)
