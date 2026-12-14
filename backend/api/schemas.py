"""FastAPI request/response DTO schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from backend.domain.models import (
    JapaneseRegister,
    LangCode,
    PracticeMode,
    WrittenFormat,
)


class ClusterCreateRequest(BaseModel):
    id: str = Field(..., min_length=2, max_length=64)
    title: str = Field(..., min_length=2, max_length=120)
    level: str = Field(..., min_length=1, max_length=24)
    forms: list[str] = Field(..., min_length=1, max_length=12)
    decision_rule: str = Field(..., min_length=4, max_length=400)


class ClusterUpdateRequest(BaseModel):
    id: str = Field(..., min_length=2, max_length=64)
    title: str = Field(..., min_length=2, max_length=120)
    level: str = Field(..., min_length=1, max_length=24)
    forms: list[str] = Field(..., min_length=1, max_length=12)
    decision_rule: str = Field(..., min_length=4, max_length=400)


class DrillGenerateRequest(BaseModel):
    cluster_id: str = Field(..., min_length=1)
    mode: PracticeMode = "oral"
    lang: LangCode = "en"


class OralFeedbackRequest(BaseModel):
    cluster_id: str = Field(..., min_length=1)
    topic: str = ""
    transcript_take1: str = Field(..., min_length=1)
    self_audit: str = ""
    lang: LangCode = "en"


class WrittenFeedbackRequest(BaseModel):
    cluster_id: str = Field(..., min_length=1)
    topic: str = ""
    draft_take1: str = Field(..., min_length=1)
    self_audit: str = ""
    written_format: WrittenFormat = "quick-message"
    register_style: JapaneseRegister = "polite"
    lang: LangCode = "en"


class StructureErrorDTO(BaseModel):
    original: str = ""
    corrected: str = ""
    reason: str = ""


class FeedbackPayloadDTO(BaseModel):
    structure_errors: list[StructureErrorDTO] = Field(default_factory=list)
    native_version: str = ""
    missed_opportunities: list[str] | str = Field(default_factory=list)
    take2_keywords: list[str] = Field(default_factory=list)
    error_categories: list[str] = Field(default_factory=list)
    suggested_mission: str = ""
    register_notes: str | None = None


class SessionSaveRequest(BaseModel):
    cluster_id: str = Field(..., min_length=1)
    mode: PracticeMode = "oral"
    written_format: WrittenFormat | None = None
    register_style: JapaneseRegister | None = None
    topic: str = ""
    temp_audio_id_take1: str | None = None
    transcript_take1: str = ""
    self_audit: str = ""
    feedback: FeedbackPayloadDTO = Field(default_factory=FeedbackPayloadDTO)
    temp_audio_id_take2: str | None = None
    transcript_take2: str | None = None
    mission_24h: str = ""
    lang: LangCode = "en"


class MissionToggleRequest(BaseModel):
    done: bool


class DemoStatusResponse(BaseModel):
    demo_mode: bool
    source: Literal["env", "header", "off"]
