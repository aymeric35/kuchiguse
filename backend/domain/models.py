"""Pure domain models for Kuchiguse (Oral & Written Japanese Output Cockpit)."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator

LangCode = Literal["en", "fr"]
PracticeMode = Literal["oral", "written"]
WrittenFormat = Literal["quick-message", "mini-journal", "business-email"]
JapaneseRegister = Literal["casual", "polite", "business"]

ErrorCategory = Literal[
    "particules",
    "conjugaison",
    "choix-nuance",
    "calque-fr",
    "registre",
    "vocabulaire",
]

ALLOWED_ERROR_CATEGORIES: frozenset[str] = frozenset(
    {
        "particules",
        "conjugaison",
        "choix-nuance",
        "calque-fr",
        "registre",
        "vocabulaire",
    }
)

CLUSTER_ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def normalize_lang(lang: str | None) -> LangCode:
    return "fr" if str(lang or "").strip().lower().startswith("fr") else "en"


def normalize_error_categories(categories: list[str] | None) -> list[ErrorCategory]:
    if not categories:
        return []
    seen: set[str] = set()
    normalized: list[ErrorCategory] = []
    for cat in categories:
        cleaned = str(cat).strip().lower()
        if cleaned in ALLOWED_ERROR_CATEGORIES and cleaned not in seen:
            seen.add(cleaned)
            normalized.append(cleaned)  # type: ignore[arg-type]
    return normalized


class Cluster(BaseModel):
    """Strict 7-key cluster schema matching data/clusters.json."""

    id: str = Field(..., min_length=2, max_length=64)
    title: str = Field(..., min_length=2, max_length=120)
    level: str = Field(..., min_length=1, max_length=24)
    forms: list[str] = Field(..., min_length=1, max_length=12)
    decision_rule: str = Field(..., min_length=4, max_length=400)
    sessions_count: int = Field(default=0, ge=0)
    last_practiced: str | None = None

    @field_validator("id")
    @classmethod
    def validate_id_slug(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not CLUSTER_ID_RE.match(cleaned):
            raise ValueError(
                "Cluster id must be lowercase kebab-case (letters, digits, hyphens)."
            )
        return cleaned

    @field_validator("forms")
    @classmethod
    def validate_forms_non_empty(cls, values: list[str]) -> list[str]:
        cleaned = [v.strip() for v in values if v and v.strip()]
        if not cleaned:
            raise ValueError("Cluster must contain at least one grammar form.")
        return cleaned


class DrillCard(BaseModel):
    context_fr: str = Field(
        description="Concrete everyday micro-scenario (1-2 sentences) in the requested coaching language."
    )
    target_form: str = Field(
        description="The exact form from the cluster expected for this scenario."
    )
    natural_jp: str = Field(
        description="Natural Japanese model sentence matching the requested mode/register."
    )
    explanation_fr: str = Field(
        description="Short, clear explanation in the requested coaching language justifying this nuance."
    )


class DrillResult(BaseModel):
    cards: list[DrillCard] = Field(
        description="Exactly 6 micro-scenarios covering all forms of the cluster."
    )


class StructureError(BaseModel):
    original: str = Field(description="Problematic segment extracted from Take 1 / Draft 1.")
    corrected: str = Field(description="Natural Japanese reformulation.")
    reason: str = Field(description="Concise explanation in the requested coaching language.")


class FeedbackResult(BaseModel):
    structure_errors: list[StructureError] = Field(
        default_factory=list,
        description="Targeted list of main structural/register/nuance errors (max 6).",
    )
    native_version: str = Field(
        default="",
        description="Complete natural Japanese reformulation.",
    )
    missed_opportunities: list[str] = Field(
        default_factory=list,
        description="Specific places where the week's cluster forms could have been used naturally.",
    )
    take2_keywords: list[str] = Field(
        default_factory=list,
        description="3 to 4 short Japanese keywords drawn from native_version for blind Take 2 / Rewrite 2.",
    )
    error_categories: list[ErrorCategory] = Field(
        default_factory=list,
        description="Normalized error categories.",
    )
    suggested_mission: str = Field(
        default="",
        description="1 concrete Japanese phrasing to use in real life within 24h.",
    )
    register_notes: str | None = Field(
        default=None,
        description="Optional register/kanji/style note specifically for written output.",
    )


class HistoryEntry(BaseModel):
    """Lightweight append-only record stored in data/history.json for dashboard & 24h missions."""

    id: str
    date: str
    timestamp: str
    mode: PracticeMode = "oral"
    written_format: WrittenFormat | None = None
    register_style: JapaneseRegister | None = None
    cluster_id: str
    cluster_title: str
    topic: str = ""
    error_categories: list[ErrorCategory] = Field(default_factory=list)
    take2_completed: bool = False
    mission_24h: str = ""
    mission_done: bool = False
    note_filename: str | None = None


class SessionExportData(BaseModel):
    """Domain payload passed to the Markdown renderer and Vault exporter."""

    session_date: str
    mode: PracticeMode = "oral"
    written_format: WrittenFormat | None = None
    register_style: JapaneseRegister | None = None
    cluster: Cluster
    topic: str = ""
    take1_text: str = ""
    self_audit: str = ""
    feedback: FeedbackResult
    take2_text: str | None = None
    mission_24h: str = ""
    take1_audio_filename: str | None = None
    take2_audio_filename: str | None = None
    lang: LangCode = "en"
