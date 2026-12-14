"""Dependency Injection container wiring Ports to Real or Demo Adapters."""

from __future__ import annotations

from dataclasses import dataclass, field

from backend.adapters.demo_adapters import (
    DemoCoachLLMAdapter,
    DemoTranscriberAdapter,
    DemoVaultExporterAdapter,
)
from backend.adapters.gemini_adapter import GeminiCoachAdapter
from backend.adapters.json_cluster_repo import JsonClusterRepository
from backend.adapters.json_history_repo import JsonHistoryRepository
from backend.adapters.obsidian_vault_adapter import ObsidianVaultAdapter
from backend.adapters.whisper_adapter import FasterWhisperAdapter
from backend.config import AppSettings
from backend.domain.errors import ResourceNotFoundError
from backend.domain.models import HistoryEntry
from backend.ports.cluster_repo_port import ClusterRepositoryPort
from backend.ports.history_repo_port import HistoryRepositoryPort
from backend.ports.llm_port import CoachLLMPort
from backend.ports.transcriber_port import TranscriberPort
from backend.ports.vault_exporter_port import VaultExporterPort


class InMemoryDemoHistoryRepository:
    """Seeded in-memory history repository for Demo Mode so the dashboard is immediately rich."""

    def __init__(self) -> None:
        self._entries: list[HistoryEntry] = [
            HistoryEntry(
                id="demo-001",
                date="2026-12-12",
                timestamp="2026-12-12T19:10:00",
                mode="oral",
                cluster_id="supposition-ouidire",
                cluster_title="Supposition & ouï-dire",
                topic="Weather & commute",
                error_categories=["choix-nuance", "particules"],
                take2_completed=True,
                mission_24h="もうすぐ雨が降りそうだから傘を持っていく",
                mission_done=True,
                note_filename="2026-12-12_191000_supposition-ouidire_oral.md",
            ),
            HistoryEntry(
                id="demo-002",
                date="2026-12-13",
                timestamp="2026-12-13T12:30:00",
                mode="written",
                written_format="business-email",
                register_style="business",
                cluster_id="but-changement",
                cluster_title="But, effort & changement",
                topic="Rescheduling a team meeting",
                error_categories=["registre", "choix-nuance"],
                take2_completed=True,
                mission_24h="遅れないように早めに準備しておきます",
                mission_done=False,
                note_filename="2026-12-13_123000_but-changement_written.md",
            ),
            HistoryEntry(
                id="demo-003",
                date="2026-12-14",
                timestamp="2026-12-14T08:45:00",
                mode="oral",
                cluster_id="cause-consequence",
                cluster_title="Cause, raison & conséquence",
                topic="Late train this morning",
                error_categories=["calque-fr", "particules"],
                take2_completed=False,
                mission_24h="電車の遅延のせいで少し遅れそうです",
                mission_done=False,
                note_filename="2026-12-14_084500_cause-consequence_oral.md",
            ),
        ]

    def list_entries(self) -> list[HistoryEntry]:
        return list(self._entries)

    def append_entry(self, entry: HistoryEntry) -> HistoryEntry:
        self._entries.append(entry)
        return entry

    def toggle_mission(self, entry_id: str, done: bool) -> HistoryEntry:
        for idx, entry in enumerate(self._entries):
            if entry.id == entry_id:
                updated = entry.model_copy(update={"mission_done": done})
                self._entries[idx] = updated
                return updated
        raise ResourceNotFoundError(f"Demo history entry not found: '{entry_id}'.")


@dataclass
class AppContainer:
    settings: AppSettings = field(default_factory=AppSettings)
    cluster_repo: ClusterRepositoryPort | None = None
    history_repo: HistoryRepositoryPort | None = None
    llm: CoachLLMPort | None = None
    transcriber: TranscriberPort | None = None
    vault_exporter: VaultExporterPort | None = None

    demo_llm: DemoCoachLLMAdapter = field(default_factory=DemoCoachLLMAdapter)
    demo_transcriber: DemoTranscriberAdapter = field(default_factory=DemoTranscriberAdapter)
    demo_vault: DemoVaultExporterAdapter = field(default_factory=DemoVaultExporterAdapter)
    demo_history_repo: InMemoryDemoHistoryRepository = field(
        default_factory=InMemoryDemoHistoryRepository
    )

    def __post_init__(self) -> None:
        if self.cluster_repo is None:
            self.cluster_repo = JsonClusterRepository(self.settings.clusters_path)
        if self.history_repo is None:
            self.history_repo = JsonHistoryRepository(self.settings.history_path)
        if self.llm is None:
            self.llm = GeminiCoachAdapter(self.settings)
        if self.transcriber is None:
            self.transcriber = FasterWhisperAdapter(self.settings)
        if self.vault_exporter is None:
            self.vault_exporter = ObsidianVaultAdapter(self.settings)

    def resolve_demo(self, header_value: str | None) -> bool:
        if self.settings.demo_mode:
            return True
        if header_value and header_value.strip().lower() in {"1", "true", "yes", "on"}:
            return True
        return False

    def get_llm(self, demo: bool) -> CoachLLMPort:
        assert self.llm is not None
        return self.demo_llm if demo else self.llm

    def get_transcriber(self, demo: bool) -> TranscriberPort:
        assert self.transcriber is not None
        return self.demo_transcriber if demo else self.transcriber

    def get_vault_exporter(self, demo: bool) -> VaultExporterPort:
        assert self.vault_exporter is not None
        return self.demo_vault if demo else self.vault_exporter

    def get_history_repo(self, demo: bool) -> HistoryRepositoryPort:
        assert self.history_repo is not None
        return self.demo_history_repo if demo else self.history_repo
