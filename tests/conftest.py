"""Shared pytest fixtures using isolated temporary files (zero network, zero Whisper downloads)."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import create_app
from backend.api.container import AppContainer
from backend.config import PROJECT_ROOT, AppSettings


@pytest.fixture()
def isolated_settings(tmp_path: Path) -> AppSettings:
    clusters_file = tmp_path / "clusters.json"
    shutil.copy2(PROJECT_ROOT / "data" / "clusters.json", clusters_file)
    history_file = tmp_path / "history.json"
    return AppSettings(
        clusters_path=clusters_file,
        history_path=history_file,
        frontend_dist_dir=tmp_path / "dist",
    )


@pytest.fixture()
def test_container(isolated_settings: AppSettings) -> AppContainer:
    return AppContainer(settings=isolated_settings)


@pytest.fixture()
def client(test_container: AppContainer) -> TestClient:
    app = create_app(container=test_container)
    return TestClient(app)
