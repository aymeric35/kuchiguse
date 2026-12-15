"""JSON file adapter for ClusterRepositoryPort preserving the strict 7-key clusters.json schema."""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any

from backend.domain.errors import ResourceConflictError, ResourceNotFoundError
from backend.domain.models import Cluster


class JsonClusterRepository:
    def __init__(self, clusters_path: Path) -> None:
        self._path = clusters_path
        self._lock = threading.Lock()

    def _read_raw(self) -> list[dict[str, Any]]:
        if not self._path.exists():
            raise FileNotFoundError(f"Clusters file not found: {self._path}")
        with self._path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        if not isinstance(data, list):
            raise ValueError("data/clusters.json must contain a JSON array.")
        return data

    def _write_atomic(self, clusters: list[Cluster]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        payload = [
            {
                "id": c.id,
                "title": c.title,
                "level": c.level,
                "forms": list(c.forms),
                "decision_rule": c.decision_rule,
                "sessions_count": c.sessions_count,
                "last_practiced": c.last_practiced,
            }
            for c in clusters
        ]
        tmp_path = self._path.with_suffix(".json.tmp")
        with tmp_path.open("w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        os.replace(tmp_path, self._path)

    def list_all(self) -> list[Cluster]:
        with self._lock:
            return [Cluster.model_validate(item) for item in self._read_raw()]

    def get_by_id(self, cluster_id: str) -> Cluster | None:
        for cluster in self.list_all():
            if cluster.id == cluster_id:
                return cluster
        return None

    def create(self, cluster: Cluster) -> Cluster:
        with self._lock:
            clusters = [Cluster.model_validate(item) for item in self._read_raw()]
            if any(c.id == cluster.id for c in clusters):
                raise ResourceConflictError(f"Cluster '{cluster.id}' already exists.")
            clusters.append(cluster)
            self._write_atomic(clusters)
            return cluster

    def update(self, cluster_id: str, cluster: Cluster) -> Cluster:
        with self._lock:
            clusters = [Cluster.model_validate(item) for item in self._read_raw()]
            idx = next((i for i, c in enumerate(clusters) if c.id == cluster_id), None)
            if idx is None:
                raise ResourceNotFoundError(f"Cluster not found: '{cluster_id}'.")

            # Prevent ID collision if renamed
            if cluster.id != cluster_id and any(c.id == cluster.id for c in clusters):
                raise ResourceConflictError(f"Cluster '{cluster.id}' already exists.")

            existing = clusters[idx]
            merged = cluster.model_copy(
                update={
                    "sessions_count": existing.sessions_count,
                    "last_practiced": existing.last_practiced,
                }
            )
            clusters[idx] = merged
            self._write_atomic(clusters)
            return merged

    def delete(self, cluster_id: str) -> None:
        with self._lock:
            clusters = [Cluster.model_validate(item) for item in self._read_raw()]
            new_clusters = [c for c in clusters if c.id != cluster_id]
            if len(new_clusters) == len(clusters):
                raise ResourceNotFoundError(f"Cluster not found: '{cluster_id}'.")
            self._write_atomic(new_clusters)

    def record_practice(self, cluster_id: str, practiced_date: str) -> Cluster:
        with self._lock:
            clusters = [Cluster.model_validate(item) for item in self._read_raw()]
            idx = next((i for i, c in enumerate(clusters) if c.id == cluster_id), None)
            if idx is None:
                raise ResourceNotFoundError(f"Cluster not found: '{cluster_id}'.")

            current = clusters[idx]
            updated = current.model_copy(
                update={
                    "sessions_count": current.sessions_count + 1,
                    "last_practiced": practiced_date,
                }
            )
            clusters[idx] = updated
            self._write_atomic(clusters)
            return updated
