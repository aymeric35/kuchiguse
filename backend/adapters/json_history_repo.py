"""Append-only JSON adapter for HistoryRepositoryPort (data/history.json, zero DB)."""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path

from backend.domain.errors import ResourceNotFoundError
from backend.domain.models import HistoryEntry


class JsonHistoryRepository:
    def __init__(self, history_path: Path) -> None:
        self._path = history_path
        self._lock = threading.Lock()

    def _read_entries(self) -> list[HistoryEntry]:
        if not self._path.exists():
            return []
        with self._path.open("r", encoding="utf-8") as fh:
            raw = json.load(fh)
        if not isinstance(raw, list):
            return []
        return [HistoryEntry.model_validate(item) for item in raw]

    def _write_atomic(self, entries: list[HistoryEntry]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self._path.with_suffix(".json.tmp")
        with tmp_path.open("w", encoding="utf-8") as fh:
            json.dump(
                [e.model_dump() for e in entries],
                fh,
                ensure_ascii=False,
                indent=2,
            )
            fh.write("\n")
        os.replace(tmp_path, self._path)

    def list_entries(self) -> list[HistoryEntry]:
        with self._lock:
            return self._read_entries()

    def append_entry(self, entry: HistoryEntry) -> HistoryEntry:
        with self._lock:
            entries = self._read_entries()
            entries.append(entry)
            self._write_atomic(entries)
            return entry

    def toggle_mission(self, entry_id: str, done: bool) -> HistoryEntry:
        with self._lock:
            entries = self._read_entries()
            for idx, entry in enumerate(entries):
                if entry.id == entry_id:
                    updated = entry.model_copy(update={"mission_done": done})
                    entries[idx] = updated
                    self._write_atomic(entries)
                    return updated
            raise ResourceNotFoundError(f"History entry not found: '{entry_id}'.")
