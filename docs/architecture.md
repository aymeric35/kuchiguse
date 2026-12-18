# Kuchiguse V3 Architecture Guide (Tauri v2 + Rust + Vue 3)

Kuchiguse is a native, zero-database desktop cockpit for **spoken (`会話`) and written (`文章`) Japanese output training**, packaged with **Tauri v2**, a **Hexagonal Rust backend (`src-tauri/`)**, **`whisper-rs` (`whisper.cpp`)**, and a **Vue 3 + TypeScript + Pinia frontend (`frontend/`)**.

---

## High-Level System Diagram

```mermaid
flowchart LR
    subgraph WebView["Tauri v2 WebView (Vue 3 + TypeScript + Pinia)"]
        UI["Feature Views\n(Drill / Oral / Written / Feedback / Dashboard / Clusters / Settings)"]
        Audio["Web Audio API +\nOfflineAudioContext 16kHz PCM"]
        Transport["KuchiguseApi Interface\n(TauriApiClient | BrowserDemoApiClient)"]
        UI --> Transport
        Audio --> UI
    end

    subgraph Rust["Rust Backend (src-tauri/)"]
        Cmds["Tauri IPC Commands\n(commands/mod.rs)"]
        Domain["Pure Domain\n(models, sorting, markdown)"]
        Cmds --> Domain
    end

    subgraph Adapters["Rust Adapters"]
        Gemini["GeminiCoachAdapter\n(reqwest rustls + fallback)"]
        Whisper["WhisperRsAdapter\n(lazy whisper.cpp + pure WAV)"]
        Downloader["ModelManager\n(HF streaming downloader)"]
        Obsidian["ObsidianVaultExporter\n(serde_yaml + .wav embeds)"]
        Tokenizer["JapaneseTokenizerAdapter\n(lazy Lindera IPADIC offline)"]
        Updater["Tauri v2 Signed Updater\n(Ed25519 + GitHub latest.json)"]
        JsonRepo["SettingsStore / ClusterRepo / HistoryRepo\n(atomic JSON files)"]
        Demo["DemoAdapters\n(100% offline deterministic)"]
    end

    Transport -->|Tauri invoke / events| Cmds
    Cmds --> Gemini
    Cmds --> Whisper
    Cmds --> Downloader
    Cmds --> Obsidian
    Cmds --> Tokenizer
    Cmds --> Updater
    Cmds --> JsonRepo
    Cmds --> Demo
```

---

## Key Architectural Highlights

1. **Zero Python / Zero `ffmpeg` Runtime Dependency:**
   - Microphone capture happens in the WebView via `MediaRecorder` and is resampled to exact **16 kHz mono `Float32` PCM** using standard Web Audio API (`OfflineAudioContext`).
   - Rust feeds the `f32` buffer directly into lazy-loaded **`whisper-rs`** (`kotoba-tech/kotoba-whisper-v2.0-ggml`) and encodes lossless `.wav` attachments with a pure-Rust 44-byte RIFF header.
2. **In-App Onboarding, Model Downloader & Signed Auto-Updates (`SettingsView.vue`):**
   - Learners never touch `.env` files or terminals: Gemini API key, model fallback chain, Obsidian vault folders (native OS dialog), and one-click `kotoba-whisper-v2.0-ggml` download (with live progress events) are all managed directly inside the app.
   - Native desktop auto-updates (`tauri-plugin-updater` + `tauri-plugin-process`) verify Ed25519 signatures against the embedded public key using GitHub Releases `latest.json` manifests, without relaxing the WebView CSP.
3. **Offline Kanji Reading Lookup (`JapaneseTokenizerAdapter` + `JapaneseText.vue`):**
   - Lazy-loaded `lindera` (embedded IPADIC) tokenizes Japanese text in Rust (< 1 ms) with contextual disambiguation and okurigana-aligned `<ruby>` rendering, providing non-spoiler hover/focus popovers and a global Furigana toggle.
4. **Full Test Pyramid & Accessibility:**
   - **Rust (`cargo fmt`, `cargo clippy -D warnings`, `cargo test`)**: unit tests for domain sorting, YAML/Markdown rendering, atomic JSON repos, pure WAV encoding, lazy Whisper invariants, and `wiremock`-backed Gemini 503 fallback & 401 fail-fast tests.
   - **Frontend (`vue-tsc`, `Vitest` + `@testing-library/vue`)**: store & component tests verifying strict blind recall DOM isolation, written format/register mapping, Cluster CRUD, and Dashboard toggles.
   - **E2E + WCAG 2.1 AA (`Playwright` + `@axe-core/playwright`)**: runs against the built Vue SPA via `BrowserDemoApiClient`, verifying Oral, Written, Comparison, Dashboard, Cluster Manager, and Settings screens with **zero WCAG 2.1 AA violations**.

---

## Architecture Decision Records (ADRs)

- [ADR 001 — Vue 3 + Vite over Nuxt](adr/001-vue3-vite-over-nuxt.md)
- [ADR 002 — Hexagonal Backend & Offline Demo Adapters](adr/002-hexagonal-backend-and-demo-adapters.md)
- [ADR 003 — Zero-Database File Persistence](adr/003-file-based-persistence-no-db.md)
- [ADR 004 — Dual Oral & Written Active-Recall Loops](adr/004-oral-and-written-active-recall-loops.md)
- [ADR 005 — Migration to Tauri v2 + Rust + `whisper-rs`](adr/005-tauri-v2-rust-whisper-rs.md)

---

## Future Technical Roadmap

- **Upgrade Japanese Morphological Dictionary from IPADIC to UniDic (NINJAL):** IPADIC (2007) keeps the installer lightweight (~15 MB) and handles common N4/N3 homographs via contextual post-processing rules (`降り`, `間`, `方`, `後`, `何`). Migrating to **UniDic** (either embedded or downloaded on-demand in **Settings**, mirroring the Kotoba-Whisper model manager) would dramatically improve long-tail contextual reading accuracy for literary/advanced Japanese without relying on hand-maintained disambiguation rules.
- **Yomitan-style Glosses (JMdict):** Enrich the kanji hover popover with concise EN/FR definitions alongside reading and dictionary base form.
- **OS Keyring Secret Storage:** Store the Gemini API key in the native OS credential store (`keyring`) instead of `0600`-protected `settings.json`.
