use std::fs;
use std::path::PathBuf;
use std::sync::Mutex;

use crate::domain::errors::{AppError, AppResult};
use crate::domain::models::HistoryEntry;

/// Append-only JSON repository for zero-DB progress dashboard & 24h missions checklist.
pub struct JsonHistoryRepository {
    path: PathBuf,
    lock: Mutex<()>,
}

impl JsonHistoryRepository {
    pub fn new(path: PathBuf) -> Self {
        Self {
            path,
            lock: Mutex::new(()),
        }
    }

    fn read_locked(&self) -> AppResult<Vec<HistoryEntry>> {
        if !self.path.exists() {
            return Ok(Vec::new());
        }
        let raw = fs::read_to_string(&self.path)?;
        let entries: Vec<HistoryEntry> = serde_json::from_str(&raw)?;
        Ok(entries)
    }

    fn write_locked(&self, entries: &[HistoryEntry]) -> AppResult<()> {
        if let Some(parent) = self.path.parent() {
            fs::create_dir_all(parent)?;
        }
        let json = serde_json::to_string_pretty(entries)?;
        let tmp_path = self.path.with_extension("json.tmp");
        fs::write(&tmp_path, format!("{json}\n"))?;
        fs::rename(&tmp_path, &self.path)?;
        Ok(())
    }

    pub fn list_entries(&self) -> AppResult<Vec<HistoryEntry>> {
        let _guard = self.lock.lock().unwrap();
        self.read_locked()
    }

    pub fn append_entry(&self, entry: HistoryEntry) -> AppResult<HistoryEntry> {
        let _guard = self.lock.lock().unwrap();
        let mut entries = self.read_locked()?;
        entries.push(entry.clone());
        self.write_locked(&entries)?;
        Ok(entry)
    }

    pub fn toggle_mission(&self, entry_id: &str, done: bool) -> AppResult<HistoryEntry> {
        let _guard = self.lock.lock().unwrap();
        let mut entries = self.read_locked()?;
        let found = entries
            .iter_mut()
            .find(|e| e.id == entry_id)
            .ok_or_else(|| AppError::NotFound(format!("History entry not found: '{entry_id}'.")))?;
        found.mission_done = done;
        let cloned = found.clone();
        self.write_locked(&entries)?;
        Ok(cloned)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::domain::models::PracticeMode;
    use tempfile::tempdir;

    #[test]
    fn appends_and_toggles_missions() {
        let dir = tempdir().unwrap();
        let repo = JsonHistoryRepository::new(dir.path().join("history.json"));
        assert!(repo.list_entries().unwrap().is_empty());

        repo.append_entry(HistoryEntry {
            id: "entry-1".into(),
            date: "2026-12-15".into(),
            timestamp: "2026-12-15T12:00:00".into(),
            mode: PracticeMode::Oral,
            written_format: None,
            register_style: None,
            cluster_id: "supposition-ouidire".into(),
            cluster_title: "Supposition".into(),
            topic: "Rain".into(),
            error_categories: vec!["particules".into()],
            take2_completed: true,
            mission_24h: "雨が降りそう".into(),
            mission_done: false,
            note_filename: None,
        })
        .unwrap();

        let toggled = repo.toggle_mission("entry-1", true).unwrap();
        assert!(toggled.mission_done);
        assert!(repo.list_entries().unwrap()[0].mission_done);
    }
}
