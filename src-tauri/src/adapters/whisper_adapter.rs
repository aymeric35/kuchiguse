use std::fs::{self, OpenOptions};
use std::io::Write;
use std::path::{Path, PathBuf};
use std::sync::Mutex;

use uuid::Uuid;
use whisper_rs::{FullParams, SamplingStrategy, WhisperContext, WhisperContextParameters};

use crate::domain::errors::{AppError, AppResult};
use crate::domain::models::TranscribeResponse;

pub const WHISPER_SAMPLE_RATE: u32 = 16_000;

/// Pure Rust 16kHz mono 16-bit PCM WAV encoder (zero ffmpeg dependency!).
pub fn encode_pcm_f32_to_wav(samples: &[f32], sample_rate: u32) -> Vec<u8> {
    let num_samples = samples.len() as u32;
    let data_bytes = num_samples * 2;
    let riff_size = 36 + data_bytes;

    let mut buf = Vec::with_capacity((44 + data_bytes) as usize);
    buf.extend_from_slice(b"RIFF");
    buf.extend_from_slice(&riff_size.to_le_bytes());
    buf.extend_from_slice(b"WAVE");
    buf.extend_from_slice(b"fmt ");
    buf.extend_from_slice(&16u32.to_le_bytes()); // PCM chunk size
    buf.extend_from_slice(&1u16.to_le_bytes()); // PCM format
    buf.extend_from_slice(&1u16.to_le_bytes()); // mono
    buf.extend_from_slice(&sample_rate.to_le_bytes());
    buf.extend_from_slice(&(sample_rate * 2).to_le_bytes()); // byte rate
    buf.extend_from_slice(&2u16.to_le_bytes()); // block align
    buf.extend_from_slice(&16u16.to_le_bytes()); // bits per sample
    buf.extend_from_slice(b"data");
    buf.extend_from_slice(&data_bytes.to_le_bytes());

    for &s in samples {
        let clamped = s.clamp(-1.0, 1.0);
        let i16_val = (clamped * 32767.0).round() as i16;
        buf.extend_from_slice(&i16_val.to_le_bytes());
    }
    buf
}

struct LoadedModel {
    path: PathBuf,
    ctx: WhisperContext,
}

/// Strictly lazy-loaded whisper-rs adapter + temporary WAV audio manager.
/// Never loads any Whisper weights at app startup — only on the first transcription call.
pub struct WhisperRsAdapter {
    temp_dir: PathBuf,
    loaded: Mutex<Option<LoadedModel>>,
}

impl WhisperRsAdapter {
    pub fn new(temp_dir: PathBuf) -> Self {
        Self {
            temp_dir,
            loaded: Mutex::new(None),
        }
    }

    pub fn is_loaded(&self) -> bool {
        self.loaded.lock().unwrap().is_some()
    }

    pub fn save_temp_wav(&self, samples: &[f32]) -> AppResult<(String, PathBuf)> {
        if samples.len() < 800 {
            return Err(AppError::Audio(
                "Recording is empty or too short (< 0.05s). Check your microphone and try again."
                    .into(),
            ));
        }
        fs::create_dir_all(&self.temp_dir)?;
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            let _ = fs::set_permissions(&self.temp_dir, fs::Permissions::from_mode(0o700));
        }
        let audio_id = Uuid::new_v4().simple().to_string();
        let dest = self.temp_dir.join(format!("{audio_id}.wav"));
        let wav_bytes = encode_pcm_f32_to_wav(samples, WHISPER_SAMPLE_RATE);
        let mut opts = OpenOptions::new();
        opts.write(true).create(true).truncate(true);
        #[cfg(unix)]
        {
            use std::os::unix::fs::OpenOptionsExt;
            opts.mode(0o600);
        }
        let mut file = opts.open(&dest)?;
        file.write_all(&wav_bytes)?;
        Ok((audio_id, dest))
    }

    pub fn get_temp_audio_path(&self, temp_audio_id: &str) -> Option<PathBuf> {
        if temp_audio_id.len() != 32 || !temp_audio_id.chars().all(|c| c.is_ascii_hexdigit()) {
            return None;
        }
        let path = self.temp_dir.join(format!("{temp_audio_id}.wav"));
        if path.exists() {
            Some(path)
        } else {
            None
        }
    }

    pub fn transcribe_pcm(
        &self,
        model_path: &Path,
        samples: &[f32],
    ) -> AppResult<TranscribeResponse> {
        if !model_path.exists() {
            return Err(AppError::Configuration(format!(
                "Whisper model file not found at '{}'. Open Settings to download kotoba-whisper-v2.0-ggml first (or enable Demo Mode).",
                model_path.display()
            )));
        }

        let (temp_audio_id, _wav_path) = self.save_temp_wav(samples)?;

        let mut guard = self.loaded.lock().unwrap();
        let needs_load = match guard.as_ref() {
            Some(m) => m.path != model_path,
            None => true,
        };
        if needs_load {
            let params = WhisperContextParameters::default();
            let path_str = model_path.to_str().ok_or_else(|| {
                AppError::Audio("Whisper model path contains invalid UTF-8.".into())
            })?;
            let ctx = WhisperContext::new_with_params(path_str, params)
                .map_err(|e| AppError::Audio(format!("Failed to load Whisper model: {e}")))?;
            *guard = Some(LoadedModel {
                path: model_path.to_path_buf(),
                ctx,
            });
        }

        let loaded = guard.as_ref().unwrap();
        let mut state = loaded
            .ctx
            .create_state()
            .map_err(|e| AppError::Audio(format!("Failed to initialize Whisper state: {e}")))?;

        let mut params = FullParams::new(SamplingStrategy::Greedy { best_of: 1 });
        params.set_language(Some("ja"));
        params.set_translate(false);
        params.set_no_context(true);
        params.set_print_special(false);
        params.set_print_progress(false);
        params.set_print_realtime(false);
        params.set_print_timestamps(false);

        state
            .full(params, samples)
            .map_err(|e| AppError::Audio(format!("Whisper inference failed: {e}")))?;

        let num_segments = state.full_n_segments();
        let mut transcript = String::new();
        for idx in 0..num_segments {
            if let Some(seg) = state.get_segment(idx) {
                if let Ok(text) = seg.to_str_lossy() {
                    transcript.push_str(text.trim());
                }
            }
        }

        Ok(TranscribeResponse {
            transcript: transcript.trim().to_string(),
            temp_audio_id,
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use tempfile::tempdir;

    #[test]
    fn encodes_valid_16khz_mono_wav_header_and_is_strictly_lazy() {
        let dir = tempdir().unwrap();
        let adapter = WhisperRsAdapter::new(dir.path().to_path_buf());
        assert!(!adapter.is_loaded());

        // Rejects tiny audio
        assert!(adapter.save_temp_wav(&[0.0; 100]).is_err());

        // Rejects path traversal
        assert!(adapter.get_temp_audio_path("../etc/passwd").is_none());

        // Valid 1s sine wave
        let samples: Vec<f32> = (0..16_000)
            .map(|i| (2.0 * std::f32::consts::PI * 440.0 * (i as f32) / 16_000.0).sin() * 0.5)
            .collect();
        let (id, path) = adapter.save_temp_wav(&samples).unwrap();
        assert_eq!(adapter.get_temp_audio_path(&id), Some(path.clone()));

        let bytes = fs::read(&path).unwrap();
        assert_eq!(&bytes[0..4], b"RIFF");
        assert_eq!(&bytes[8..12], b"WAVE");
        assert_eq!(bytes.len(), 44 + 16_000 * 2);
        assert!(!adapter.is_loaded());
    }
}
