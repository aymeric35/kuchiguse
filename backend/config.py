"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_GEMINI_MODEL = "gemini-4-hydrogen"
DEFAULT_GEMINI_FALLBACK_MODELS = (
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
)
DEFAULT_WHISPER_MODEL = "kotoba-tech/kotoba-whisper-v2.0-faster"


@dataclass(frozen=True)
class AppSettings:
    clusters_path: Path = PROJECT_ROOT / "data" / "clusters.json"
    history_path: Path = PROJECT_ROOT / "data" / "history.json"
    frontend_dist_dir: Path = PROJECT_ROOT / "frontend" / "dist"

    @property
    def demo_mode(self) -> bool:
        return os.getenv("DEMO_MODE", "").strip().lower() in {"1", "true", "yes", "on"}

    @property
    def gemini_api_key(self) -> str:
        return os.getenv("GEMINI_API_KEY", "").strip()

    @property
    def gemini_model_chain(self) -> list[str]:
        primary = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
        raw_fallbacks = os.getenv("GEMINI_FALLBACK_MODELS")
        if raw_fallbacks is None:
            fallbacks = list(DEFAULT_GEMINI_FALLBACK_MODELS)
        else:
            fallbacks = [m.strip() for m in raw_fallbacks.split(",") if m.strip()]

        chain: list[str] = []
        for model_name in [primary, *fallbacks]:
            if model_name and model_name not in chain:
                chain.append(model_name)
        return chain

    @property
    def whisper_model(self) -> str:
        return os.getenv("WHISPER_MODEL", DEFAULT_WHISPER_MODEL).strip() or DEFAULT_WHISPER_MODEL

    @property
    def obsidian_vault_dir(self) -> str:
        return os.getenv("OBSIDIAN_VAULT_DIR", "").strip()

    @property
    def obsidian_audio_dir(self) -> str:
        return os.getenv("OBSIDIAN_AUDIO_DIR", "").strip()
