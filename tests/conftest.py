"""
D: Fixtures mock INTERFACES — tests are fully decoupled from
   OpenAIProvider, LMStudioProvider, JsonProfileRepository, LangChain,
   and the filesystem.
create_autospec() enforces that mocks are structurally identical to the
interface, verifying that real implementations are substitutable.
"""

from unittest.mock import create_autospec
from pathlib import Path
import pytest

from src.domain.interfaces.i_llm_provider       import ILLMProvider
from src.domain.interfaces.i_profile_repository import IProfileRepository
from src.domain.models.email_models import (
    ParsedInput, DetectedIntent, IntentType,
    ToneProfile, EmailDraft, UserProfile,
)

_DRAFT_DICT = {
    "subject_line"   : "Follow-Up: Tuesday's Demo",
    "greeting"       : "Hi Sarah,",
    "body_paragraphs": [
        "I'm following up on our upcoming product demo.",
        "Please confirm that Tuesday still works for you.",
    ],
    "call_to_action" : "Could you confirm your availability by Thursday EOD?",
    "closing"        : "Best regards,",
}

@pytest.fixture
def mock_llm() -> ILLMProvider:
    m = create_autospec(ILLMProvider, instance=True)
    m.complete_json.return_value = _DRAFT_DICT.copy()
    return m

@pytest.fixture
def mock_repo() -> IProfileRepository:
    m = create_autospec(IProfileRepository, instance=True)
    m.get_profile.return_value = UserProfile(user_id="test")
    return m

@pytest.fixture
def sample_parsed() -> ParsedInput:
    return ParsedInput(
        raw_prompt="Follow-up to Sarah Chen about Tuesday demo.",
        recipient_name="Sarah Chen", recipient_role="Head of Product",
        recipient_company="Acme Corp",
        email_purpose="Remind about Tuesday demo",
        preferred_tone="formal", max_words=150,
    )

@pytest.fixture
def sample_intent() -> DetectedIntent:
    return DetectedIntent(
        intent=IntentType.FOLLOW_UP, confidence=0.95,
        urgency_level="medium",
        suggested_subject="Follow-Up: Tuesday's Demo",
    )

@pytest.fixture
def sample_tone() -> ToneProfile:
    return ToneProfile(
        tone_name="formal", formality_level=4,
        vocabulary_style="Professional and precise",
        sentence_structure="Clear, structured sentences",
        opening_style="Hi [Name],", closing_style="Best regards,",
        things_to_avoid=["slang", "contractions"],
        example_phrases=["I wanted to follow up"],
    )

@pytest.fixture
def sample_draft() -> EmailDraft:
    return EmailDraft(**_DRAFT_DICT)

@pytest.fixture
def tmp_repo(tmp_path: Path):
    """Real JsonProfileRepository on tmp path — for repository-specific tests only."""
    from src.infrastructure.persistence.json_profile_repository \
        import JsonProfileRepository
    p = tmp_path / "profiles.json"
    p.write_text("{}")
    return JsonProfileRepository(path=p)

@pytest.fixture
def tone_dir(tmp_path: Path) -> Path:
    """Injected tone dir — keeps agent tests independent of real data/ folder."""
    d = tmp_path / "tone_samples"
    d.mkdir()
    (d / "formal.txt").write_text("This is a formal example email.")
    return d
