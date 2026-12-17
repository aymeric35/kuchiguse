use std::fs::{self, OpenOptions};
use std::io::Write;
use std::path::PathBuf;
use std::sync::Mutex;

use crate::domain::errors::AppResult;
use crate::domain::models::UserSettings;

/// Atomic JSON settings store located in the OS app_config_dir.
pub struct SettingsStore {
    path: PathBuf,
    lock: Mutex<()>,
}

impl SettingsStore {
    pub fn new(path: PathBuf) -> Self {
        Self {
            path,
            lock: Mutex::new(()),
        }
    }

    pub fn load(&self) -> AppResult<UserSettings> {
        let _guard = self.lock.lock().unwrap();
        if !self.path.exists() {
            return Ok(UserSettings::default());
        }
        let raw = fs::read_to_string(&self.path)?;
        let parsed: UserSettings = serde_json::from_str(&raw)?;
        Ok(parsed)
    }

    pub fn save(&self, settings: &UserSettings) -> AppResult<()> {
        let _guard = self.lock.lock().unwrap();
        if let Some(parent) = self.path.parent() {
            fs::create_dir_all(parent)?;
        }
        let json = serde_json::to_string_pretty(settings)?;
        let tmp_path = self.path.with_extension("json.tmp");
        write_private_file(&tmp_path, format!("{json}\n").as_bytes())?;
        fs::rename(&tmp_path, &self.path)?;
        Ok(())
    }
}

/// Writes bytes to a file restricted to owner read/write (0o600) on Unix
/// so local API keys are never readable by other OS users.
fn write_private_file(path: &PathBuf, bytes: &[u8]) -> std::io::Result<()> {
    let mut opts = OpenOptions::new();
    opts.write(true).create(true).truncate(true);

    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        opts.mode(0o600);
    }

    let mut file = opts.open(path)?;

    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        file.set_permissions(fs::Permissions::from_mode(0o600))?;
    }

    file.write_all(bytes)?;
    file.sync_all()?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use tempfile::tempdir;

    #[test]
    fn loads_default_then_persists_settings_atomically() {
        let dir = tempdir().unwrap();
        let settings_path = dir.path().join("settings.json");
        let store = SettingsStore::new(settings_path.clone());
        let initial = store.load().unwrap();
        assert!(!initial.has_valid_api_key());
        assert_eq!(initial.gemini_model, "gemini-4-hydrogen");

        let mut updated = initial;
        updated.gemini_api_key = "AIza-fake-test-key".into();
        updated.obsidian_vault_dir = "/tmp/vault".into();
        store.save(&updated).unwrap();

        let reloaded = store.load().unwrap();
        assert!(reloaded.has_valid_api_key());
        assert_eq!(reloaded.obsidian_vault_dir, "/tmp/vault");

        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            let mode = fs::metadata(&settings_path).unwrap().permissions().mode() & 0o777;
            assert_eq!(mode, 0o600);
        }
    }
}
