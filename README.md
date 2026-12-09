# Japanese Output Cockpit (Whisper + Gemini + Obsidian)

A local (`localhost`), database-free web application built to run a structured **spoken Japanese (`会話`) output training protocol** in 4 steps:

1. **Timed Decision Drill** (fast grammar nuance reflex)
2. **Monologue Take 1 (90s) + Self-Audit** (local Whisper transcription)
3. **AI Contrastive Feedback + Compressed Take 2 (60s)** (correction hidden, keyword cues only)
4. **24h Mission + Obsidian Export** (Markdown/YAML note + `.mp3` audio embeds)

> **Scope note:** This app is focused exclusively on **spoken output** (there is no separate writing module). Gemini prompts target natural spoken Japanese rather than stiff textbook/written phrasing. The interface and AI coaching support both **English** and **French** via an in-app **EN / FR** toggle.

---

## Architecture & Design Choices

- **Zero database:** state lives purely in [`data/clusters.json`](data/clusters.json) and exported Markdown/YAML notes inside your Obsidian vault.
- **Zero frontend framework / zero build step:** a single dark-mode [`static/index.html`](static/index.html) file (HTML + CSS + Vanilla JS).
- **100% browser audio capture:** uses Web Audio API / `MediaRecorder` and uploads audio to the local backend via `multipart/form-data`.
- **Free local transcription:** `faster-whisper` (`cpu` / `int8`, `language="ja"`, `vad_filter=True`, `condition_on_previous_text=False`) with strict **lazy loading** — the model is only loaded on the first `/api/transcribe` call, never at server startup.
- **Gemini AI coach with automatic fallback:** official `google-genai` SDK with structured JSON outputs (Pydantic schemas) and automatic fallback across backup models on `503` / `429` / transient errors.
- **Clean Obsidian export:** YAML frontmatter generated via `PyYAML`, automatic `.mp3` conversion via `ffmpeg` (with clean `.webm` fallback if `ffmpeg` is unavailable), and an **Obsidian Tasks**-compatible checkbox.

---

## Installation & Setup

### 1. Python virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

*(Optional but recommended: install `ffmpeg` in your `PATH` so recorded audio is automatically converted to `.mp3` on export.)*

### 2. Environment variables (`.env`)

Create your `.env` file from `.env.example`:

```bash
cp .env.example .env
```

Fill in your configuration in `.env`:

```env
# Google AI Studio API key (https://aistudio.google.com/apikey)
GEMINI_API_KEY=your_gemini_api_key_here

# Primary Gemini model + comma-separated fallback models used automatically on 503/429
GEMINI_MODEL=gemini-4-hydrogen
GEMINI_FALLBACK_MODELS=gemini-3.8-flash,gemini-3.6-flash,gemini-3.5-flash-lite

# faster-whisper model (downloaded locally on the first recording)
WHISPER_MODEL=kotoba-tech/kotoba-whisper-v2.0-faster

# Paths to your Obsidian vault folders (e.g. WSL paths to Windows)
OBSIDIAN_VAULT_DIR=/mnt/c/Users/YOUR_USER/Obsidian/Output_Sessions
OBSIDIAN_AUDIO_DIR=/mnt/c/Users/YOUR_USER/Obsidian/Attachments
```

### 3. Run the local server

```bash
source .venv/bin/activate
uvicorn app:app --host 127.0.0.1 --port 8000 --reload
```

Then open **http://127.0.0.1:8000** in your browser. Use the **EN / FR** toggle in the top bar to switch both the interface and Gemini's coaching language at any time.

---

## Session Workflow (~15–20 min)

### Step 1 — Decision Drill (5 min) · *Build instant nuance reflex*
1. Pick a **grammar cluster** from the grid (automatically sorted by lowest `sessions_count` first, then oldest / never-practiced `last_practiced`).
2. Review the cluster's **Decision Rule** (e.g. direct visual impression `そう` vs hearsay `らしい`).
3. Adjust the per-card countdown (`4s` default) and click **Generate Drill (6 cards)**.
4. For each real-life scenario, **say your Japanese sentence out loud** before the timer runs out:
   - **`Space`**: reveal the target form, natural spoken Japanese sentence, and explanation — press **`Space`** again for the next card.
   - **`R`**: restart the timer on the current card.
   *(You can also skip straight to Step 2 if you are already warmed up.)*

### Step 2 — Take 1 (90s) & Self-Audit · *Speak first, spot your own gaps*
1. Enter a **real-life topic for today** (or click one of the quick-inspiration chips).
2. Press **`Space`** (or click **Record Take 1**) and speak freely in Japanese for up to **90 seconds**. Press **`Space`** again to stop.
3. Whisper transcribes your audio locally *(the very first transcription takes a bit longer while the model loads into memory)*.
4. **Self-audit:** listen back to your own recording, inspect the transcript (editable if Whisper misheard a word), and jot down hesitations, missing vocabulary, or grammar doubts in **My Self-Audit**.
5. Click **Analyze with AI** (highlighted once you've listened back or entered your self-audit).

### Step 3 — AI Feedback & Compressed Take 2 (60s) · *Recall without reading*
1. Review Gemini's structured feedback:
   - **Error categories** (`particules`, `conjugaison`, `choix-nuance`, `calque-fr`, `registre`, `vocabulaire`)
   - **Natural spoken version** of your monologue
   - **Structural corrections** (`original` → `corrected` + explanation)
   - **Missed opportunities** to use the week's grammar cluster
   - **3–4 Japanese keywords** extracted from the natural version
2. Click **Start Take 2 (60s) — Hide Correction**:
   - All feedback and corrections are **completely hidden** from view — only the **3–4 Japanese keywords** remain on screen.
   - Press **`Space`** and re-deliver your monologue in **60 seconds** from memory using only those cues.
   *(Take 2 is optional if you want to jump straight to export.)*

### Step 4 — 24h Mission & Obsidian Export · *Bring it into real life*
1. Review or edit the **24h Mission** pre-filled by the AI (one concrete expression to use in a real conversation within 24 hours).
2. Click **Save to Obsidian**:
   - Audio recordings (Take 1 & Take 2) are converted to `.mp3` via `ffmpeg` (or copied as raw `.webm` fallback) into `OBSIDIAN_AUDIO_DIR`.
   - A timestamped Markdown note is written to `OBSIDIAN_VAULT_DIR` with YAML frontmatter (`type: jp-output-session`, `tags: [japonais/output]`), audio embeds `![[...]]`, transcripts, self-audit, feedback, and an **Obsidian Tasks** checkbox:
     ```markdown
     - [ ] Use « ... » in a real conversation
     ```
   - `data/clusters.json` is automatically updated (`sessions_count + 1`, `last_practiced = YYYY-MM-DD`).

---

## Customizing `data/clusters.json`

You can freely edit or replace [`data/clusters.json`](data/clusters.json) with your own JLPT N4/N3/N2 grammar clusters as long as every item follows this exact schema:

```json
[
  {
    "id": "supposition-ouidire",
    "title": "Supposition & ouï-dire",
    "level": "N4/N3",
    "forms": ["〜そう", "〜みたい", "〜らしい", "〜ようだ"],
    "decision_rule": "Apparence directe (そう) / constat familier (みたい) / ouï-dire (らしい) / déduction posée (ようだ)",
    "sessions_count": 0,
    "last_practiced": null
  }
]
```

---

## Project Structure

```text
.
├── app.py                        # FastAPI server & API routes
├── requirements.txt              # Python dependencies
├── .env.example                  # Environment configuration template
├── data/
│   └── clusters.json             # Grammar clusters & session counters
├── services/
│   ├── whisper_service.py        # Local faster-whisper transcription (lazy-loaded)
│   ├── gemini_service.py         # Structured Drill & Feedback (google-genai + fallback)
│   └── obsidian_service.py       # Audio/Markdown/YAML export & clusters.json updates
└── static/
    └── index.html                # Full 4-step bilingual UI (Vanilla JS, EN/FR)
```
