"""Unit tests for pure domain sorting, validation, and dashboard aggregation."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from backend.domain.models import Cluster, HistoryEntry, normalize_error_categories, normalize_lang
from backend.domain.sorting import compute_dashboard_summary, sort_clusters_for_practice


def _make_cluster(cid: str, count: int = 0, last: str | None = None) -> Cluster:
    return Cluster(
        id=cid,
        title=f"Title {cid}",
        level="N4/N3",
        forms=["〜そう"],
        decision_rule="Rule description",
        sessions_count=count,
        last_practiced=last,
    )


def test_sort_clusters_spaced_repetition_order() -> None:
    items = [
        _make_cluster("c-two", count=2, last="2026-12-01"),
        _make_cluster("c-one-new", count=1, last="2026-12-05"),
        _make_cluster("c-one-null", count=1, last=None),
        _make_cluster("c-one-old", count=1, last="2026-12-02"),
        _make_cluster("c-zero", count=0, last=None),
    ]
    ordered = [c.id for c in sort_clusters_for_practice(items)]
    assert ordered == ["c-zero", "c-one-null", "c-one-old", "c-one-new", "c-two"]


def test_cluster_id_validation_enforces_kebab_case() -> None:
    with pytest.raises(ValidationError):
        Cluster(
            id="Invalid_ID!",
            title="Bad",
            level="N4",
            forms=["〜そう"],
            decision_rule="Valid rule",
        )


def test_normalize_error_categories_and_lang() -> None:
    assert normalize_error_categories(["particules", "PARTICULES", "unknown", "calque-fr"]) == [
        "particules",
        "calque-fr",
    ]
    assert normalize_lang("fr-FR") == "fr"
    assert normalize_lang("en-US") == "en"
    assert normalize_lang(None) == "en"


def test_compute_dashboard_summary() -> None:
    clusters = [_make_cluster("cluster-a", 2, "2026-12-10"), _make_cluster("cluster-b", 0, None)]
    history = [
        HistoryEntry(
            id="h1",
            date="2026-12-10",
            timestamp="2026-12-10T10:00:00",
            mode="oral",
            cluster_id="cluster-a",
            cluster_title="Title cluster-a",
            error_categories=["particules", "choix-nuance"],
            take2_completed=True,
            mission_24h="雨が降りそう",
            mission_done=True,
        ),
        HistoryEntry(
            id="h2",
            date="2026-12-11",
            timestamp="2026-12-11T10:00:00",
            mode="written",
            written_format="business-email",
            register_style="business",
            cluster_id="cluster-a",
            cluster_title="Title cluster-a",
            error_categories=["particules", "registre"],
            take2_completed=False,
            mission_24h="ご確認のほど",
            mission_done=False,
        ),
    ]
    summary = compute_dashboard_summary(clusters, history)
    assert summary["total_sessions"] == 2
    assert summary["oral_sessions"] == 1
    assert summary["written_sessions"] == 1
    assert summary["take2_completion_rate"] == 50
    assert summary["unique_practice_days"] == 2
    assert summary["last_session_date"] == "2026-12-11"
    assert summary["error_breakdown"][0] == {"category": "particules", "count": 2}
    assert summary["missions_completed"] == 1
    assert summary["missions_total"] == 2
    assert summary["clusters_practiced"] == 1
    assert summary["clusters_total"] == 2
