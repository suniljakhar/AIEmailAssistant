# S: run() generates tone profiles; create_custom_tone() creates user tones.
#    Both concern tone — class stays cohesive on one domain concept.
# O: New built-in tones → new .txt file. No code changes.
#    New custom tone → create_custom_tone(). Open via data extension.
# D: tone_samples_dir injected → fully testable without real filesystem.

from pathlib import Path
from src.use_cases.agents.base_agent          import BaseAgent
from src.domain.models.email_models           import ParsedInput, DetectedIntent, ToneProfile
from src.domain.interfaces.i_llm_provider     import ILLMProvider


class ToneStylistAgent(BaseAgent):

    _SYSTEM = """\
You are a master communications coach for Fortune 500 executives.
Define precise, actionable writing guidelines for the requested tone.
Factor in email intent, recipient seniority, and relationship context.
Return ONLY a valid JSON object. No other text."""

    _CUSTOM_SYSTEM = """\
You are a linguistic analyst. Given a tone name, description, and an example
email the user wrote themselves, produce detailed guidelines that capture this
tone precisely for an AI draft writer.
Return ONLY a valid JSON object. No other text."""

    def __init__(self, llm: ILLMProvider, tone_samples_dir: Path) -> None:
        # D: directory injected — not read from settings here
        super().__init__(llm)
        self._dir    : Path           = tone_samples_dir
        self._samples: dict[str, str] = {}
        self._load_samples()

    def _load_samples(self) -> None:
        # S: loading isolated from business logic
        for f in self._dir.glob("*.txt"):
            self._samples[f.stem] = f.read_text()
        custom = self._dir / "custom"
        if custom.exists():
            for f in custom.glob("*.txt"):
                self._samples[f.stem] = f.read_text()

    def available_tones(self) -> list[str]:
        from src.config import settings   # cross-cutting — allowed
        built_in = list(settings.TONE_OPTIONS)
        return built_in + [k for k in self._samples if k not in built_in]

    def run(self, tone: str,
            intent: DetectedIntent,
            parsed: ParsedInput) -> ToneProfile:
        sample   = self._samples.get(tone, "")
        user_msg = (
            f"Tone               : {tone}\n"
            f"Intent             : {intent.intent.value}"
              f" (urgency: {intent.urgency_level})\n"
            f"Recipient role     : {parsed.recipient_role}\n"
            f"Relationship notes : {parsed.context_notes}\n\n"
            f"Example email in this tone:\n{sample}"
        )
        data   = self._llm.complete_json(
            system=self._SYSTEM, user=user_msg,
            schema_hint=self.schema_hint(ToneProfile),
        )
        result = ToneProfile(**data)
        print("[ToneStylistAgent] Done.")
        return result

    def create_custom_tone(self, name: str,
                           description  : str,
                           example_email: str) -> ToneProfile:
        """O: custom/ directory is the extension point — zero code changes."""
        data   = self._llm.complete_json(
            system=self._CUSTOM_SYSTEM,
            user=(f"Tone name: {name}\nDescription: {description}\n\n"
                  f"Example email:\n{example_email}"),
            schema_hint=self.schema_hint(ToneProfile),
        )
        profile           = ToneProfile(**data)
        profile.tone_name = name
        profile.is_custom = True
        custom_dir = self._dir / "custom"
        custom_dir.mkdir(parents=True, exist_ok=True)
        (custom_dir / f"{name}.txt").write_text(example_email)
        self._samples[name] = example_email
        print(f"[ToneStylistAgent] Custom tone '{name}' saved.")
        return profile
