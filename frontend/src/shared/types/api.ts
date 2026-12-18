export type LangCode = "en" | "fr";
export type PracticeMode = "oral" | "written";
export type WrittenFormat = "quick-message" | "mini-journal" | "business-email";
export type JapaneseRegister = "casual" | "polite" | "business";
export type ErrorCategory =
  | "particules"
  | "conjugaison"
  | "choix-nuance"
  | "calque-fr"
  | "registre"
  | "vocabulaire";

export interface Cluster {
  id: string;
  title: string;
  level: string;
  forms: string[];
  decision_rule: string;
  sessions_count: number;
  last_practiced: string | null;
}

export interface ClusterUpsertPayload {
  id: string;
  title: string;
  level: string;
  forms: string[];
  decision_rule: string;
}

export interface DrillCard {
  context_fr: string;
  target_form: string;
  natural_jp: string;
  explanation_fr: string;
}

export interface DrillGenerateResponse {
  cluster_id: string;
  model_used: string;
  cards: DrillCard[];
}

export interface StructureError {
  original: string;
  corrected: string;
  reason: string;
}

export interface FeedbackResponse {
  structure_errors: StructureError[];
  native_version: string;
  missed_opportunities: string[];
  take2_keywords: string[];
  error_categories: ErrorCategory[];
  suggested_mission: string;
  register_notes: string | null;
  model_used?: string;
}

export interface TranscribeResponse {
  transcript: string;
  temp_audio_id: string;
}

export interface SessionSaveResponse {
  note_path: string;
  note_filename: string;
  audio_files: string[];
  ffmpeg_used: boolean;
  markdown_preview: string;
  demo_mode: boolean;
  updated_cluster: Cluster;
}

export interface UserSettings {
  gemini_api_key: string;
  gemini_model: string;
  gemini_fallback_models: string[];
  obsidian_vault_dir: string;
  obsidian_audio_dir: string;
  whisper_model_id: string;
  demo_mode: boolean;
}

export interface WhisperModelCatalogItem {
  id: string;
  label: string;
  filename: string;
  url: string;
  approx_size_mb: number;
  downloaded: boolean;
  local_path: string | null;
}

export interface DownloadProgressEvent {
  model_id: string;
  downloaded_bytes: number;
  total_bytes: number;
  percent: number;
  done: boolean;
}

export interface ConfigStatusResponse {
  demo_mode: boolean;
  demo_env_forced: boolean;
  gemini: {
    configured: boolean;
    model: string;
    fallback_models: string[];
    issue: string | null;
    issue_en: string | null;
  };
  obsidian: {
    configured: boolean;
    issues: string[];
    issues_en: string[];
    ffmpeg_available: boolean;
  };
  whisper: {
    model: string;
    loaded: boolean;
    model_downloaded: boolean;
    model_path: string | null;
  };
}

export interface DashboardMissionItem {
  id: string;
  date: string;
  mode: PracticeMode;
  cluster_id: string;
  cluster_title: string;
  mission_24h: string;
  mission_done: boolean;
}

export interface DashboardSummary {
  total_sessions: number;
  oral_sessions: number;
  written_sessions: number;
  take2_completion_rate: number;
  unique_practice_days: number;
  last_session_date: string | null;
  error_breakdown: Array<{ category: ErrorCategory; count: number }>;
  missions: DashboardMissionItem[];
  missions_completed: number;
  missions_total: number;
  clusters_practiced: number;
  clusters_total: number;
}

export interface JapaneseToken {
  surface: string;
  reading: string | null;
  base_form: string | null;
  base_reading: string | null;
  has_kanji: boolean;
}

export interface AppUpdateInfo {
  currentVersion: string;
  version: string;
  date?: string;
  body?: string;
}

export interface UpdateDownloadProgress {
  downloadedBytes: number;
  totalBytes: number;
  percent: number;
}
