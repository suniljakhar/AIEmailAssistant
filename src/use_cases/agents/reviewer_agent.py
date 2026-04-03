# S: ONE job — score draft quality; optionally produce a corrected version.

from src.use_cases.agents.base_agent import BaseAgent
from src.domain.models.email_models  import (
    ParsedInput, DetectedIntent, ToneProfile, EmailDraft, ReviewResult)


class ReviewerAgent(BaseAgent):

    _SYSTEM = """\
You are a meticulous business communication editor.
Score the email on 4 dimensions (0–10 each). Be specific — vague feedback
helps nobody.
FAIL the draft (passed=false) if ANY is true:
  • overall_score < 7.0
  • Any grammar error present
  • CTA absent or too vague to act on
  • Tone deviates more than 2 formality points from target
  • Any hard constraint violated
On failure: populate revised_draft with a fully corrected version.
Return ONLY a valid JSON object. No other text."""

    def run(self, draft: EmailDraft,
            intent: DetectedIntent,
            tone  : ToneProfile,
            parsed: ParsedInput) -> ReviewResult:
        user_msg = (
            f"Target tone      : {tone.tone_name} (formality {tone.formality_level}/5)\n"
            f"Target intent    : {intent.intent.value}\n"
            f"Hard constraints : {parsed.constraints or 'None'}\n"
            f"Max words        : {parsed.max_words}\n\n"
            f"Draft:\n{draft.full_email}"
        )
        data = self._llm.complete_json(
            system=self._SYSTEM, user=user_msg,
            schema_hint=self.schema_hint(ReviewResult),
        )
        if data.get("revised_draft"):
            data["revised_draft"] = EmailDraft(**data["revised_draft"])
        result = ReviewResult(**data)
        status = "✅ PASS" if result.passed else "❌ FAIL"
        print(f"[ReviewerAgent] {status} score={result.overall_score:.1f}")
        return result
