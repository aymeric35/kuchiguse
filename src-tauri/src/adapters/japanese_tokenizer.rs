use std::borrow::Cow;
use std::sync::OnceLock;

use lindera::dictionary::load_dictionary;
use lindera::mode::Mode;
use lindera::segmenter::Segmenter;

use crate::domain::errors::{AppError, AppResult};
use crate::domain::models::JapaneseToken;

/// Offline Japanese morphological analyzer powered by Lindera + embedded IPADIC.
/// Lazily initializes on the first lookup call so app startup remains instant.
#[derive(Default)]
pub struct JapaneseTokenizerAdapter {
    segmenter: OnceLock<Result<Segmenter, String>>,
}

impl JapaneseTokenizerAdapter {
    fn get_segmenter(&self) -> AppResult<&Segmenter> {
        let init = self.segmenter.get_or_init(|| {
            let dictionary = load_dictionary("embedded://ipadic")
                .map_err(|e| format!("Failed to load embedded IPADIC dictionary: {e}"))?;
            Ok(Segmenter::new(Mode::Normal, dictionary, None))
        });

        match init {
            Ok(seg) => Ok(seg),
            Err(msg) => Err(AppError::Internal(msg.clone())),
        }
    }

    pub fn is_loaded(&self) -> bool {
        self.segmenter.get().is_some()
    }

    /// Tokenizes Japanese text losslessly and attaches contextual hiragana readings
    /// and dictionary base forms to kanji-bearing words.
    pub fn tokenize(&self, text: &str) -> AppResult<Vec<JapaneseToken>> {
        if text.is_empty() {
            return Ok(Vec::new());
        }

        let segmenter = self.get_segmenter()?;
        let mut raw_tokens = segmenter
            .segment(Cow::Borrowed(text))
            .map_err(|e| AppError::Internal(format!("Japanese tokenization failed: {e}")))?;

        let mut out = Vec::with_capacity(raw_tokens.len());
        let mut cursor: usize = 0;

        for token in raw_tokens.iter_mut() {
            if token.byte_start > cursor && token.byte_start <= text.len() {
                out.push(JapaneseToken {
                    surface: text[cursor..token.byte_start].to_string(),
                    reading: None,
                    base_form: None,
                    base_reading: None,
                    has_kanji: false,
                });
            }

            let surface = token.surface.to_string();
            let has_kanji = contains_kanji(&surface);

            let (reading, base_form, base_reading) = if has_kanji {
                let raw_reading = token
                    .get_detail(7)
                    .map(str::trim)
                    .filter(|r| !r.is_empty() && *r != "*")
                    .map(katakana_to_hiragana);

                let raw_base = token
                    .get_detail(6)
                    .map(str::trim)
                    .filter(|b| !b.is_empty() && *b != "*" && *b != surface.as_str())
                    .map(ToString::to_string);

                let computed_base_reading = raw_base
                    .as_deref()
                    .and_then(|base| reading_for_word(segmenter, base));

                (raw_reading, raw_base, computed_base_reading)
            } else {
                (None, None, None)
            };

            out.push(JapaneseToken {
                surface,
                reading,
                base_form,
                base_reading,
                has_kanji,
            });

            if token.byte_end > cursor && token.byte_end <= text.len() {
                cursor = token.byte_end;
            }
        }

        if cursor < text.len() {
            out.push(JapaneseToken {
                surface: text[cursor..].to_string(),
                reading: None,
                base_form: None,
                base_reading: None,
                has_kanji: false,
            });
        }

        disambiguate_contextual_readings(&mut out);

        Ok(out)
    }
}

/// Weather precipitation nouns that strongly select 降る (ふり) over 降りる (おり).
const PRECIPITATION_NOUNS: &[&str] = &[
    "雨",
    "雪",
    "大雨",
    "小雨",
    "霧雨",
    "通り雨",
    "にわか雨",
    "長雨",
    "梅雨",
    "雷雨",
    "大雪",
    "小雪",
    "粉雪",
    "吹雪",
    "雹",
    "霰",
    "みぞれ",
];

fn is_clause_boundary(surface: &str) -> bool {
    matches!(surface, "。" | "！" | "？" | "!" | "?" | "\n")
}

/// Fixes well-known IPADIC bigram disambiguation blind spots using a short clause window.
/// Examples:
/// - `雨が降りそう` -> `降る (ふり)` instead of `降りる (おり)`
/// - `夜の間に` -> `あいだ` instead of `ま` (while preserving `間に合う`, `いつの間にか`, `あっという間`)
/// - `早く寝た方がいい` / `バスの方が早い` -> `ほう` instead of `かた`
/// - `仕事の後に` / `後で` -> `あと` (while preserving `5分後` -> `ご`)
/// - `何ですか` / `何時` -> `なん` vs `何を食べたい` -> `なに`
fn disambiguate_contextual_readings(tokens: &mut [JapaneseToken]) {
    for i in 0..tokens.len() {
        match tokens[i].surface.as_str() {
            "降り" => disambiguate_furi_oriru(tokens, i),
            "間" => disambiguate_aida_ma(tokens, i),
            "方" => disambiguate_hou_kata(tokens, i),
            "後" => disambiguate_ato_go(tokens, i),
            "何" => disambiguate_nani_nan(tokens, i),
            _ => {}
        }
    }
}

fn disambiguate_furi_oriru(tokens: &mut [JapaneseToken], i: usize) {
    let mut saw_precipitation = false;
    let mut saw_wo_particle = false;

    let start = i.saturating_sub(4);
    for prev in tokens[start..i].iter().rev() {
        if is_clause_boundary(&prev.surface) {
            break;
        }
        if prev.surface == "を" {
            saw_wo_particle = true;
        }
        if PRECIPITATION_NOUNS.contains(&prev.surface.as_str()) {
            saw_precipitation = true;
            break;
        }
    }

    if saw_precipitation && !saw_wo_particle {
        tokens[i].reading = Some("ふり".to_string());
        tokens[i].base_form = Some("降る".to_string());
        tokens[i].base_reading = Some("ふる".to_string());
    } else if saw_wo_particle {
        tokens[i].reading = Some("おり".to_string());
        tokens[i].base_form = Some("降りる".to_string());
        tokens[i].base_reading = Some("おりる".to_string());
    }
}

fn disambiguate_aida_ma(tokens: &mut [JapaneseToken], i: usize) {
    let prev1 = i.checked_sub(1).map(|idx| tokens[idx].surface.as_str());
    let prev2 = i.checked_sub(2).map(|idx| tokens[idx].surface.as_str());
    let next1 = tokens.get(i + 1).map(|t| t.surface.as_str());
    let next2 = tokens.get(i + 2).map(|t| t.surface.as_str());

    // Fixed expressions where 間 is unambiguously read ま
    let is_ma_idiom = matches!(
        (next1, next2),
        (Some("に"), Some(n2)) if n2.starts_with('合')
    ) || matches!(
        (next1, next2),
        (Some("も"), Some("なく")) | (Some("もなく"), _)
    ) || matches!(
        (next1, next2),
        (Some("が"), Some(n2))
            if n2.starts_with('悪') || n2.starts_with('抜') || n2.starts_with('空')
    ) || matches!(
        (prev2, prev1),
        (Some("いつ"), Some("の")) | (_, Some("いつの"))
    ) || matches!(prev1, Some("いう") | Some("云う"))
        || matches!((prev2, prev1), (Some("床"), Some("の")));

    if is_ma_idiom {
        tokens[i].reading = Some("ま".to_string());
        return;
    }

    // Temporal/spatial span uses where 間 is read あいだ
    // e.g. 夜の間に, 寝ている間に, 長い間, この間, その間
    let is_aida_context = matches!(
        prev1,
        Some("の" | "この" | "その" | "あの" | "長い" | "短い" | "いる" | "いた" | "てる" | "てた")
    ) || prev1.is_some_and(|p| p.ends_with('る') || p.ends_with('い'));

    if is_aida_context {
        tokens[i].reading = Some("あいだ".to_string());
    }
}

fn disambiguate_hou_kata(tokens: &mut [JapaneseToken], i: usize) {
    let prev1 = i.checked_sub(1).map(|idx| tokens[idx].surface.as_str());
    let next1 = tokens.get(i + 1).map(|t| t.surface.as_str());

    // Demonstrative + 方 = polite person (この方, あの方 -> かた)
    if matches!(prev1, Some("この" | "その" | "あの" | "どの")) {
        tokens[i].reading = Some("かた".to_string());
        return;
    }

    // Comparison / advice pattern (〜た方がいい, 〜ない方がいい, バスの方が早い -> ほう)
    if matches!(prev1, Some("た" | "だ" | "ない" | "なかった"))
        || (next1 == Some("が") && prev1 == Some("の"))
    {
        tokens[i].reading = Some("ほう".to_string());
    }
}

fn disambiguate_ato_go(tokens: &mut [JapaneseToken], i: usize) {
    let prev1 = i.checked_sub(1).map(|idx| tokens[idx].surface.as_str());
    let next1 = tokens.get(i + 1).map(|t| t.surface.as_str());

    if matches!(
        prev1,
        Some("秒" | "分" | "時間" | "日" | "週間" | "ヶ月" | "か月" | "カ月" | "年")
    ) {
        tokens[i].reading = Some("ご".to_string());
        return;
    }

    if next1 == Some("で") || matches!(prev1, Some("の" | "その" | "この")) {
        tokens[i].reading = Some("あと".to_string());
    }
}

fn disambiguate_nani_nan(tokens: &mut [JapaneseToken], i: usize) {
    let next1 = tokens.get(i + 1).map(|t| t.surface.as_str());
    if matches!(
        next1,
        Some(
            "です"
                | "だ"
                | "の"
                | "時"
                | "人"
                | "分"
                | "円"
                | "回"
                | "度"
                | "日"
                | "月"
                | "年"
                | "歳"
                | "階"
                | "個"
                | "冊"
                | "枚"
                | "本"
                | "台"
        )
    ) {
        tokens[i].reading = Some("なん".to_string());
    } else if matches!(next1, Some("を" | "が" | "も" | "か")) {
        tokens[i].reading = Some("なに".to_string());
    }
}

fn reading_for_word(segmenter: &Segmenter, word: &str) -> Option<String> {
    let mut tokens = segmenter.segment(Cow::Borrowed(word)).ok()?;
    if tokens.is_empty() {
        return None;
    }
    let mut acc = String::new();
    for tok in tokens.iter_mut() {
        if let Some(raw) = tok
            .get_detail(7)
            .map(str::trim)
            .filter(|r| !r.is_empty() && *r != "*")
        {
            acc.push_str(&katakana_to_hiragana(raw));
        } else {
            acc.push_str(tok.surface.as_ref());
        }
    }
    if acc.is_empty() {
        None
    } else {
        Some(acc)
    }
}

pub fn contains_kanji(s: &str) -> bool {
    s.chars().any(|c| {
        matches!(
            c,
            '\u{4E00}'..='\u{9FFF}'
                | '\u{3400}'..='\u{4DBF}'
                | '\u{F900}'..='\u{FAFF}'
                | '\u{3005}'
        )
    })
}

pub fn katakana_to_hiragana(s: &str) -> String {
    s.chars()
        .map(|c| {
            let code = c as u32;
            if (0x30A1..=0x30F6).contains(&code) {
                char::from_u32(code - 0x60).unwrap_or(c)
            } else {
                c
            }
        })
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn converts_katakana_to_hiragana_and_detects_kanji() {
        assert_eq!(katakana_to_hiragana("デンシャ"), "でんしゃ");
        assert_eq!(katakana_to_hiragana("チエン"), "ちえん");
        assert_eq!(katakana_to_hiragana("オクレル"), "おくれる");
        assert_eq!(katakana_to_hiragana("ラーメン"), "らーめん");
        assert!(contains_kanji("電車"));
        assert!(contains_kanji("遅れ"));
        assert!(contains_kanji("人々"));
        assert!(!contains_kanji("せいで"));
        assert!(!contains_kanji("カタカナ"));
        assert!(!contains_kanji("Hello 123"));
    }

    #[test]
    fn tokenizes_contextual_kanji_readings_and_base_forms_lazily() {
        let adapter = JapaneseTokenizerAdapter::default();
        assert!(!adapter.is_loaded());

        let sentence = "電車の遅延のせいで、約束の時間に遅れちゃった。";
        let tokens = adapter.tokenize(sentence).unwrap();
        assert!(adapter.is_loaded());

        // Lossless round-trip check
        let reconstructed: String = tokens.iter().map(|t| t.surface.as_str()).collect();
        assert_eq!(reconstructed, sentence);

        let find = |surface: &str| {
            tokens
                .iter()
                .find(|t| t.surface == surface)
                .unwrap_or_else(|| panic!("token '{surface}' not found in {tokens:?}"))
        };

        let densha = find("電車");
        assert!(densha.has_kanji);
        assert_eq!(densha.reading.as_deref(), Some("でんしゃ"));
        assert_eq!(densha.base_form, None);

        let chien = find("遅延");
        assert!(chien.has_kanji);
        assert_eq!(chien.reading.as_deref(), Some("ちえん"));

        let yakusoku = find("約束");
        assert_eq!(yakusoku.reading.as_deref(), Some("やくそく"));

        let jikan = find("時間");
        assert_eq!(jikan.reading.as_deref(), Some("じかん"));

        let okure = find("遅れ");
        assert!(okure.has_kanji);
        assert_eq!(okure.reading.as_deref(), Some("おくれ"));
        assert_eq!(okure.base_form.as_deref(), Some("遅れる"));
        assert_eq!(okure.base_reading.as_deref(), Some("おくれる"));

        // Non-kanji particle should not carry reading
        let particle = find("の");
        assert!(!particle.has_kanji);
        assert_eq!(particle.reading, None);
    }

    #[test]
    fn preserves_spaces_newlines_and_empty_input_losslessly() {
        let adapter = JapaneseTokenizerAdapter::default();
        assert!(adapter.tokenize("").unwrap().is_empty());

        let multiline = "本日の打ち合わせ\n15分 早めに開始します。";
        let tokens = adapter.tokenize(multiline).unwrap();
        let reconstructed: String = tokens.iter().map(|t| t.surface.as_str()).collect();
        assert_eq!(reconstructed, multiline);
    }

    #[test]
    fn disambiguates_furu_vs_oriru_from_clause_context() {
        let adapter = JapaneseTokenizerAdapter::default();

        let rain_tokens = adapter
            .tokenize("うわ、もうすぐ雨が降りそうだね。")
            .unwrap();
        let rain_furi = rain_tokens.iter().find(|t| t.surface == "降り").unwrap();
        assert_eq!(rain_furi.reading.as_deref(), Some("ふり"));
        assert_eq!(rain_furi.base_form.as_deref(), Some("降る"));
        assert_eq!(rain_furi.base_reading.as_deref(), Some("ふる"));

        let train_tokens = adapter.tokenize("次の駅で電車を降りそうだ。").unwrap();
        let train_ori = train_tokens.iter().find(|t| t.surface == "降り").unwrap();
        assert_eq!(train_ori.reading.as_deref(), Some("おり"));
        assert_eq!(train_ori.base_form.as_deref(), Some("降りる"));
        assert_eq!(train_ori.base_reading.as_deref(), Some("おりる"));
    }

    #[test]
    fn disambiguates_aida_vs_ma_and_other_common_n4_n3_homographs() {
        let adapter = JapaneseTokenizerAdapter::default();

        let reading_of = |sentence: &str, target: &str| {
            let tokens = adapter.tokenize(sentence).unwrap();
            tokens
                .iter()
                .find(|t| t.surface == target)
                .unwrap_or_else(|| panic!("token '{target}' not found in {tokens:?}"))
                .reading
                .clone()
        };

        // 間: あいだ vs ま
        assert_eq!(
            reading_of("夜の間に雨が降ったようだ。", "間").as_deref(),
            Some("あいだ")
        );
        assert_eq!(
            reading_of("寝ている間にメールが来ていた。", "間").as_deref(),
            Some("あいだ")
        );
        assert_eq!(
            reading_of("長い間待っていたよ。", "間").as_deref(),
            Some("あいだ")
        );
        assert_eq!(
            reading_of("電車に間に合うかな。", "間に合う").as_deref(),
            Some("まにあう")
        );
        assert_eq!(
            reading_of("いつの間にか雨が止んでいた。", "いつの間にか").as_deref(),
            Some("いつのまにか")
        );
        assert_eq!(
            reading_of("あっという間に終わった。", "あっという間に").as_deref(),
            Some("あっというまに")
        );
        assert_eq!(
            reading_of("間もなく電車が来ます。", "間もなく").as_deref(),
            Some("まもなく")
        );
        assert_eq!(
            reading_of("ちょっと間が悪いな。", "間").as_deref(),
            Some("ま")
        );

        // 方: ほう vs かた
        assert_eq!(
            reading_of("早く寝た方がいいよ。", "方").as_deref(),
            Some("ほう")
        );
        assert_eq!(
            reading_of("電車よりバスの方が早い。", "方").as_deref(),
            Some("ほう")
        );
        assert_eq!(
            reading_of("あの方は先生です。", "方").as_deref(),
            Some("かた")
        );

        // 後: あと vs ご
        assert_eq!(
            reading_of("仕事の後に飲みに行こう。", "後").as_deref(),
            Some("あと")
        );
        assert_eq!(
            reading_of("後で連絡するね。", "後で").as_deref(),
            Some("あとで")
        );
        assert_eq!(
            reading_of("5分後に会いましょう。", "後").as_deref(),
            Some("ご")
        );

        // 何: なに vs なん
        assert_eq!(reading_of("何を食べたい？", "何").as_deref(), Some("なに"));
        assert_eq!(
            reading_of("何時に集合する？", "何").as_deref(),
            Some("なん")
        );
        assert_eq!(reading_of("何ですか？", "何").as_deref(), Some("なん"));
    }
}
