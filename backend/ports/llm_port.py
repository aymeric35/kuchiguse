"""Port interface for AI coaching (Drill, Oral Feedback, Written Feedback)."""

from __future__ import annotations

from typing import Any, Protocol

from backend.domain.models import (
    Cluster,
    DrillResult,
    FeedbackResult,
    JapaneseRegister,
    LangCode,
    PracticeMode,
    WrittenFormat,
)


class CoachLLMPort(Protocol):
    def get_config_status(self) -> dict[str, Any]: ...

    def generate_drill(
        self,
        *,
        cluster: Cluster,
        lang: LangCode,
        mode: PracticeMode = "oral",
    ) -> tuple[DrillResult, str]: ...

    def generate_oral_feedback(
        self,
        *,
        cluster: Cluster,
        topic: str,
        transcript_take1: str,
        self_audit: str,
        lang: LangCode,
    ) -> tuple[FeedbackResult, str]: ...

    def generate_written_feedback(
        self,
        *,
        cluster: Cluster,
        topic: str,
        draft_take1: str,
        self_audit: str,
        written_format: WrittenFormat,
        register_style: JapaneseRegister,
        lang: LangCode,
    ) -> tuple[FeedbackResult, str]: ...
