# ADR 002 — Hexagonal Backend & Offline Demo Adapters

## Status
Accepted

## Context
AI applications often suffer from two chronic issues:
1. Tight coupling between HTTP handlers, LLM SDKs, local ML models, and filesystem exports makes automated testing slow or brittle.
2. Portfolio reviewers and CI pipelines cannot easily test the app without provisioning API keys, downloading gigabytes of Whisper weights, or mounting an Obsidian vault.

## Decision
Structure `backend/` using **Ports & Adapters (Hexagonal Architecture)** and provide first-class offline **`Demo*Adapters`** toggleable via `DEMO_MODE=true` or per-request `X-Demo-Mode: true` headers.

## Rationale
- Pure domain logic (`sorting`, `markdown_renderer`, Pydantic invariants) achieves ~100% unit test coverage in milliseconds.
- `DemoCoachLLMAdapter`, `DemoTranscriberAdapter`, and `DemoVaultExporterAdapter` implement the exact same `Protocol` ports as Gemini, Whisper, and Obsidian.
- Reviewers can explore Oral, Written, Comparison, Dashboard, and Export workflows locally in seconds, and Playwright E2E + axe-core tests run deterministically in CI.

## Consequences
- Slight increase in file count compared to flat scripts, paid back immediately in maintainability, testability, and zero-friction demos.
