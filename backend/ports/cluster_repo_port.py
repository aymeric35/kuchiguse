"""Port interface for grammar cluster persistence."""

from __future__ import annotations

from typing import Protocol

from backend.domain.models import Cluster


class ClusterRepositoryPort(Protocol):
    def list_all(self) -> list[Cluster]: ...

    def get_by_id(self, cluster_id: str) -> Cluster | None: ...

    def create(self, cluster: Cluster) -> Cluster: ...

    def update(self, cluster_id: str, cluster: Cluster) -> Cluster: ...

    def delete(self, cluster_id: str) -> None: ...

    def record_practice(self, cluster_id: str, practiced_date: str) -> Cluster: ...
