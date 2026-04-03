# S: ONE job — inject user-profile voice into a draft.
# D: Depends on IProfileRepository (domain interface), not JSON files.
#    Receives both ILLMProvider and IProfileRepository via constructor.

import json
from src.use_cases.agents.base_agent            import BaseAgent
from src.domain.models.email_models             import ParsedInput, EmailDraft
from src.domain.interfaces.i_llm_provider       import ILLMProvider
from src.domain.interfaces.i_profile_repository import IProfileRepository


class PersonalizerAgent(BaseAgent):

    _SYSTEM = """\
You are a personal writing assistant who knows this professional's voice.
Make subtle micro-adjustments to phrasing, transitions, and closings.
Do not change the core message, structure, or call-to-action.
Replace [Your Name] with the real signature if available in the profile.
Return ONLY a valid JSON object. No other text."""

    def __init__(self, llm: ILLMProvider, repo: IProfileRepository) -> None:
        # D: both deps injected — neither ever instantiated here
        super().__init__(llm)
        self._repo = repo

    def run(self, draft: EmailDraft,
            parsed : ParsedInput,
            user_id: str) -> EmailDraft:
        profile = self._repo.get_profile(user_id)
        # Skip when profile has no useful personalisation data
        if not (profile.name or profile.style_notes or profile.email_signature):
            print("[PersonalizerAgent] No profile data — skipping.")
            return draft
        user_msg = (
            f"User profile:\n{json.dumps(profile.model_dump(), indent=2)}\n\n"
            f"Draft to personalise:\n{draft.full_email}"
        )
        data   = self._llm.complete_json(
            system=self._SYSTEM, user=user_msg,
            schema_hint=self.schema_hint(EmailDraft),
        )
        result = EmailDraft(**data)
        print("[PersonalizerAgent] Done.")
        return result
