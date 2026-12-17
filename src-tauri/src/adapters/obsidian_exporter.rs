use std::fs;
use std::path::{Path, PathBuf};

use chrono::Local;

use crate::domain::errors::{AppError, AppResult};
use crate::domain::markdown::render_session_markdown;
use crate::domain::models::{
    LangCode, ObsidianConfigStatus, PracticeMode, SessionExportData, UserSettings,
};

pub struct ObsidianVaultExporter;

impl ObsidianVaultExporter {
    pub fn get_config_status(settings: &UserSettings) -> ObsidianConfigStatus {
        let mut issues_fr = Vec::new();
        let mut issues_en = Vec::new();

        for (label, raw) in [
            ("Obsidian Vault folder", settings.obsidian_vault_dir.trim()),
            ("Obsidian Audio folder", settings.obsidian_audio_dir.trim()),
        ] {
            if raw.is_empty() {
                issues_fr.push(format!("{label} non configuré dans Réglages"));
                issues_en.push(format!("{label} not configured in Settings"));
            } else {
                let p = Path::new(raw);
                if !p.exists() && !p.parent().map(Path::exists).unwrap_or(false) {
                    issues_fr.push(format!("{label} introuvable ({raw})"));
                    issues_en.push(format!("{label} not found ({raw})"));
                }
            }
        }

        ObsidianConfigStatus {
            configured: issues_fr.is_empty(),
            issues: issues_fr,
            issues_en,
            ffmpeg_available: false, // Pure Rust WAV export requires zero ffmpeg
        }
    }

    fn validate_dir(label: &str, raw: &str, lang: LangCode) -> AppResult<PathBuf> {
        let trimmed = raw.trim();
        if trimmed.is_empty() {
            return Err(AppError::Configuration(if lang.is_fr() {
                format!("{label} non configuré. Sélectionnez votre dossier Obsidian dans Réglages.")
            } else {
                format!("{label} is not configured. Pick your Obsidian folder in Settings.")
            }));
        }
        let path = PathBuf::from(trimmed);
        if path.exists() {
            if !path.is_dir() {
                return Err(AppError::Configuration(format!(
                    "{label} ({trimmed}) is not a directory."
                )));
            }
        } else {
            if !path.parent().map(Path::exists).unwrap_or(false) {
                return Err(AppError::Configuration(format!(
                    "{label} parent folder does not exist: {trimmed}"
                )));
            }
            fs::create_dir_all(&path)?;
        }
        Ok(path)
    }

    pub fn export_session(
        settings: &UserSettings,
        mut data: SessionExportData,
        take1_temp_audio: Option<PathBuf>,
        take2_temp_audio: Option<PathBuf>,
    ) -> AppResult<(String, String, Vec<String>, String)> {
        let vault_dir = Self::validate_dir(
            "Obsidian Vault folder",
            &settings.obsidian_vault_dir,
            data.lang,
        )?;
        let audio_dir = if take1_temp_audio.is_some() || take2_temp_audio.is_some() {
            Some(Self::validate_dir(
                "Obsidian Audio folder",
                &settings.obsidian_audio_dir,
                data.lang,
            )?)
        } else {
            None
        };

        let now = Local::now();
        let ts = now.format("%Y-%m-%d_%H%M%S").to_string();
        let slug: String = data
            .cluster
            .id
            .chars()
            .map(|c| {
                if c.is_ascii_alphanumeric() || c == '-' || c == '_' {
                    c
                } else {
                    '-'
                }
            })
            .collect();

        let mut audio_files = Vec::new();
        if let (Some(src1), Some(ref a_dir)) = (take1_temp_audio, &audio_dir) {
            let name = format!("{ts}_{slug}_prise1.wav");
            fs::copy(&src1, a_dir.join(&name))
                .map_err(|e| AppError::Export(format!("Failed copying Take 1 audio: {e}")))?;
            data.take1_audio_filename = Some(name.clone());
            audio_files.push(name);
        }
        if let (Some(src2), Some(ref a_dir)) = (take2_temp_audio, &audio_dir) {
            let name = format!("{ts}_{slug}_prise2.wav");
            fs::copy(&src2, a_dir.join(&name))
                .map_err(|e| AppError::Export(format!("Failed copying Take 2 audio: {e}")))?;
            data.take2_audio_filename = Some(name.clone());
            audio_files.push(name);
        }

        let markdown = render_session_markdown(&data);
        let mode_suffix = match data.mode {
            PracticeMode::Oral => "oral",
            PracticeMode::Written => "written",
        };
        let note_filename = format!("{ts}_{slug}_{mode_suffix}.md");
        let note_path = vault_dir.join(&note_filename);
        fs::write(&note_path, &markdown)
            .map_err(|e| AppError::Export(format!("Failed writing Markdown note: {e}")))?;

        Ok((
            note_path.to_string_lossy().to_string(),
            note_filename,
            audio_files,
            markdown,
        ))
    }
}
