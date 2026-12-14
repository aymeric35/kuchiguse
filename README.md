# Kuchiguse (口癖) — Japanese Oral & Written Output Cockpit

A local (`localhost`), zero-database Japanese output training workbench built to turn passive JLPT N4/N3/N2 grammar into **active spoken (`会話`) and written (`文章`) reflexes**.

Built with a **Hexagonal (Ports & Adapters) FastAPI backend**, **Vue 3 + Vite + TypeScript + Pinia frontend**, **lazy-loaded local `faster-whisper`**, **structured Gemini coaching with automatic fallback**, **Obsidian Markdown/YAML export**, and **WCAG 2.1 AA verified accessibility**.

---

## Highlights

- **Dual Output Modes (Oral & Written):**
  - **Oral Mode (`会話`):** 6-card timed Decision Drill (`Space`/`R`) → 90s browser monologue (`MediaRecorder` + Web Audio level meter) → local Whisper transcription + self-audit → natural spoken Japanese feedback → **60s Blind Take 2** (corrections completely unmounted from the DOM, 3–4 Japanese cues only) → **3-column Progress Comparison** (`Take 1 → Take 2 → Natural`) → 24h Mission & Obsidian export.
  - **Written Mode (`文章`):** 3 realistic formats (**Quick Message / LINE**, **Mini Journal / 日記**, **Short Pro Email / ビジネス**) with explicit register targeting (`casual`, `polite`, `business`) → Draft 1 + self-audit → register/style + structural feedback → **Blind Rewrite 2** → **3-column Comparison** → Obsidian export.
- **Offline Demo Mode (zero setup for reviewers):** Toggle **Demo Mode** in the top bar (or run `DEMO_MODE=true`) to test every oral, written, dashboard, and export flow locally **without a Gemini API key, Whisper download, or Obsidian vault**.
- **Progress Dashboard & 24h Missions:** Zero-DB analytics computed from `data/clusters.json` and `data/history.json` (Oral/Written split, blind recall completion rate, most frequent error categories, and interactive 24h missions checklist).
- **In-UI Cluster Manager:** Create, edit, and delete grammar clusters directly from the UI while enforcing the strict 7-key `data/clusters.json` schema.
- **Bilingual EN / FR:** Live **EN | FR** toggle switching both the UI and Gemini's coaching language.
- **Clean Architecture & Full Test Pyramid:** `pytest` (+ coverage) + `ruff`, `Vitest` + `@testing-library/vue`, `Playwright` E2E + `@axe-core/playwright` WCAG 2.1 AA audits, and GitHub Actions CI.

---

## Quick Start

### Option A — Instant Demo Mode (No API key, no Whisper download)

```bash
# 1. Backend environment
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 2. Build Vue 3 frontend
cd frontend && npm install && npm run build && cd ..

# 3. Launch in Offline Demo Mode
DEMO_MODE=true uvicorn app:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000** and explore both Oral and Written modes immediately.

### Option B — Full Local Setup (Whisper + Gemini + Obsidian)

1. Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```
2. Configure `.env`:
   ```env
   GEMINI_API_KEY=your_gemini_api_key_here
   GEMINI_MODEL=gemini-4-hydrogen
   GEMINI_FALLBACK_MODELS=gemini-3.8-flash,gemini-3.6-flash,gemini-3.5-flash-lite
   WHISPER_MODEL=kotoba-tech/kotoba-whisper-v2.0-faster
   OBSIDIAN_VAULT_DIR=/mnt/c/Users/YOUR_USER/Obsidian/Output_Sessions
   OBSIDIAN_AUDIO_DIR=/mnt/c/Users/YOUR_USER/Obsidian/Attachments
   DEMO_MODE=false
   ```
3. Build the frontend once (or run Vite in dev mode with hot reload):
   ```bash
   # Production single-process build served by FastAPI
   cd frontend && npm install && npm run build && cd ..
   source .venv/bin/activate
   uvicorn app:app --host 127.0.0.1 --port 8000 --reload
   ```
   *(Optional dev mode with Vite HMR: run `uvicorn app:app --reload` in one terminal and `cd frontend && npm run dev` in another at `http://127.0.0.1:5173`.)*

*(Optional recommended: install `ffmpeg` in your `PATH` for fast browser audio decoding and `.mp3` conversion on Obsidian export — clean PyAV 19+ and raw `.webm` fallbacks are built in.)*

---

## Testing, Linting & Accessibility

```bash
# Backend lint + unit & integration tests with coverage (no Whisper download, no real Gemini calls)
source .venv/bin/activate
pip install -r requirements-dev.txt
ruff check backend app.py tests
pytest --cov --cov-report=term-missing

# Frontend typecheck, build & Vitest unit/component tests
cd frontend
npm run build
npm run test:coverage

# Full-stack Playwright E2E + axe-core WCAG 2.1 AA accessibility tests
npx playwright install chromium
npm run test:e2e
```

---

## Architecture & Documentation

- **[Architecture Guide](docs/architecture.md)** — Hexagonal backend layers, Mermaid system diagram, frontend feature slices, and test pyramid.
- **Architecture Decision Records (ADRs):**
  - [ADR 001 — Vue 3 + Vite over Nuxt](docs/adr/001-vue3-vite-over-nuxt.md)
  - [ADR 002 — Hexagonal Backend & Offline Demo Adapters](docs/adr/002-hexagonal-backend-and-demo-adapters.md)
  - [ADR 003 — Zero-Database File Persistence](docs/adr/003-file-based-persistence-no-db.md)
  - [ADR 004 — Dual Oral & Written Active-Recall Loops](docs/adr/004-oral-and-written-active-recall-loops.md)

---

## Project Structure

```text
.
├── app.py                        # FastAPI ASGI factory & SPA static server
├── backend/
│   ├── config.py                 # Environment settings & fallback chain
│   ├── domain/                   # Pure models, sorting, dashboard stats, Markdown/YAML renderer
│   ├── ports/                    # Python Protocol interfaces
│   ├── adapters/                 # Gemini, Lazy Whisper, Obsidian, JSON repos, Offline Demo adapters
│   ├── application/              # Use cases orchestrating domain + ports
│   └── api/                      # Thin FastAPI routes, DTOs, DI container
├── frontend/                     # Vue 3 + Vite + TypeScript + Pinia SPA
│   ├── src/                      # Features (drill, oral, written, feedback, export, dashboard, clusters)
│   └── e2e/                      # Playwright E2E + @axe-core/playwright WCAG 2.1 AA tests
├── tests/                        # Backend pytest unit & integration tests
├── docs/                         # Architecture guide & ADRs
├── .github/workflows/ci.yml      # GitHub Actions CI pipeline
└── data/clusters.json            # Grammar clusters (strict 7-key schema)
```
