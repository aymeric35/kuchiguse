"""Service de transcription locale via faster-whisper (lazy-loaded)."""

from __future__ import annotations

import logging
import os
import re
import tempfile
import threading
import time
import uuid
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

DEFAULT_WHISPER_MODEL = "kotoba-tech/kotoba-whisper-v2.0-faster"
TEMP_AUDIO_DIR = Path(tempfile.gettempdir()) / "japanese_output_audio"
TEMP_AUDIO_TTL_SECONDS = 24 * 60 * 60  # Nettoyage des fichiers temporaires > 24h

ALLOWED_EXTENSIONS = {".webm", ".ogg", ".opus", ".mp4", ".m4a", ".wav", ".mp3"}
MIME_TO_EXT = {
    "audio/webm": ".webm",
    "audio/ogg": ".ogg",
    "audio/opus": ".opus",
    "audio/mp4": ".m4a",
    "audio/x-m4a": ".m4a",
    "audio/mpeg": ".mp3",
    "audio/wav": ".wav",
    "audio/x-wav": ".wav",
}
SAFE_AUDIO_ID_RE = re.compile(r"^[a-f0-9]{32}$")


class WhisperServiceError(RuntimeError):
    """Erreur métier lors de la transcription ou gestion audio temporaire."""


class WhisperService:
    """Singleton lazy-loaded autour de faster-whisper.

    Le modèle n'est JAMAIS instancié à l'import ni au démarrage du serveur FastAPI :
    il est chargé uniquement au premier appel à `transcribe_audio`.
    """

    def __init__(self) -> None:
        self._model: Any = None
        self._loaded_model_name: str | None = None
        self._lock = threading.Lock()

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    def get_configured_model_name(self) -> str:
        return os.getenv("WHISPER_MODEL", DEFAULT_WHISPER_MODEL).strip() or DEFAULT_WHISPER_MODEL

    def _get_model(self) -> Any:
        model_name = self.get_configured_model_name()
        if self._model is not None and self._loaded_model_name == model_name:
            return self._model

        with self._lock:
            if self._model is not None and self._loaded_model_name == model_name:
                return self._model

            logger.info("Chargement lazy du modèle faster-whisper : %s", model_name)
            try:
                from faster_whisper import WhisperModel

                self._model = WhisperModel(
                    model_name,
                    device="cpu",
                    compute_type="int8",
                )
                self._loaded_model_name = model_name
            except Exception as exc:
                raise WhisperServiceError(
                    f"Impossible de charger le modèle Whisper « {model_name} » : {exc}"
                ) from exc

        return self._model

    def _ensure_temp_dir(self) -> Path:
        TEMP_AUDIO_DIR.mkdir(parents=True, exist_ok=True)
        return TEMP_AUDIO_DIR

    def _cleanup_stale_files(self) -> None:
        if not TEMP_AUDIO_DIR.exists():
            return
        now = time.time()
        for item in TEMP_AUDIO_DIR.iterdir():
            if not item.is_file():
                continue
            try:
                if now - item.stat().st_mtime > TEMP_AUDIO_TTL_SECONDS:
                    item.unlink(missing_ok=True)
            except OSError:
                continue

    def _resolve_extension(self, filename: str | None, content_type: str | None) -> str:
        if filename:
            ext = Path(filename).suffix.lower()
            if ext in ALLOWED_EXTENSIONS:
                return ext
        if content_type:
            base_mime = content_type.split(";", 1)[0].strip().lower()
            if base_mime in MIME_TO_EXT:
                return MIME_TO_EXT[base_mime]
        return ".webm"

    def save_temp_audio(
        self,
        audio_bytes: bytes,
        filename: str | None = None,
        content_type: str | None = None,
    ) -> tuple[str, Path]:
        if not audio_bytes or len(audio_bytes) < 256:
            raise WhisperServiceError(
                "Fichier audio vide ou trop court. Vérifiez votre microphone et réessayez."
            )

        self._ensure_temp_dir()
        self._cleanup_stale_files()

        temp_audio_id = uuid.uuid4().hex
        ext = self._resolve_extension(filename, content_type)
        dest_path = TEMP_AUDIO_DIR / f"{temp_audio_id}{ext}"
        dest_path.write_bytes(audio_bytes)
        return temp_audio_id, dest_path

    def get_temp_audio_path(self, temp_audio_id: str) -> Path | None:
        if not temp_audio_id or not SAFE_AUDIO_ID_RE.match(temp_audio_id):
            return None
        if not TEMP_AUDIO_DIR.exists():
            return None
        matches = list(TEMP_AUDIO_DIR.glob(f"{temp_audio_id}.*"))
        if not matches:
            return None
        return matches[0]

    def transcribe_audio(
        self,
        audio_bytes: bytes,
        filename: str | None = None,
        content_type: str | None = None,
    ) -> dict[str, str]:
        temp_audio_id, audio_path = self.save_temp_audio(
            audio_bytes=audio_bytes,
            filename=filename,
            content_type=content_type,
        )
        model = self._get_model()

        try:
            segments, _info = model.transcribe(
                str(audio_path),
                language="ja",
                vad_filter=True,
                condition_on_previous_text=False,
            )
            transcript = "".join(segment.text.strip() for segment in segments).strip()
        except Exception as exc:
            raise WhisperServiceError(
                f"Erreur lors de la transcription audio Whisper : {exc}"
            ) from exc

        return {
            "transcript": transcript,
            "temp_audio_id": temp_audio_id,
        }


whisper_service = WhisperService()
