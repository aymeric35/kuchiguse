"""Service d'export Obsidian (audios + notes Markdown/YAML) et gestion de clusters.json."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

ALLOWED_ERROR_CATEGORIES = {
    "particules",
    "conjugaison",
    "choix-nuance",
    "calque-fr",
    "registre",
    "vocabulaire",
}

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CLUSTERS_PATH = PROJECT_ROOT / "data" / "clusters.json"


class ObsidianConfigError(RuntimeError):
    """Erreur de configuration des chemins Obsidian dans .env."""


class ObsidianExportError(RuntimeError):
    """Erreur d'écriture lors de l'export Obsidian."""


def load_clusters(clusters_path: Path = DEFAULT_CLUSTERS_PATH) -> list[dict[str, Any]]:
    if not clusters_path.exists():
        raise FileNotFoundError(f"Fichier introuvable : {clusters_path}")
    with clusters_path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, list):
        raise ValueError("data/clusters.json doit contenir un tableau JSON.")
    return data


def get_sorted_clusters(clusters_path: Path = DEFAULT_CLUSTERS_PATH) -> list[dict[str, Any]]:
    """Retourne les clusters triés par sessions_count croissant puis last_practiced (null en premier)."""
    clusters = load_clusters(clusters_path)
    return sorted(
        clusters,
        key=lambda c: (
            int(c.get("sessions_count", 0)),
            c.get("last_practiced") is not None,
            str(c.get("last_practiced") or ""),
        ),
    )


def find_cluster_by_id(
    cluster_id: str,
    clusters_path: Path = DEFAULT_CLUSTERS_PATH,
) -> dict[str, Any] | None:
    for cluster in load_clusters(clusters_path):
        if cluster.get("id") == cluster_id:
            return cluster
    return None


def update_cluster_stats(
    cluster_id: str,
    practiced_date: str,
    clusters_path: Path = DEFAULT_CLUSTERS_PATH,
) -> dict[str, Any]:
    clusters = load_clusters(clusters_path)
    updated_cluster: dict[str, Any] | None = None

    for cluster in clusters:
        if cluster.get("id") == cluster_id:
            cluster["sessions_count"] = int(cluster.get("sessions_count", 0)) + 1
            cluster["last_practiced"] = practiced_date
            updated_cluster = cluster
            break

    if updated_cluster is None:
        raise ValueError(f"Cluster introuvable : {cluster_id}")

    tmp_path = clusters_path.with_suffix(".json.tmp")
    with tmp_path.open("w", encoding="utf-8") as fh:
        json.dump(clusters, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    os.replace(tmp_path, clusters_path)
    return updated_cluster


def _validate_obsidian_dir(env_var: str, lang: str = "fr") -> Path:
    is_en = str(lang or "").strip().lower().startswith("en")
    raw_value = os.getenv(env_var, "").strip()
    if not raw_value:
        raise ObsidianConfigError(
            f"{env_var} is not configured in your .env file. Set the path to your Obsidian vault (see .env.example)."
            if is_en
            else f"La variable {env_var} n'est pas configurée dans votre fichier .env. Définissez le chemin vers votre coffre Obsidian (voir .env.example)."
        )
    if "TON_USER" in raw_value or "YOUR_USER" in raw_value:
        raise ObsidianConfigError(
            f"{env_var} still contains the example placeholder path ({raw_value}). Replace it with your real Obsidian vault path in .env."
            if is_en
            else f"La variable {env_var} contient encore le chemin d'exemple ({raw_value}). Remplacez-la par le chemin réel de votre coffre Obsidian dans .env."
        )

    target = Path(raw_value).expanduser()
    if target.exists():
        if not target.is_dir():
            raise ObsidianConfigError(
                f"{env_var} ({target}) exists but is not a directory."
                if is_en
                else f"Le chemin {env_var} ({target}) existe mais n'est pas un dossier."
            )
    else:
        if not target.parent.exists():
            raise ObsidianConfigError(
                f"{env_var} does not exist and its parent folder cannot be found: {target}. Check that your Obsidian vault is mounted/accessible and fix .env."
                if is_en
                else f"Le dossier {env_var} n'existe pas et son dossier parent est introuvable : {target}. Vérifiez que votre coffre Obsidian est bien monté/accessible et corrigez .env."
            )
        try:
            target.mkdir(parents=False, exist_ok=True)
        except OSError as exc:
            raise ObsidianConfigError(
                f"Cannot create {env_var} ({target}): {exc}"
                if is_en
                else f"Impossible de créer le dossier {env_var} ({target}) : {exc}"
            ) from exc

    if not os.access(target, os.W_OK):
        raise ObsidianConfigError(
            f"{env_var} ({target}) is not writable."
            if is_en
            else f"Le dossier {env_var} ({target}) n'est pas accessible en écriture."
        )

    return target


def get_obsidian_config_status() -> dict[str, Any]:
    """Vérifie sans rien créer l'état des variables Obsidian pour l'UI."""
    issues_fr: list[str] = []
    issues_en: list[str] = []
    for var in ("OBSIDIAN_VAULT_DIR", "OBSIDIAN_AUDIO_DIR"):
        raw = os.getenv(var, "").strip()
        if not raw:
            issues_fr.append(f"{var} non configuré dans .env")
            issues_en.append(f"{var} is not configured in .env")
        elif "TON_USER" in raw or "YOUR_USER" in raw:
            issues_fr.append(f"{var} contient encore le chemin d'exemple")
            issues_en.append(f"{var} still uses the example placeholder path")
        else:
            path = Path(raw).expanduser()
            if not path.exists() and not path.parent.exists():
                issues_fr.append(f"{var} introuvable ({raw})")
                issues_en.append(f"{var} not found ({raw})")
    return {
        "configured": len(issues_fr) == 0,
        "issues": issues_fr,
        "issues_en": issues_en,
        "ffmpeg_available": shutil.which("ffmpeg") is not None,
    }


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", value.strip()).strip("-")
    return slug or "session"


def export_audio_file(
    source_path: Path,
    audio_dir: Path,
    base_stem: str,
) -> tuple[str, bool]:
    """Convertit l'audio en .mp3 via ffmpeg si disponible, sinon copie le fichier brut en fallback.

    Retourne (nom_fichier_final, ffmpeg_utilise).
    """
    if not source_path.exists():
        raise ObsidianExportError(
            f"Fichier audio temporaire introuvable ({source_path.name}). "
            f"Veuillez ré-enregistrer ou sauvegarder sans audio."
        )

    ffmpeg_bin = shutil.which("ffmpeg")
    if ffmpeg_bin:
        mp3_filename = f"{base_stem}.mp3"
        mp3_dest = audio_dir / mp3_filename
        try:
            result = subprocess.run(
                [
                    ffmpeg_bin,
                    "-y",
                    "-i",
                    str(source_path),
                    "-vn",
                    "-acodec",
                    "libmp3lame",
                    "-q:a",
                    "4",
                    str(mp3_dest),
                ],
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            )
            if result.returncode == 0 and mp3_dest.exists() and mp3_dest.stat().st_size > 0:
                return mp3_filename, True
            mp3_dest.unlink(missing_ok=True)
        except (OSError, subprocess.SubprocessError):
            mp3_dest.unlink(missing_ok=True)

    # Fallback propre : conserver l'extension brute (.webm, .ogg, etc.) sans planter
    raw_ext = source_path.suffix.lower() or ".webm"
    raw_filename = f"{base_stem}{raw_ext}"
    raw_dest = audio_dir / raw_filename
    try:
        shutil.copy2(source_path, raw_dest)
    except OSError as exc:
        raise ObsidianExportError(
            f"Impossible de copier le fichier audio vers {audio_dir} : {exc}"
        ) from exc
    return raw_filename, False


def _normalize_error_categories(categories: list[str] | None) -> list[str]:
    if not categories:
        return []
    seen: set[str] = set()
    normalized: list[str] = []
    for cat in categories:
        cleaned = str(cat).strip().lower()
        if cleaned in ALLOWED_ERROR_CATEGORIES and cleaned not in seen:
            seen.add(cleaned)
            normalized.append(cleaned)
    return normalized


def render_session_markdown(
    *,
    session_date: str,
    cluster: dict[str, Any],
    topic: str,
    transcript_take1: str,
    self_audit: str,
    feedback: dict[str, Any],
    mission_24h: str,
    take1_audio_filename: str | None = None,
    take2_audio_filename: str | None = None,
    transcript_take2: str | None = None,
    lang: str = "fr",
) -> str:
    """Génère le contenu Markdown complet avec frontmatter YAML via PyYAML."""
    is_en = str(lang or "").strip().lower().startswith("en")
    take2_completed = bool(
        (transcript_take2 and transcript_take2.strip()) or take2_audio_filename
    )
    error_categories = _normalize_error_categories(feedback.get("error_categories"))

    frontmatter_data: dict[str, Any] = {
        "date": session_date,
        "type": "jp-output-session",
        "cluster": cluster["id"],
        "target_forms": list(cluster.get("forms", [])),
        "error_categories": error_categories,
        "take2_completed": take2_completed,
        "tags": ["japonais/output"],
    }

    yaml_block = yaml.safe_dump(
        frontmatter_data,
        allow_unicode=True,
        sort_keys=False,
        default_flow_style=False,
    ).strip()

    labels = (
        {
            "title": f"# Japanese Output Session — {session_date} · {cluster.get('title', cluster['id'])}",
            "cluster": "Cluster",
            "rule": "Decision rule",
            "topic": "## Today's Topic",
            "none": "_Not provided_",
            "take1": "## Take 1 (90s)",
            "t1_trans": "### Take 1 Transcript",
            "no_trans": "_No transcript_",
            "audit": "## Self-Audit",
            "feedback": "## AI Feedback",
            "native": "### Natural Spoken Version",
            "na": "_Not available_",
            "errors": "### Structural Corrections",
            "no_errors": "_No major structural errors noted._",
            "missed": "### Missed Opportunities (Weekly Cluster)",
            "no_missed": "_No missed opportunities flagged._",
            "keywords": "### Take 2 Keywords",
            "take2": "## Compressed Take 2 (60s)",
            "t2_trans": "### Take 2 Transcript",
            "no_take2": "_Take 2 was not completed during this session._",
            "mission": "## 24h Mission",
            "task_tpl": "- [ ] Use « {mission} » in a real conversation",
        }
        if is_en
        else {
            "title": f"# Session Output Japonais — {session_date} · {cluster.get('title', cluster['id'])}",
            "cluster": "Cluster",
            "rule": "Règle de décision",
            "topic": "## Sujet du jour",
            "none": "_Non renseigné_",
            "take1": "## Prise 1 (90s)",
            "t1_trans": "### Transcription Prise 1",
            "no_trans": "_Aucune transcription_",
            "audit": "## Auto-audit",
            "feedback": "## Feedback IA",
            "native": "### Version naturelle (oral)",
            "na": "_Non disponible_",
            "errors": "### Corrections de structure",
            "no_errors": "_Aucune erreur majeure relevée._",
            "missed": "### Opportunités manquées (cluster de la semaine)",
            "no_missed": "_Aucune opportunité manquée signalée._",
            "keywords": "### Mots-clés Prise 2",
            "take2": "## Prise 2 compressée (60s)",
            "t2_trans": "### Transcription Prise 2",
            "no_take2": "_Prise 2 non effectuée lors de cette session._",
            "mission": "## Mission 24h",
            "task_tpl": "- [ ] Placer « {mission} » dans une vraie conversation",
        }
    )

    lines: list[str] = [
        "---",
        yaml_block,
        "---",
        "",
        labels["title"],
        "",
        f"> **{labels['cluster']} :** `{cluster['id']}` ({cluster.get('level', '')}) — {' / '.join(cluster.get('forms', []))}",
        f"> **{labels['rule']} :** {cluster.get('decision_rule', '')}",
        "",
        labels["topic"],
        "",
        topic.strip() or labels["none"],
        "",
        labels["take1"],
        "",
    ]

    if take1_audio_filename:
        lines.extend([f"![[{take1_audio_filename}]]", ""])

    lines.extend(
        [
            labels["t1_trans"],
            "",
            transcript_take1.strip() or labels["no_trans"],
            "",
            labels["audit"],
            "",
            self_audit.strip() or labels["none"],
            "",
            labels["feedback"],
            "",
            labels["native"],
            "",
            str(feedback.get("native_version", "")).strip() or labels["na"],
            "",
            labels["errors"],
            "",
        ]
    )

    structure_errors = feedback.get("structure_errors") or []
    if structure_errors:
        for err in structure_errors:
            original = str(err.get("original", "")).strip()
            corrected = str(err.get("corrected", "")).strip()
            reason = str(err.get("reason", "")).strip()
            lines.append(f"- ~~{original}~~ → **{corrected}**")
            if reason:
                lines.append(f"  - {reason}")
    else:
        lines.append(labels["no_errors"])

    lines.extend(["", labels["missed"], ""])
    missed = feedback.get("missed_opportunities")
    if isinstance(missed, list):
        cleaned_missed = [str(item).strip() for item in missed if str(item).strip()]
        if cleaned_missed:
            for item in cleaned_missed:
                lines.append(f"- {item}")
        else:
            lines.append(labels["no_missed"])
    elif isinstance(missed, str) and missed.strip():
        lines.append(missed.strip())
    else:
        lines.append(labels["no_missed"])

    keywords = [
        str(kw).strip()
        for kw in (feedback.get("take2_keywords") or [])
        if str(kw).strip()
    ]
    if keywords:
        lines.extend(["", labels["keywords"], ""])
        lines.append(" · ".join(f"`{kw}`" for kw in keywords))

    lines.extend(["", labels["take2"], ""])
    if take2_completed:
        if take2_audio_filename:
            lines.extend([f"![[{take2_audio_filename}]]", ""])
        lines.extend(
            [
                labels["t2_trans"],
                "",
                (transcript_take2 or "").strip() or labels["no_trans"],
            ]
        )
    else:
        lines.append(labels["no_take2"])

    clean_mission = mission_24h.strip() or str(feedback.get("suggested_mission", "")).strip() or "..."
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


def save_session_to_obsidian(
    *,
    cluster_id: str,
    topic: str,
    transcript_take1: str,
    self_audit: str,
    feedback: dict[str, Any],
    mission_24h: str,
    take1_temp_audio_path: Path | None = None,
    take2_temp_audio_path: Path | None = None,
    transcript_take2: str | None = None,
    clusters_path: Path = DEFAULT_CLUSTERS_PATH,
    now: datetime | None = None,
    lang: str = "fr",
) -> dict[str, Any]:
    """Exporte les audios et la note dans Obsidian, puis met à jour data/clusters.json."""
    cluster = find_cluster_by_id(cluster_id, clusters_path=clusters_path)
    if cluster is None:
        raise ValueError(f"Cluster introuvable : {cluster_id}")

    vault_dir = _validate_obsidian_dir("OBSIDIAN_VAULT_DIR", lang=lang)
    audio_dir = _validate_obsidian_dir("OBSIDIAN_AUDIO_DIR", lang=lang)

    current_time = now or datetime.now()
    session_date = current_time.strftime("%Y-%m-%d")
    timestamp_prefix = current_time.strftime("%Y-%m-%d_%H%M%S")
    cluster_slug = _slugify(cluster_id)

    audio_files: list[str] = []
    take1_audio_filename: str | None = None
    take2_audio_filename: str | None = None
    ffmpeg_used = False

    if take1_temp_audio_path is not None:
        take1_audio_filename, used = export_audio_file(
            source_path=take1_temp_audio_path,
            audio_dir=audio_dir,
            base_stem=f"{timestamp_prefix}_{cluster_slug}_prise1",
        )
        audio_files.append(take1_audio_filename)
        ffmpeg_used = ffmpeg_used or used

    if take2_temp_audio_path is not None:
        take2_audio_filename, used = export_audio_file(
            source_path=take2_temp_audio_path,
            audio_dir=audio_dir,
            base_stem=f"{timestamp_prefix}_{cluster_slug}_prise2",
        )
        audio_files.append(take2_audio_filename)
        ffmpeg_used = ffmpeg_used or used

    markdown_content = render_session_markdown(
        session_date=session_date,
        cluster=cluster,
        topic=topic,
        transcript_take1=transcript_take1,
        self_audit=self_audit,
        feedback=feedback,
        mission_24h=mission_24h,
        take1_audio_filename=take1_audio_filename,
        take2_audio_filename=take2_audio_filename,
        transcript_take2=transcript_take2,
        lang=lang,
    )

    note_filename = f"{timestamp_prefix}_{cluster_slug}.md"
    note_path = vault_dir / note_filename
    try:
        note_path.write_text(markdown_content, encoding="utf-8")
    except OSError as exc:
        raise ObsidianExportError(
            f"Impossible d'écrire la note Markdown dans {note_path} : {exc}"
        ) from exc

    updated_cluster = update_cluster_stats(
        cluster_id=cluster_id,
        practiced_date=session_date,
        clusters_path=clusters_path,
    )

    return {
        "note_path": str(note_path),
        "note_filename": note_filename,
        "audio_files": audio_files,
        "ffmpeg_used": ffmpeg_used,
        "updated_cluster": updated_cluster,
    }
