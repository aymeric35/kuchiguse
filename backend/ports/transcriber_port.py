"""Port interface for local speech transcription and temporary audio storage."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol


class TranscriberPort(Protocol):
    @property
    def is_loaded(self) -> bool: ...

    def get_configured_model_name(self) -> str: ...

    def get_temp_audio_path(self, temp_audio_id: str) -> Path | None: ...

    def transcribe_audio(
        self,
        audio_bytes: bytes,
        filename: str | None = None,
        content_type: str | None = None,
    ) -> dict[str, str]: ...
