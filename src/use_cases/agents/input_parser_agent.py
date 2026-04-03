# S: ONE job — parse raw user text into ParsedInput.
# O: Prompt improvements don't require structural class changes.
# D: Depends on ILLMProvider via BaseAgent injection.

from src.use_cases.agents.base_agent import BaseAgent
from src.domain.models.email_models  import ParsedInput


class InputParserAgent(BaseAgent):

    _SYSTEM = """\
You are an expert email communication analyst with 15 years of corporate
writing experience. Extract structured metadata from the user's natural-
language description. Infer every optional field from context where possible
(e.g. "I need to apologise" → preferred_tone = "empathetic").
Return ONLY a valid JSON object. No other text."""

    def run(self, raw_input: str) -> ParsedInput:
        data = self._llm.complete_json(
            system=self._SYSTEM,
            user=raw_input,
            schema_hint=self.schema_hint(ParsedInput),
        )
        data["raw_prompt"] = raw_input
        result = ParsedInput(**data)
        print("[InputParserAgent] Done.")
        return result
