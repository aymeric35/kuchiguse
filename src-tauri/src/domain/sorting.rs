use std::collections::{BTreeSet, HashMap};

use serde::{Deserialize, Serialize};

use crate::domain::models::{Cluster, HistoryEntry, PracticeMode};

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ErrorBreakdownItem {
    pub category: String,
    pub count: usize,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct DashboardMissionItem {
    pub id: String,
    pub date: String,
    pub mode: PracticeMode,
    pub cluster_id: String,
    pub cluster_title: String,
    pub mission_24h: String,
    pub mission_done: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct DashboardSummary {
    pub total_sessions: usize,
    pub oral_sessions: usize,
    pub written_sessions: usize,
    pub take2_completion_rate: u32,
    pub unique_practice_days: usize,
    pub last_session_date: Option<String>,
    pub error_breakdown: Vec<ErrorBreakdownItem>,
    pub missions: Vec<DashboardMissionItem>,
    pub missions_completed: usize,
    pub missions_total: usize,
    pub clusters_practiced: usize,
    pub clusters_total: usize,
}

/// Sort clusters by sessions_count ascending, then last_practiced (None first, then oldest ISO date).
pub fn sort_clusters_for_practice(mut clusters: Vec<Cluster>) -> Vec<Cluster> {
    clusters.sort_by(|a, b| {
        a.sessions_count
            .cmp(&b.sessions_count)
            .then_with(|| a.last_practiced.is_some().cmp(&b.last_practiced.is_some()))
            .then_with(|| {
                a.last_practiced
                    .as_deref()
                    .unwrap_or("")
                    .cmp(b.last_practiced.as_deref().unwrap_or(""))
            })
    });
    clusters
}

/// Compute zero-DB dashboard stats from clusters + append-only history entries.
pub fn compute_dashboard_summary(
    clusters: &[Cluster],
    history: &[HistoryEntry],
) -> DashboardSummary {
    let total_sessions = history.len();
    let oral_sessions = history
        .iter()
        .filter(|h| h.mode == PracticeMode::Oral)
        .count();
    let written_sessions = history
        .iter()
        .filter(|h| h.mode == PracticeMode::Written)
        .count();
    let take2_completed = history.iter().filter(|h| h.take2_completed).count();

    let mut err_counts: HashMap<String, usize> = HashMap::new();
    for entry in history {
        for cat in &entry.error_categories {
            *err_counts.entry(cat.clone()).or_insert(0) += 1;
        }
    }
    let mut error_breakdown: Vec<ErrorBreakdownItem> = err_counts
        .into_iter()
        .map(|(category, count)| ErrorBreakdownItem { category, count })
        .collect();
    error_breakdown.sort_by(|a, b| {
        b.count
            .cmp(&a.count)
            .then_with(|| a.category.cmp(&b.category))
    });

    let practice_dates: BTreeSet<&str> = history
        .iter()
        .map(|h| h.date.as_str())
        .filter(|d| !d.is_empty())
        .collect();
    let last_session_date = practice_dates.iter().next_back().map(|s| (*s).to_string());

    let missions: Vec<DashboardMissionItem> = history
        .iter()
        .rev()
        .filter(|e| !e.mission_24h.trim().is_empty())
        .map(|e| DashboardMissionItem {
            id: e.id.clone(),
            date: e.date.clone(),
            mode: e.mode,
            cluster_id: e.cluster_id.clone(),
            cluster_title: e.cluster_title.clone(),
            mission_24h: e.mission_24h.clone(),
            mission_done: e.mission_done,
        })
        .collect();

    let missions_total = missions.len();
    let missions_completed = missions.iter().filter(|m| m.mission_done).count();

    let take2_completion_rate = if total_sessions > 0 {
        ((take2_completed as f64 / total_sessions as f64) * 100.0).round() as u32
    } else {
        0
    };

    DashboardSummary {
        total_sessions,
        oral_sessions,
        written_sessions,
        take2_completion_rate,
        unique_practice_days: practice_dates.len(),
        last_session_date,
        error_breakdown,
        missions: missions.into_iter().take(30).collect(),
        missions_completed,
        missions_total,
        clusters_practiced: clusters.iter().filter(|c| c.sessions_count > 0).count(),
        clusters_total: clusters.len(),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn mk_cluster(id: &str, count: u32, last: Option<&str>) -> Cluster {
        Cluster {
            id: id.into(),
            title: format!("Title {id}"),
            level: "N4/N3".into(),
            forms: vec!["〜そう".into()],
            decision_rule: "Sample rule".into(),
            sessions_count: count,
            last_practiced: last.map(str::to_string),
        }
    }

    #[test]
    fn sorts_clusters_by_count_then_null_then_oldest_date() {
        let items = vec![
            mk_cluster("c-two", 2, Some("2026-12-01")),
            mk_cluster("c-one-new", 1, Some("2026-12-05")),
            mk_cluster("c-one-null", 1, None),
            mk_cluster("c-one-old", 1, Some("2026-12-02")),
            mk_cluster("c-zero", 0, None),
        ];
        let ids: Vec<String> = sort_clusters_for_practice(items)
            .into_iter()
            .map(|c| c.id)
            .collect();
        assert_eq!(
            ids,
            vec!["c-zero", "c-one-null", "c-one-old", "c-one-new", "c-two"]
        );
    }

    #[test]
    fn computes_dashboard_summary_accurately() {
        let clusters = vec![
            mk_cluster("cluster-a", 2, Some("2026-12-14")),
            mk_cluster("cluster-b", 0, None),
        ];
        let history = vec![
            HistoryEntry {
                id: "h1".into(),
                date: "2026-12-13".into(),
                timestamp: "2026-12-13T10:00:00".into(),
                mode: PracticeMode::Oral,
                written_format: None,
                register_style: None,
                cluster_id: "cluster-a".into(),
                cluster_title: "Title cluster-a".into(),
                topic: "Weather".into(),
                error_categories: vec!["particules".into(), "choix-nuance".into()],
                take2_completed: true,
                mission_24h: "雨が降りそう".into(),
                mission_done: true,
                note_filename: None,
            },
            HistoryEntry {
                id: "h2".into(),
                date: "2026-12-14".into(),
                timestamp: "2026-12-14T10:00:00".into(),
                mode: PracticeMode::Written,
                written_format: None,
                register_style: None,
                cluster_id: "cluster-a".into(),
                cluster_title: "Title cluster-a".into(),
                topic: "Email".into(),
                error_categories: vec!["particules".into(), "registre".into()],
                take2_completed: false,
                mission_24h: "ご確認のほど".into(),
                mission_done: false,
                note_filename: None,
            },
        ];

        let summary = compute_dashboard_summary(&clusters, &history);
        assert_eq!(summary.total_sessions, 2);
        assert_eq!(summary.oral_sessions, 1);
        assert_eq!(summary.written_sessions, 1);
        assert_eq!(summary.take2_completion_rate, 50);
        assert_eq!(summary.unique_practice_days, 2);
        assert_eq!(summary.last_session_date.as_deref(), Some("2026-12-14"));
        assert_eq!(summary.error_breakdown[0].category, "particules");
        assert_eq!(summary.error_breakdown[0].count, 2);
        assert_eq!(summary.missions_completed, 1);
        assert_eq!(summary.missions_total, 2);
        assert_eq!(summary.clusters_practiced, 1);
    }
}
