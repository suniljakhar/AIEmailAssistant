# S: ONE job — coordinate agents and manage the review-retry loop.
#    No LLM calls. No file I/O. No data transformation of any kind.
# O: New agent step → inject new class + add one call.
#    Existing agent classes are NEVER modified.
# D: All 7 dependencies injected. IProfileRepository, not any concrete class.

import uuid
from src.domain.interfaces.i_profile_repository import IProfileRepository
from src.use_cases.agents.input_parser_agent    import InputParserAgent
from src.use_cases.agents.intent_detector_agent import IntentDetectorAgent
from src.use_cases.agents.tone_stylist_agent    import ToneStylistAgent
from src.use_cases.agents.draft_writer_agent    import DraftWriterAgent
from src.use_cases.agents.personalizer_agent    import PersonalizerAgent
from src.use_cases.agents.reviewer_agent        import ReviewerAgent


class PipelineError(Exception):
    pass


class PipelineOrchestrator:

    MAX_RETRIES = 2

    def __init__(self,
                 parser      : InputParserAgent,
                 detector    : IntentDetectorAgent,
                 stylist     : ToneStylistAgent,
                 writer      : DraftWriterAgent,
                 personalizer: PersonalizerAgent,
                 reviewer    : ReviewerAgent,
                 repo        : IProfileRepository) -> None:
        self._parser       = parser
        self._detector     = detector
        self._stylist      = stylist
        self._writer       = writer
        self._personalizer = personalizer
        self._reviewer     = reviewer
        self._repo         = repo

    def execute(self, raw_input: str,
                tone   : str,
                user_id: str = "default") -> dict:
        session_id  = str(uuid.uuid4())
        retry_count = 0
        try:
            parsed = self._parser.run(raw_input)
            intent = self._detector.run(parsed)
            tone_p = self._stylist.run(tone, intent, parsed)
            draft  = self._writer.run(parsed, intent, tone_p)
            draft  = self._personalizer.run(draft, parsed, user_id)
            review = self._reviewer.run(draft, intent, tone_p, parsed)

            while not review.passed and retry_count < self.MAX_RETRIES:
                retry_count += 1
                print(f"[PipelineOrchestrator] Retry {retry_count}/"
                      f"{self.MAX_RETRIES} (score={review.overall_score:.1f})")
                issues = "\n".join(review.issues + review.suggestions)
                draft  = self._writer.regenerate(draft, issues, parsed, tone_p)
                draft  = self._personalizer.run(draft, parsed, user_id)
                review = self._reviewer.run(draft, intent, tone_p, parsed)

            final = review.revised_draft or draft
            self._repo.log_draft(user_id, final, tone, review.overall_score)
            return {
                "final_draft"    : final,
                "review_result"  : review,
                "detected_intent": intent,
                "tone_profile"   : tone_p,
                "session_id"     : session_id,
                "retry_count"    : retry_count,
            }
        except Exception as exc:
            raise PipelineError(
                f"Pipeline failed [session={session_id}]: {exc}"
            ) from exc
