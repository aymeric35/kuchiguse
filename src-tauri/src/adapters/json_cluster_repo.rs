use std::fs;
use std::path::PathBuf;
use std::sync::Mutex;

use crate::domain::errors::{AppError, AppResult};
use crate::domain::models::{Cluster, ClusterUpsertPayload};
use crate::domain::sorting::sort_clusters_for_practice;

const DEFAULT_CLUSTERS_JSON: &str = include_str!("../../../data/clusters.json");

/// Atomic JSON CRUD repository preserving the strict 7-key clusters.json schema.
pub struct JsonClusterRepository {
    path: PathBuf,
    lock: Mutex<()>,
}

impl JsonClusterRepository {
    pub fn new(path: PathBuf) -> Self {
        Self {
            path,
            lock: Mutex::new(()),
        }
    }

    fn ensure_seeded_locked(&self) -> AppResult<()> {
        if !self.path.exists() {
            if let Some(parent) = self.path.parent() {
                fs::create_dir_all(parent)?;
            }
            fs::write(&self.path, DEFAULT_CLUSTERS_JSON)?;
        }
        Ok(())
    }

    fn read_locked(&self) -> AppResult<Vec<Cluster>> {
        self.ensure_seeded_locked()?;
        let raw = fs::read_to_string(&self.path)?;
        let clusters: Vec<Cluster> = serde_json::from_str(&raw)?;
        Ok(clusters)
    }

    fn write_locked(&self, clusters: &[Cluster]) -> AppResult<()> {
        if let Some(parent) = self.path.parent() {
            fs::create_dir_all(parent)?;
        }
        let json = serde_json::to_string_pretty(clusters)?;
        let tmp_path = self.path.with_extension("json.tmp");
        fs::write(&tmp_path, format!("{json}\n"))?;
        fs::rename(&tmp_path, &self.path)?;
        Ok(())
    }

    pub fn list_sorted(&self) -> AppResult<Vec<Cluster>> {
        let _guard = self.lock.lock().unwrap();
        let clusters = self.read_locked()?;
        Ok(sort_clusters_for_practice(clusters))
    }

    pub fn get_by_id(&self, cluster_id: &str) -> AppResult<Cluster> {
        let _guard = self.lock.lock().unwrap();
        let clusters = self.read_locked()?;
        clusters
            .into_iter()
            .find(|c| c.id == cluster_id)
            .ok_or_else(|| AppError::NotFound(format!("Cluster not found: '{cluster_id}'.")))
    }

    pub fn create(&self, payload: ClusterUpsertPayload) -> AppResult<Cluster> {
        let _guard = self.lock.lock().unwrap();
        let mut clusters = self.read_locked()?;
        let cluster = Cluster {
            id: payload.id.trim().to_lowercase(),
            title: payload.title.trim().to_string(),
            level: payload.level.trim().to_string(),
            forms: payload
                .forms
                .into_iter()
                .map(|f| f.trim().to_string())
                .filter(|f| !f.is_empty())
                .collect(),
            decision_rule: payload.decision_rule.trim().to_string(),
            sessions_count: 0,
            last_practiced: None,
        };
        cluster.validate().map_err(AppError::Validation)?;

        if clusters.iter().any(|c| c.id == cluster.id) {
            return Err(AppError::Conflict(format!(
                "Cluster '{}' already exists.",
                cluster.id
            )));
        }

        clusters.push(cluster.clone());
        self.write_locked(&clusters)?;
        Ok(cluster)
    }

    pub fn update(&self, cluster_id: &str, payload: ClusterUpsertPayload) -> AppResult<Cluster> {
        let _guard = self.lock.lock().unwrap();
        let mut clusters = self.read_locked()?;
        let idx = clusters
            .iter()
            .position(|c| c.id == cluster_id)
            .ok_or_else(|| AppError::NotFound(format!("Cluster not found: '{cluster_id}'.")))?;

        let new_id = payload.id.trim().to_lowercase();
        if new_id != cluster_id && clusters.iter().any(|c| c.id == new_id) {
            return Err(AppError::Conflict(format!(
                "Cluster '{new_id}' already exists."
            )));
        }

        let existing = &clusters[idx];
        let updated = Cluster {
            id: new_id,
            title: payload.title.trim().to_string(),
            level: payload.level.trim().to_string(),
            forms: payload
                .forms
                .into_iter()
                .map(|f| f.trim().to_string())
                .filter(|f| !f.is_empty())
                .collect(),
            decision_rule: payload.decision_rule.trim().to_string(),
            sessions_count: existing.sessions_count,
            last_practiced: existing.last_practiced.clone(),
        };
        updated.validate().map_err(AppError::Validation)?;

        clusters[idx] = updated.clone();
        self.write_locked(&clusters)?;
        Ok(updated)
    }

    pub fn delete(&self, cluster_id: &str) -> AppResult<()> {
        let _guard = self.lock.lock().unwrap();
        let mut clusters = self.read_locked()?;
        if clusters.len() <= 1 {
            return Err(AppError::Validation(
                "Cannot delete the last remaining cluster.".into(),
            ));
        }
        let orig_len = clusters.len();
        clusters.retain(|c| c.id != cluster_id);
        if clusters.len() == orig_len {
            return Err(AppError::NotFound(format!(
                "Cluster not found: '{cluster_id}'."
            )));
        }
        self.write_locked(&clusters)?;
        Ok(())
    }

    pub fn record_practice(&self, cluster_id: &str, practiced_date: &str) -> AppResult<Cluster> {
        let _guard = self.lock.lock().unwrap();
        let mut clusters = self.read_locked()?;
        let item = clusters
            .iter_mut()
            .find(|c| c.id == cluster_id)
            .ok_or_else(|| AppError::NotFound(format!("Cluster not found: '{cluster_id}'.")))?;
        item.sessions_count += 1;
        item.last_practiced = Some(practiced_date.to_string());
        let cloned = item.clone();
        self.write_locked(&clusters)?;
        Ok(cloned)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use tempfile::tempdir;

    #[test]
    fn seeds_defaults_and_supports_full_crud() {
        let dir = tempdir().unwrap();
        let repo = JsonClusterRepository::new(dir.path().join("clusters.json"));

        let initial = repo.list_sorted().unwrap();
        assert_eq!(initial.len(), 5);

        let created = repo
            .create(ClusterUpsertPayload {
                id: "obligation-advice".into(),
                title: "Obligation & Advice".into(),
                level: "N4/N3".into(),
                forms: vec!["〜べきだ".into(), "〜ほうがいい".into()],
                decision_rule: "Moral duty vs practical advice".into(),
            })
            .unwrap();
        assert_eq!(created.id, "obligation-advice");

        // Duplicate conflicts
        assert!(repo
            .create(ClusterUpsertPayload {
                id: "obligation-advice".into(),
                title: "Dup".into(),
                level: "N4".into(),
                forms: vec!["〜べきだ".into()],
                decision_rule: "Duplicate".into(),
            })
            .is_err());

        let practiced = repo
            .record_practice("obligation-advice", "2026-12-15")
            .unwrap();
        assert_eq!(practiced.sessions_count, 1);

        // Update preserves stats
        let updated = repo
            .update(
                "obligation-advice",
                ClusterUpsertPayload {
                    id: "obligation-advice".into(),
                    title: "Obligation Updated".into(),
                    level: "N3".into(),
                    forms: vec!["〜べきだ".into(), "〜なければならない".into()],
                    decision_rule: "Updated rule".into(),
                },
            )
            .unwrap();
        assert_eq!(updated.sessions_count, 1);
        assert_eq!(updated.last_practiced.as_deref(), Some("2026-12-15"));

        repo.delete("obligation-advice").unwrap();
        assert_eq!(repo.list_sorted().unwrap().len(), 5);
    }
}
