"""FastAPI API routes wired to clean hexagonal use cases."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, File, Header, HTTPException, Request, Response, UploadFile
from fastapi.concurrency import run_in_threadpool

from backend.api.container import AppContainer
from backend.api.schemas import (
    ClusterCreateRequest,
    ClusterUpdateRequest,
    DrillGenerateRequest,
    MissionToggleRequest,
    OralFeedbackRequest,
    SessionSaveRequest,
    WrittenFeedbackRequest,
)
from backend.application.use_cases import (
    ClusterUseCases,
    DashboardUseCases,
    DrillUseCase,
    OralFeedbackUseCase,
    SaveSessionUseCase,
    WrittenFeedbackUseCase,
)
from backend.domain.errors import (
    AudioProcessingError,
    ConfigurationError,
    DomainValidationError,
    ExportError,
    ResourceConflictError,
    ResourceNotFoundError,
    UpstreamServiceError,
)
from backend.domain.models import (
    Cluster,
    FeedbackResult,
    HistoryEntry,
    StructureError,
    normalize_error_categories,
)

router = APIRouter(prefix="/api")


def _container(request: Request) -> AppContainer:
    return request.app.state.container


def _translate_error(exc: Exception) -> HTTPException:
    if isinstance(exc, (ConfigurationError, DomainValidationError, AudioProcessingError)):
        return HTTPException(status_code=400, detail=str(exc))
    if isinstance(exc, ResourceNotFoundError):
        return HTTPException(status_code=404, detail=str(exc))
    if isinstance(exc, ResourceConflictError):
        return HTTPException(status_code=409, detail=str(exc))
    if isinstance(exc, UpstreamServiceError):
        return HTTPException(status_code=502, detail=str(exc))
    if isinstance(exc, ExportError):
        return HTTPException(status_code=500, detail=str(exc))
    return HTTPException(status_code=500, detail=str(exc))


@router.get("/config/status")
def api_config_status(
    request: Request,
    x_demo_mode: str | None = Header(default=None),
) -> dict[str, Any]:
    container = _container(request)
    is_demo = container.resolve_demo(x_demo_mode)
    llm = container.get_llm(is_demo)
    vault = container.get_vault_exporter(is_demo)
    transcriber = container.get_transcriber(is_demo)
    return {
        "demo_mode": is_demo,
        "demo_env_forced": container.settings.demo_mode,
        "gemini": llm.get_config_status(),
        "obsidian": vault.get_config_status(),
        "whisper": {
            "model": transcriber.get_configured_model_name(),
            "loaded": transcriber.is_loaded,
        },
    }


# --- Clusters CRUD ---


@router.get("/clusters")
def api_list_clusters(request: Request) -> list[dict[str, Any]]:
    container = _container(request)
    assert container.cluster_repo is not None
    try:
        use_cases = ClusterUseCases(container.cluster_repo)
        return [c.model_dump() for c in use_cases.list_sorted()]
    except Exception as exc:
        raise _translate_error(exc) from exc


@router.post("/clusters", status_code=201)
def api_create_cluster(payload: ClusterCreateRequest, request: Request) -> dict[str, Any]:
    container = _container(request)
    assert container.cluster_repo is not None
    try:
        cluster = Cluster(
            id=payload.id,
            title=payload.title.strip(),
            level=payload.level.strip(),
            forms=payload.forms,
            decision_rule=payload.decision_rule.strip(),
            sessions_count=0,
            last_practiced=None,
        )
        created = ClusterUseCases(container.cluster_repo).create(cluster)
        return created.model_dump()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise _translate_error(exc) from exc


@router.put("/clusters/{cluster_id}")
def api_update_cluster(
    cluster_id: str,
    payload: ClusterUpdateRequest,
    request: Request,
) -> dict[str, Any]:
    container = _container(request)
    assert container.cluster_repo is not None
    try:
        cluster = Cluster(
            id=payload.id,
            title=payload.title.strip(),
            level=payload.level.strip(),
            forms=payload.forms,
            decision_rule=payload.decision_rule.strip(),
        )
        updated = ClusterUseCases(container.cluster_repo).update(cluster_id, cluster)
        return updated.model_dump()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise _translate_error(exc) from exc


@router.delete("/clusters/{cluster_id}", status_code=204)
def api_delete_cluster(cluster_id: str, request: Request) -> Response:
    container = _container(request)
    assert container.cluster_repo is not None
    try:
        ClusterUseCases(container.cluster_repo).delete(cluster_id)
        return Response(status_code=204)
    except Exception as exc:
        raise _translate_error(exc) from exc


# --- Step 1: Decision Drill ---


@router.post("/drill/generate")
def api_generate_drill(
    payload: DrillGenerateRequest,
    request: Request,
    response: Response,
    x_demo_mode: str | None = Header(default=None),
) -> dict[str, Any]:
    container = _container(request)
    assert container.cluster_repo is not None
    is_demo = container.resolve_demo(x_demo_mode)
    try:
        use_case = DrillUseCase(container.cluster_repo, container.get_llm(is_demo))
        cluster, drill, model_used = use_case.execute(
            cluster_id=payload.cluster_id,
            lang=payload.lang,
            mode=payload.mode,
        )
        response.headers["X-Gemini-Model-Used"] = model_used
        return {
            "cluster_id": cluster.id,
            "model_used": model_used,
            "cards": [c.model_dump() for c in drill.cards],
        }
    except Exception as exc:
        raise _translate_error(exc) from exc


# --- Step 2: Audio Transcription (Lazy Whisper or Demo) ---


@router.post("/transcribe")
async def api_transcribe(
    request: Request,
    audio: Annotated[UploadFile, File(...)],
    x_demo_mode: Annotated[str | None, Header()] = None,
) -> dict[str, str]:
    container = _container(request)
    is_demo = container.resolve_demo(x_demo_mode)
    transcriber = container.get_transcriber(is_demo)
    audio_bytes = await audio.read()
    try:
        return await run_in_threadpool(
            transcriber.transcribe_audio,
            audio_bytes,
            audio.filename,
            audio.content_type,
        )
    except Exception as exc:
        raise _translate_error(exc) from exc


# --- Step 2 -> 3: Oral & Written AI Feedback ---


@router.post("/feedback")
def api_generate_oral_feedback(
    payload: OralFeedbackRequest,
    request: Request,
    response: Response,
    x_demo_mode: str | None = Header(default=None),
) -> dict[str, Any]:
    container = _container(request)
    assert container.cluster_repo is not None
    is_demo = container.resolve_demo(x_demo_mode)
    try:
        use_case = OralFeedbackUseCase(container.cluster_repo, container.get_llm(is_demo))
        result, model_used = use_case.execute(
            cluster_id=payload.cluster_id,
            topic=payload.topic,
            transcript_take1=payload.transcript_take1,
            self_audit=payload.self_audit,
            lang=payload.lang,
        )
        response.headers["X-Gemini-Model-Used"] = model_used
        return result.model_dump()
    except Exception as exc:
        raise _translate_error(exc) from exc


@router.post("/feedback/written")
def api_generate_written_feedback(
    payload: WrittenFeedbackRequest,
    request: Request,
    response: Response,
    x_demo_mode: str | None = Header(default=None),
) -> dict[str, Any]:
    container = _container(request)
    assert container.cluster_repo is not None
    is_demo = container.resolve_demo(x_demo_mode)
    try:
        use_case = WrittenFeedbackUseCase(container.cluster_repo, container.get_llm(is_demo))
        result, model_used = use_case.execute(
            cluster_id=payload.cluster_id,
            topic=payload.topic,
            draft_take1=payload.draft_take1,
            self_audit=payload.self_audit,
            written_format=payload.written_format,
            register_style=payload.register_style,
            lang=payload.lang,
        )
        response.headers["X-Gemini-Model-Used"] = model_used
        return result.model_dump()
    except Exception as exc:
        raise _translate_error(exc) from exc


# --- Step 4: Save Session to Obsidian + Update History ---


@router.post("/session/save")
def api_save_session(
    payload: SessionSaveRequest,
    request: Request,
    x_demo_mode: str | None = Header(default=None),
) -> dict[str, Any]:
    container = _container(request)
    assert container.cluster_repo is not None
    is_demo = container.resolve_demo(x_demo_mode)

    missed_list = (
        [payload.feedback.missed_opportunities]
        if isinstance(payload.feedback.missed_opportunities, str)
        and payload.feedback.missed_opportunities.strip()
        else (
            list(payload.feedback.missed_opportunities)
            if isinstance(payload.feedback.missed_opportunities, list)
            else []
        )
    )
    domain_feedback = FeedbackResult(
        structure_errors=[
            StructureError(
                original=e.original,
                corrected=e.corrected,
                reason=e.reason,
            )
            for e in payload.feedback.structure_errors
        ],
        native_version=payload.feedback.native_version,
        missed_opportunities=missed_list,
        take2_keywords=list(payload.feedback.take2_keywords),
        error_categories=normalize_error_categories(payload.feedback.error_categories),
        suggested_mission=payload.feedback.suggested_mission,
        register_notes=payload.feedback.register_notes,
    )

    try:
        use_case = SaveSessionUseCase(
            cluster_repo=container.cluster_repo,
            history_repo=container.get_history_repo(is_demo),
            transcriber=container.get_transcriber(is_demo),
            vault_exporter=container.get_vault_exporter(is_demo),
        )
        result = use_case.execute(
            cluster_id=payload.cluster_id,
            mode=payload.mode,
            topic=payload.topic,
            take1_text=payload.transcript_take1,
            self_audit=payload.self_audit,
            feedback=domain_feedback,
            mission_24h=payload.mission_24h,
            temp_audio_id_take1=payload.temp_audio_id_take1,
            temp_audio_id_take2=payload.temp_audio_id_take2,
            take2_text=payload.transcript_take2,
            written_format=payload.written_format,
            register_style=payload.register_style,
            lang=payload.lang,
            is_demo=is_demo,
        )
        # In demo mode, also record the entry into the in-memory demo history so Dashboard reflects it
        if is_demo and result.get("note_filename"):
            now_dt = datetime.now()
            container.demo_history_repo.append_entry(
                HistoryEntry(
                    id=f"demo-{uuid.uuid4().hex[:6]}",
                    date=now_dt.strftime("%Y-%m-%d"),
                    timestamp=now_dt.isoformat(timespec="seconds"),
                    mode=payload.mode,
                    written_format=payload.written_format,
                    register_style=payload.register_style,
                    cluster_id=payload.cluster_id,
                    cluster_title=result["updated_cluster"]["title"],
                    topic=payload.topic.strip(),
                    error_categories=domain_feedback.error_categories,
                    take2_completed=bool(payload.transcript_take2 and payload.transcript_take2.strip()),
                    mission_24h=payload.mission_24h.strip() or domain_feedback.suggested_mission,
                    mission_done=False,
                    note_filename=result["note_filename"],
                )
            )
        return result
    except Exception as exc:
        raise _translate_error(exc) from exc


# --- Dashboard & 24h Missions ---


@router.get("/dashboard/summary")
def api_dashboard_summary(
    request: Request,
    x_demo_mode: str | None = Header(default=None),
) -> dict[str, Any]:
    container = _container(request)
    assert container.cluster_repo is not None
    is_demo = container.resolve_demo(x_demo_mode)
    use_cases = DashboardUseCases(container.cluster_repo, container.get_history_repo(is_demo))
    return use_cases.get_summary()


@router.patch("/dashboard/missions/{entry_id}")
def api_toggle_mission(
    entry_id: str,
    payload: MissionToggleRequest,
    request: Request,
    x_demo_mode: str | None = Header(default=None),
) -> dict[str, Any]:
    container = _container(request)
    assert container.cluster_repo is not None
    is_demo = container.resolve_demo(x_demo_mode)
    try:
        use_cases = DashboardUseCases(container.cluster_repo, container.get_history_repo(is_demo))
        updated = use_cases.toggle_mission(entry_id, payload.done)
        return updated.model_dump()
    except Exception as exc:
        raise _translate_error(exc) from exc
