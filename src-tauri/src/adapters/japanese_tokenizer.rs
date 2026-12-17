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

        Ok(out)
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
}
