"""Pure Markdown + YAML frontmatter renderer for Obsidian session notes (Oral & Written, EN/FR)."""

from __future__ import annotations

from typing import Any

import yaml

from backend.domain.models import SessionExportData, normalize_error_categories


def render_session_markdown(data: SessionExportData) -> str:
    """Generate an Obsidian-compatible Markdown note with PyYAML frontmatter."""
    is_en = data.lang == "en"
    is_written = data.mode == "written"

    take2_completed = bool(
        (data.take2_text and data.take2_text.strip()) or data.take2_audio_filename
    )
    error_categories = normalize_error_categories(list(data.feedback.error_categories))

    tags = ["japonais/output", f"japonais/output/{data.mode}"]
    frontmatter_data: dict[str, Any] = {
        "date": data.session_date,
        "type": "jp-output-session",
        "mode": data.mode,
        "cluster": data.cluster.id,
        "target_forms": list(data.cluster.forms),
        "error_categories": error_categories,
        "take2_completed": take2_completed,
        "tags": tags,
    }
    if is_written:
        if data.written_format:
            frontmatter_data["written_format"] = data.written_format
        if data.register_style:
            frontmatter_data["register"] = data.register_style

    yaml_block = yaml.safe_dump(
        frontmatter_data,
        allow_unicode=True,
        sort_keys=False,
        default_flow_style=False,
    ).strip()

    if is_en:
        mode_label = "Written" if is_written else "Spoken"
        labels = {
            "title": f"# Japanese Output ({mode_label}) — {data.session_date} · {data.cluster.title}",
            "cluster": "Cluster",
            "rule": "Decision rule",
            "format": "Format & Register",
            "topic": "## Today's Topic",
            "none": "_Not provided_",
            "take1": "## Draft 1" if is_written else "## Take 1 (90s)",
            "t1_text": "### Draft 1 Text" if is_written else "### Take 1 Transcript",
            "no_text": "_No content_",
            "audit": "## Self-Audit",
            "feedback": "## AI Feedback",
            "native": "### Natural Written Version" if is_written else "### Natural Spoken Version",
            "register_notes": "### Register & Style Notes",
            "na": "_Not available_",
            "errors": "### Structural Corrections",
            "no_errors": "_No major structural errors noted._",
            "missed": "### Missed Opportunities (Weekly Cluster)",
            "no_missed": "_No missed opportunities flagged._",
            "keywords": "### Blind Recall Keywords",
            "take2": "## Blind Rewrite 2" if is_written else "## Compressed Take 2 (60s)",
            "t2_text": "### Rewrite 2 Text" if is_written else "### Take 2 Transcript",
            "no_take2": (
                "_Rewrite 2 was not completed during this session._"
                if is_written
                else "_Take 2 was not completed during this session._"
            ),
            "mission": "## 24h Mission",
            "task_tpl": "- [ ] Use « {mission} » in a real conversation",
        }
    else:
        mode_label = "Écrit" if is_written else "Oral"
        labels = {
            "title": f"# Session Output Japonais ({mode_label}) — {data.session_date} · {data.cluster.title}",
            "cluster": "Cluster",
            "rule": "Règle de décision",
            "format": "Format & Registre",
            "topic": "## Sujet du jour",
            "none": "_Non renseigné_",
            "take1": "## Brouillon 1" if is_written else "## Prise 1 (90s)",
            "t1_text": "### Texte Brouillon 1" if is_written else "### Transcription Prise 1",
            "no_text": "_Aucun contenu_",
            "audit": "## Auto-audit",
            "feedback": "## Feedback IA",
            "native": "### Version naturelle (écrit)" if is_written else "### Version naturelle (oral)",
            "register_notes": "### Remarques de registre & style",
            "na": "_Non disponible_",
            "errors": "### Corrections de structure",
            "no_errors": "_Aucune erreur majeure relevée._",
            "missed": "### Opportunités manquées (cluster de la semaine)",
            "no_missed": "_Aucune opportunité manquée signalée._",
            "keywords": "### Mots-clés Prise 2",
            "take2": "## Réécriture 2 (aveugle)" if is_written else "## Prise 2 compressée (60s)",
            "t2_text": "### Texte Réécriture 2" if is_written else "### Transcription Prise 2",
            "no_take2": (
                "_Réécriture 2 non effectuée lors de cette session._"
                if is_written
                else "_Prise 2 non effectuée lors de cette session._"
            ),
            "mission": "## Mission 24h",
            "task_tpl": "- [ ] Placer « {mission} » dans une vraie conversation",
        }

    lines: list[str] = [
        "---",
        yaml_block,
        "---",
        "",
        labels["title"],
        "",
        f"> **{labels['cluster']} :** `{data.cluster.id}` ({data.cluster.level}) — {' / '.join(data.cluster.forms)}",
        f"> **{labels['rule']} :** {data.cluster.decision_rule}",
    ]

    if is_written and (data.written_format or data.register_style):
        fmt_parts = [p for p in (data.written_format, data.register_style) if p]
        lines.append(f"> **{labels['format']} :** {' · '.join(fmt_parts)}")

    lines.extend(
        [
            "",
            labels["topic"],
            "",
            data.topic.strip() or labels["none"],
            "",
            labels["take1"],
            "",
        ]
    )

    if data.take1_audio_filename:
        lines.extend([f"![[{data.take1_audio_filename}]]", ""])

    lines.extend(
        [
            labels["t1_text"],
            "",
            data.take1_text.strip() or labels["no_text"],
            "",
            labels["audit"],
            "",
            data.self_audit.strip() or labels["none"],
            "",
            labels["feedback"],
            "",
            labels["native"],
            "",
            data.feedback.native_version.strip() or labels["na"],
            "",
        ]
    )

    if data.feedback.register_notes and data.feedback.register_notes.strip():
        lines.extend(
            [
                labels["register_notes"],
                "",
                data.feedback.register_notes.strip(),
                "",
            ]
        )

    lines.extend([labels["errors"], ""])

    if data.feedback.structure_errors:
        for err in data.feedback.structure_errors:
            lines.append(f"- ~~{err.original.strip()}~~ → **{err.corrected.strip()}**")
            if err.reason.strip():
                lines.append(f"  - {err.reason.strip()}")
    else:
        lines.append(labels["no_errors"])

    lines.extend(["", labels["missed"], ""])
    cleaned_missed = [m.strip() for m in data.feedback.missed_opportunities if m.strip()]
    if cleaned_missed:
        for item in cleaned_missed:
            lines.append(f"- {item}")
    else:
        lines.append(labels["no_missed"])

    keywords = [kw.strip() for kw in data.feedback.take2_keywords if kw.strip()]
    if keywords:
        lines.extend(["", labels["keywords"], ""])
        lines.append(" · ".join(f"`{kw}`" for kw in keywords))

    lines.extend(["", labels["take2"], ""])
    if take2_completed:
        if data.take2_audio_filename:
            lines.extend([f"![[{data.take2_audio_filename}]]", ""])
        lines.extend(
            [
                labels["t2_text"],
                "",
                (data.take2_text or "").strip() or labels["no_text"],
            ]
        )
    else:
        lines.append(labels["no_take2"])

    clean_mission = (
        data.mission_24h.strip()
        or data.feedback.suggested_mission.strip()
        or "..."
    )
    lines.extend(
        [
            "",
            labels["mission"],
            "",
            labels["task_tpl"].format(mission=clean_mission),
            "",
        ]
    )

    return "\n".join(lines)
