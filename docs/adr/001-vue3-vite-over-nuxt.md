# ADR 001 — Vue 3 + Vite + TypeScript + Pinia over Nuxt

## Status
Accepted

## Context
The initial prototype lived in a single monolithic `static/index.html` file. As the product expanded to include Written Mode, a Progress Dashboard, Cluster CRUD, Demo Mode, and automated unit/E2E/accessibility tests, a modular frontend architecture became necessary.

## Decision
Adopt **Vue 3 + Vite + TypeScript + Pinia** compiled into a static bundle served directly by FastAPI in production (with Vite dev-server proxying `/api` during development), rather than Nuxt.

## Rationale
- Kuchiguse is a local, 100% client-interactive workbench relying heavily on browser-only APIs (`MediaRecorder`, `AudioContext`, `localStorage`, real-time timers).
- SEO and server-side rendering (SSR) provide zero value for a localhost personal cockpit.
- Python/FastAPI is already required to host `faster-whisper` locally; adding Nuxt's Nitro Node server would introduce a second runtime and SSR hydration complexity without product benefit.

## Consequences
- Single production process (`uvicorn app:app`) serves both API and SPA cleanly.
- Fast builds (< 1s), strict `vue-tsc` type checking, and straightforward Vitest + Playwright testing.
