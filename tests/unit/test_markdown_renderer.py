"""Unit tests for Obsidian Markdown + YAML rendering (Oral & Written, EN & FR)."""

from __future__ import annotations

import yaml

from backend.domain.markdown_renderer import render_session_markdown
from backend.domain.models import Cluster, FeedbackResult, SessionExportData, StructureError


def _sample_cluster() -> Cluster:
    return Cluster(
        id="supposition-ouidire",
        title="Supposition & ouï-dire",
        level="N4/N3",
        forms=["〜そう", "〜みたい", "〜らしい", "〜ようだ"],
        decision_rule="Apparence directe (そう) / constat familier (みたい) / ouï-dire (らしい) / déduction posée (ようだ)",
    )


def _sample_feedback() -> FeedbackResult:
    return FeedbackResult(
        structure_errors=[
            StructureError(
                original="雨が降るらしいと思います",
                corrected="雨が降りそうだなと思う",
                reason="Direct visual cue -> そう.",
            )
        ],
        native_version="もうすぐ雨が降りそうだから傘を持っていこう。",
        missed_opportunities=["Use 〜みたい for casual observations."],
        take2_keywords=["雨が降りそう", "傘を持っていこう"],
        error_categories=["choix-nuance", "particules"],
        suggested_mission="もうすぐ雨が降りそうだから傘を持っていく",
        register_notes="Consistent polite endings.",
    )


def test_render_oral_markdown_fr() -> None:
    md = render_session_markdown(
        SessionExportData(
            session_date="2026-12-14",
            mode="oral",
            cluster=_sample_cluster(),
            topic="La météo",
            take1_text="雨が降るらしいと思います。",
            self_audit="Hésitation sur そう.",
            feedback=_sample_feedback(),
            take2_text="もうすぐ雨が降りそう。",
            mission_24h="もうすぐ雨が降りそうだから傘を持っていく",
            take1_audio_filename="2026-12-14_100000_supposition-ouidire_prise1.mp3",
            take2_audio_filename="2026-12-14_100000_supposition-ouidire_prise2.mp3",
            lang="fr",
        )
    )
    assert md.startswith("---\n")
    _, fm_raw, body = md.split("---\n", 2)
    fm = yaml.safe_load(fm_raw)
    assert fm["date"] == "2026-12-14"
    assert fm["type"] == "jp-output-session"
    assert fm["mode"] == "oral"
    assert fm["cluster"] == "supposition-ouidire"
    assert fm["target_forms"] == ["〜そう", "〜みたい", "〜らしい", "〜ようだ"]
    assert fm["error_categories"] == ["choix-nuance", "particules"]
    assert fm["take2_completed"] is True
    assert "japonais/output" in fm["tags"]
    assert "![[2026-12-14_100000_supposition-ouidire_prise1.mp3]]" in body
    assert "![[2026-12-14_100000_supposition-ouidire_prise2.mp3]]" in body
    assert "- [ ] Placer « もうすぐ雨が降りそうだから傘を持っていく » dans une vraie conversation" in body


def test_render_written_markdown_en() -> None:
    md = render_session_markdown(
        SessionExportData(
            session_date="2026-12-14",
            mode="written",
            written_format="business-email",
            register_style="business",
            cluster=_sample_cluster(),
            topic="Rescheduling a meeting",
            take1_text="打ち合わせの件です。",
            self_audit="Not sure about keigo.",
            feedback=_sample_feedback(),
            take2_text="本日の打ち合わせの件ですが、早めに開始できればと思います。",
            mission_24h="早めに開始できればと思います",
            lang="en",
        )
    )
    _, fm_raw, body = md.split("---\n", 2)
    fm = yaml.safe_load(fm_raw)
    assert fm["mode"] == "written"
    assert fm["written_format"] == "business-email"
    assert fm["register"] == "business"
    assert "japonais/output/written" in fm["tags"]
    assert "### Register & Style Notes" in body
    assert "## Blind Rewrite 2" in body
    assert "- [ ] Use « 早めに開始できればと思います » in a real conversation" in body
