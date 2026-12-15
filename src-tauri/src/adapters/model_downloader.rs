use std::fs::{self, File};
use std::io::Write;
use std::path::{Path, PathBuf};

use futures_util::StreamExt;

use crate::domain::errors::{AppError, AppResult};
use crate::domain::models::{DownloadProgressEvent, WhisperModelCatalogItem};

struct ModelSpec {
    id: &'static str,
    label: &'static str,
    filename: &'static str,
    url: &'static str,
    approx_size_mb: u32,
}

const MODEL_CATALOG: &[ModelSpec] = &[
    ModelSpec {
        id: "kotoba-whisper-v2.0-q5",
        label: "Kotoba Whisper v2.0 Q5_0 (Recommended — Fast & Compact, ~530 MB)",
        filename: "ggml-kotoba-whisper-v2.0-q5_0.bin",
        url: "https://huggingface.co/kotoba-tech/kotoba-whisper-v2.0-ggml/resolve/main/ggml-kotoba-whisper-v2.0-q5_0.bin",
        approx_size_mb: 530,
    },
    ModelSpec {
        id: "kotoba-whisper-v2.0",
        label: "Kotoba Whisper v2.0 Full FP16 (Highest Accuracy, ~1.5 GB)",
        filename: "ggml-kotoba-whisper-v2.0.bin",
        url: "https://huggingface.co/kotoba-tech/kotoba-whisper-v2.0-ggml/resolve/main/ggml-kotoba-whisper-v2.0.bin",
        approx_size_mb: 1510,
    },
];

pub struct ModelManager {
    models_dir: PathBuf,
}

impl ModelManager {
    pub fn new(models_dir: PathBuf) -> Self {
        Self { models_dir }
    }

    pub fn list_catalog(&self) -> Vec<WhisperModelCatalogItem> {
        MODEL_CATALOG
            .iter()
            .map(|spec| {
                let path = self.models_dir.join(spec.filename);
                let downloaded =
                    path.exists() && path.metadata().map(|m| m.len() > 1024).unwrap_or(false);
                WhisperModelCatalogItem {
                    id: spec.id.to_string(),
                    label: spec.label.to_string(),
                    filename: spec.filename.to_string(),
                    url: spec.url.to_string(),
                    approx_size_mb: spec.approx_size_mb,
                    downloaded,
                    local_path: if downloaded {
                        Some(path.to_string_lossy().to_string())
                    } else {
                        None
                    },
                }
            })
            .collect()
    }

    pub fn resolve_model_path(&self, model_id: &str) -> Option<PathBuf> {
        let spec = MODEL_CATALOG
            .iter()
            .find(|s| s.id == model_id)
            .or_else(|| MODEL_CATALOG.first())?;
        let path = self.models_dir.join(spec.filename);
        if path.exists() {
            Some(path)
        } else {
            None
        }
    }

    pub fn model_filename_for_id(&self, model_id: &str) -> AppResult<(&'static str, &'static str)> {
        let spec = MODEL_CATALOG
            .iter()
            .find(|s| s.id == model_id)
            .ok_or_else(|| {
                AppError::NotFound(format!("Unknown Whisper model id: '{model_id}'."))
            })?;
        Ok((spec.filename, spec.url))
    }

    pub async fn download_model<F>(&self, model_id: &str, mut on_progress: F) -> AppResult<PathBuf>
    where
        F: FnMut(DownloadProgressEvent),
    {
        let (filename, url) = self.model_filename_for_id(model_id)?;
        fs::create_dir_all(&self.models_dir)?;

        let final_path = self.models_dir.join(filename);
        if final_path.exists() {
            let size = final_path.metadata()?.len();
            on_progress(DownloadProgressEvent {
                model_id: model_id.to_string(),
                downloaded_bytes: size,
                total_bytes: size,
                percent: 100,
                done: true,
            });
            return Ok(final_path);
        }

        let part_path = self.models_dir.join(format!("{filename}.part"));
        let client = reqwest::Client::new();
        let response = client
            .get(url)
            .send()
            .await
            .map_err(|e| AppError::Upstream(format!("Failed to start model download: {e}")))?;

        if !response.status().is_success() {
            return Err(AppError::Upstream(format!(
                "Hugging Face returned HTTP {} while downloading {filename}.",
                response.status()
            )));
        }

        let total_bytes = response.content_length().unwrap_or(0);
        let mut file = File::create(&part_path)?;
        let mut downloaded: u64 = 0;
        let mut last_percent: u8 = 0;
        let mut stream = response.bytes_stream();

        while let Some(chunk) = stream.next().await {
            let bytes = chunk
                .map_err(|e| AppError::Upstream(format!("Model download interrupted: {e}")))?;
            file.write_all(&bytes)?;
            downloaded += bytes.len() as u64;

            let pct = if total_bytes > 0 {
                ((downloaded as f64 / total_bytes as f64) * 100.0).min(99.0) as u8
            } else {
                0
            };
            if pct != last_percent || downloaded == bytes.len() as u64 {
                last_percent = pct;
                on_progress(DownloadProgressEvent {
                    model_id: model_id.to_string(),
                    downloaded_bytes: downloaded,
                    total_bytes,
                    percent: pct,
                    done: false,
                });
            }
        }

        file.flush()?;
        drop(file);
        fs::rename(&part_path, &final_path)?;

        on_progress(DownloadProgressEvent {
            model_id: model_id.to_string(),
            downloaded_bytes: downloaded,
            total_bytes: total_bytes.max(downloaded),
            percent: 100,
            done: true,
        });

        Ok(final_path)
    }

    pub fn delete_model(&self, model_id: &str) -> AppResult<()> {
        let (filename, _) = self.model_filename_for_id(model_id)?;
        let path: &Path = &self.models_dir.join(filename);
        if path.exists() {
            fs::remove_file(path)?;
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use tempfile::tempdir;

    #[test]
    fn lists_catalog_and_detects_local_file() {
        let dir = tempdir().unwrap();
        let manager = ModelManager::new(dir.path().to_path_buf());

        let list = manager.list_catalog();
        assert_eq!(list.len(), 2);
        assert!(list.iter().all(|m| !m.downloaded));

        // Simulate downloaded file
        let fake_path = dir.path().join(&list[0].filename);
        fs::write(&fake_path, vec![0u8; 2048]).unwrap();

        let list2 = manager.list_catalog();
        assert!(list2[0].downloaded);
        assert_eq!(
            manager.resolve_model_path(&list[0].id),
            Some(fake_path.clone())
        );

        manager.delete_model(&list[0].id).unwrap();
        assert!(!fake_path.exists());
    }
}
