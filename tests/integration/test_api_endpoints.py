"""Integration tests for all FastAPI endpoints via TestClient (zero real network/Whisper)."""

from __future__ import annotations

import os
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

DEMO_HEADERS = {"X-Demo-Mode": "true"}


def test_root_and_clusters_return_200(client: TestClient) -> None:
    resp_root = client.get("/")
    assert resp_root.status_code == 200

    resp_clusters = client.get("/api/clusters")
    assert resp_clusters.status_code == 200
    clusters = resp_clusters.json()
    assert len(clusters) == 5
    assert clusters[0]["id"] == "supposition-ouidire"

    resp_cfg = client.get("/api/config/status")
    assert resp_cfg.status_code == 200
    assert resp_cfg.json()["whisper"]["loaded"] is False


def test_cluster_crud_endpoints(client: TestClient) -> None:
    # Create
    res = client.post(
        "/api/clusters",
        json={
            "id": "obligation-advice",
            "title": "Obligation & Advice",
            "level": "N4/N3",
            "forms": ["〜なければならない", "〜ほうがいい", "〜べきだ"],
            "decision_rule": "Rule obligation vs practical advice vs moral duty",
        },
    )
    assert res.status_code == 201
    assert res.json()["id"] == "obligation-advice"

    # Conflict on duplicate
    dup = client.post(
        "/api/clusters",
        json={
            "id": "obligation-advice",
            "title": "Duplicate",
            "level": "N4",
            "forms": ["〜べきだ"],
            "decision_rule": "Duplicate test",
        },
    )
    assert dup.status_code == 409

    # Update
    upd = client.put(
        "/api/clusters/obligation-advice",
        json={
            "id": "obligation-advice",
            "title": "Obligation & Strong Advice",
            "level": "N3",
            "forms": ["〜なければならない", "〜ほうがいい", "〜べきだ"],
            "decision_rule": "Updated decision rule",
        },
    )
    assert upd.status_code == 200
    assert upd.json()["title"] == "Obligation & Strong Advice"

    # Delete
    deleted = client.delete("/api/clusters/obligation-advice")
    assert deleted.status_code == 204


def test_full_demo_oral_and_written_flows(client: TestClient) -> None:
    # 1. Demo Drill (EN)
    drill = client.post(
        "/api/drill/generate",
        json={"cluster_id": "supposition-ouidire", "mode": "oral", "lang": "en"},
        headers=DEMO_HEADERS,
    )
    assert drill.status_code == 200
    assert drill.headers["x-gemini-model-used"] == "demo-offline-coach"
    assert len(drill.json()["cards"]) == 6

    # 2. Demo Transcribe (no real Whisper loaded!)
    transcribe = client.post(
        "/api/transcribe",
        files={"audio": ("take1.webm", b"0" * 1024, "audio/webm")},
        headers=DEMO_HEADERS,
    )
    assert transcribe.status_code == 200
    assert transcribe.json()["transcript"]

    # 3. Demo Oral Feedback
    oral_fb = client.post(
        "/api/feedback",
        json={
            "cluster_id": "supposition-ouidire",
            "topic": "Weather",
            "transcript_take1": transcribe.json()["transcript"],
            "self_audit": "Not sure about そう vs らしい",
            "lang": "en",
        },
        headers=DEMO_HEADERS,
    )
    assert oral_fb.status_code == 200
    fb_json = oral_fb.json()
    assert 3 <= len(fb_json["take2_keywords"]) <= 4

    # 4. Demo Written Feedback
    written_fb = client.post(
        "/api/feedback/written",
        json={
            "cluster_id": "supposition-ouidire",
            "topic": "Meeting reschedule",
            "draft_take1": "本日の会議についてですが、時間がかかりそうです。",
            "self_audit": "Checking business register",
            "written_format": "business-email",
            "register_style": "business",
            "lang": "en",
        },
        headers=DEMO_HEADERS,
    )
    assert written_fb.status_code == 200
    assert written_fb.json()["register_notes"]

    # 5. Demo Save Session
    saved = client.post(
        "/api/session/save",
        json={
            "cluster_id": "supposition-ouidire",
            "mode": "written",
            "written_format": "business-email",
            "register_style": "business",
            "topic": "Meeting reschedule",
            "transcript_take1": "本日の会議について",
            "self_audit": "Keigo check",
            "feedback": written_fb.json(),
            "transcript_take2": "本日の打ち合わせの件ですが、早めに開始できればと思います。",
            "mission_24h": "早めに共有いたします",
            "lang": "en",
        },
        headers=DEMO_HEADERS,
    )
    assert saved.status_code == 200
    assert saved.json()["demo_mode"] is True
    assert "- [ ] Use « 早めに共有いたします » in a real conversation" in saved.json()["markdown_preview"]

    # 6. Demo Dashboard & Mission Toggle
    dash = client.get("/api/dashboard/summary", headers=DEMO_HEADERS)
    assert dash.status_code == 200
    missions = dash.json()["missions"]
    assert len(missions) >= 3

    target_id = missions[0]["id"]
    toggled = client.patch(
        f"/api/dashboard/missions/{target_id}",
        json={"done": True},
        headers=DEMO_HEADERS,
    )
    assert toggled.status_code == 200
    assert toggled.json()["mission_done"] is True


def test_real_obsidian_save_updates_clusters_and_history(
    client: TestClient,
    tmp_path: Path,
) -> None:
    vault = tmp_path / "vault"
    audio = tmp_path / "audio"
    vault.mkdir()
    audio.mkdir()

    env = {"OBSIDIAN_VAULT_DIR": str(vault), "OBSIDIAN_AUDIO_DIR": str(audio), "DEMO_MODE": "false"}
    with patch.dict(os.environ, env, clear=False):
        saved = client.post(
            "/api/session/save",
            json={
                "cluster_id": "but-changement",
                "mode": "written",
                "written_format": "mini-journal",
                "register_style": "polite",
                "topic": "Daily study",
                "transcript_take1": "毎日日本語を話すようにしています。",
                "self_audit": "Used ようにする",
                "feedback": {
                    "native_version": "毎日少しずつ日本語を話すようにしています。",
                    "error_categories": ["particules"],
                    "take2_keywords": ["毎日少しずつ", "話すようにしています"],
                    "suggested_mission": "毎日少しずつ話すようにしています",
                },
                "mission_24h": "毎日少しずつ話すようにしています",
                "lang": "fr",
            },
        )
    assert saved.status_code == 200
    data = saved.json()
    assert Path(data["note_path"]).exists()
    assert data["updated_cluster"]["sessions_count"] == 1

    dash = client.get("/api/dashboard/summary")
    assert dash.status_code == 200
    assert dash.json()["total_sessions"] == 1
    assert dash.json()["written_sessions"] == 1


def test_missing_config_returns_clear_400_errors(client: TestClient) -> None:
    with patch.dict(
        os.environ,
        {"GEMINI_API_KEY": "", "OBSIDIAN_VAULT_DIR": "", "OBSIDIAN_AUDIO_DIR": "", "DEMO_MODE": "false"},
        clear=False,
    ):
        r1 = client.post("/api/drill/generate", json={"cluster_id": "supposition-ouidire", "lang": "en"})
        assert r1.status_code == 400
        assert "GEMINI_API_KEY" in r1.json()["detail"]

        r2 = client.post(
            "/api/session/save",
            json={
                "cluster_id": "supposition-ouidire",
                "mode": "oral",
                "transcript_take1": "テスト",
                "feedback": {},
                "mission_24h": "テスト",
                "lang": "en",
            },
        )
        assert r2.status_code == 400
        assert "OBSIDIAN_VAULT_DIR" in r2.json()["detail"]
