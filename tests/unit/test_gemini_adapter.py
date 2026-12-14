"""Unit tests for GeminiCoachAdapter (100% mocked, zero real network calls)."""

from __future__ import annotations

import os
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from backend.adapters.gemini_adapter import GeminiCoachAdapter
from backend.config import AppSettings
from backend.domain.errors import ConfigurationError, UpstreamServiceError
from backend.domain.models import Cluster, DrillCard, DrillResult, FeedbackResult


def _cluster() -> Cluster:
    return Cluster(
        id="supposition-ouidire",
        title="Supposition & ouï-dire",
        level="N4/N3",
        forms=["〜そう", "〜みたい", "〜らしい", "〜ようだ"],
        decision_rule="Apparence directe (そう) / ouï-dire (らしい)",
    )


def _fake_drill() -> DrillResult:
    return DrillResult(
        cards=[
            DrillCard(
                context_fr="Dark clouds",
                target_form="〜そう",
                natural_jp="雨が降りそう。",
                explanation_fr="Direct sight.",
            )
        ]
        * 6
    )


def test_missing_api_key_raises_config_error() -> None:
    adapter = GeminiCoachAdapter(AppSettings())
    with patch.dict(os.environ, {"GEMINI_API_KEY": ""}, clear=False):
        with pytest.raises(ConfigurationError, match="GEMINI_API_KEY"):
            adapter.generate_drill(cluster=_cluster(), lang="en")
        with pytest.raises(ConfigurationError, match="GEMINI_API_KEY"):
            adapter.generate_drill(cluster=_cluster(), lang="fr")


def test_automatic_fallback_on_503_and_429() -> None:
    adapter = GeminiCoachAdapter(AppSettings())
    called: list[str] = []

    def fake_gen(*, model, contents, config):
        called.append(model)
        if model == "gemini-4-hydrogen":
            raise RuntimeError("503 UNAVAILABLE: high demand")
        if model == "gemini-3.8-flash":
            raise RuntimeError("429 RESOURCE_EXHAUSTED")
        return SimpleNamespace(parsed=_fake_drill(), text=None)

    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = fake_gen

    env = {
        "GEMINI_API_KEY": "fake-key",
        "GEMINI_MODEL": "gemini-4-hydrogen",
        "GEMINI_FALLBACK_MODELS": "gemini-3.8-flash,gemini-3.6-flash",
    }
    with patch.dict(os.environ, env, clear=False):
        with patch("backend.adapters.gemini_adapter.genai.Client", return_value=mock_client):
            drill, model_used = adapter.generate_drill(cluster=_cluster(), lang="en")

    assert model_used == "gemini-3.6-flash"
    assert called == ["gemini-4-hydrogen", "gemini-3.8-flash", "gemini-3.6-flash"]
    assert len(drill.cards) == 6


def test_auth_error_401_fails_fast_without_fallback() -> None:
    adapter = GeminiCoachAdapter(AppSettings())
    called: list[str] = []

    def fake_gen(*, model, contents, config):
        called.append(model)
        raise RuntimeError("401 API_KEY_INVALID")

    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = fake_gen

    with patch.dict(os.environ, {"GEMINI_API_KEY": "bad-key", "GEMINI_MODEL": "gemini-4-hydrogen"}, clear=False):
        with patch("backend.adapters.gemini_adapter.genai.Client", return_value=mock_client):
            with pytest.raises(UpstreamServiceError, match="Invalid"):
                adapter.generate_drill(cluster=_cluster(), lang="en")
    assert called == ["gemini-4-hydrogen"]


def test_written_feedback_passes_format_register_and_language() -> None:
    adapter = GeminiCoachAdapter(AppSettings())
    captured = {}

    def fake_gen(*, model, contents, config):
        captured["system"] = config.system_instruction
        captured["contents"] = contents
        return SimpleNamespace(
            parsed=FeedbackResult(
                native_version="お疲れ様です。",
                take2_keywords=["a", "b", "c", "d", "e"],
                register_notes="Good keigo.",
            ),
            text=None,
        )

    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = fake_gen

    with patch.dict(os.environ, {"GEMINI_API_KEY": "fake-key"}, clear=False):
        with patch("backend.adapters.gemini_adapter.genai.Client", return_value=mock_client):
            fb, _ = adapter.generate_written_feedback(
                cluster=_cluster(),
                topic="Meeting",
                draft_take1="会議について",
                self_audit="",
                written_format="business-email",
                register_style="business",
                lang="en",
            )

    assert "WRITTEN Japanese coach" in captured["system"]
    assert "business-email" in captured["contents"] or "business" in captured["contents"].lower()
    assert len(fb.take2_keywords) == 4  # Capped strictly at 4
