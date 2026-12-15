"""Port interface for lightweight session history and 24h missions tracking."""

from __future__ import annotations

from typing import Protocol

from backend.domain.models import HistoryEntry


class HistoryRepositoryPort(Protocol):
    def list_entries(self) -> list[HistoryEntry]: ...

    def append_entry(self, entry: HistoryEntry) -> HistoryEntry: ...

    def toggle_mission(self, entry_id: str, done: bool) -> HistoryEntry: ...
