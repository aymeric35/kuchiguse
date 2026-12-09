# Cockpit Output Japonais (Whisper + Gemini + Obsidian)

Application web locale (`localhost`) sans base de données conçue pour exécuter un protocole d'**entraînement oral spontané en japonais (`会話`)** en 4 étapes :

1. **Decision Drill chronométré** (réflexe de nuance)
2. **Monologue Prise 1 (90s) + Auto-audit** (transcription locale Whisper)
3. **Feedback IA contrastif + Prise 2 compressée (60s)** (correction masquée, repères uniquement)
4. **Mission 24h + Export Obsidian** (note Markdown/YAML + audios `.mp3`)

> **Note :** L'application est dédiée à l'expression **orale** (aucun module écrit séparé). Les prompts Gemini ciblent un japonais parlé naturel et évitent le style manuel scolaire.

---

## Architecture & choix techniques

- **Zéro base de données :** état stocké uniquement dans [`data/clusters.json`](data/clusters.json) et exporté en notes Markdown/YAML dans votre coffre Obsidian.
- **Zéro framework frontend / zéro build :** un seul fichier [`static/index.html`](static/index.html) en mode sombre (HTML + CSS + Vanilla JS).
- **Audio 100 % navigateur :** capture via Web Audio API / `MediaRecorder`, envoyé au backend en `multipart/form-data`.
- **Transcription locale gratuite :** `faster-whisper` (`cpu` / `int8`, `language="ja"`, `vad_filter=True`, `condition_on_previous_text=False`) chargé en **lazy loading** uniquement lors du premier appel à `/api/transcribe`.
- **Coach IA Gemini avec fallback automatique :** SDK officiel `google-genai` avec sortie JSON structurée (schémas Pydantic) et bascule automatique sur des modèles de secours en cas de `503` / `429` / indisponibilité.
- **Export Obsidian propre :** frontmatter YAML via `PyYAML`, conversion audio `.mp3` via `ffmpeg` (avec fallback propre en `.webm` si `ffmpeg` est absent), et case à cocher compatible plugin **Obsidian Tasks**.

---

## Installation & configuration

### 1. Environnement Python

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

*(Optionnel recommandé : installer `ffmpeg` dans le PATH pour convertir automatiquement les enregistrements en `.mp3` lors de l'export Obsidian.)*

### 2. Configuration de `.env`

Créez votre fichier `.env` à partir de `.env.example` :

```bash
cp .env.example .env
```

Renseignez vos valeurs dans `.env` :

```env
# Clé API Google AI Studio (https://aistudio.google.com/apikey)
GEMINI_API_KEY=votre_cle_api

# Modèle principal + modèles de secours essayés automatiquement en cas de 503/429
GEMINI_MODEL=gemini-4-hydrogen
GEMINI_FALLBACK_MODELS=gemini-3.8-flash,gemini-3.6-flash,gemini-3.5-flash-lite

# Modèle faster-whisper (téléchargé localement au 1er enregistrement)
WHISPER_MODEL=kotoba-tech/kotoba-whisper-v2.0-faster

# Chemins vers votre coffre Obsidian (ex: chemins WSL vers Windows)
OBSIDIAN_VAULT_DIR=/mnt/c/Users/TON_USER/Obsidian/Output_Sessions
OBSIDIAN_AUDIO_DIR=/mnt/c/Users/TON_USER/Obsidian/Attachments
```

### 3. Lancer le serveur local

```bash
source .venv/bin/activate
uvicorn app:app --host 127.0.0.1 --port 8000 --reload
```

Ouvrez ensuite **http://127.0.0.1:8000** dans votre navigateur.

---

## Workflow d'une session complète (~15–20 min)

### Étape 1 — Decision Drill (5 min) · *Échauffer le réflexe*
1. Sélectionnez un **cluster** dans la grille (triée automatiquement par `sessions_count` croissant, puis `last_practiced` avec « Jamais pratiqué » en premier).
2. Relisez la **règle de décision** du cluster (ex. `そう` apparence directe vs `らしい` ouï-dire).
3. Réglez si besoin la durée par carte (`4s` par défaut) puis cliquez sur **Générer le drill (6 cartes)**.
4. Pour chaque micro-scénario en français, **formulez votre phrase japonaise à voix haute** avant la fin du chrono :
   - **`Espace`** : révéler la forme attendue + la phrase naturelle + l'explication, puis **`Espace`** à nouveau pour passer à la carte suivante.
   - **`R`** : relancer le chrono sur la carte actuelle.
   *(Vous pouvez aussi passer directement à l'Étape 2 si vous êtes déjà échauffé.)*

### Étape 2 — Prise 1 (90s) & Double Audit · *Parler puis repérer ses blocages*
1. Saisissez un **sujet réel du jour** (ou choisissez une puce d'inspiration).
2. Appuyez sur **`Espace`** (ou cliquez sur **Enregistrer Prise 1**) et parlez librement en japonais pendant **90 secondes max**. Réappuyez sur **`Espace`** pour arrêter.
3. Whisper transcrit localement votre enregistrement *(le tout premier appel charge le modèle en mémoire)*.
4. **Auto-audit :** réécoutez votre voix avec le lecteur audio, relisez la transcription (modifiable à la main si Whisper a fait une petite coquille), puis notez dans **Mon auto-audit** vos hésitations, mots manquants ou doutes de nuance.
5. Cliquez sur **Analyser avec l'IA** (mis en avant dès que vous avez réécouté l'audio ou saisi votre auto-audit).

### Étape 3 — Feedback IA & Prise 2 compressée (60s) · *Ancrer sans lire*
1. Consultez le feedback structuré :
   - **Catégories d'erreurs** (`particules`, `conjugaison`, `choix-nuance`, `calque-fr`, `registre`, `vocabulaire`)
   - **Version orale naturelle** complète
   - **Corrections de structure** (`original` → `corrigé` + explication en français)
   - **Opportunités manquées** d'utiliser le cluster de la semaine
   - **3 à 4 mots-clés japonais** tirés de la version naturelle
2. Cliquez sur **Lancer Prise 2 (60s) — Masquer la correction** :
   - La correction est **entièrement masquée** : seuls les **3–4 mots-clés** restent à l'écran.
   - Appuyez sur **`Espace`** et reformulez votre monologue en **60 secondes** de mémoire en vous appuyant uniquement sur ces repères.
   *(La Prise 2 est optionnelle si vous souhaitez exporter directement.)*

### Étape 4 — Mission 24h & Export Obsidian · *Transférer dans la vraie vie*
1. Ajustez si besoin la **Mission 24h** pré-remplie par l'IA (une tournure concrète à glisser dans une vraie conversation sous 24h).
2. Cliquez sur **Sauvegarder dans Obsidian** :
   - Les audios sont convertis en `.mp3` (ou copiés en `.webm` en fallback) dans `OBSIDIAN_AUDIO_DIR`.
   - Une note horodatée est créée dans `OBSIDIAN_VAULT_DIR` avec frontmatter YAML (`type: jp-output-session`, `tags: [japonais/output]`), embeds audio `![[...]]`, transcriptions, auto-audit, feedback et case à cocher compatible **Obsidian Tasks** :
     ```markdown
     - [ ] Placer « ... » dans une vraie conversation
     ```
   - `data/clusters.json` est mis à jour automatiquement (`sessions_count + 1`, `last_practiced = YYYY-MM-DD`).

---

## Personnaliser `data/clusters.json`

Vous pouvez éditer ou remplacer [`data/clusters.json`](data/clusters.json) librement en respectant ce schéma strict pour chaque entrée :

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

## Structure du projet

```text
.
├── app.py                        # Serveur FastAPI et routes API
├── requirements.txt              # Dépendances Python
├── .env.example                  # Modèle de configuration
├── data/
│   └── clusters.json             # Clusters grammaticaux et suivi des sessions
├── services/
│   ├── whisper_service.py        # Transcription locale faster-whisper (lazy-loaded)
│   ├── gemini_service.py         # Drill + Feedback structuré (google-genai + fallback)
│   └── obsidian_service.py       # Export audio/Markdown/YAML et MAJ clusters.json
└── static/
    └── index.html                # Interface complète en 4 étapes (Vanilla JS)
```
