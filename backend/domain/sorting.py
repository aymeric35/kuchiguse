"""Pure domain logic for spaced-repetition cluster sorting and dashboard stats."""

from __future__ import annotations

from collections import Counter
from typing import Any

from backend.domain.models import Cluster, HistoryEntry


def sort_clusters_for_practice(clusters: list[Cluster]) -> list[Cluster]:
    """Sort clusters by sessions_count ascending, then last_practiced (None first, then oldest)."""
    return sorted(
        clusters,
        key=lambda c: (
            c.sessions_count,
            c.last_practiced is not None,
            c.last_practiced or "",
        ),
    )


def compute_dashboard_summary(
    clusters: list[Cluster],
    history: list[HistoryEntry],
) -> dict[str, Any]:
    """Compute zero-DB progress statistics from clusters.json + history.json."""
    total_sessions = len(history)
    oral_sessions = sum(1 for h in history if h.mode == "oral")
    written_sessions = sum(1 for h in history if h.mode == "written")
    take2_completed = sum(1 for h in history if h.take2_completed)

    error_counter: Counter[str] = Counter()
    for entry in history:
        for cat in entry.error_categories:
            error_counter[cat] += 1

    error_breakdown = [
        {"category": cat, "count": count}
        for cat, count in error_counter.most_common()
    ]

    # Unique practice dates sorted descending for streak info
    practice_dates = sorted({h.date for h in history if h.date}, reverse=True)

    # Active & recent missions (newest first)
    missions = [
        {
            "id": entry.id,
            "date": entry.date,
            "mode": entry.mode,
            "cluster_id": entry.cluster_id,
            "cluster_title": entry.cluster_title,
            "mission_24h": entry.mission_24h,
            "mission_done": entry.mission_done,
        }
        for entry in reversed(history)
        if entry.mission_24h.strip()
    ]

    completed_missions = sum(1 for m in missions if m["mission_done"])

    return {
        "total_sessions": total_sessions,
        "oral_sessions": oral_sessions,
        "written_sessions": written_sessions,
        "take2_completion_rate": round((take2_completed / total_sessions) * 100) if total_sessions else 0,
        "unique_practice_days": len(practice_dates),
        "last_session_date": practice_dates[0] if practice_dates else None,
        "error_breakdown": error_breakdown,
        "missions": missions[:30],
        "missions_completed": completed_missions,
        "missions_total": len(missions),
        "clusters_practiced": sum(1 for c in clusters if c.sessions_count > 0),
        "clusters_total": len(clusters),
    }
