"""Application use cases orchestrating domain logic and ports."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from backend.domain.errors import DomainValidationError, ResourceNotFoundError
from backend.domain.models import (
    Cluster,
    DrillResult,
    FeedbackResult,
    HistoryEntry,
    JapaneseRegister,
    LangCode,
    PracticeMode,
    SessionExportData,
    WrittenFormat,
    normalize_error_categories,
    normalize_lang,
)
from backend.domain.sorting import compute_dashboard_summary, sort_clusters_for_practice
from backend.ports.cluster_repo_port import ClusterRepositoryPort
from backend.ports.history_repo_port import HistoryRepositoryPort
from backend.ports.llm_port import CoachLLMPort
from backend.ports.transcriber_port import TranscriberPort
from backend.ports.vault_exporter_port import VaultExporterPort


class ClusterUseCases:
    def __init__(self, repo: ClusterRepositoryPort) -> None:
        self._repo = repo

    def list_sorted(self) -> list[Cluster]:
        return sort_clusters_for_practice(self._repo.list_all())

    def get(self, cluster_id: str) -> Cluster:
        cluster = self._repo.get_by_id(cluster_id)
        if cluster is None:
            raise ResourceNotFoundError(f"Cluster not found: '{cluster_id}'.")
        return cluster

    def create(self, cluster: Cluster) -> Cluster:
        return self._repo.create(cluster)

    def update(self, cluster_id: str, cluster: Cluster) -> Cluster:
        return self._repo.update(cluster_id, cluster)

    def delete(self, cluster_id: str) -> None:
        all_clusters = self._repo.list_all()
        if len(all_clusters) <= 1:
            raise DomainValidationError("Cannot delete the last remaining cluster.")
        self._repo.delete(cluster_id)


class DrillUseCase:
    def __init__(self, repo: ClusterRepositoryPort, llm: CoachLLMPort) -> None:
        self._repo = repo
        self._llm = llm

    def execute(
        self,
        *,
        cluster_id: str,
        lang: str = "en",
        mode: PracticeMode = "oral",
    ) -> tuple[Cluster, DrillResult, str]:
        cluster = self._repo.get_by_id(cluster_id)
        if cluster is None:
            raise ResourceNotFoundError(f"Cluster not found: '{cluster_id}'.")
        resolved_lang: LangCode = normalize_lang(lang)
        drill, model_used = self._llm.generate_drill(
            cluster=cluster, lang=resolved_lang, mode=mode
        )
        return cluster, drill, model_used


class OralFeedbackUseCase:
    def __init__(self, repo: ClusterRepositoryPort, llm: CoachLLMPort) -> None:
        self._repo = repo
        self._llm = llm

    def execute(
        self,
        *,
        cluster_id: str,
        topic: str,
        transcript_take1: str,
        self_audit: str = "",
        lang: str = "en",
    ) -> tuple[FeedbackResult, str]:
        cluster = self._repo.get_by_id(cluster_id)
        if cluster is None:
            raise ResourceNotFoundError(f"Cluster not found: '{cluster_id}'.")
        if not transcript_take1.strip():
            raise DomainValidationError("Take 1 transcript cannot be empty.")
        return self._llm.generate_oral_feedback(
            cluster=cluster,
            topic=topic,
            transcript_take1=transcript_take1,
            self_audit=self_audit,
            lang=normalize_lang(lang),
        )


class WrittenFeedbackUseCase:
    def __init__(self, repo: ClusterRepositoryPort, llm: CoachLLMPort) -> None:
        self._repo = repo
        self._llm = llm

    def execute(
        self,
        *,
        cluster_id: str,
        topic: str,
        draft_take1: str,
        self_audit: str = "",
        written_format: WrittenFormat = "quick-message",
        register_style: JapaneseRegister = "polite",
        lang: str = "en",
    ) -> tuple[FeedbackResult, str]:
        cluster = self._repo.get_by_id(cluster_id)
        if cluster is None:
            raise ResourceNotFoundError(f"Cluster not found: '{cluster_id}'.")
        if not draft_take1.strip():
            raise DomainValidationError("Draft 1 text cannot be empty.")
        return self._llm.generate_written_feedback(
            cluster=cluster,
            topic=topic,
            draft_take1=draft_take1,
            self_audit=self_audit,
            written_format=written_format,
            register_style=register_style,
            lang=normalize_lang(lang),
        )


class SaveSessionUseCase:
    def __init__(
        self,
        cluster_repo: ClusterRepositoryPort,
        history_repo: HistoryRepositoryPort,
        transcriber: TranscriberPort,
        vault_exporter: VaultExporterPort,
    ) -> None:
        self._cluster_repo = cluster_repo
        self._history_repo = history_repo
        self._transcriber = transcriber
        self._vault_exporter = vault_exporter

    def execute(
        self,
        *,
        cluster_id: str,
        mode: PracticeMode,
        topic: str,
        take1_text: str,
        self_audit: str,
        feedback: FeedbackResult,
        mission_24h: str,
        temp_audio_id_take1: str | None = None,
        temp_audio_id_take2: str | None = None,
        take2_text: str | None = None,
        written_format: WrittenFormat | None = None,
        register_style: JapaneseRegister | None = None,
        lang: str = "en",
        is_demo: bool = False,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        cluster = self._cluster_repo.get_by_id(cluster_id)
        if cluster is None:
            raise ResourceNotFoundError(f"Cluster not found: '{cluster_id}'.")

        take1_path = None
        take2_path = None
        if not is_demo and mode == "oral":
            if temp_audio_id_take1:
                take1_path = self._transcriber.get_temp_audio_path(temp_audio_id_take1)
                if take1_path is None:
                    raise DomainValidationError("Take 1 temporary audio was not found or expired.")
            if temp_audio_id_take2:
                take2_path = self._transcriber.get_temp_audio_path(temp_audio_id_take2)
                if take2_path is None:
                    raise DomainValidationError("Take 2 temporary audio was not found or expired.")

        current_time = now or datetime.now()
        session_date = current_time.strftime("%Y-%m-%d")

        export_data = SessionExportData(
            session_date=session_date,
            mode=mode,
            written_format=written_format,
            register_style=register_style,
            cluster=cluster,
            topic=topic,
            take1_text=take1_text,
            self_audit=self_audit,
            feedback=feedback,
            take2_text=take2_text,
            mission_24h=mission_24h,
            lang=normalize_lang(lang),
        )

        export_result = self._vault_exporter.export_session(
            data=export_data,
            take1_temp_audio_path=take1_path,
            take2_temp_audio_path=take2_path,
            now=current_time,
        )

        # In demo mode, avoid mutating real user's clusters.json & history.json unless non-demo
        if is_demo:
            updated_cluster = cluster.model_copy(
                update={
                    "sessions_count": cluster.sessions_count + 1,
                    "last_practiced": session_date,
                }
            )
            history_entry = None
        else:
            updated_cluster = self._cluster_repo.record_practice(cluster_id, session_date)
            clean_mission = mission_24h.strip() or feedback.suggested_mission.strip()
            history_entry = self._history_repo.append_entry(
                HistoryEntry(
                    id=uuid.uuid4().hex[:12],
                    date=session_date,
                    timestamp=current_time.isoformat(timespec="seconds"),
                    mode=mode,
                    written_format=written_format,
                    register_style=register_style,
                    cluster_id=cluster.id,
                    cluster_title=cluster.title,
                    topic=topic.strip(),
                    error_categories=normalize_error_categories(list(feedback.error_categories)),
                    take2_completed=bool(
                        (take2_text and take2_text.strip()) or take2_path is not None
                    ),
                    mission_24h=clean_mission,
                    mission_done=False,
                    note_filename=export_result.get("note_filename"),
                )
            )

        return {
            **export_result,
            "updated_cluster": updated_cluster.model_dump(),
            "history_entry": history_entry.model_dump() if history_entry else None,
        }


class DashboardUseCases:
    def __init__(
        self,
        cluster_repo: ClusterRepositoryPort,
        history_repo: HistoryRepositoryPort,
    ) -> None:
        self._cluster_repo = cluster_repo
        self._history_repo = history_repo

    def get_summary(self) -> dict[str, Any]:
        return compute_dashboard_summary(
            self._cluster_repo.list_all(),
            self._history_repo.list_entries(),
        )

    def toggle_mission(self, entry_id: str, done: bool) -> HistoryEntry:
        return self._history_repo.toggle_mission(entry_id, done)
