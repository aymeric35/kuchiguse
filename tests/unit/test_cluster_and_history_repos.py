"""Unit tests for JSON file adapters (clusters.json and history.json)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.adapters.json_cluster_repo import JsonClusterRepository
from backend.adapters.json_history_repo import JsonHistoryRepository
from backend.domain.errors import ResourceConflictError, ResourceNotFoundError
from backend.domain.models import Cluster, HistoryEntry


def test_cluster_repo_crud_and_strict_schema(tmp_path: Path) -> None:
    path = tmp_path / "clusters.json"
    path.write_text("[]", encoding="utf-8")
    repo = JsonClusterRepository(path)

    created = repo.create(
        Cluster(
            id="my-cluster",
            title="Test Cluster",
            level="N3",
            forms=["〜わけだ", "〜はずだ"],
            decision_rule="Conclusion vs expectation",
        )
    )
    assert created.sessions_count == 0
    assert created.last_practiced is None

    with pytest.raises(ResourceConflictError):
        repo.create(created)

    practiced = repo.record_practice("my-cluster", "2026-12-14")
    assert practiced.sessions_count == 1
    assert practiced.last_practiced == "2026-12-14"

    updated = repo.update(
        "my-cluster",
        Cluster(
            id="my-cluster",
            title="Updated Cluster",
            level="N3",
            forms=["〜わけだ", "〜はずだ", "〜に違いない"],
            decision_rule="Updated rule",
        ),
    )
    # Updating metadata preserves practice stats
    assert updated.title == "Updated Cluster"
    assert updated.sessions_count == 1
    assert updated.last_practiced == "2026-12-14"

    # Strict 7-key schema verified on disk
    raw = json.loads(path.read_text(encoding="utf-8"))
    assert len(raw) == 1
    assert set(raw[0].keys()) == {
        "id",
        "title",
        "level",
        "forms",
        "decision_rule",
        "sessions_count",
        "last_practiced",
    }

    repo.delete("my-cluster")
    assert repo.list_all() == []
    with pytest.raises(ResourceNotFoundError):
        repo.delete("my-cluster")


def test_history_repo_append_and_toggle(tmp_path: Path) -> None:
    path = tmp_path / "history.json"
    repo = JsonHistoryRepository(path)
    assert repo.list_entries() == []

    entry = HistoryEntry(
        id="abc123",
        date="2026-12-14",
        timestamp="2026-12-14T18:00:00",
        mode="oral",
        cluster_id="supposition-ouidire",
        cluster_title="Supposition",
        mission_24h="雨が降りそう",
    )
    repo.append_entry(entry)
    assert len(repo.list_entries()) == 1

    toggled = repo.toggle_mission("abc123", True)
    assert toggled.mission_done is True
    assert repo.list_entries()[0].mission_done is True

    with pytest.raises(ResourceNotFoundError):
        repo.toggle_mission("missing", True)
