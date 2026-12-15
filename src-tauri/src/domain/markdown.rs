use serde::Serialize;

use crate::domain::models::{
    normalize_error_categories, LangCode, PracticeMode, SessionExportData,
};

#[derive(Debug, Serialize)]
struct ObsidianFrontmatter {
    date: String,
    #[serde(rename = "type")]
    note_type: String,
    mode: String,
    cluster: String,
    target_forms: Vec<String>,
    error_categories: Vec<String>,
    take2_completed: bool,
    tags: Vec<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    written_format: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    register: Option<String>,
}

/// Pure Obsidian Markdown + YAML frontmatter renderer (Oral & Written, EN & FR).
pub fn render_session_markdown(data: &SessionExportData) -> String {
    let is_en = matches!(data.lang, LangCode::En);
    let is_written = matches!(data.mode, PracticeMode::Written);

    let take2_completed = data
        .take2_text
        .as_deref()
        .map(|s| !s.trim().is_empty())
        .unwrap_or(false)
        || data.take2_audio_filename.is_some();

    let error_categories = normalize_error_categories(&data.feedback.error_categories);

    let fm = ObsidianFrontmatter {
        date: data.session_date.clone(),
        note_type: "jp-output-session".to_string(),
        mode: data.mode.as_str().to_string(),
        cluster: data.cluster.id.clone(),
        target_forms: data.cluster.forms.clone(),
        error_categories,
        take2_completed,
        tags: vec![
            "japonais/output".to_string(),
            format!("japonais/output/{}", data.mode.as_str()),
        ],
        written_format: if is_written {
            data.written_format.map(|f| f.as_str().to_string())
        } else {
            None
        },
        register: if is_written {
            data.register_style.map(|r| r.as_str().to_string())
        } else {
            None
        },
    };

    let yaml_block = serde_yaml::to_string(&fm)
        .unwrap_or_default()
        .trim()
        .to_string();

    let mut lines: Vec<String> = vec!["---".into(), yaml_block, "---".into(), "".into()];

    let mode_label = match (is_en, is_written) {
        (true, true) => "Written",
        (true, false) => "Spoken",
        (false, true) => "Écrit",
        (false, false) => "Oral",
    };

    if is_en {
        lines.push(format!(
            "# Japanese Output ({mode_label}) — {} · {}",
            data.session_date, data.cluster.title
        ));
        lines.push("".into());
        lines.push(format!(
            "> **Cluster:** `{}` ({}) — {}",
            data.cluster.id,
            data.cluster.level,
            data.cluster.forms.join(" / ")
        ));
        lines.push(format!(
            "> **Decision rule:** {}",
            data.cluster.decision_rule
        ));
    } else {
        lines.push(format!(
            "# Session Output Japonais ({mode_label}) — {} · {}",
            data.session_date, data.cluster.title
        ));
        lines.push("".into());
        lines.push(format!(
            "> **Cluster :** `{}` ({}) — {}",
            data.cluster.id,
            data.cluster.level,
            data.cluster.forms.join(" / ")
        ));
        lines.push(format!(
            "> **Règle de décision :** {}",
            data.cluster.decision_rule
        ));
    }

    if is_written {
        let mut fmt_parts = Vec::new();
        if let Some(f) = data.written_format {
            fmt_parts.push(f.as_str());
        }
        if let Some(r) = data.register_style {
            fmt_parts.push(r.as_str());
        }
        if !fmt_parts.is_empty() {
            let lbl = if is_en {
                "Format & Register:"
            } else {
                "Format & Registre :"
            };
            lines.push(format!("> **{lbl}** {}", fmt_parts.join(" · ")));
        }
    }

    let topic_text = if data.topic.trim().is_empty() {
        if is_en {
            "_Not provided_"
        } else {
            "_Non renseigné_"
        }
    } else {
        data.topic.trim()
    };

    lines.push("".into());
    lines.push(
        if is_en {
            "## Today's Topic"
        } else {
            "## Sujet du jour"
        }
        .into(),
    );
    lines.push("".into());
    lines.push(topic_text.into());
    lines.push("".into());

    lines.push(
        match (is_en, is_written) {
            (true, true) => "## Draft 1",
            (true, false) => "## Take 1 (90s)",
            (false, true) => "## Brouillon 1",
            (false, false) => "## Prise 1 (90s)",
        }
        .into(),
    );
    lines.push("".into());

    if let Some(ref audio_name) = data.take1_audio_filename {
        lines.push(format!("![[{audio_name}]]"));
        lines.push("".into());
    }

    lines.push(
        match (is_en, is_written) {
            (true, true) => "### Draft 1 Text",
            (true, false) => "### Take 1 Transcript",
            (false, true) => "### Texte Brouillon 1",
            (false, false) => "### Transcription Prise 1",
        }
        .into(),
    );
    lines.push("".into());
    lines.push(if data.take1_text.trim().is_empty() {
        if is_en {
            "_No content_"
        } else {
            "_Aucun contenu_"
        }
        .into()
    } else {
        data.take1_text.trim().into()
    });
    lines.push("".into());

    lines.push(
        if is_en {
            "## Self-Audit"
        } else {
            "## Auto-audit"
        }
        .into(),
    );
    lines.push("".into());
    lines.push(if data.self_audit.trim().is_empty() {
        if is_en {
            "_Not provided_"
        } else {
            "_Non renseigné_"
        }
        .into()
    } else {
        data.self_audit.trim().into()
    });
    lines.push("".into());

    lines.push(
        if is_en {
            "## AI Feedback"
        } else {
            "## Feedback IA"
        }
        .into(),
    );
    lines.push("".into());
    lines.push(
        match (is_en, is_written) {
            (true, true) => "### Natural Written Version",
            (true, false) => "### Natural Spoken Version",
            (false, true) => "### Version naturelle (écrit)",
            (false, false) => "### Version naturelle (oral)",
        }
        .into(),
    );
    lines.push("".into());
    lines.push(if data.feedback.native_version.trim().is_empty() {
        if is_en {
            "_Not available_"
        } else {
            "_Non disponible_"
        }
        .into()
    } else {
        data.feedback.native_version.trim().into()
    });
    lines.push("".into());

    if let Some(ref reg_notes) = data.feedback.register_notes {
        if !reg_notes.trim().is_empty() {
            lines.push(
                if is_en {
                    "### Register & Style Notes"
                } else {
                    "### Remarques de registre & style"
                }
                .into(),
            );
            lines.push("".into());
            lines.push(reg_notes.trim().into());
            lines.push("".into());
        }
    }

    lines.push(
        if is_en {
            "### Structural Corrections"
        } else {
            "### Corrections de structure"
        }
        .into(),
    );
    lines.push("".into());
    if data.feedback.structure_errors.is_empty() {
        lines.push(
            if is_en {
                "_No major structural errors noted._"
            } else {
                "_Aucune erreur majeure relevée._"
            }
            .into(),
        );
    } else {
        for err in &data.feedback.structure_errors {
            lines.push(format!(
                "- ~~{}~~ → **{}**",
                err.original.trim(),
                err.corrected.trim()
            ));
            if !err.reason.trim().is_empty() {
                lines.push(format!("  - {}", err.reason.trim()));
            }
        }
    }

    lines.push("".into());
    lines.push(
        if is_en {
            "### Missed Opportunities (Weekly Cluster)"
        } else {
            "### Opportunités manquées (cluster de la semaine)"
        }
        .into(),
    );
    lines.push("".into());
    let cleaned_missed: Vec<&str> = data
        .feedback
        .missed_opportunities
        .iter()
        .map(|s| s.trim())
        .filter(|s| !s.is_empty())
        .collect();
    if cleaned_missed.is_empty() {
        lines.push(
            if is_en {
                "_No missed opportunities flagged._"
            } else {
                "_Aucune opportunité manquée signalée._"
            }
            .into(),
        );
    } else {
        for item in cleaned_missed {
            lines.push(format!("- {item}"));
        }
    }

    let keywords: Vec<String> = data
        .feedback
        .take2_keywords
        .iter()
        .map(|s| s.trim())
        .filter(|s| !s.is_empty())
        .map(|kw| format!("`{kw}`"))
        .collect();
    if !keywords.is_empty() {
        lines.push("".into());
        lines.push(
            if is_en {
                "### Blind Recall Keywords"
            } else {
                "### Mots-clés Prise 2"
            }
            .into(),
        );
        lines.push("".into());
        lines.push(keywords.join(" · "));
    }

    lines.push("".into());
    lines.push(
        match (is_en, is_written) {
            (true, true) => "## Blind Rewrite 2",
            (true, false) => "## Compressed Take 2 (60s)",
            (false, true) => "## Réécriture 2 (aveugle)",
            (false, false) => "## Prise 2 compressée (60s)",
        }
        .into(),
    );
    lines.push("".into());

    if take2_completed {
        if let Some(ref audio2) = data.take2_audio_filename {
            lines.push(format!("![[{audio2}]]"));
            lines.push("".into());
        }
        lines.push(
            match (is_en, is_written) {
                (true, true) => "### Rewrite 2 Text",
                (true, false) => "### Take 2 Transcript",
                (false, true) => "### Texte Réécriture 2",
                (false, false) => "### Transcription Prise 2",
            }
            .into(),
        );
        lines.push("".into());
        lines.push(
            data.take2_text
                .as_deref()
                .map(|s| s.trim())
                .filter(|s| !s.is_empty())
                .unwrap_or(if is_en {
                    "_No content_"
                } else {
                    "_Aucun contenu_"
                })
                .into(),
        );
    } else {
        lines.push(
            match (is_en, is_written) {
                (true, true) => "_Rewrite 2 was not completed during this session._",
                (true, false) => "_Take 2 was not completed during this session._",
                (false, true) => "_Réécriture 2 non effectuée lors de cette session._",
                (false, false) => "_Prise 2 non effectuée lors de cette session._",
            }
            .into(),
        );
    }

    let clean_mission = if !data.mission_24h.trim().is_empty() {
        data.mission_24h.trim()
    } else if !data.feedback.suggested_mission.trim().is_empty() {
        data.feedback.suggested_mission.trim()
    } else {
        "..."
    };

    lines.push("".into());
    lines.push(
        if is_en {
            "## 24h Mission"
        } else {
            "## Mission 24h"
        }
        .into(),
    );
    lines.push("".into());
    lines.push(if is_en {
        format!("- [ ] Use « {clean_mission} » in a real conversation")
    } else {
        format!("- [ ] Placer « {clean_mission} » dans une vraie conversation")
    });
    lines.push("".into());

    lines.join("\n")
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::domain::models::{
        Cluster, FeedbackResult, JapaneseRegister, StructureError, WrittenFormat,
    };

    #[test]
    fn renders_valid_yaml_frontmatter_and_obsidian_tasks() {
        let data = SessionExportData {
            session_date: "2026-12-15".into(),
            mode: PracticeMode::Written,
            written_format: Some(WrittenFormat::BusinessEmail),
            register_style: Some(JapaneseRegister::Business),
            cluster: Cluster {
                id: "supposition-ouidire".into(),
                title: "Supposition & ouï-dire".into(),
                level: "N4/N3".into(),
                forms: vec!["〜そう".into(), "〜らしい".into()],
                decision_rule: "Apparence directe vs ouï-dire".into(),
                sessions_count: 0,
                last_practiced: None,
            },
            topic: "Rescheduling a meeting".into(),
            take1_text: "会議についてです。".into(),
            self_audit: "Checking keigo.".into(),
            feedback: FeedbackResult {
                structure_errors: vec![StructureError {
                    original: "会議についてです".into(),
                    corrected: "本日の打ち合わせの件ですが".into(),
                    reason: "More natural business opener.".into(),
                }],
                native_version: "お疲れ様です。本日の打ち合わせの件ですが。".into(),
                missed_opportunities: vec!["Use 〜そう".into()],
                take2_keywords: vec!["本日の打ち合わせ".into()],
                error_categories: vec!["registre".into(), "invalid-cat".into()],
                suggested_mission: "早めに共有いたします".into(),
                register_notes: Some("Keep polite endings consistent.".into()),
            },
            take2_text: Some("本日の打ち合わせの件ですが、よろしくお願いします。".into()),
            mission_24h: "早めに共有いたします".into(),
            take1_audio_filename: None,
            take2_audio_filename: None,
            lang: LangCode::En,
        };

        let md = render_session_markdown(&data);
        assert!(md.starts_with("---\n"));
        let parts: Vec<&str> = md.splitn(3, "---\n").collect();
        let parsed: serde_yaml::Value = serde_yaml::from_str(parts[1]).expect("valid yaml");
        assert_eq!(parsed["type"], "jp-output-session");
        assert_eq!(parsed["mode"], "written");
        assert_eq!(parsed["register"], "business");
        assert_eq!(parsed["take2_completed"], true);
        assert!(md.contains("- [ ] Use « 早めに共有いたします » in a real conversation"));
        assert!(md.contains("### Register & Style Notes"));
    }
}
