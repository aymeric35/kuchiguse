use std::collections::HashMap;
use std::sync::Mutex;
use std::time::{Duration, Instant};

use serde::de::DeserializeOwned;
use serde_json::{json, Value};

use crate::domain::errors::{AppError, AppResult};
use crate::domain::models::{
    Cluster, DrillResult, FeedbackResult, GeminiConfigStatus, JapaneseRegister, LangCode,
    PracticeMode, UserSettings, WrittenFormat,
};

const DEFAULT_GEMINI_BASE_URL: &str = "https://generativelanguage.googleapis.com";
const TRANSIENT_COOLDOWN_SECS: u64 = 60;
const QUOTA_OR_NOT_FOUND_COOLDOWN_SECS: u64 = 300;

#[derive(Debug, Clone, Copy)]
enum ThinkingProfile {
    /// Fast structured drill generation (~2-8s on Gemini 3/4 with low thinking).
    Drill,
    /// Deeper linguistic nuance analysis for Oral/Written feedback.
    Feedback,
}

impl ThinkingProfile {
    fn timeout(self) -> Duration {
        match self {
            Self::Drill => Duration::from_secs(20),
            Self::Feedback => Duration::from_secs(35),
        }
    }

    fn thinking_level(self) -> &'static str {
        match self {
            Self::Drill => "low",
            Self::Feedback => "medium",
        }
    }

    fn thinking_budget(self) -> u32 {
        match self {
            Self::Drill => 512,
            Self::Feedback => 1024,
        }
    }
}

pub struct GeminiCoachAdapter {
    client: reqwest::Client,
    base_url: String,
    cooldowns: Mutex<HashMap<String, Instant>>,
}

impl Default for GeminiCoachAdapter {
    fn default() -> Self {
        Self::new(DEFAULT_GEMINI_BASE_URL.to_string())
    }
}

impl GeminiCoachAdapter {
    pub fn new(base_url: String) -> Self {
        let client = reqwest::Client::builder()
            .connect_timeout(Duration::from_secs(10))
            .build()
            .unwrap_or_default();
        Self {
            client,
            base_url,
            cooldowns: Mutex::new(HashMap::new()),
        }
    }

    fn filter_active_models(&self, chain: &[String]) -> Vec<String> {
        let now = Instant::now();
        let mut map = self.cooldowns.lock().unwrap();
        map.retain(|_, until| *until > now);
        let active: Vec<String> = chain
            .iter()
            .filter(|m| !map.contains_key(m.as_str()))
            .cloned()
            .collect();
        if active.is_empty() {
            // Never lock the user out if every model recently failed
            chain.to_vec()
        } else {
            active
        }
    }

    fn mark_cooldown(&self, model_name: &str, secs: u64) {
        let mut map = self.cooldowns.lock().unwrap();
        map.insert(
            model_name.to_string(),
            Instant::now() + Duration::from_secs(secs),
        );
    }

    fn clear_cooldown(&self, model_name: &str) {
        let mut map = self.cooldowns.lock().unwrap();
        map.remove(model_name);
    }

    pub fn get_config_status(settings: &UserSettings) -> GeminiConfigStatus {
        let chain = settings.model_chain();
        let configured = settings.has_valid_api_key();
        GeminiConfigStatus {
            configured,
            model: chain[0].clone(),
            fallback_models: chain.into_iter().skip(1).collect(),
            issue: if configured {
                None
            } else {
                Some("Clé API Gemini non configurée dans Réglages.".into())
            },
            issue_en: if configured {
                None
            } else {
                Some("Gemini API key is not configured in Settings.".into())
            },
        }
    }

    fn drill_schema() -> Value {
        json!({
            "type": "OBJECT",
            "properties": {
                "cards": {
                    "type": "ARRAY",
                    "items": {
                        "type": "OBJECT",
                        "properties": {
                            "context_fr": { "type": "STRING" },
                            "target_form": { "type": "STRING" },
                            "natural_jp": { "type": "STRING" },
                            "explanation_fr": { "type": "STRING" }
                        },
                        "required": ["context_fr", "target_form", "natural_jp", "explanation_fr"]
                    }
                }
            },
            "required": ["cards"]
        })
    }

    fn feedback_schema() -> Value {
        json!({
            "type": "OBJECT",
            "properties": {
                "structure_errors": {
                    "type": "ARRAY",
                    "items": {
                        "type": "OBJECT",
                        "properties": {
                            "original": { "type": "STRING" },
                            "corrected": { "type": "STRING" },
                            "reason": { "type": "STRING" }
                        },
                        "required": ["original", "corrected", "reason"]
                    }
                },
                "native_version": { "type": "STRING" },
                "missed_opportunities": {
                    "type": "ARRAY",
                    "items": { "type": "STRING" }
                },
                "take2_keywords": {
                    "type": "ARRAY",
                    "items": { "type": "STRING" }
                },
                "error_categories": {
                    "type": "ARRAY",
                    "items": {
                        "type": "STRING",
                        "enum": ["particules", "conjugaison", "choix-nuance", "calque-fr", "registre", "vocabulaire"]
                    }
                },
                "suggested_mission": { "type": "STRING" },
                "register_notes": { "type": "STRING", "nullable": true }
            },
            "required": [
                "structure_errors",
                "native_version",
                "missed_opportunities",
                "take2_keywords",
                "error_categories",
                "suggested_mission"
            ]
        })
    }

    #[allow(clippy::too_many_arguments)]
    async fn call_with_fallback<T: DeserializeOwned>(
        &self,
        settings: &UserSettings,
        system_instruction: &str,
        user_prompt: &str,
        schema: Value,
        temperature: f64,
        profile: ThinkingProfile,
        lang: LangCode,
    ) -> AppResult<(T, String)> {
        if !settings.has_valid_api_key() {
            return Err(AppError::Configuration(if lang.is_fr() {
                "Clé API Gemini manquante. Ouvrez Réglages pour ajouter votre clé Google AI Studio (ou activez le Mode Démo).".into()
            } else {
                "Gemini API key is missing. Open Settings to add your Google AI Studio key (or enable Demo Mode).".into()
            }));
        }

        let full_chain = settings.model_chain();
        let models = self.filter_active_models(&full_chain);
        let api_key = settings.gemini_api_key.trim();
        let mut attempts: Vec<(String, String)> = Vec::new();
        let request_timeout = profile.timeout();

        for (idx, model_name) in models.iter().enumerate() {
            if !is_valid_model_id(model_name) {
                return Err(AppError::Configuration(if lang.is_fr() {
                    format!("Nom de modèle Gemini invalide : '{model_name}'. Utilisez uniquement lettres, chiffres, '-', '_' ou '.'.")
                } else {
                    format!("Invalid Gemini model name: '{model_name}'. Only ASCII letters, digits, '-', '_', and '.' are allowed.")
                }));
            }
            let url = format!(
                "{}/v1beta/models/{}:generateContent",
                self.base_url.trim_end_matches('/'),
                model_name
            );

            let thinking_cfg = thinking_config_for_model(model_name, profile);
            let mut allow_thinking = thinking_cfg.is_some();

            loop {
                let mut gen_cfg = json!({
                    "responseMimeType": "application/json",
                    "responseSchema": schema,
                    "temperature": temperature
                });
                if allow_thinking {
                    if let Some(ref tc) = thinking_cfg {
                        gen_cfg["thinkingConfig"] = tc.clone();
                    }
                }

                let body = json!({
                    "system_instruction": {
                        "parts": [{ "text": system_instruction }]
                    },
                    "contents": [{
                        "parts": [{ "text": user_prompt }]
                    }],
                    "generationConfig": gen_cfg
                });

                let send_res = self
                    .client
                    .post(&url)
                    .timeout(request_timeout)
                    .header("x-goog-api-key", api_key)
                    .json(&body)
                    .send()
                    .await;

                match send_res {
                    Ok(resp) => {
                        let status = resp.status();
                        let raw_text = resp.text().await.unwrap_or_default();

                        if status.as_u16() == 401 || status.as_u16() == 403 {
                            return Err(AppError::Upstream(if lang.is_fr() {
                                "Clé API Gemini invalide ou refusée. Vérifiez-la dans Réglages."
                                    .into()
                            } else {
                                "Invalid or rejected Gemini API key. Check your key in Settings."
                                    .into()
                            }));
                        }

                        // If a model does not support thinkingConfig, retry once without it.
                        if status.as_u16() == 400 && allow_thinking {
                            allow_thinking = false;
                            continue;
                        }

                        if status.is_success() {
                            let parsed_root: Value =
                                serde_json::from_str(&raw_text).map_err(|e| {
                                    AppError::Upstream(format!(
                                        "Invalid JSON from Gemini ({model_name}): {e}"
                                    ))
                                })?;
                            let text = extract_candidate_text(&parsed_root).ok_or_else(|| {
                                AppError::Upstream(format!(
                                    "Empty response from Gemini ({model_name})."
                                ))
                            })?;
                            let typed: T = serde_json::from_str(text).map_err(|e| {
                                AppError::Upstream(format!(
                                    "Failed to parse structured Gemini JSON ({model_name}): {e}"
                                ))
                            })?;
                            self.clear_cooldown(model_name);
                            return Ok((typed, model_name.clone()));
                        }

                        let code = status.as_u16();
                        let is_fallbackable = matches!(code, 404 | 429 | 500 | 502 | 503 | 504);
                        let err_msg = format!("HTTP {code}");
                        attempts.push((model_name.clone(), err_msg.clone()));

                        if is_fallbackable {
                            let cooldown_secs = if matches!(code, 404 | 429) {
                                QUOTA_OR_NOT_FOUND_COOLDOWN_SECS
                            } else {
                                TRANSIENT_COOLDOWN_SECS
                            };
                            self.mark_cooldown(model_name, cooldown_secs);
                            if idx + 1 < models.len() {
                                break;
                            }
                        }

                        if attempts.len() == 1 {
                            return Err(AppError::Upstream(format!(
                                "Gemini API error ({model_name}): HTTP {code}"
                            )));
                        }
                        let summary = attempts
                            .iter()
                            .map(|(m, e)| format!("{m}: {e}"))
                            .collect::<Vec<_>>()
                            .join(" | ");
                        return Err(AppError::Upstream(format!(
                            "All attempted Gemini models failed ({summary})"
                        )));
                    }
                    Err(net_err) => {
                        let reason = if net_err.is_timeout() {
                            format!("timeout ({}s)", request_timeout.as_secs())
                        } else {
                            net_err.to_string()
                        };
                        attempts.push((model_name.clone(), reason.clone()));
                        self.mark_cooldown(model_name, TRANSIENT_COOLDOWN_SECS);
                        if idx + 1 < models.len() {
                            break;
                        }
                        return Err(AppError::Upstream(format!(
                            "Network error calling Gemini ({model_name}): {reason}"
                        )));
                    }
                }
            }
        }

        Err(AppError::Upstream("No Gemini model configured.".into()))
    }

    pub async fn generate_drill(
        &self,
        settings: &UserSettings,
        cluster: &Cluster,
        mode: PracticeMode,
        lang: LangCode,
    ) -> AppResult<(DrillResult, String)> {
        let forms_str = cluster.forms.join(", ");
        let (system_instruction, user_prompt) = if lang.is_fr() {
            let style = if matches!(mode, PracticeMode::Oral) {
                "japonais oral naturel (会話)"
            } else {
                "japonais écrit naturel (messages/journal)"
            };
            (
                format!(
                    "Tu es un coach exigeant de japonais (niveau N4/N3) pour un apprenant francophone.\n\
                     Génère EXACTEMENT 6 micro-scénarios concrets et logiques du quotidien couvrant TOUTES les formes du cluster.\n\
                     Règles impératives de qualité :\n\
                     1. Cohérence factuelle stricte : `natural_jp` DOIT correspondre fidèlement à CHAQUE fait concret de `context_fr` (même cause, même action, même intention : ne remplace jamais un détail comme une grève par un simple retard, et si `context_fr` dit que tu t'excuses ou remercies, inclus-le dans `natural_jp`).\n\
                     2. Scénarios réalistes : `context_fr` doit décrire une situation crédible et précise (avec l'interlocuteur : ami, collègue, supérieur, serveur…), sans donner la forme japonaise cible.\n\
                     3. Cohérence du registre et du lexique : `natural_jp` doit être en {style}, court et idiomatique, JAMAIS scolaire, avec un vocabulaire et une politesse (タメ口 / です・ます / 敬語) parfaitement adaptés à l'interlocuteur (ex. pas de mots formels d'annonce officielle comme 電車の遅延 dans une phrase familière entre amis).\n\
                     4. Forme cible et explication contrastive : `target_form` doit reprendre exactement une des formes du cluster et apparaître réellement dans `natural_jp`. `explanation_fr` explique brièvement pourquoi cette forme s'impose ici plutôt qu'une autre forme du cluster.\n\
                     Rédige `context_fr` et `explanation_fr` en FRANÇAIS clair."
                ),
                format!(
                    "Cluster : {} ({}, {})\nFormes : {}\nRègle : {}\nGénère 6 cartes de Decision Drill parfaitement cohérentes entre `context_fr` et `natural_jp`.",
                    cluster.title, cluster.id, cluster.level, forms_str, cluster.decision_rule
                ),
            )
        } else {
            let style = if matches!(mode, PracticeMode::Oral) {
                "natural spoken Japanese (会話)"
            } else {
                "natural written Japanese for real messages/journals"
            };
            (
                format!(
                    "You are a sharp Japanese coach (JLPT N4/N3) for an English-speaking learner.\n\
                     Generate EXACTLY 6 concrete, logically realistic everyday micro-scenarios covering ALL forms in the cluster.\n\
                     Mandatory quality rules:\n\
                     1. Strict factual alignment: `natural_jp` MUST match EVERY concrete detail of `context_fr` (same cause, same action, same intent — never swap a detail like a strike for a generic train delay, and if `context_fr` says you apologize or thank someone, include that in `natural_jp`).\n\
                     2. Realistic scenarios: `context_fr` must describe a natural, plausible real-life situation (specifying the interlocutor: friend, coworker, boss, waiter, etc.) without spoiling the target Japanese form.\n\
                     3. Register & lexical consistency: `natural_jp` must be {style}, concise and idiomatic — NEVER stiff textbook style — with politeness (casual / です・ます / keigo) and word choices matching the interlocutor (e.g. avoid stiff announcement nouns like 電車の遅延 in casual speech with a friend).\n\
                     4. Target form & contrastive explanation: `target_form` must be one of the cluster's forms and actually appear in `natural_jp`. `explanation_fr` briefly explains why this form fits better here than the other forms in the cluster.\n\
                     Write BOTH `context_fr` and `explanation_fr` strictly in clear ENGLISH."
                ),
                format!(
                    "Cluster: {} ({}, {})\nForms: {}\nRule: {}\nGenerate 6 realistic Decision Drill cards in English where every `natural_jp` matches `context_fr` faithfully.",
                    cluster.title, cluster.id, cluster.level, forms_str, cluster.decision_rule
                ),
            )
        };

        self.call_with_fallback(
            settings,
            &system_instruction,
            &user_prompt,
            Self::drill_schema(),
            0.5,
            ThinkingProfile::Drill,
            lang,
        )
        .await
    }

    pub async fn generate_oral_feedback(
        &self,
        settings: &UserSettings,
        cluster: &Cluster,
        topic: &str,
        transcript_take1: &str,
        self_audit: &str,
        lang: LangCode,
    ) -> AppResult<(FeedbackResult, String)> {
        let forms_str = cluster.forms.join(", ");
        let (system_instruction, user_prompt) = if lang.is_fr() {
            (
                "Tu es un coach d'expression orale japonaise (N4/N3) pour un apprenant francophone.\n\
                 Explications en FRANÇAIS clair ; japonais en oral naturel (会話), JAMAIS scolaire.\n\
                 `take2_keywords` : STRICTEMENT 3 à 4 repères japonais courts tirés de `native_version`.\n\
                 `register_notes` : null."
                    .to_string(),
                format!(
                    "Cluster : {} ({})\nFormes : {}\nRègle : {}\nSujet : {}\nTranscription Prise 1 :\n{}\nAuto-audit :\n{}",
                    cluster.title, cluster.id, forms_str, cluster.decision_rule, topic, transcript_take1, self_audit
                ),
            )
        } else {
            (
                "You are a spoken-Japanese coach (JLPT N4/N3) for an English-speaking learner.\n\
                 All explanations in clear ENGLISH; all Japanese in natural spoken Japanese (会話), NEVER stiff textbook style.\n\
                 `take2_keywords`: STRICTLY 3 to 4 short Japanese cues from `native_version`.\n\
                 `register_notes`: null."
                    .to_string(),
                format!(
                    "Cluster: {} ({})\nForms: {}\nRule: {}\nTopic: {}\nTake 1 Transcript:\n{}\nSelf-Audit:\n{}",
                    cluster.title, cluster.id, forms_str, cluster.decision_rule, topic, transcript_take1, self_audit
                ),
            )
        };

        let (mut result, model_used): (FeedbackResult, String) = self
            .call_with_fallback(
                settings,
                &system_instruction,
                &user_prompt,
                Self::feedback_schema(),
                0.4,
                ThinkingProfile::Feedback,
                lang,
            )
            .await?;
        result.take2_keywords.truncate(4);
        Ok((result, model_used))
    }

    #[allow(clippy::too_many_arguments)]
    pub async fn generate_written_feedback(
        &self,
        settings: &UserSettings,
        cluster: &Cluster,
        topic: &str,
        draft_take1: &str,
        self_audit: &str,
        written_format: WrittenFormat,
        register_style: JapaneseRegister,
        lang: LangCode,
    ) -> AppResult<(FeedbackResult, String)> {
        let forms_str = cluster.forms.join(", ");
        let (system_instruction, user_prompt) = if lang.is_fr() {
            (
                "Tu es un coach exigeant d'expression ÉCRITE japonaise (N4/N3) pour un apprenant francophone.\n\
                 Explications et `register_notes` en FRANÇAIS clair.\n\
                 Vérifie la cohérence du registre demandé (pas de mélange だ/です), le naturel du format, les connecteurs et l'usage du cluster.\n\
                 `take2_keywords` : STRICTEMENT 3 à 4 repères japonais courts tirés de `native_version`."
                    .to_string(),
                format!(
                    "Cluster : {} ({})\nFormes : {}\nFormat : {}\nRegistre : {}\nSujet : {}\nBrouillon 1 :\n{}\nAuto-audit :\n{}",
                    cluster.title,
                    cluster.id,
                    forms_str,
                    written_format.as_str(),
                    register_style.as_str(),
                    topic,
                    draft_take1,
                    self_audit
                ),
            )
        } else {
            (
                "You are a sharp WRITTEN Japanese coach (JLPT N4/N3) for an English-speaking learner.\n\
                 Write all explanations and `register_notes` in clear ENGLISH.\n\
                 Evaluate register consistency (no accidental mixing of だ/です), format naturalness, connectors, kanji/kana balance, and cluster usage.\n\
                 `take2_keywords`: STRICTLY 3 to 4 short Japanese cues from `native_version`."
                    .to_string(),
                format!(
                    "Cluster: {} ({})\nForms: {}\nFormat: {}\nTarget register: {}\nTopic: {}\nDraft 1:\n{}\nSelf-Audit:\n{}",
                    cluster.title,
                    cluster.id,
                    forms_str,
                    written_format.as_str(),
                    register_style.as_str(),
                    topic,
                    draft_take1,
                    self_audit
                ),
            )
        };

        let (mut result, model_used): (FeedbackResult, String) = self
            .call_with_fallback(
                settings,
                &system_instruction,
                &user_prompt,
                Self::feedback_schema(),
                0.35,
                ThinkingProfile::Feedback,
                lang,
            )
            .await?;
        result.take2_keywords.truncate(4);
        Ok((result, model_used))
    }
}

fn thinking_config_for_model(model_name: &str, profile: ThinkingProfile) -> Option<Value> {
    let lower = model_name.to_ascii_lowercase();
    if lower.contains("lite") {
        return None;
    }
    if lower.starts_with("gemini-3") || lower.starts_with("gemini-4") {
        return Some(json!({ "thinkingLevel": profile.thinking_level() }));
    }
    if lower.starts_with("gemini-2.5") {
        return Some(json!({ "thinkingBudget": profile.thinking_budget() }));
    }
    None
}

fn extract_candidate_text(root: &Value) -> Option<&str> {
    let parts = root
        .get("candidates")?
        .get(0)?
        .get("content")?
        .get("parts")?
        .as_array()?;
    parts
        .iter()
        .find(|part| part.get("thought").and_then(Value::as_bool) != Some(true))
        .and_then(|part| part.get("text"))
        .and_then(Value::as_str)
        .filter(|s| !s.trim().is_empty())
}

fn is_valid_model_id(name: &str) -> bool {
    !name.is_empty()
        && name.len() <= 100
        && !name.contains("..")
        && name
            .chars()
            .all(|c| c.is_ascii_alphanumeric() || matches!(c, '-' | '_' | '.'))
}

#[cfg(test)]
mod tests {
    use super::*;
    use wiremock::matchers::{method, path};
    use wiremock::{Mock, MockServer, ResponseTemplate};

    fn sample_cluster() -> Cluster {
        Cluster {
            id: "supposition-ouidire".into(),
            title: "Supposition & ouï-dire".into(),
            level: "N4/N3".into(),
            forms: vec!["〜そう".into(), "〜らしい".into()],
            decision_rule: "Visual vs hearsay".into(),
            sessions_count: 0,
            last_practiced: None,
        }
    }

    #[tokio::test]
    async fn falls_back_on_503_to_next_model() {
        let server = MockServer::start().await;

        Mock::given(method("POST"))
            .and(path("/v1beta/models/gemini-4-hydrogen:generateContent"))
            .respond_with(ResponseTemplate::new(503).set_body_string("UNAVAILABLE"))
            .mount(&server)
            .await;

        let ok_payload = json!({
            "candidates": [{
                "content": {
                    "parts": [{
                        "text": serde_json::to_string(&json!({
                            "cards": [{
                                "context_fr": "Dark clouds",
                                "target_form": "〜そう",
                                "natural_jp": "雨が降りそう。",
                                "explanation_fr": "Direct visual cue."
                            }]
                        })).unwrap()
                    }]
                }
            }]
        });

        Mock::given(method("POST"))
            .and(path("/v1beta/models/gemini-3.8-flash:generateContent"))
            .respond_with(ResponseTemplate::new(200).set_body_json(ok_payload))
            .mount(&server)
            .await;

        let adapter = GeminiCoachAdapter::new(server.uri());
        let settings = UserSettings {
            gemini_api_key: "fake-key".into(),
            gemini_model: "gemini-4-hydrogen".into(),
            gemini_fallback_models: vec!["gemini-3.8-flash".into()],
            ..UserSettings::default()
        };

        let (drill, model_used) = adapter
            .generate_drill(
                &settings,
                &sample_cluster(),
                PracticeMode::Oral,
                LangCode::En,
            )
            .await
            .unwrap();
        assert_eq!(model_used, "gemini-3.8-flash");
        assert_eq!(drill.cards.len(), 1);
    }

    #[tokio::test]
    async fn fails_fast_on_401_without_calling_fallback() {
        let server = MockServer::start().await;

        Mock::given(method("POST"))
            .and(path("/v1beta/models/gemini-4-hydrogen:generateContent"))
            .respond_with(ResponseTemplate::new(401).set_body_string("API_KEY_INVALID"))
            .expect(1)
            .mount(&server)
            .await;

        Mock::given(method("POST"))
            .and(path("/v1beta/models/gemini-3.8-flash:generateContent"))
            .respond_with(ResponseTemplate::new(200))
            .expect(0)
            .mount(&server)
            .await;

        let adapter = GeminiCoachAdapter::new(server.uri());
        let settings = UserSettings {
            gemini_api_key: "bad-key".into(),
            gemini_model: "gemini-4-hydrogen".into(),
            gemini_fallback_models: vec!["gemini-3.8-flash".into()],
            ..UserSettings::default()
        };

        let res = adapter
            .generate_drill(
                &settings,
                &sample_cluster(),
                PracticeMode::Oral,
                LangCode::En,
            )
            .await;
        assert!(res.is_err());
    }

    #[tokio::test]
    async fn rejects_malformed_model_name_before_http_call() {
        let server = MockServer::start().await;
        let adapter = GeminiCoachAdapter::new(server.uri());
        let settings = UserSettings {
            gemini_api_key: "valid-key".into(),
            gemini_model: "../../evil?x=1".into(),
            gemini_fallback_models: vec![],
            ..UserSettings::default()
        };

        let res = adapter
            .generate_drill(
                &settings,
                &sample_cluster(),
                PracticeMode::Oral,
                LangCode::En,
            )
            .await;
        assert!(matches!(res, Err(AppError::Configuration(_))));
    }

    #[tokio::test]
    async fn sends_low_thinking_level_for_gemini_4_drill_and_skips_thought_parts() {
        use wiremock::matchers::body_partial_json;

        let server = MockServer::start().await;
        let drill_json = json!({
            "cards": [{
                "context_fr": "Rain clouds",
                "target_form": "〜そう",
                "natural_jp": "雨が降りそう",
                "explanation_fr": "Direct observation"
            }]
        })
        .to_string();

        Mock::given(method("POST"))
            .and(path("/v1beta/models/gemini-4-hydrogen:generateContent"))
            .and(body_partial_json(json!({
                "generationConfig": {
                    "thinkingConfig": { "thinkingLevel": "low" }
                }
            })))
            .respond_with(ResponseTemplate::new(200).set_body_json(json!({
                "candidates": [{
                    "content": {
                        "parts": [
                            { "thought": true, "text": "Internal reasoning..." },
                            { "text": drill_json }
                        ]
                    }
                }]
            })))
            .expect(1)
            .mount(&server)
            .await;

        let adapter = GeminiCoachAdapter::new(server.uri());
        let settings = UserSettings {
            gemini_api_key: "valid-key".into(),
            gemini_model: "gemini-4-hydrogen".into(),
            gemini_fallback_models: vec!["gemini-3.8-flash".into()],
            ..UserSettings::default()
        };

        let (drill, model_used) = adapter
            .generate_drill(
                &settings,
                &sample_cluster(),
                PracticeMode::Oral,
                LangCode::En,
            )
            .await
            .unwrap();
        assert_eq!(model_used, "gemini-4-hydrogen");
        assert_eq!(drill.cards.len(), 1);
    }

    #[tokio::test]
    async fn retries_same_model_without_thinking_config_on_400() {
        use wiremock::matchers::body_partial_json;

        let server = MockServer::start().await;
        let drill_json = json!({
            "cards": [{
                "context_fr": "Rain clouds",
                "target_form": "〜そう",
                "natural_jp": "雨が降りそう",
                "explanation_fr": "Direct observation"
            }]
        })
        .to_string();

        Mock::given(method("POST"))
            .and(path("/v1beta/models/gemini-4-hydrogen:generateContent"))
            .and(body_partial_json(json!({
                "generationConfig": {
                    "thinkingConfig": { "thinkingLevel": "low" }
                }
            })))
            .respond_with(ResponseTemplate::new(400).set_body_string("thinkingConfig unsupported"))
            .expect(1)
            .mount(&server)
            .await;

        Mock::given(method("POST"))
            .and(path("/v1beta/models/gemini-4-hydrogen:generateContent"))
            .respond_with(ResponseTemplate::new(200).set_body_json(json!({
                "candidates": [{
                    "content": { "parts": [{ "text": drill_json }] }
                }]
            })))
            .expect(1)
            .mount(&server)
            .await;

        let adapter = GeminiCoachAdapter::new(server.uri());
        let settings = UserSettings {
            gemini_api_key: "valid-key".into(),
            gemini_model: "gemini-4-hydrogen".into(),
            gemini_fallback_models: vec!["gemini-3.5-flash-lite".into()],
            ..UserSettings::default()
        };

        let (_, model_used) = adapter
            .generate_drill(
                &settings,
                &sample_cluster(),
                PracticeMode::Oral,
                LangCode::En,
            )
            .await
            .unwrap();
        assert_eq!(model_used, "gemini-4-hydrogen");
    }

    #[tokio::test]
    async fn skips_cooled_down_model_on_subsequent_calls() {
        let server = MockServer::start().await;
        let drill_json = json!({
            "cards": [{
                "context_fr": "Rain clouds",
                "target_form": "〜そう",
                "natural_jp": "雨が降りそう",
                "explanation_fr": "Direct observation"
            }]
        })
        .to_string();

        Mock::given(method("POST"))
            .and(path("/v1beta/models/gemini-4-hydrogen:generateContent"))
            .respond_with(ResponseTemplate::new(503).set_body_string("UNAVAILABLE"))
            .expect(1)
            .mount(&server)
            .await;

        Mock::given(method("POST"))
            .and(path("/v1beta/models/gemini-3.8-flash:generateContent"))
            .respond_with(ResponseTemplate::new(200).set_body_json(json!({
                "candidates": [{
                    "content": { "parts": [{ "text": drill_json }] }
                }]
            })))
            .expect(2)
            .mount(&server)
            .await;

        let adapter = GeminiCoachAdapter::new(server.uri());
        let settings = UserSettings {
            gemini_api_key: "valid-key".into(),
            gemini_model: "gemini-4-hydrogen".into(),
            gemini_fallback_models: vec!["gemini-3.8-flash".into()],
            ..UserSettings::default()
        };

        // Call 1: hits gemini-4-hydrogen (503 -> cooled down), falls back to gemini-3.8-flash
        let (_, m1) = adapter
            .generate_drill(
                &settings,
                &sample_cluster(),
                PracticeMode::Oral,
                LangCode::En,
            )
            .await
            .unwrap();
        assert_eq!(m1, "gemini-3.8-flash");

        // Call 2: bypasses cooled-down gemini-4-hydrogen directly to gemini-3.8-flash
        let (_, m2) = adapter
            .generate_drill(
                &settings,
                &sample_cluster(),
                PracticeMode::Oral,
                LangCode::En,
            )
            .await
            .unwrap();
        assert_eq!(m2, "gemini-3.8-flash");
    }
}
