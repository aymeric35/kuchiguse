# Kuchiguse Architecture Guide

Kuchiguse is a local, zero-database Japanese Oral & Written Output training cockpit built with a **Hexagonal (Ports & Adapters) Python/FastAPI backend** and a **feature-sliced Vue 3 + Vite + TypeScript + Pinia frontend**.

---

## High-Level System Diagram

```mermaid
flowchart LR
    subgraph Browser["Browser (Vue 3 + TypeScript + Pinia)"]
        UI["Feature Views\n(Drill / Oral / Written / Feedback / Dashboard / Clusters)"]
        Audio["Web Audio API +\nMediaRecorder"]
        Client["Typed API Client\n(X-Demo-Mode header)"]
        UI --> Client
        Audio --> UI
    end

    subgraph FastAPI["FastAPI Backend (Hexagonal Architecture)"]
        Routes["API Layer\n(backend/api/routes.py)"]
        UC["Application Use Cases\n(backend/application/use_cases.py)"]
        Domain["Pure Domain\n(models, sorting, markdown_renderer)"]
        Ports["Ports (Python Protocols)"]
        Routes --> UC
        UC --> Domain
        UC --> Ports
    end

    subgraph Adapters["Swappable Adapters"]
        Gemini["GeminiCoachAdapter\n(google-genai + fallback)"]
        Whisper["FasterWhisperAdapter\n(lazy-loaded + ffmpeg/PyAV)"]
        Obsidian["ObsidianVaultAdapter\n(PyYAML + ffmpeg mp3)"]
        JsonRepo["JsonClusterRepo &\nJsonHistoryRepo"]
        Demo["Demo Adapters\n(100% offline deterministic)"]
    end

    Client -->|HTTP JSON / multipart| Routes
    Ports -.-> Gemini
    Ports -.-> Whisper
    Ports -.-> Obsidian
    Ports -.-> JsonRepo
    Ports -.-> Demo
```

---

## Backend Layer Responsibilities (`backend/`)

| Layer | Path | Rules & Dependencies |
| --- | --- | --- |
| **Domain** | `backend/domain/` | Pure Python + Pydantic models, spaced-repetition sorting, dashboard aggregation, Obsidian YAML/Markdown rendering. **Zero** dependency on FastAPI, Whisper, Gemini, or filesystem I/O. |
| **Ports** | `backend/ports/` | Typed `typing.Protocol` interfaces (`CoachLLMPort`, `TranscriberPort`, `ClusterRepositoryPort`, `HistoryRepositoryPort`, `VaultExporterPort`). |
| **Application** | `backend/application/` | Orchestration use cases (`ClusterUseCases`, `DrillUseCase`, `OralFeedbackUseCase`, `WrittenFeedbackUseCase`, `SaveSessionUseCase`, `DashboardUseCases`). |
| **Adapters** | `backend/adapters/` | Concrete integrations: `GeminiCoachAdapter` (structured Pydantic JSON + automatic model fallback on 503/429/404), `FasterWhisperAdapter` (strict lazy loading + ffmpeg/PyAV 19 float32 decoder), `ObsidianVaultAdapter`, `JsonClusterRepository`, `JsonHistoryRepository`, and offline `Demo*Adapters`. |
| **API / DI** | `backend/api/` & `app.py` | Thin FastAPI routers, DTO schemas, `AppContainer` dependency injection (switches seamlessly between Real and Demo adapters via `DEMO_MODE=true` or per-request `X-Demo-Mode: true`), and static serving of `frontend/dist`. |

---

## Frontend Feature Architecture (`frontend/src/`)

- **`shared/`**: strict API contracts (`types/api.ts`), typed HTTP client (`api/client.ts`), EN/FR i18n dictionary & composable (`i18n/`), reusable `useAudioRecorder` composable (`audio/`).
- **`stores/`**: Pinia stores cleanly separated by responsibility (`appStore`, `clusterStore`, `sessionStore`, `dashboardStore`).
- **`components/`**: App chrome (`TopBar`, `AlertBanners`, `StepperNav`).
- **`features/`**: Self-contained feature views:
  - `drill/StepDrill.vue` — Oral/Written mode selector, cluster grid, timed 6-card flashcard arena (`Space` / `R`).
  - `oral/StepTake1Oral.vue` — 90s browser recorder, live mic level meter, local playback, self-audit.
  - `written/StepDraft1Written.vue` — 3 formats (`quick-message`, `mini-journal`, `business-email`), register selector, character counter, self-audit.
  - `feedback/StepFeedbackRecall.vue` — Feedback consultation, **strictly unmounted correction** during Blind Take 2 / Rewrite 2 (`v-if`), and 3-column **Progress Comparison** (`Take 1 -> Take 2 -> Natural`).
  - `export/StepMissionExport.vue` — 24h mission editor, live Obsidian Tasks preview, export & Markdown preview.
  - `dashboard/DashboardView.vue` — Zero-DB progress metrics, error category breakdown, interactive 24h missions checklist.
  - `clusters/ClusterManagerView.vue` — Accessible CRUD over `data/clusters.json`.

---

## Testing & Accessibility Strategy

1. **Backend (`pytest` + `pytest-cov` + `ruff`)**: unit tests on domain/ports/adapters (mocked Gemini fallback, synthetic ffmpeg + PyAV 19 audio decoding, strict lazy-loading assertion) and FastAPI `TestClient` integration tests.
2. **Frontend (`Vitest` + `@testing-library/vue`)**: component & store tests verifying blind recall DOM isolation, written format-to-register mapping, and EN/FR i18n.
3. **Full-Stack E2E + Accessibility (`Playwright` + `@axe-core/playwright`)**: runs against live FastAPI + built Vue bundle in `DEMO_MODE=true`, asserting complete Oral, Written, Dashboard, and Cluster flows plus **zero WCAG 2.1 AA violations** across every screen.

---

## Architecture Decision Records (ADRs)

- [ADR 001 — Vue 3 + Vite over Nuxt](adr/001-vue3-vite-over-nuxt.md)
- [ADR 002 — Hexagonal Backend & Offline Demo Adapters](adr/002-hexagonal-backend-and-demo-adapters.md)
- [ADR 003 — Zero-Database File Persistence (`clusters.json`, `history.json`, Obsidian)](adr/003-file-based-persistence-no-db.md)
- [ADR 004 — Dual Oral & Written Active-Recall Loops](adr/004-oral-and-written-active-recall-loops.md)
