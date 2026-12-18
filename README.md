# Kuchiguse (口癖) — Japanese Oral & Written Output Desktop App

A pre-packaged, zero-database **native desktop application** (Windows / macOS / Linux) built to turn passive JLPT N4/N3/N2 grammar into **active spoken (`会話`) and written (`文章`) reflexes**.

Powered by **Tauri v2**, a **Hexagonal Rust backend**, **local `whisper.cpp` (`whisper-rs` + `kotoba-whisper-v2.0-ggml`)**, **Gemini structured coaching with automatic fallback**, **Obsidian Markdown/YAML export**, and a **WCAG 2.1 AA verified Vue 3 + TypeScript frontend**.

> **Zero Python, zero `ffmpeg`, zero terminal required for end users:** download the installer, click once in **Settings** to fetch the Japanese Whisper model, paste your free Google AI Studio key, and start practicing.

---

## Highlights

- **Dual Output Loops (Oral & Written):**
  - **Oral Mode (`会話`):** 6-card timed Decision Drill (`Space`/`R`) → 90s voice monologue → **100% local Japanese Whisper (`kotoba-whisper-v2.0-ggml`)** + self-audit → natural spoken feedback → **60s Blind Take 2** (corrections completely unmounted from the DOM, 3–4 Japanese cues only) → **3-column Progress Comparison** (`Take 1 → Take 2 → Natural`) → 24h Mission & Obsidian export.
  - **Written Mode (`文章`):** 3 realistic formats (**Quick Message / LINE**, **Mini Journal / 日記**, **Short Pro Email / ビジネス**) with register discipline (`casual`, `polite`, `business`) → Draft 1 + self-audit → register/style + structural feedback → **Blind Rewrite 2** → **3-column Comparison** → Obsidian export.
- **In-App Settings & One-Click Model Manager:**
  - Native OS folder picker for your Obsidian vault & audio attachments.
  - One-click streaming download for `kotoba-whisper-v2.0-ggml` (`Q5_0` ~530 MB recommended or Full FP16 ~1.5 GB) with live progress bar.
  - Configurable primary Gemini model (`gemini-4-hydrogen`) + automatic fallback chain (`gemini-3-flash-preview`, `gemini-3.1-flash-lite`, `gemini-3.5-flash-lite`).
- **Offline Demo Mode:** Try every Oral, Written, Dashboard, and Cluster flow immediately without an API key or Whisper download.
- **Progress Dashboard & Cluster Manager:** Zero-DB error breakdown, interactive 24h Missions checklist, and full CRUD over your grammar clusters.
- **Offline Kanji Reading Lookup & Furigana:** Built-in Rust morphological tokenizer (`lindera` + embedded IPADIC) provides instant non-spoiler kanji reading popovers (with dictionary base forms) on hover/focus and an optional global Furigana toggle.
- **Signed In-App Auto-Updates:** Native Tauri v2 updater (`Ed25519`-signed GitHub Releases) checks silently on startup and lets you update & restart in one click from the banner or **Settings**.
- **Bilingual EN / FR:** Live **EN | FR** toggle switching both the UI and Gemini's coaching language.

---

## For Learners — Download & Launch

1. Download the installer for your OS from **GitHub Releases** (`.exe`/`.msi` for Windows, `.dmg` for macOS, `.AppImage`/`.deb` for Linux).
   *(Note: as an indie open-source app without paid Apple/Windows signing certs, your OS may show a one-time "Unverified developer" prompt on first launch.)*
2. Launch **Kuchiguse** and open the **Settings** tab:
   - Paste your free Google AI Studio API key (`https://aistudio.google.com/apikey`).
   - Click **Download model** next to **Kotoba Whisper v2.0 Q5_0** (~530 MB, downloaded once).
   - Pick your **Obsidian Notes** and **Obsidian Audio** folders using **Browse...**.
3. Switch to **Practice** — or toggle **Demo Mode** at any time to explore offline.

---

## For Developers — Build & Test Locally

### Prerequisites
- **Node.js 22+**
- **Rust stable (`rustup`)**, **CMake**, **Clang / `libclang`**
- **Linux only:** `build-essential pkg-config libssl-dev libwebkit2gtk-4.1-dev libgtk-3-dev librsvg2-dev libayatana-appindicator3-dev`

### Run in Desktop Dev Mode
```bash
cd frontend && npm install && cd ..
frontend/node_modules/.bin/tauri dev
```

### Build Native Installer Bundle
```bash
frontend/node_modules/.bin/tauri build
```

### Run Full Test, Lint & Accessibility Suite
```bash
# Rust formatting, Clippy, and unit tests (mocked Gemini + WAV + repos + domain)
cargo fmt --manifest-path src-tauri/Cargo.toml --check
cargo clippy --manifest-path src-tauri/Cargo.toml --all-targets -- -D warnings
cargo test --manifest-path src-tauri/Cargo.toml

# Frontend typecheck, build, Vitest unit tests, and Playwright E2E + axe-core WCAG 2.1 AA
cd frontend
npm run build
npm run test:coverage
npx playwright install chromium
npm run test:e2e
```

---

## Architecture & ADRs

- **[Architecture Guide](docs/architecture.md)**
- [ADR 001 — Vue 3 + Vite over Nuxt](docs/adr/001-vue3-vite-over-nuxt.md)
- [ADR 002 — Hexagonal Backend & Offline Demo Adapters](docs/adr/002-hexagonal-backend-and-demo-adapters.md)
- [ADR 003 — Zero-Database File Persistence](docs/adr/003-file-based-persistence-no-db.md)
- [ADR 004 — Dual Oral & Written Active-Recall Loops](docs/adr/004-oral-and-written-active-recall-loops.md)
- [ADR 005 — Tauri v2 + Rust + `whisper-rs` Desktop Migration](docs/adr/005-tauri-v2-rust-whisper-rs.md)
