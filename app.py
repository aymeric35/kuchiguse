"""Cockpit local d'entraînement Output Japonais (FastAPI + Whisper + Gemini + Obsidian)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, Response, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from services.gemini_service import (
    GeminiAPIError,
    GeminiConfigError,
    generate_drill,
    generate_feedback,
    get_gemini_config_status,
)
from services.obsidian_service import (
    ObsidianConfigError,
    ObsidianExportError,
    find_cluster_by_id,
    get_obsidian_config_status,
    get_sorted_clusters,
    save_session_to_obsidian,
)
from services.whisper_service import WhisperServiceError, whisper_service

BASE_DIR = Path(__file__).resolve().parent
STATIC_INDEX_PATH = BASE_DIR / "static" / "index.html"

# Charge .env au démarrage sans jamais instancier WhisperModel
load_dotenv(BASE_DIR / ".env")

app = FastAPI(
    title="Cockpit Output Japonais",
    description="Entraînement oral japonais local en 3 boucles (Decision Drill, Prise 1 + Feedback IA, Prise 2 + Obsidian).",
    version="1.0.0",
)


# --- Schémas de requêtes API ---


class DrillGenerateRequest(BaseModel):
    cluster_id: str = Field(..., min_length=1)
    lang: Literal["en", "fr"] = "en"


class FeedbackRequest(BaseModel):
    cluster_id: str = Field(..., min_length=1)
    topic: str = ""
    transcript_take1: str = Field(..., min_length=1)
    self_audit: str = ""
    lang: Literal["en", "fr"] = "en"


class StructureErrorInput(BaseModel):
    original: str = ""
    corrected: str = ""
    reason: str = ""


class FeedbackPayload(BaseModel):
    structure_errors: list[StructureErrorInput] = Field(default_factory=list)
    native_version: str = ""
    missed_opportunities: list[str] | str = Field(default_factory=list)
    take2_keywords: list[str] = Field(default_factory=list)
    error_categories: list[str] = Field(default_factory=list)
    suggested_mission: str = ""


class SessionSaveRequest(BaseModel):
    cluster_id: str = Field(..., min_length=1)
    topic: str = ""
    temp_audio_id_take1: str | None = None
    transcript_take1: str = ""
    self_audit: str = ""
    feedback: FeedbackPayload = Field(default_factory=FeedbackPayload)
    temp_audio_id_take2: str | None = None
    transcript_take2: str | None = None
    mission_24h: str = ""
    lang: Literal["en", "fr"] = "en"


# --- Routes ---


@app.get("/", include_in_schema=False)
def serve_index() -> FileResponse:
    if not STATIC_INDEX_PATH.exists():
        raise HTTPException(status_code=500, detail="Fichier static/index.html introuvable.")
    return FileResponse(STATIC_INDEX_PATH)


@app.get("/api/config/status")
def api_config_status() -> dict[str, Any]:
    """Expose l'état de configuration (.env) sans déclencher Whisper ni appeler Gemini."""
    return {
        "gemini": get_gemini_config_status(),
        "obsidian": get_obsidian_config_status(),
        "whisper": {
            "model": whisper_service.get_configured_model_name(),
            "loaded": whisper_service.is_loaded,
        },
    }


@app.get("/api/clusters")
def api_get_clusters() -> list[dict[str, Any]]:
    """Retourne les clusters triés par sessions_count croissant puis last_practiced (null en premier)."""
    try:
        return get_sorted_clusters()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Impossible de lire data/clusters.json : {exc}",
        ) from exc


@app.post("/api/drill/generate")
def api_generate_drill(payload: DrillGenerateRequest, response: Response) -> dict[str, Any]:
    """Génère 6 micro-scénarios de Decision Drill pour un cluster donné via Gemini (avec fallback)."""
    cluster = find_cluster_by_id(payload.cluster_id)
    if cluster is None:
        raise HTTPException(
            status_code=404,
            detail=f"Cluster introuvable : « {payload.cluster_id} ».",
        )

    try:
        result, model_used = generate_drill(cluster, lang=payload.lang)
        response.headers["X-Gemini-Model-Used"] = model_used
        return {
            "cluster_id": cluster["id"],
            "model_used": model_used,
            "cards": [card.model_dump() for card in result.cards],
        }
    except GeminiConfigError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except GeminiAPIError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/transcribe")
async def api_transcribe(audio: UploadFile = File(...)) -> dict[str, str]:
    """Transcrit un fichier audio via faster-whisper (lazy-loaded au 1er appel uniquement)."""
    audio_bytes = await audio.read()
    try:
        return await run_in_threadpool(
            whisper_service.transcribe_audio,
            audio_bytes,
            audio.filename,
            audio.content_type,
        )
    except WhisperServiceError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Erreur inattendue lors de la transcription audio : {exc}",
        ) from exc


@app.post("/api/feedback")
def api_generate_feedback(payload: FeedbackRequest, response: Response) -> dict[str, Any]:
    """Analyse la Prise 1 et l'auto-audit via Gemini (avec fallback) et retourne un JSON structuré."""
    cluster = find_cluster_by_id(payload.cluster_id)
    if cluster is None:
        raise HTTPException(
            status_code=404,
            detail=f"Cluster introuvable : « {payload.cluster_id} ».",
        )

    if not payload.transcript_take1.strip():
        raise HTTPException(
            status_code=400,
            detail="La transcription de la Prise 1 est vide. Enregistrez ou saisissez votre texte avant d'analyser.",
        )

    try:
        result, model_used = generate_feedback(
            cluster=cluster,
            topic=payload.topic,
            transcript_take1=payload.transcript_take1,
            self_audit=payload.self_audit,
            lang=payload.lang,
        )
        response.headers["X-Gemini-Model-Used"] = model_used
        return result.model_dump()
    except GeminiConfigError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except GeminiAPIError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/session/save")
def api_save_session(payload: SessionSaveRequest) -> dict[str, Any]:
    """Convertit/copie les audios, crée la note Obsidian et met à jour data/clusters.json."""
    cluster = find_cluster_by_id(payload.cluster_id)
    if cluster is None:
        raise HTTPException(
            status_code=404,
            detail=f"Cluster introuvable : « {payload.cluster_id} ».",
        )

    take1_path = None
    if payload.temp_audio_id_take1:
        take1_path = whisper_service.get_temp_audio_path(payload.temp_audio_id_take1)
        if take1_path is None:
            raise HTTPException(
                status_code=400,
                detail="L'audio temporaire de la Prise 1 est introuvable ou a expiré.",
            )

    take2_path = None
    if payload.temp_audio_id_take2:
        take2_path = whisper_service.get_temp_audio_path(payload.temp_audio_id_take2)
        if take2_path is None:
            raise HTTPException(
                status_code=400,
                detail="L'audio temporaire de la Prise 2 est introuvable ou a expiré.",
            )

    try:
        return save_session_to_obsidian(
            cluster_id=payload.cluster_id,
            topic=payload.topic,
            transcript_take1=payload.transcript_take1,
            self_audit=payload.self_audit,
            feedback=payload.feedback.model_dump(),
            mission_24h=payload.mission_24h,
            take1_temp_audio_path=take1_path,
            take2_temp_audio_path=take2_path,
            transcript_take2=payload.transcript_take2,
            lang=payload.lang,
        )
    except ObsidianConfigError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ObsidianExportError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=True)
