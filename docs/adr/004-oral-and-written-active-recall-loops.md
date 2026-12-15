# ADR 004 — Dual Oral & Written Active-Recall Loops

## Status
Accepted

## Context
Spoken fluency (`会話`) and written accuracy (`文章`, register consistency, kanji/kana balance) train overlapping grammar clusters but require distinct constraints and feedback criteria.

## Decision
Share the same grammar clusters and 4-step active-recall structure across two explicit modes:
- **Oral Mode (`会話`)**: 90s spontaneous monologue → local Whisper transcription + self-audit → spoken-Japanese feedback → 60s blind Take 2 (corrections unmounted from DOM, 3–4 cues only) → side-by-side comparison → 24h mission & Obsidian export.
- **Written Mode (`文章`)**: 3 real-world formats (`quick-message` / LINE, `mini-journal` / 日記, `business-email` / ビジネス) with explicit register targeting (`casual`, `polite`, `business`) → Draft 1 + self-audit → register/style + structural feedback → blind Rewrite 2 → side-by-side comparison → 24h mission & Obsidian export.

## Consequences
- Written output avoids becoming a generic essay checker by enforcing real formats, register discipline, and blind memory recall.
- Both modes produce unified Obsidian frontmatter (`mode: oral | written`) and feed the same progress dashboard.
