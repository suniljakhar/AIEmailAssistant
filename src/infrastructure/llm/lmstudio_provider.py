"""
LAYER 3 — LMStudioProvider (Adapter)

S: ONE job — call LM Studio/Qwen2.5, return text or parsed JSON.
O: CLOSED. Swap Qwen2.5 for Llama 4 → update LMS_MODEL in .env. No code change.
D: Implements ILLMProvider — dependency arrow points inward to domain.
"""
from __future__ import annotations
import time
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from src.domain.interfaces.i_llm_provider import ILLMProvider, LLMProviderError
from src.infrastructure.llm.openai_provider import _parse_json

_BACKOFF = [2, 4]   # seconds between retries


class LMStudioProvider(ILLMProvider):

    def __init__(self,
                 base_url   : str,
                 model      : str,
                 api_key    : str,
                 max_tokens : int,
                 timeout    : int,
                 temperature: float = 0.7) -> None:
        # D: all config injected
        self._llm = ChatOpenAI(
            model=model, api_key=api_key, base_url=base_url,
            max_tokens=max_tokens, temperature=temperature, timeout=timeout,
        )

    def complete(self, system: str, user: str) -> str:
        messages = [SystemMessage(content=system), HumanMessage(content=user)]
        last_exc : Exception = RuntimeError("no attempts made")
        for attempt in range(3):
            try:
                return self._llm.invoke(messages).content
            except Exception as exc:
                last_exc = exc
                if attempt < len(_BACKOFF):
                    time.sleep(_BACKOFF[attempt])
        raise LLMProviderError(
            f"LM Studio exhausted 3 retries: {last_exc}"
        ) from last_exc

    def complete_json(self, system: str, user: str, schema_hint: str) -> dict:
        aug = (system
               + "\n\nCRITICAL: Respond ONLY with a valid JSON object. "
                 "No markdown fences, no explanation, no preamble. "
                 "Start with { and end with }.")
        return _parse_json(
            self.complete(aug, user + f"\n\nRequired fields:\n{schema_hint}")
        )
