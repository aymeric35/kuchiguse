# ADR 005 — Migration to Tauri v2 + Rust + `whisper-rs` Desktop App

## Status
Accepted (V3)

## Context
V2 delivered a clean FastAPI + Vue 3 architecture, but sharing Kuchiguse as an open-source tool for non-technical Japanese learners still required installing Python, creating a `.venv`, editing `.env`, installing `ffmpeg`, and running `uvicorn` in a terminal.

## Decision
Replace the Python backend with a **native Tauri v2 + Rust backend** (`src-tauri/`) wrapping the existing **Vue 3 + TypeScript + Pinia frontend** (`frontend/`):
- **Local Japanese speech recognition:** `whisper-rs` (`whisper.cpp`) with lazy-loaded **`kotoba-tech/kotoba-whisper-v2.0-ggml`** downloaded on demand inside the app's **Settings** screen (with live progress bar).
- **Zero `ffmpeg` requirement:** The WebView resamples recorded microphone audio into exact 16 kHz mono `Float32` PCM via standard Web Audio API (`OfflineAudioContext`), and Rust writes lossless 16 kHz `.wav` files directly with a pure-Rust 44-byte RIFF header.
- **Direct Gemini REST client:** `reqwest` (rustls) with structured `responseSchema` JSON output and automatic fallback across configured models on 503/429/404, tested offline with `wiremock`.
- **Cross-platform pre-packaged installers:** `.github/workflows/release.yml` uses `tauri-apps/tauri-action` to produce `.exe`/`.msi`, `.dmg`, and `.AppImage`/`.deb` builds on every `v*` tag.
- **Browser Demo Fallback for E2E & Accessibility CI:** `frontend/src/shared/api/client.ts` automatically uses `TauriApiClient` inside the native desktop app and `BrowserDemoApiClient` inside Chromium so Playwright + `@axe-core/playwright` WCAG 2.1 AA audits continue running headlessly in CI.

## Consequences
- Single Rust + Vue 3 codebase (no duplicate Python & Rust backends to maintain).
- Non-technical learners download and double-click one ~15 MB app instead of wrestling with Python environments or WSL paths.
- Unsigned indie binaries may trigger a one-time macOS Gatekeeper / Windows SmartScreen prompt until code-signing certificates are added.
