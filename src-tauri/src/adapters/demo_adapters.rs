use std::sync::Mutex;

use chrono::Local;
use uuid::Uuid;

use crate::domain::errors::{AppError, AppResult};
use crate::domain::markdown::render_session_markdown;
use crate::domain::models::{
    Cluster, DrillCard, DrillResult, FeedbackResult, HistoryEntry, JapaneseRegister, LangCode,
    PracticeMode, SessionExportData, StructureError, TranscribeResponse, WrittenFormat,
};

pub struct DemoAdapters {
    history: Mutex<Vec<HistoryEntry>>,
}

impl Default for DemoAdapters {
    fn default() -> Self {
        Self {
            history: Mutex::new(vec![
                HistoryEntry {
                    id: "demo-001".into(),
                    date: "2026-12-13".into(),
                    timestamp: "2026-12-13T19:10:00".into(),
                    mode: PracticeMode::Oral,
                    written_format: None,
                    register_style: None,
                    cluster_id: "supposition-ouidire".into(),
                    cluster_title: "Supposition & ouï-dire".into(),
                    topic: "Weather & commute".into(),
                    error_categories: vec!["choix-nuance".into(), "particules".into()],
                    take2_completed: true,
                    mission_24h: "もうすぐ雨が降りそうだから傘を持っていく".into(),
                    mission_done: true,
                    note_filename: Some("2026-12-13_191000_supposition-ouidire_oral.md".into()),
                },
                HistoryEntry {
                    id: "demo-002".into(),
                    date: "2026-12-14".into(),
                    timestamp: "2026-12-14T12:30:00".into(),
                    mode: PracticeMode::Written,
                    written_format: Some(WrittenFormat::BusinessEmail),
                    register_style: Some(JapaneseRegister::Business),
                    cluster_id: "but-changement".into(),
                    cluster_title: "But, effort & changement".into(),
                    topic: "Rescheduling a team meeting".into(),
                    error_categories: vec!["registre".into(), "choix-nuance".into()],
                    take2_completed: true,
                    mission_24h: "遅れないように早めに準備しておきます".into(),
                    mission_done: false,
                    note_filename: Some("2026-12-14_123000_but-changement_written.md".into()),
                },
                HistoryEntry {
                    id: "demo-003".into(),
                    date: "2026-12-15".into(),
                    timestamp: "2026-12-15T08:45:00".into(),
                    mode: PracticeMode::Oral,
                    written_format: None,
                    register_style: None,
                    cluster_id: "cause-consequence".into(),
                    cluster_title: "Cause, raison & conséquence".into(),
                    topic: "Late train this morning".into(),
                    error_categories: vec!["calque-fr".into(), "particules".into()],
                    take2_completed: false,
                    mission_24h: "電車の遅延のせいで少し遅れそうです".into(),
                    mission_done: false,
                    note_filename: Some("2026-12-15_084500_cause-consequence_oral.md".into()),
                },
            ]),
        }
    }
}

impl DemoAdapters {
    pub fn generate_drill(&self, cluster: &Cluster, lang: LangCode) -> (DrillResult, String) {
        let forms = &cluster.forms;
        let f0 = forms.first().cloned().unwrap_or_else(|| "〜そう".into());
        let f1 = forms
            .get(1 % forms.len())
            .cloned()
            .unwrap_or_else(|| f0.clone());
        let f2 = forms
            .get(2 % forms.len())
            .cloned()
            .unwrap_or_else(|| f0.clone());
        let f3 = forms
            .get(3 % forms.len())
            .cloned()
            .unwrap_or_else(|| f0.clone());

        let cards = if lang.is_fr() {
            vec![
                DrillCard {
                    context_fr: "Tu regardes le ciel qui devient tout gris avant de sortir de chez toi.".into(),
                    target_form: f0.clone(),
                    natural_jp: "うわ、もうすぐ雨が降りそうだね。傘持ってこう。".into(),
                    explanation_fr: format!("Observation visuelle directe : {f0} exprime cette impression immédiate."),
                },
                DrillCard {
                    context_fr: "Un collègue a l'air épuisé ce matin ; tu fais un constat familier.".into(),
                    target_form: f1.clone(),
                    natural_jp: "田中さん、昨日あまり寝られなかったみたいだよ。".into(),
                    explanation_fr: format!("Constat familier à l'oral : {f1} sonne très naturel."),
                },
                DrillCard {
                    context_fr: "Un ami t'a dit que le nouveau ramen ferme tôt le dimanche.".into(),
                    target_form: f2.clone(),
                    natural_jp: "あの新しいラーメン屋、日曜は早く閉まるらしいよ。".into(),
                    explanation_fr: format!("Information rapportée (ouï-dire) : {f2} s'impose ici."),
                },
                DrillCard {
                    context_fr: "En analysant calmement l'avancée du projet, tu déduis qu'il faudra un jour de plus.".into(),
                    target_form: f3.clone(),
                    natural_jp: "この状況を見ると、もう一日必要になるようです。".into(),
                    explanation_fr: format!("Déduction posée à partir d'indices concrets : {f3} convient bien."),
                },
                DrillCard {
                    context_fr: "Un cheesecake en vitrine a l'air délicieux ; tu réagis spontanément.".into(),
                    target_form: f0.clone(),
                    natural_jp: "あのチーズケーキ、めっちゃおいしそう！".into(),
                    explanation_fr: format!("Réaction directe à l'apparence visuelle : {f0}."),
                },
                DrillCard {
                    context_fr: "Tu as lu aux infos que les trains seront retardés demain matin.".into(),
                    target_form: f2.clone(),
                    natural_jp: "明日の朝、電車が遅れるらしいから早めに家を出よう。".into(),
                    explanation_fr: format!("Information issue des médias : {f2} marque le ouï-dire."),
                },
            ]
        } else {
            vec![
                DrillCard {
                    context_fr: "You look up at dark gray clouds right before stepping out.".into(),
                    target_form: f0.clone(),
                    natural_jp: "うわ、もうすぐ雨が降りそうだね。傘を持っていこう。".into(),
                    explanation_fr: format!(
                        "Direct visual impression: {f0} captures immediate appearance."
                    ),
                },
                DrillCard {
                    context_fr:
                        "A coworker looks exhausted at standup; you make a casual observation."
                            .into(),
                    target_form: f1.clone(),
                    natural_jp: "田中さん、昨日あまり寝られなかったみたいだよ。".into(),
                    explanation_fr: format!(
                        "Casual spoken observation: {f1} sounds natural in conversation."
                    ),
                },
                DrillCard {
                    context_fr: "A friend told you the new ramen shop closes early on Sundays."
                        .into(),
                    target_form: f2.clone(),
                    natural_jp: "あの新しいラーメン屋、日曜は早く閉まるらしいよ。".into(),
                    explanation_fr: format!("Second-hand information: {f2} clearly marks hearsay."),
                },
                DrillCard {
                    context_fr:
                        "Reviewing the project metrics calmly, you deduce you need one extra day."
                            .into(),
                    target_form: f3.clone(),
                    natural_jp: "この状況を見ると、もう一日必要になるようです。".into(),
                    explanation_fr: format!(
                        "Reasoned deduction from objective evidence: {f3} fits a composed tone."
                    ),
                },
                DrillCard {
                    context_fr: "You spot a cheesecake in a bakery window and react immediately."
                        .into(),
                    target_form: f0.clone(),
                    natural_jp: "あのチーズケーキ、すごくおいしそう！".into(),
                    explanation_fr: format!(
                        "Immediate visual reaction: {f0} is the natural reflex."
                    ),
                },
                DrillCard {
                    context_fr:
                        "You read in the news that trains might be delayed tomorrow morning.".into(),
                    target_form: f2.clone(),
                    natural_jp: "明日の朝、電車が遅れるらしいから早めに出よう。".into(),
                    explanation_fr: format!(
                        "Reported news information: {f2} conveys hearsay cleanly."
                    ),
                },
            ]
        };

        (DrillResult { cards }, "demo-offline-coach".into())
    }

    pub fn transcribe(&self, take: u8) -> TranscribeResponse {
        let transcript = if take == 2 {
            "夕方になって空が急に暗くなって、もうすぐ雨が降りそうだったから、濡れないように急いで駅まで歩いたよ。"
        } else {
            "今日夕方、空が暗くなって雨が降るらしいと思います。だから早く家に帰るために走りました。"
        };
        TranscribeResponse {
            transcript: transcript.into(),
            temp_audio_id: format!("demo_{}", &Uuid::new_v4().simple().to_string()[..12]),
        }
    }

    pub fn generate_oral_feedback(
        &self,
        cluster: &Cluster,
        lang: LangCode,
    ) -> (FeedbackResult, String) {
        let f0 = cluster
            .forms
            .first()
            .cloned()
            .unwrap_or_else(|| "〜そう".into());
        let fb = FeedbackResult {
            structure_errors: vec![
                StructureError {
                    original: "雨が降るらしいと思います".into(),
                    corrected: "もうすぐ雨が降りそうだなと思う".into(),
                    reason: if lang.is_fr() {
                        format!("Tu vois les nuages directement : utilise {f0} plutôt que le ouï-dire.")
                    } else {
                        format!("You're looking directly at the clouds: use {f0} instead of hearsay.")
                    },
                },
                StructureError {
                    original: "早く家に帰るために走りました".into(),
                    corrected: "雨に濡れないように急いで帰った".into(),
                    reason: if lang.is_fr() {
                        "À l'oral, exprimer le but non-volontaire avec 〜ように est plus fluide.".into()
                    } else {
                        "In spoken Japanese, framing around avoiding getting wet with 〜ように flows better.".into()
                    },
                },
            ],
            native_version: "夕方になったら空が急に暗くなって、もうすぐ雨が降りそうだったんだよね。濡れないように急いで駅まで歩いたよ。".into(),
            missed_opportunities: vec![if lang.is_fr() {
                format!("Tu pouvais placer {f0} dès l'ouverture pour décrire le ciel.")
            } else {
                format!("Use {f0} right at the start to react to what you directly observed.")
            }],
            take2_keywords: vec![
                "空が急に暗くなって".into(),
                "雨が降りそうだった".into(),
                "濡れないように".into(),
                "急いで駅まで".into(),
            ],
            error_categories: vec!["choix-nuance".into(), "calque-fr".into(), "particules".into()],
            suggested_mission: "もうすぐ雨が降りそうだから傘を持っていく".into(),
            register_notes: None,
        };
        (fb, "demo-offline-coach".into())
    }

    pub fn generate_written_feedback(
        &self,
        cluster: &Cluster,
        written_format: WrittenFormat,
        register_style: JapaneseRegister,
        lang: LangCode,
    ) -> (FeedbackResult, String) {
        let f0 = cluster
            .forms
            .first()
            .cloned()
            .unwrap_or_else(|| "〜そう".into());
        let (native, keywords, mission) = match register_style {
            JapaneseRegister::Business => (
                "お疲れ様です。本日の打ち合わせの件ですが、想定より作業が増えそうなため、念のため15分ほど早めに開始できればと思います。ご確認のほどよろしくお願いいたします。",
                vec!["本日の打ち合わせ", "作業が増えそうなため", "早めに開始できれば", "ご確認のほど"],
                "想定より時間がかかりそうなため、早めに共有いたします",
            ),
            JapaneseRegister::Casual => (
                "おつかれ！今日めっちゃ雨降りそうじゃない？帰りに濡れないように、今のうちに駅ナカで傘買っとくことにしたよ〜。",
                vec!["雨降りそうじゃない", "濡れないように", "今のうちに", "傘買っとく"],
                "今日めっちゃ混みそうだから早めに集合しよう",
            ),
            JapaneseRegister::Polite => (
                "今日は朝から少し肌寒く、午後には雨が降りそうでした。帰りに困らないように、出かける前に折りたたみ傘をカバンに入れておきました。",
                vec!["朝から少し肌寒く", "雨が降りそうでした", "困らないように", "折りたたみ傘"],
                "午後から雨が降りそうなので、折りたたみ傘を持ってきました",
            ),
        };

        let fb = FeedbackResult {
            structure_errors: vec![StructureError {
                original: "雨は降ると思います".into(),
                corrected: "雨が降りそうです".into(),
                reason: if lang.is_fr() {
                    format!("La particule が + {f0} exprime mieux un constat direct.")
                } else {
                    format!("Using particle が with {f0} expresses direct appearance cleanly.")
                },
            }],
            native_version: native.into(),
            missed_opportunities: vec![if lang.is_fr() {
                format!(
                    "Intègre {f0} dès la première phrase dans ce format ({}).",
                    written_format.as_str()
                )
            } else {
                format!(
                    "Drop {f0} into your opening sentence in this {} format.",
                    written_format.as_str()
                )
            }],
            take2_keywords: keywords.into_iter().map(str::to_string).collect(),
            error_categories: vec![
                "registre".into(),
                "choix-nuance".into(),
                "particules".into(),
            ],
            suggested_mission: mission.into(),
            register_notes: Some(if lang.is_fr() {
                format!(
                    "Registre cible ({}) : veille à ne pas mélanger formes neutres et polies.",
                    register_style.as_str()
                )
            } else {
                format!("Target register ({}): keep verb endings consistent throughout without mixing だ and です.", register_style.as_str())
            }),
        };
        (fb, "demo-offline-coach".into())
    }

    pub fn export_demo_session(
        &self,
        mut data: SessionExportData,
    ) -> (String, String, Vec<String>, String) {
        let now = Local::now();
        let ts = now.format("%Y-%m-%d_%H%M%S").to_string();
        let mode_suffix = data.mode.as_str();
        let note_filename = format!("{ts}_{}_{mode_suffix}.md", data.cluster.id);

        let mut audio_files = Vec::new();
        if matches!(data.mode, PracticeMode::Oral) {
            let a1 = format!("{ts}_{}_prise1.wav", data.cluster.id);
            data.take1_audio_filename = Some(a1.clone());
            audio_files.push(a1);
            if data
                .take2_text
                .as_deref()
                .map(|s| !s.trim().is_empty())
                .unwrap_or(false)
            {
                let a2 = format!("{ts}_{}_prise2.wav", data.cluster.id);
                data.take2_audio_filename = Some(a2.clone());
                audio_files.push(a2);
            }
        }
        let markdown = render_session_markdown(&data);

        let mut guard = self.history.lock().unwrap();
        guard.push(HistoryEntry {
            id: format!("demo-{}", &Uuid::new_v4().simple().to_string()[..6]),
            date: now.format("%Y-%m-%d").to_string(),
            timestamp: now.format("%Y-%m-%dT%H:%M:%S").to_string(),
            mode: data.mode,
            written_format: data.written_format,
            register_style: data.register_style,
            cluster_id: data.cluster.id.clone(),
            cluster_title: data.cluster.title.clone(),
            topic: data.topic.clone(),
            error_categories: data.feedback.error_categories.clone(),
            take2_completed: data
                .take2_text
                .as_deref()
                .map(|s| !s.trim().is_empty())
                .unwrap_or(false),
            mission_24h: if !data.mission_24h.trim().is_empty() {
                data.mission_24h.clone()
            } else {
                data.feedback.suggested_mission.clone()
            },
            mission_done: false,
            note_filename: Some(note_filename.clone()),
        });

        (
            format!("[DEMO VAULT]/{note_filename}"),
            note_filename,
            audio_files,
            markdown,
        )
    }

    pub fn list_history(&self) -> Vec<HistoryEntry> {
        self.history.lock().unwrap().clone()
    }

    pub fn toggle_mission(&self, entry_id: &str, done: bool) -> AppResult<HistoryEntry> {
        let mut guard = self.history.lock().unwrap();
        let entry = guard.iter_mut().find(|e| e.id == entry_id).ok_or_else(|| {
            AppError::NotFound(format!("Demo history entry not found: '{entry_id}'."))
        })?;
        entry.mission_done = done;
        Ok(entry.clone())
    }
}
