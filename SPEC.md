# SPEC — Cockpit local d'entraînement Output Japonais (Obsidian + Whisper + Gemini)

## Objectif
Application web locale (localhost) sans base de données permettant d'exécuter un protocole d'entraînement oral japonais en 3 boucles :
1. Decision Drill chronométré
2. Monologue Prise 1 + Auto-audit + Feedback IA
3. Prise 2 compressée (correction masquée) + Mission 24h + Export Obsidian

## Contraintes strictes
- **Zéro base de données** (pas de SQLite) : stockage uniquement via `data/clusters.json` et export en notes Markdown/YAML dans un coffre Obsidian.
- **Zéro framework frontend / zéro build step** : un seul fichier `static/index.html` (HTML + CSS propre en mode sombre + Vanilla JS).
- **Audio 100 % navigateur** : capture via Web Audio API / MediaRecorder dans le navigateur Windows, envoyé au backend en `multipart/form-data`. Ne PAS utiliser `pyaudio` ou `sounddevice`.
- **Transcription locale gratuite** : `faster-whisper` avec `device="cpu"`, `compute_type="int8"`, `language="ja"`, `vad_filter=True`, `condition_on_previous_text=False`.
  - **Lazy loading obligatoire** : le modèle Whisper ne doit JAMAIS être chargé au démarrage du serveur, uniquement lors du premier appel à `/api/transcribe`.
  - Convertir les audios sauvegardés en `.mp3` via `ffmpeg` si disponible dans le PATH, sinon conserver le format brut (`.webm`) en fallback propre sans planter.
- **SDK Gemini officiel** : utiliser `google-genai` (`from google import genai` et `from google.genai import types`), avec `system_instruction` dans `GenerateContentConfig` et sortie JSON structurée (`response_mime_type="application/json"` + schéma Pydantic).

## Configuration (`.env` et `.env.example`)
- `GEMINI_API_KEY`
- `GEMINI_MODEL` (configurable, ex: modèle Flash actif sur Google AI Studio)
- `WHISPER_MODEL` (défaut : `kotoba-tech/kotoba-whisper-v2.0-faster`)
- `OBSIDIAN_VAULT_DIR` (chemin WSL vers le dossier des sessions, ex: `/mnt/c/Users/TON_USER/Obsidian/Output_Sessions`)
- `OBSIDIAN_AUDIO_DIR` (dossier pièces jointes Obsidian)

## Structure du projet
- `app.py` (FastAPI + uvicorn sur `127.0.0.1:8000`)
- `requirements.txt`
- `services/whisper_service.py` (singleton lazy-loaded + gestion fichiers temporaires audio)
- `services/gemini_service.py` (génération du drill + analyse contrastive structurée)
- `services/obsidian_service.py` (écriture Markdown avec frontmatter généré proprement via `PyYAML`)
- `data/clusters.json`
- `static/index.html`

## Schéma strict de `data/clusters.json`
Respecter impérativement cette structure exacte pour chaque objet du tableau JSON afin de permettre le remplacement ultérieur du fichier sans casser le code :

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

Initialiser `data/clusters.json` avec 5 clusters de test pertinents pour l'oral N4/N3 (dont `supposition-ouidire` et `but-changement` : `〜ために / 〜ように / 〜ようになる / 〜ようにする`).

## Endpoints API
1. `GET /api/clusters` : retourne les clusters de `data/clusters.json` triés par `sessions_count` croissant puis `last_practiced` (`null` en premier).
2. `POST /api/drill/generate` : prend `{cluster_id}` -> appelle Gemini pour générer 6 micro-scénarios concrets en français testant la distinction entre les formes du cluster, chacun avec `{context_fr, target_form, natural_jp, explanation_fr}`.
3. `POST /api/transcribe` : reçoit un fichier audio -> transcrit via `faster-whisper`, garde l'audio dans un dossier temporaire et retourne `{transcript, temp_audio_id}`.
4. `POST /api/feedback` : reçoit `{cluster_id, topic, transcript_take1, self_audit}` -> appelle Gemini (explications en français, japonais oral naturel, pas de style manuel/écrit) et retourne un JSON strict :
   - `structure_errors`: liste de `{original, corrected, reason}`
   - `native_version`: reformulation orale naturelle complète
   - `missed_opportunities`: où le cluster de la semaine aurait pu être utilisé
   - `take2_keywords`: 3 à 4 mots-clés/expressions courtes en japonais tirés de `native_version` (pour guider la Prise 2 sans lire la correction)
   - `error_categories`: liste normalisée parmi `["particules", "conjugaison", "choix-nuance", "calque-fr", "registre", "vocabulaire"]`
   - `suggested_mission`: 1 tournure concrète à placer dans une vraie conversation sous 24h
5. `POST /api/session/save` : reçoit l'état complet (cluster, sujet, `temp_audio_id` prise 1 & prise 2 optionnelle, transcriptions, auto-audit, feedback, mission 24h) -> convertit/copie les audios dans `OBSIDIAN_AUDIO_DIR`, écrit la note horodatée dans `OBSIDIAN_VAULT_DIR`, incrémente `sessions_count` et met à jour `last_practiced` (YYYY-MM-DD) dans `data/clusters.json`.

## Parcours UI (`static/index.html`) en 4 étapes
- **Étape 1 — Decision Drill (5 min) :** Sélection du cluster (avec rappel de sa `decision_rule`) -> chargement des 6 cartes -> chrono visuel de 4 secondes par carte (réglable) + raccourci clavier `Espace` pour révéler la réponse / passer à la carte suivante.
- **Étape 2 — Prise 1 & Double Audit :** Champ libre pour le sujet réel du jour -> bouton/touche `Espace` pour enregistrer (chrono 90s) -> lecteur audio de sa propre voix + affichage de la transcription Whisper -> champ textarea « Mon auto-audit » (bouton « Analyser avec l'IA » mis en avant après saisie/écoute).
- **Étape 3 — Feedback & Prise 2 compressée :** Affichage clair du feedback -> bouton « Lancer Prise 2 (60s) » qui **masque entièrement la correction** et n'affiche à l'écran que les 3-4 `take2_keywords` + chrono 60s + enregistrement audio + transcription.
- **Étape 4 — Mission 24h & Export Obsidian :** Champ éditable pré-rempli avec `suggested_mission` -> bouton « Sauvegarder dans Obsidian » avec affichage du chemin du fichier créé.

## Format de la note Obsidian générée
Frontmatter YAML généré avec `PyYAML` (`allow_unicode=True`, `sort_keys=False`) :
- `date` (YYYY-MM-DD)
- `type: jp-output-session`
- `cluster` (id du cluster)
- `target_forms` (liste des formes du cluster)
- `error_categories` (liste normalisée)
- `take2_completed` (`true`/`false`)
- `tags: [japonais/output]`

Corps Markdown :
- Embeds audio `![[nom_prise1.mp3]]` (et `![[nom_prise2.mp3]]` si Prise 2 faite)
- Sujet, Transcriptions Prise 1 & Prise 2, Auto-audit, Feedback structuré
- Section Mission 24h avec case à cocher compatible plugin Tasks : `- [ ] Placer « ... » dans une vraie conversation`

## Règles de vérification pour l'agent (IMPORTANT)
- **NE PAS télécharger le modèle Whisper** et **NE PAS appeler `/api/transcribe`** lors des tests de validation.
- **NE PAS faire d'appel réseau réel vers l'API Gemini** lors des tests.
- Vérifier uniquement : création du `.venv`, installation des dépendances, démarrage propre de `uvicorn`, réponse HTTP 200 sur `GET /` et `GET /api/clusters`, et validité des schémas/imports (tests unitaires mockés bienvenus si besoin).
