use serde::{Deserialize, Serialize};

pub const DEFAULT_GEMINI_MODEL: &str = "gemini-4-hydrogen";
pub const DEFAULT_FALLBACK_MODELS: &[&str] = &[
    "gemini-3-flash-preview",
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash-lite",
];

pub const ALLOWED_ERROR_CATEGORIES: &[&str] = &[
    "particules",
    "conjugaison",
    "choix-nuance",
    "calque-fr",
    "registre",
    "vocabulaire",
];

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize, Default)]
#[serde(rename_all = "lowercase")]
pub enum LangCode {
    #[default]
    En,
    Fr,
}

impl LangCode {
    pub fn is_fr(self) -> bool {
        matches!(self, Self::Fr)
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize, Default)]
#[serde(rename_all = "lowercase")]
pub enum PracticeMode {
    #[default]
    Oral,
    Written,
}

impl PracticeMode {
    pub fn as_str(self) -> &'static str {
        match self {
            Self::Oral => "oral",
            Self::Written => "written",
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum WrittenFormat {
    QuickMessage,
    MiniJournal,
    BusinessEmail,
}

impl WrittenFormat {
    pub fn as_str(self) -> &'static str {
        match self {
            Self::QuickMessage => "quick-message",
            Self::MiniJournal => "mini-journal",
            Self::BusinessEmail => "business-email",
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum JapaneseRegister {
    Casual,
    Polite,
    Business,
}

impl JapaneseRegister {
    pub fn as_str(self) -> &'static str {
        match self {
            Self::Casual => "casual",
            Self::Polite => "polite",
            Self::Business => "business",
        }
    }
}

/// Strict 7-key cluster schema matching data/clusters.json.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct Cluster {
    pub id: String,
    pub title: String,
    pub level: String,
    pub forms: Vec<String>,
    pub decision_rule: String,
    #[serde(default)]
    pub sessions_count: u32,
    #[serde(default)]
    pub last_practiced: Option<String>,
}

impl Cluster {
    pub fn validate(&self) -> Result<(), String> {
        let id = self.id.trim();
        if id.len() < 2 || id.len() > 64 {
            return Err("Cluster id must be between 2 and 64 characters.".into());
        }
        if !id
            .chars()
            .all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || c == '-')
            || id.starts_with('-')
            || id.ends_with('-')
            || id.contains("--")
        {
            return Err(
                "Cluster id must be lowercase kebab-case (letters, digits, single hyphens).".into(),
            );
        }
        if self.title.trim().len() < 2 {
            return Err("Cluster title must be at least 2 characters.".into());
        }
        if self.level.trim().is_empty() {
            return Err("Cluster level is required.".into());
        }
        let non_empty_forms: Vec<&str> = self
            .forms
            .iter()
            .map(|f| f.trim())
            .filter(|f| !f.is_empty())
            .collect();
        if non_empty_forms.is_empty() {
            return Err("Cluster must contain at least one grammar form.".into());
        }
        if self.decision_rule.trim().len() < 4 {
            return Err("Decision rule must be at least 4 characters.".into());
        }
        Ok(())
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ClusterUpsertPayload {
    pub id: String,
    pub title: String,
    pub level: String,
    pub forms: Vec<String>,
    pub decision_rule: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct DrillCard {
    pub context_fr: String,
    pub target_form: String,
    pub natural_jp: String,
    pub explanation_fr: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct DrillResult {
    pub cards: Vec<DrillCard>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct DrillGenerateResponse {
    pub cluster_id: String,
    pub model_used: String,
    pub cards: Vec<DrillCard>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct StructureError {
    #[serde(default)]
    pub original: String,
    #[serde(default)]
    pub corrected: String,
    #[serde(default)]
    pub reason: String,
}

#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct FeedbackResult {
    #[serde(default)]
    pub structure_errors: Vec<StructureError>,
    #[serde(default)]
    pub native_version: String,
    #[serde(default)]
    pub missed_opportunities: Vec<String>,
    #[serde(default)]
    pub take2_keywords: Vec<String>,
    #[serde(default)]
    pub error_categories: Vec<String>,
    #[serde(default)]
    pub suggested_mission: String,
    #[serde(default)]
    pub register_notes: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct FeedbackWithModel {
    #[serde(flatten)]
    pub feedback: FeedbackResult,
    pub model_used: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct TranscribeResponse {
    pub transcript: String,
    pub temp_audio_id: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct HistoryEntry {
    pub id: String,
    pub date: String,
    pub timestamp: String,
    pub mode: PracticeMode,
    #[serde(default)]
    pub written_format: Option<WrittenFormat>,
    #[serde(default)]
    pub register_style: Option<JapaneseRegister>,
    pub cluster_id: String,
    pub cluster_title: String,
    #[serde(default)]
    pub topic: String,
    #[serde(default)]
    pub error_categories: Vec<String>,
    #[serde(default)]
    pub take2_completed: bool,
    #[serde(default)]
    pub mission_24h: String,
    #[serde(default)]
    pub mission_done: bool,
    #[serde(default)]
    pub note_filename: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SessionExportData {
    pub session_date: String,
    pub mode: PracticeMode,
    pub written_format: Option<WrittenFormat>,
    pub register_style: Option<JapaneseRegister>,
    pub cluster: Cluster,
    pub topic: String,
    pub take1_text: String,
    pub self_audit: String,
    pub feedback: FeedbackResult,
    pub take2_text: Option<String>,
    pub mission_24h: String,
    pub take1_audio_filename: Option<String>,
    pub take2_audio_filename: Option<String>,
    pub lang: LangCode,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SessionSaveResponse {
    pub note_path: String,
    pub note_filename: String,
    pub audio_files: Vec<String>,
    pub ffmpeg_used: bool,
    pub markdown_preview: String,
    pub demo_mode: bool,
    pub updated_cluster: Cluster,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct UserSettings {
    #[serde(default)]
    pub gemini_api_key: String,
    #[serde(default = "default_gemini_model")]
    pub gemini_model: String,
    #[serde(default = "default_fallback_models")]
    pub gemini_fallback_models: Vec<String>,
    #[serde(default)]
    pub obsidian_vault_dir: String,
    #[serde(default)]
    pub obsidian_audio_dir: String,
    #[serde(default)]
    pub whisper_model_id: String,
    #[serde(default)]
    pub demo_mode: bool,
}

fn default_gemini_model() -> String {
    DEFAULT_GEMINI_MODEL.to_string()
}

fn default_fallback_models() -> Vec<String> {
    DEFAULT_FALLBACK_MODELS
        .iter()
        .map(|s| (*s).to_string())
        .collect()
}

impl Default for UserSettings {
    fn default() -> Self {
        Self {
            gemini_api_key: String::new(),
            gemini_model: default_gemini_model(),
            gemini_fallback_models: default_fallback_models(),
            obsidian_vault_dir: String::new(),
            obsidian_audio_dir: String::new(),
            whisper_model_id: "kotoba-whisper-v2.0-q5".to_string(),
            demo_mode: false,
        }
    }
}

impl UserSettings {
    pub fn model_chain(&self) -> Vec<String> {
        let primary = if self.gemini_model.trim().is_empty() {
            DEFAULT_GEMINI_MODEL.to_string()
        } else {
            self.gemini_model.trim().to_string()
        };
        let mut chain = vec![primary];
        for m in &self.gemini_fallback_models {
            let clean = m.trim();
            if !clean.is_empty() && !chain.iter().any(|x| x == clean) {
                chain.push(clean.to_string());
            }
        }
        chain
    }

    pub fn has_valid_api_key(&self) -> bool {
        let key = self.gemini_api_key.trim();
        !key.is_empty()
            && !key.eq_ignore_ascii_case("your_gemini_api_key_here")
            && !key.to_lowercase().contains("your_gemini")
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct WhisperModelCatalogItem {
    pub id: String,
    pub label: String,
    pub filename: String,
    pub url: String,
    pub approx_size_mb: u32,
    pub downloaded: bool,
    pub local_path: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct DownloadProgressEvent {
    pub model_id: String,
    pub downloaded_bytes: u64,
    pub total_bytes: u64,
    pub percent: u8,
    pub done: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct GeminiConfigStatus {
    pub configured: bool,
    pub model: String,
    pub fallback_models: Vec<String>,
    pub issue: Option<String>,
    pub issue_en: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ObsidianConfigStatus {
    pub configured: bool,
    pub issues: Vec<String>,
    pub issues_en: Vec<String>,
    pub ffmpeg_available: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct WhisperConfigStatus {
    pub model: String,
    pub loaded: bool,
    pub model_downloaded: bool,
    pub model_path: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ConfigStatusResponse {
    pub demo_mode: bool,
    pub demo_env_forced: bool,
    pub gemini: GeminiConfigStatus,
    pub obsidian: ObsidianConfigStatus,
    pub whisper: WhisperConfigStatus,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct JapaneseToken {
    /// Exact surface slice from the original text (lossless concatenation).
    pub surface: String,
    /// Hiragana reading for kanji-bearing tokens (None for pure kana/punctuation/unknown).
    pub reading: Option<String>,
    /// Dictionary/base form when conjugated or inflected (e.g., 遅れ -> 遅れる).
    pub base_form: Option<String>,
    /// Hiragana reading of the base form when `base_form` is present.
    pub base_reading: Option<String>,
    /// True if `surface` contains at least one kanji character.
    pub has_kanji: bool,
}

pub fn normalize_error_categories(categories: &[String]) -> Vec<String> {
    let mut out = Vec::new();
    for cat in categories {
        let clean = cat.trim().to_lowercase();
        if ALLOWED_ERROR_CATEGORIES.contains(&clean.as_str()) && !out.contains(&clean) {
            out.push(clean);
        }
    }
    out
}
