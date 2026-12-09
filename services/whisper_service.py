"""Service de transcription locale via faster-whisper (lazy-loaded)."""

from __future__ import annotations

import io
import logging
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import uuid
from pathlib import Path
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)

DEFAULT_WHISPER_MODEL = "kotoba-tech/kotoba-whisper-v2.0-faster"
WHISPER_SAMPLE_RATE = 16000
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


def decode_audio_to_float32(audio_path: Path, sample_rate: int = WHISPER_SAMPLE_RATE) -> np.ndarray:
    """Décode un fichier audio (.webm/.ogg/.m4a/.wav/.mp3) en tableau numpy float32 mono 16 kHz.

    Utilise ffmpeg en priorité (rapide et compatible avec tous les flux MediaRecorder),
    avec fallback PyAV compatible PyAV 19+ (sans le paramètre obsolète `metadata_errors`).
    """
    ffmpeg_bin = shutil.which("ffmpeg")
    if ffmpeg_bin:
        try:
            proc = subprocess.run(
                [
                    ffmpeg_bin,
                    "-nostdin",
                    "-threads",
                    "0",
                    "-i",
                    str(audio_path),
                    "-f",
                    "s16le",
                    "-ac",
                    "1",
                    "-acodec",
                    "pcm_s16le",
                    "-ar",
                    str(sample_rate),
                    "-",
                ],
                capture_output=True,
                timeout=60,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout:
                return np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float32) / 32768.0
            logger.warning(
                "Décodage ffmpeg échoué (code %s), tentative via PyAV : %s",
                proc.returncode,
                proc.stderr.decode("utf-8", errors="ignore")[:300],
            )
        except (OSError, subprocess.SubprocessError) as exc:
            logger.warning("Décodage ffmpeg indisponible (%s), tentative via PyAV.", exc)

    # Fallback PyAV compatible av >= 11..19+ (sans metadata_errors supprimé dans PyAV 19)
    try:
        import av

        resampler = av.audio.resampler.AudioResampler(
            format="s16",
            layout="mono",
            rate=sample_rate,
        )
        raw_buffer = io.BytesIO()
        with av.open(str(audio_path), mode="r") as container:
            for frame in container.decode(audio=0):
                resampled = resampler.resample(frame)
                if resampled is None:
                    continue
                frames_list = resampled if isinstance(resampled, list) else [resampled]
                for out_frame in frames_list:
                    raw_buffer.write(out_frame.to_ndarray().astype(np.int16).tobytes())
            # Flush resampler
            flushed = resampler.resample(None)
            if flushed:
                frames_list = flushed if isinstance(flushed, list) else [flushed]
                for out_frame in frames_list:
                    raw_buffer.write(out_frame.to_ndarray().astype(np.int16).tobytes())

        pcm = raw_buffer.getvalue()
        if not pcm:
            raise WhisperServiceError("Aucune piste audio exploitable trouvée dans l'enregistrement.")
        return np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768.0
    except WhisperServiceError:
        raise
    except Exception as exc:
        raise WhisperServiceError(f"Impossible de décoder le fichier audio : {exc}") from exc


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
        audio_array = decode_audio_to_float32(audio_path)
        model = self._get_model()

        try:
            segments, _info = model.transcribe(
                audio_array,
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
