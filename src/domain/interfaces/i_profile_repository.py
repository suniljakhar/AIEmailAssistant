"""
LAYER 1 — IProfileRepository Port

I: Interface exposes only what callers need — get/update/log/analytics.
   No file-system methods, no JSON-specific concerns, nothing about
   storage technology.
O: New backends (Mongo, Redis, SQLite) add a new file in
   infrastructure/persistence/. This interface file NEVER changes.
D: PipelineOrchestrator and PersonalizerAgent depend on this abstraction.
   Neither ever imports JsonProfileRepository.
"""
from __future__ import annotations
from abc import ABC, abstractmethod
from src.domain.models.email_models import UserProfile, EmailDraft


class IProfileRepository(ABC):
    """Port — defines what the domain expects from any profile store."""

    # ── Core read / write ──────────────────────────────────────────

    @abstractmethod
    def get_profile(self, user_id: str) -> UserProfile:
        """Return profile or an empty default UserProfile. Never raises."""
        ...

    @abstractmethod
    def update_profile(self, user_id: str, updates: dict) -> None:
        """Merge updates into the profile and persist."""
        ...

    @abstractmethod
    def log_draft(self,
                  user_id     : str,
                  draft       : EmailDraft,
                  tone        : str,
                  review_score: float,
                  feedback    : str = "") -> None:
        """Prepend draft entry; increment total_emails; persist."""
        ...

    # ── Analytics (I: grouped by concern, segregated from CRUD) ───

    @abstractmethod
    def get_tone_distribution(self, user_id: str) -> dict[str, int]:
        """Return {tone_name: count} from past drafts."""
        ...

    @abstractmethod
    def get_avg_score(self, user_id: str) -> float:
        ...

    @abstractmethod
    def get_score_trend(self, user_id: str) -> list[float]:
        """Scores oldest-first (for trend line chart)."""
        ...

    @abstractmethod
    def get_top_words(self, user_id: str, n: int = 15) -> dict[str, int]:
        """Top-n non-stopword words across all past drafts."""
        ...
