# S: ONE job — classify email intent from ParsedInput.

from src.use_cases.agents.base_agent import BaseAgent
from src.domain.models.email_models  import ParsedInput, DetectedIntent


class IntentDetectorAgent(BaseAgent):

    _SYSTEM = """\
You are a strategic business communication expert. Classify the primary
intent using EXACTLY ONE value from:
  outreach, follow_up, apology, information, request,
  negotiation, thank_you, invitation
Set urgency_level to "low", "medium", or "high".
Generate a specific, compelling subject line.
Return ONLY a valid JSON object. No other text."""

    def run(self, parsed: ParsedInput) -> DetectedIntent:
        user_msg = (
            f"Recipient  : {parsed.recipient_name} ({parsed.recipient_role})"
              f" at {parsed.recipient_company}\n"
            f"Purpose    : {parsed.email_purpose}\n"
            f"Key points : {', '.join(parsed.key_points)}\n"
            f"Context    : {parsed.context_notes}"
        )
        data   = self._llm.complete_json(
            system=self._SYSTEM, user=user_msg,
            schema_hint=self.schema_hint(DetectedIntent),
        )
        result = DetectedIntent(**data)
        print("[IntentDetectorAgent] Done.")
        return result
