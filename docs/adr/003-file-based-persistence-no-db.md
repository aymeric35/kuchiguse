# ADR 003 — Zero-Database File Persistence

## Status
Accepted

## Context
We want full local ownership of learning data with zero database setup, migrations, or background daemons, while supporting both Obsidian note export and an in-app progress dashboard.

## Decision
Keep persistence strictly file-based using atomic writes (`tmp` + `os.replace`):
1. `data/clusters.json` — strict 7-key schema (`id`, `title`, `level`, `forms`, `decision_rule`, `sessions_count`, `last_practiced`).
2. `data/history.json` (git-ignored) — lightweight append-only JSON array powering the Dashboard error breakdown and interactive 24h Missions checklist.
3. Obsidian Markdown notes + YAML frontmatter + `.mp3`/`.webm` audio attachments inside the user's vault.

## Consequences
- Zero database setup; users can inspect, back up, or edit every file by hand.
- Atomic writes prevent partial-file corruption even during crashes.
