# S: ONE job — write or rewrite an EmailDraft.
# O: regenerate() extends without modifying run().
#    _build_prompt() extracted so run() stays readable (S within methods).

from src.use_cases.agents.base_agent import BaseAgent
from src.domain.models.email_models  import (
    ParsedInput, DetectedIntent, ToneProfile, EmailDraft)


class DraftWriterAgent(BaseAgent):

    _SYSTEM = """\
You are an award-winning business copywriter. Structure every email:
hook opening → value-focused body → ONE clear call-to-action.
Zero filler phrases. Match vocabulary and rhythm to the tone profile.
Honour every stated hard constraint. Populate ALL schema fields.
Return ONLY a valid JSON object. No other text."""

    def run(self, parsed: ParsedInput,
            intent: DetectedIntent,
            tone  : ToneProfile) -> EmailDraft:
        data   = self._llm.complete_json(
            system=self._SYSTEM,
            user=self._build_prompt(parsed, intent, tone),
            schema_hint=self.schema_hint(EmailDraft),
        )
        result = EmailDraft(**data)
        print(f"[DraftWriterAgent] Done. ({result.word_count} words)")
        return result

    def regenerate(self, prev: EmailDraft, feedback: str,
                   parsed: ParsedInput, tone: ToneProfile) -> EmailDraft:
        # O: extends agent without modifying run()
        data   = self._llm.complete_json(
            system=self._SYSTEM,
            user=(f"Previous draft:\n{prev.full_email}\n\n"
                  f"Issues to fix:\n{feedback}\n\n"
                  f"Rewrite addressing every issue listed. "
                  f"Max {parsed.max_words} words. {tone.tone_name} tone."),
            schema_hint=self.schema_hint(EmailDraft),
        )
        result = EmailDraft(**data)
        print(f"[DraftWriterAgent] Regenerated. ({result.word_count} words)")
        return result

    @staticmethod
    def _build_prompt(parsed: ParsedInput,
                      intent: DetectedIntent,
                      tone  : ToneProfile) -> str:
        # S: extracted so run() stays readable
        cblock = (
            "\n".join(f"  • {c}" for c in parsed.constraints)
            if parsed.constraints else "  None"
        )
        kblock = (
            "\n".join(f"  • {p}" for p in parsed.key_points)
            if parsed.key_points else "  (none)"
        )
        return (
            f"RECIPIENT  : {parsed.recipient_name}, {parsed.recipient_role}"
              f" at {parsed.recipient_company}\n"
            f"SENDER     : {parsed.sender_name or '[Sender]'}\n"
            f"PURPOSE    : {parsed.email_purpose}\n"
            f"INTENT     : {intent.intent.value}\n"
            f"URGENCY    : {intent.urgency_level}\n"
            f"KEY POINTS :\n{kblock}\n"
            f"CONSTRAINTS:\n{cblock}\n"
            f"MAX WORDS  : {parsed.max_words}\n\n"
            f"TONE — {tone.tone_name.upper()} (formality {tone.formality_level}/5):\n"
            f"  Vocabulary : {tone.vocabulary_style}\n"
            f"  Rhythm     : {tone.sentence_structure}\n"
            f"  Opening    : {tone.opening_style}\n"
            f"  Closing    : {tone.closing_style}\n"
            f"  Avoid      : {', '.join(tone.things_to_avoid)}\n"
            f"  Phrases    : {', '.join(tone.example_phrases)}"
        )
