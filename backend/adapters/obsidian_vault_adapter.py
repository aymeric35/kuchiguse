"""Obsidian vault exporter adapter (ffmpeg -> .mp3 with raw fallback + Markdown/YAML notes)."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any

from backend.config import AppSettings
from backend.domain.errors import ConfigurationError, ExportError
from backend.domain.markdown_renderer import render_session_markdown
from backend.domain.models import LangCode, SessionExportData


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", value.strip()).strip("-")
    return slug or "session"


class ObsidianVaultAdapter:
    def __init__(self, settings: AppSettings) -> None:
        self._settings = settings

    def _validate_dir(self, env_var: str, raw_value: str, lang: LangCode) -> Path:
        is_en = lang == "en"
        if not raw_value:
            raise ConfigurationError(
                f"{env_var} is not configured in your .env file. Set the path to your Obsidian vault (see .env.example)."
                if is_en
                else f"La variable {env_var} n'est pas configurée dans votre fichier .env. Définissez le chemin vers votre coffre Obsidian (voir .env.example)."
            )
        if "TON_USER" in raw_value or "YOUR_USER" in raw_value:
            raise ConfigurationError(
                f"{env_var} still contains the example placeholder path ({raw_value}). Replace it with your real Obsidian vault path in .env."
                if is_en
                else f"La variable {env_var} contient encore le chemin d'exemple ({raw_value}). Remplacez-la par le chemin réel de votre coffre Obsidian dans .env."
            )

        target = Path(raw_value).expanduser()
        if target.exists():
            if not target.is_dir():
                raise ConfigurationError(
                    f"{env_var} ({target}) exists but is not a directory."
                    if is_en
                    else f"Le chemin {env_var} ({target}) existe mais n'est pas un dossier."
                )
        else:
            if not target.parent.exists():
                raise ConfigurationError(
                    f"{env_var} does not exist and its parent folder cannot be found: {target}."
                    if is_en
                    else f"Le dossier {env_var} n'existe pas et son dossier parent est introuvable : {target}."
                )
            try:
                target.mkdir(parents=False, exist_ok=True)
            except OSError as exc:
                raise ConfigurationError(
                    f"Cannot create {env_var} ({target}): {exc}"
                    if is_en
                    else f"Impossible de créer le dossier {env_var} ({target}) : {exc}"
                ) from exc

        if not os.access(target, os.W_OK):
            raise ConfigurationError(
                f"{env_var} ({target}) is not writable."
                if is_en
                else f"Le dossier {env_var} ({target}) n'est pas accessible en écriture."
            )
        return target

    def get_config_status(self) -> dict[str, Any]:
        issues_fr: list[str] = []
        issues_en: list[str] = []
        pairs = [
            ("OBSIDIAN_VAULT_DIR", self._settings.obsidian_vault_dir),
            ("OBSIDIAN_AUDIO_DIR", self._settings.obsidian_audio_dir),
        ]
        for var, raw in pairs:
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

    def _export_audio_file(
        self,
        source_path: Path,
        audio_dir: Path,
        base_stem: str,
    ) -> tuple[str, bool]:
        if not source_path.exists():
            raise ExportError(f"Temporary audio file not found ({source_path.name}).")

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

        raw_ext = source_path.suffix.lower() or ".webm"
        raw_filename = f"{base_stem}{raw_ext}"
        raw_dest = audio_dir / raw_filename
        try:
            shutil.copy2(source_path, raw_dest)
        except OSError as exc:
            raise ExportError(f"Unable to copy audio file to {audio_dir}: {exc}") from exc
        return raw_filename, False

    def export_session(
        self,
        *,
        data: SessionExportData,
        take1_temp_audio_path: Path | None = None,
        take2_temp_audio_path: Path | None = None,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        vault_dir = self._validate_dir(
            "OBSIDIAN_VAULT_DIR", self._settings.obsidian_vault_dir, data.lang
        )
        audio_dir = self._validate_dir(
            "OBSIDIAN_AUDIO_DIR", self._settings.obsidian_audio_dir, data.lang
        )

        current_time = now or datetime.now()
        timestamp_prefix = current_time.strftime("%Y-%m-%d_%H%M%S")
        cluster_slug = _slugify(data.cluster.id)

        audio_files: list[str] = []
        take1_audio_filename: str | None = None
        take2_audio_filename: str | None = None
        ffmpeg_used = False

        if take1_temp_audio_path is not None:
            take1_audio_filename, used = self._export_audio_file(
                source_path=take1_temp_audio_path,
                audio_dir=audio_dir,
                base_stem=f"{timestamp_prefix}_{cluster_slug}_prise1",
            )
            audio_files.append(take1_audio_filename)
            ffmpeg_used = ffmpeg_used or used

        if take2_temp_audio_path is not None:
            take2_audio_filename, used = self._export_audio_file(
                source_path=take2_temp_audio_path,
                audio_dir=audio_dir,
                base_stem=f"{timestamp_prefix}_{cluster_slug}_prise2",
            )
            audio_files.append(take2_audio_filename)
            ffmpeg_used = ffmpeg_used or used

        final_data = data.model_copy(
            update={
                "take1_audio_filename": take1_audio_filename,
                "take2_audio_filename": take2_audio_filename,
            }
        )
        markdown_content = render_session_markdown(final_data)

        mode_suffix = "written" if data.mode == "written" else "oral"
        note_filename = f"{timestamp_prefix}_{cluster_slug}_{mode_suffix}.md"
        note_path = vault_dir / note_filename
        try:
            note_path.write_text(markdown_content, encoding="utf-8")
        except OSError as exc:
            raise ExportError(f"Failed to write Markdown note to {note_path}: {exc}") from exc

        return {
            "note_path": str(note_path),
            "note_filename": note_filename,
            "audio_files": audio_files,
            "ffmpeg_used": ffmpeg_used,
            "markdown_preview": markdown_content,
            "demo_mode": False,
        }
