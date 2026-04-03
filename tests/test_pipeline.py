"""
S: One clear assertion per test.
D: All tests depend on ILLMProvider + IProfileRepository interfaces.
   No concrete infrastructure class imported (except in tmp_repo fixture).
"""

import pytest
from unittest.mock import create_autospec

from src.domain.interfaces.i_llm_provider       import ILLMProvider, LLMProviderError
from src.domain.interfaces.i_profile_repository import IProfileRepository
from src.domain.models.email_models import IntentType, UserProfile

from src.use_cases.agents.input_parser_agent    import InputParserAgent
from src.use_cases.agents.intent_detector_agent import IntentDetectorAgent
from src.use_cases.agents.draft_writer_agent    import DraftWriterAgent
from src.use_cases.agents.reviewer_agent        import ReviewerAgent
from src.use_cases.agents.personalizer_agent    import PersonalizerAgent
from src.use_cases.agents.tone_stylist_agent    import ToneStylistAgent
from src.use_cases.agents.pipeline_orchestrator import PipelineOrchestrator


def test_input_parser_extracts_recipient(mock_llm):
    mock_llm.complete_json.return_value = {
        "raw_prompt": "test", "recipient_name": "Sarah Chen",
        "recipient_company": "Acme Corp",
    }
    assert InputParserAgent(mock_llm).run("test").recipient_name == "Sarah Chen"


def test_intent_detector_classifies_follow_up(mock_llm, sample_parsed):
    mock_llm.complete_json.return_value = {
        "intent": "follow_up", "confidence": 0.95,
        "urgency_level": "medium",
        "suggested_subject": "Follow-Up: Tuesday Demo",
    }
    result = IntentDetectorAgent(mock_llm).run(sample_parsed)
    assert result.intent == IntentType.FOLLOW_UP


def test_draft_writer_assembles_full_email(
        mock_llm, sample_parsed, sample_intent, sample_tone):
    result = DraftWriterAgent(mock_llm).run(
        sample_parsed, sample_intent, sample_tone)
    assert "Subject:" in result.full_email
    assert result.word_count > 0


def test_reviewer_fails_draft_below_threshold(
        mock_llm, sample_draft, sample_intent, sample_tone, sample_parsed):
    mock_llm.complete_json.return_value = {
        "passed": False, "overall_score": 4.5,
        "tone_alignment_score": 5.0, "grammar_score": 9.0,
        "clarity_score": 3.5, "professionalism_score": 4.5,
        "issues": ["Weak CTA"], "suggestions": ["Add a deadline"],
        "review_notes": "Needs a stronger CTA.",
    }
    result = ReviewerAgent(mock_llm).run(
        sample_draft, sample_intent, sample_tone, sample_parsed)
    assert result.passed is False
    assert result.overall_score < 7.0


def test_personalizer_skips_when_no_profile_data(
        mock_llm, sample_draft, sample_parsed):
    """
    D: IProfileRepository injected. S: one assertion — skips when empty.
    """
    repo = create_autospec(IProfileRepository, instance=True)
    repo.get_profile.return_value = UserProfile(user_id="u1")  # empty
    result = PersonalizerAgent(mock_llm, repo).run(
        sample_draft, sample_parsed, "u1")
    assert result.subject_line == sample_draft.subject_line
    mock_llm.complete_json.assert_not_called()


def test_json_repo_logs_and_retrieves(tmp_repo, sample_draft):
    """
    Uses real JsonProfileRepository on tmp_path — no LLM, no network.
    """
    tmp_repo.log_draft("u1", sample_draft, "formal", 8.2)
    p = tmp_repo.get_profile("u1")
    assert p.total_emails == 1
    assert p.past_drafts[0]["tone"] == "formal"


def test_orchestrator_retries_on_failed_review(
        mock_llm, mock_repo, sample_parsed, sample_intent,
        sample_tone, sample_draft, tone_dir):
    """
    S: verifies retry_count == 1 after one fail + one pass.
    D: mock_llm (ILLMProvider) + mock_repo (IProfileRepository) injected.
    O: tests orchestration without changing any agent class.
    """
    fail = {
        "passed": False, "overall_score": 5.0,
        "tone_alignment_score": 5.0, "grammar_score": 8.0,
        "clarity_score": 4.0, "professionalism_score": 5.0,
        "issues": ["Weak CTA"], "suggestions": ["Add specific deadline"],
        "review_notes": "Needs work.",
    }
    ok = {**fail, "passed": True, "overall_score": 8.5}
    mock_llm.complete_json.side_effect = [
        sample_parsed.model_dump(),  # parse
        sample_intent.model_dump(),  # detect
        sample_tone.model_dump(),    # style
        sample_draft.model_dump(),   # write
        # personalise → skipped (empty profile, no LLM call)
        fail,                        # review → fail
        sample_draft.model_dump(),   # regenerate
        # personalise again → skipped
        ok,                          # review → pass
    ]
    mock_repo.get_profile.return_value = UserProfile(user_id="test")
    orch = PipelineOrchestrator(
        InputParserAgent(mock_llm), IntentDetectorAgent(mock_llm),
        ToneStylistAgent(mock_llm, tone_dir), DraftWriterAgent(mock_llm),
        PersonalizerAgent(mock_llm, mock_repo), ReviewerAgent(mock_llm),
        mock_repo,
    )
    result = orch.execute("test prompt", "formal")
    assert result["retry_count"] == 1


def test_llm_router_fallback_sets_flag():
    """
    D: LLMRouter receives two ILLMProvider mocks via injection.
    Verifies fallback_triggered=True when primary raises LLMProviderError.
    """
    from src.infrastructure.llm.llm_router import LLMRouter
    primary  = create_autospec(ILLMProvider, instance=True)
    fallback = create_autospec(ILLMProvider, instance=True)
    primary.complete_json.side_effect   = LLMProviderError("offline")
    fallback.complete_json.return_value = {"key": "value"}
    router = LLMRouter(primary=primary, fallback=fallback,
                       active_provider="lmstudio")
    result = router.complete_json("sys", "user", "hint")
    assert router.fallback_triggered is True
    assert result == {"key": "value"}


@pytest.mark.integration
def test_integration_full_pipeline():
    import os
    if not os.getenv("OPENAI_API_KEY"):
        pytest.skip("OPENAI_API_KEY not set")
    from src.interface.workflow.graph import run_pipeline
    out = run_pipeline(
        "Follow-up to Sarah Chen at Acme Corp about Tuesday's demo.",
        "formal",
    )
    assert len(out["final_email"]) > 100
    assert out["review_score"] > 0
