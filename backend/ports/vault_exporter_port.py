"""Port interface for exporting session notes and audio files to Obsidian."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Protocol

from backend.domain.models import SessionExportData


class VaultExporterPort(Protocol):
    def get_config_status(self) -> dict[str, Any]: ...

    def export_session(
        self,
        *,
        data: SessionExportData,
        take1_temp_audio_path: Path | None = None,
        take2_temp_audio_path: Path | None = None,
        now: datetime | None = None,
    ) -> dict[str, Any]: ...
