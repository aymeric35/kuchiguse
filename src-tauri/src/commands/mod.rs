use std::path::PathBuf;

use chrono::Local;
use serde::Deserialize;
use tauri::{AppHandle, Emitter, State};
use uuid::Uuid;

use crate::adapters::demo_adapters::DemoAdapters;
use crate::adapters::gemini_adapter::GeminiCoachAdapter;
use crate::adapters::japanese_tokenizer::JapaneseTokenizerAdapter;
use crate::adapters::json_cluster_repo::JsonClusterRepository;
use crate::adapters::json_history_repo::JsonHistoryRepository;
use crate::adapters::model_downloader::ModelManager;
use crate::adapters::obsidian_exporter::ObsidianVaultExporter;
use crate::adapters::settings_store::SettingsStore;
use crate::adapters::whisper_adapter::WhisperRsAdapter;
use crate::domain::models::{
    normalize_error_categories, Cluster, ClusterUpsertPayload, ConfigStatusResponse,
    DrillGenerateResponse, FeedbackResult, FeedbackWithModel, GeminiConfigStatus, HistoryEntry,
    JapaneseRegister, JapaneseToken, LangCode, ObsidianConfigStatus, PracticeMode,
    SessionExportData, SessionSaveResponse, TranscribeResponse, UserSettings, WhisperConfigStatus,
    WhisperModelCatalogItem, WrittenFormat,
};
use crate::domain::sorting::{compute_dashboard_summary, DashboardSummary};

pub struct AppState {
    pub settings: SettingsStore,
    pub clusters: JsonClusterRepository,
    pub history: JsonHistoryRepository,
    pub gemini: GeminiCoachAdapter,
    pub whisper: WhisperRsAdapter,
    pub models: ModelManager,
    pub tokenizer: JapaneseTokenizerAdapter,
    pub demo: DemoAdapters,
}

impl AppState {
    pub fn new(config_dir: PathBuf, data_dir: PathBuf) -> Self {
        Self {
            settings: SettingsStore::new(config_dir.join("settings.json")),
            clusters: JsonClusterRepository::new(data_dir.join("clusters.json")),
            history: JsonHistoryRepository::new(data_dir.join("history.json")),
            gemini: GeminiCoachAdapter::default(),
            whisper: WhisperRsAdapter::new(data_dir.join("tmp_audio")),
            models: ModelManager::new(data_dir.join("models")),
            tokenizer: JapaneseTokenizerAdapter::default(),
            demo: DemoAdapters::default(),
        }
    }
}

fn err_str<E: std::fmt::Display>(e: E) -> String {
    e.to_string()
}

// --- Settings & Config ---

#[tauri::command]
pub fn get_settings(state: State<'_, AppState>) -> Result<UserSettings, String> {
    state.settings.load().map_err(err_str)
}

#[tauri::command]
pub fn save_settings(
    settings: UserSettings,
    state: State<'_, AppState>,
) -> Result<UserSettings, String> {
    state.settings.save(&settings).map_err(err_str)?;
    Ok(settings)
}

#[tauri::command]
pub fn get_config_status(
    demo_mode: Option<bool>,
    state: State<'_, AppState>,
) -> Result<ConfigStatusResponse, String> {
    let settings = state.settings.load().map_err(err_str)?;
    let is_demo = demo_mode.unwrap_or(settings.demo_mode);

    if is_demo {
        return Ok(ConfigStatusResponse {
            demo_mode: true,
            demo_env_forced: false,
            gemini: GeminiConfigStatus {
                configured: true,
                model: "demo-offline-coach".into(),
                fallback_models: vec![],
                issue: None,
                issue_en: None,
            },
            obsidian: ObsidianConfigStatus {
                configured: true,
                issues: vec![],
                issues_en: vec![],
                ffmpeg_available: false,
            },
            whisper: WhisperConfigStatus {
                model: "demo-whisper-mock".into(),
                loaded: false,
                model_downloaded: true,
                model_path: None,
            },
        });
    }

    let model_path = state.models.resolve_model_path(&settings.whisper_model_id);
    Ok(ConfigStatusResponse {
        demo_mode: false,
        demo_env_forced: false,
        gemini: GeminiCoachAdapter::get_config_status(&settings),
        obsidian: ObsidianVaultExporter::get_config_status(&settings),
        whisper: WhisperConfigStatus {
            model: settings.whisper_model_id.clone(),
            loaded: state.whisper.is_loaded(),
            model_downloaded: model_path.is_some(),
            model_path: model_path.map(|p| p.to_string_lossy().to_string()),
        },
    })
}

// --- Whisper Model Catalog & Downloader ---

#[tauri::command]
pub fn list_whisper_models(
    state: State<'_, AppState>,
) -> Result<Vec<WhisperModelCatalogItem>, String> {
    Ok(state.models.list_catalog())
}

#[tauri::command]
pub async fn download_whisper_model(
    model_id: String,
    app: AppHandle,
    state: State<'_, AppState>,
) -> Result<String, String> {
    let path = state
        .models
        .download_model(&model_id, |progress| {
            let _ = app.emit("whisper-download-progress", progress);
        })
        .await
        .map_err(err_str)?;

    // Also set this model as active in settings
    if let Ok(mut settings) = state.settings.load() {
        settings.whisper_model_id = model_id;
        let _ = state.settings.save(&settings);
    }

    Ok(path.to_string_lossy().to_string())
}

#[tauri::command]
pub fn delete_whisper_model(model_id: String, state: State<'_, AppState>) -> Result<(), String> {
    state.models.delete_model(&model_id).map_err(err_str)
}

// --- Clusters CRUD ---

#[tauri::command]
pub fn list_clusters(state: State<'_, AppState>) -> Result<Vec<Cluster>, String> {
    state.clusters.list_sorted().map_err(err_str)
}

#[tauri::command]
pub fn create_cluster(
    payload: ClusterUpsertPayload,
    state: State<'_, AppState>,
) -> Result<Cluster, String> {
    state.clusters.create(payload).map_err(err_str)
}

#[tauri::command]
pub fn update_cluster(
    cluster_id: String,
    payload: ClusterUpsertPayload,
    state: State<'_, AppState>,
) -> Result<Cluster, String> {
    state.clusters.update(&cluster_id, payload).map_err(err_str)
}

#[tauri::command]
pub fn delete_cluster(cluster_id: String, state: State<'_, AppState>) -> Result<(), String> {
    state.clusters.delete(&cluster_id).map_err(err_str)
}

// --- Step 1: Decision Drill ---

#[derive(Debug, Deserialize)]
pub struct DrillRequest {
    pub cluster_id: String,
    pub mode: PracticeMode,
    pub lang: LangCode,
    #[serde(default)]
    pub demo_mode: bool,
}

#[tauri::command]
pub async fn generate_drill(
    payload: DrillRequest,
    state: State<'_, AppState>,
) -> Result<DrillGenerateResponse, String> {
    let cluster = state
        .clusters
        .get_by_id(&payload.cluster_id)
        .map_err(err_str)?;
    let settings = state.settings.load().map_err(err_str)?;
    let is_demo = payload.demo_mode || settings.demo_mode;

    let (drill, model_used) = if is_demo {
        state.demo.generate_drill(&cluster, payload.lang)
    } else {
        state
            .gemini
            .generate_drill(&settings, &cluster, payload.mode, payload.lang)
            .await
            .map_err(err_str)?
    };

    Ok(DrillGenerateResponse {
        cluster_id: cluster.id,
        model_used,
        cards: drill.cards,
    })
}

// --- Step 2: Audio Transcription (Lazy whisper-rs on 16kHz f32 PCM) ---

#[derive(Debug, Deserialize)]
pub struct TranscribePcmRequest {
    pub samples: Vec<f32>,
    pub take: u8,
    #[serde(default)]
    pub demo_mode: bool,
}

#[tauri::command]
pub async fn transcribe_pcm(
    payload: TranscribePcmRequest,
    state: State<'_, AppState>,
) -> Result<TranscribeResponse, String> {
    let settings = state.settings.load().map_err(err_str)?;
    let is_demo = payload.demo_mode || settings.demo_mode;

    if is_demo {
        return Ok(state.demo.transcribe(payload.take));
    }

    let model_path = state
        .models
        .resolve_model_path(&settings.whisper_model_id)
        .ok_or_else(|| {
            "Japanese Whisper model is not downloaded yet. Open Settings to download kotoba-whisper-v2.0-ggml (or enable Demo Mode).".to_string()
        })?;

    state
        .whisper
        .transcribe_pcm(&model_path, &payload.samples)
        .map_err(err_str)
}

// --- Step 2 -> 3: Oral & Written Feedback ---

#[derive(Debug, Deserialize)]
pub struct OralFeedbackCmdRequest {
    pub cluster_id: String,
    pub topic: String,
    pub transcript_take1: String,
    pub self_audit: String,
    pub lang: LangCode,
    #[serde(default)]
    pub demo_mode: bool,
}

#[tauri::command]
pub async fn generate_oral_feedback(
    payload: OralFeedbackCmdRequest,
    state: State<'_, AppState>,
) -> Result<FeedbackWithModel, String> {
    if payload.transcript_take1.trim().is_empty() {
        return Err("Take 1 transcript cannot be empty.".into());
    }
    let cluster = state
        .clusters
        .get_by_id(&payload.cluster_id)
        .map_err(err_str)?;
    let settings = state.settings.load().map_err(err_str)?;
    let is_demo = payload.demo_mode || settings.demo_mode;

    let (feedback, model_used) = if is_demo {
        state.demo.generate_oral_feedback(&cluster, payload.lang)
    } else {
        state
            .gemini
            .generate_oral_feedback(
                &settings,
                &cluster,
                &payload.topic,
                &payload.transcript_take1,
                &payload.self_audit,
                payload.lang,
            )
            .await
            .map_err(err_str)?
    };

    Ok(FeedbackWithModel {
        feedback,
        model_used,
    })
}

#[derive(Debug, Deserialize)]
pub struct WrittenFeedbackCmdRequest {
    pub cluster_id: String,
    pub topic: String,
    pub draft_take1: String,
    pub self_audit: String,
    pub written_format: WrittenFormat,
    pub register_style: JapaneseRegister,
    pub lang: LangCode,
    #[serde(default)]
    pub demo_mode: bool,
}

#[tauri::command]
pub async fn generate_written_feedback(
    payload: WrittenFeedbackCmdRequest,
    state: State<'_, AppState>,
) -> Result<FeedbackWithModel, String> {
    if payload.draft_take1.trim().is_empty() {
        return Err("Draft 1 text cannot be empty.".into());
    }
    let cluster = state
        .clusters
        .get_by_id(&payload.cluster_id)
        .map_err(err_str)?;
    let settings = state.settings.load().map_err(err_str)?;
    let is_demo = payload.demo_mode || settings.demo_mode;

    let (feedback, model_used) = if is_demo {
        state.demo.generate_written_feedback(
            &cluster,
            payload.written_format,
            payload.register_style,
            payload.lang,
        )
    } else {
        state
            .gemini
            .generate_written_feedback(
                &settings,
                &cluster,
                &payload.topic,
                &payload.draft_take1,
                &payload.self_audit,
                payload.written_format,
                payload.register_style,
                payload.lang,
            )
            .await
            .map_err(err_str)?
    };

    Ok(FeedbackWithModel {
        feedback,
        model_used,
    })
}

// --- Step 4: Save Session to Obsidian ---

#[derive(Debug, Deserialize)]
pub struct SaveSessionCmdRequest {
    pub cluster_id: String,
    pub mode: PracticeMode,
    pub written_format: Option<WrittenFormat>,
    pub register_style: Option<JapaneseRegister>,
    pub topic: String,
    pub temp_audio_id_take1: Option<String>,
    pub transcript_take1: String,
    pub self_audit: String,
    pub feedback: FeedbackResult,
    pub temp_audio_id_take2: Option<String>,
    pub transcript_take2: Option<String>,
    pub mission_24h: String,
    pub lang: LangCode,
    #[serde(default)]
    pub demo_mode: bool,
}

#[tauri::command]
pub fn save_session(
    payload: SaveSessionCmdRequest,
    state: State<'_, AppState>,
) -> Result<SessionSaveResponse, String> {
    let cluster = state
        .clusters
        .get_by_id(&payload.cluster_id)
        .map_err(err_str)?;
    let settings = state.settings.load().map_err(err_str)?;
    let is_demo = payload.demo_mode || settings.demo_mode;

    let now = Local::now();
    let session_date = now.format("%Y-%m-%d").to_string();

    let export_data = SessionExportData {
        session_date: session_date.clone(),
        mode: payload.mode,
        written_format: payload.written_format,
        register_style: payload.register_style,
        cluster: cluster.clone(),
        topic: payload.topic.clone(),
        take1_text: payload.transcript_take1.clone(),
        self_audit: payload.self_audit.clone(),
        feedback: payload.feedback.clone(),
        take2_text: payload.transcript_take2.clone(),
        mission_24h: payload.mission_24h.clone(),
        take1_audio_filename: None,
        take2_audio_filename: None,
        lang: payload.lang,
    };

    if is_demo {
        let (note_path, note_filename, audio_files, markdown_preview) =
            state.demo.export_demo_session(export_data);
        let mut updated_cluster = cluster;
        updated_cluster.sessions_count += 1;
        updated_cluster.last_practiced = Some(session_date);
        return Ok(SessionSaveResponse {
            note_path,
            note_filename,
            audio_files,
            ffmpeg_used: false,
            markdown_preview,
            demo_mode: true,
            updated_cluster,
        });
    }

    let take1_audio = match (&payload.mode, &payload.temp_audio_id_take1) {
        (PracticeMode::Oral, Some(id)) if !id.is_empty() => state.whisper.get_temp_audio_path(id),
        _ => None,
    };
    let take2_audio = match (&payload.mode, &payload.temp_audio_id_take2) {
        (PracticeMode::Oral, Some(id)) if !id.is_empty() => state.whisper.get_temp_audio_path(id),
        _ => None,
    };

    let (note_path, note_filename, audio_files, markdown_preview) =
        ObsidianVaultExporter::export_session(&settings, export_data, take1_audio, take2_audio)
            .map_err(err_str)?;

    let updated_cluster = state
        .clusters
        .record_practice(&payload.cluster_id, &session_date)
        .map_err(err_str)?;

    let clean_mission = if !payload.mission_24h.trim().is_empty() {
        payload.mission_24h.trim().to_string()
    } else {
        payload.feedback.suggested_mission.trim().to_string()
    };

    let _ = state.history.append_entry(HistoryEntry {
        id: Uuid::new_v4().simple().to_string()[..12].to_string(),
        date: session_date,
        timestamp: now.format("%Y-%m-%dT%H:%M:%S").to_string(),
        mode: payload.mode,
        written_format: payload.written_format,
        register_style: payload.register_style,
        cluster_id: updated_cluster.id.clone(),
        cluster_title: updated_cluster.title.clone(),
        topic: payload.topic.trim().to_string(),
        error_categories: normalize_error_categories(&payload.feedback.error_categories),
        take2_completed: payload
            .transcript_take2
            .as_deref()
            .map(|s| !s.trim().is_empty())
            .unwrap_or(false),
        mission_24h: clean_mission,
        mission_done: false,
        note_filename: Some(note_filename.clone()),
    });

    Ok(SessionSaveResponse {
        note_path,
        note_filename,
        audio_files,
        ffmpeg_used: false,
        markdown_preview,
        demo_mode: false,
        updated_cluster,
    })
}

// --- Dashboard & 24h Missions ---

#[tauri::command]
pub fn get_dashboard_summary(
    demo_mode: Option<bool>,
    state: State<'_, AppState>,
) -> Result<DashboardSummary, String> {
    let settings = state.settings.load().map_err(err_str)?;
    let is_demo = demo_mode.unwrap_or(settings.demo_mode);
    let clusters = state.clusters.list_sorted().map_err(err_str)?;
    let history = if is_demo {
        state.demo.list_history()
    } else {
        state.history.list_entries().map_err(err_str)?
    };
    Ok(compute_dashboard_summary(&clusters, &history))
}

#[tauri::command]
pub fn toggle_mission(
    entry_id: String,
    done: bool,
    demo_mode: Option<bool>,
    state: State<'_, AppState>,
) -> Result<HistoryEntry, String> {
    let settings = state.settings.load().map_err(err_str)?;
    let is_demo = demo_mode.unwrap_or(settings.demo_mode);
    if is_demo {
        state.demo.toggle_mission(&entry_id, done).map_err(err_str)
    } else {
        state
            .history
            .toggle_mission(&entry_id, done)
            .map_err(err_str)
    }
}

// --- Offline Japanese Kanji Reading Lookup (Lindera IPADIC) ---

#[tauri::command]
pub fn tokenize_japanese(
    text: String,
    state: State<'_, AppState>,
) -> Result<Vec<JapaneseToken>, String> {
    state.tokenizer.tokenize(&text).map_err(err_str)
}
