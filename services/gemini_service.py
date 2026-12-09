"""Gemini service via the official google-genai SDK with structured JSON output, automatic fallback, and EN/FR coaching."""

from __future__ import annotations

import logging
import os
from typing import Any, Literal, TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

DEFAULT_GEMINI_MODEL = "gemini-4-hydrogen"
DEFAULT_GEMINI_FALLBACK_MODELS = (
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
)

TModel = TypeVar("TModel", bound=BaseModel)
LangCode = Literal["en", "fr"]

ErrorCategory = Literal[
    "particules",
    "conjugaison",
    "choix-nuance",
    "calque-fr",
    "registre",
    "vocabulaire",
]


def normalize_lang(lang: str | None) -> LangCode:
    return "fr" if str(lang or "").strip().lower().startswith("fr") else "en"


class GeminiConfigError(RuntimeError):
    """Gemini configuration error (missing or invalid API key)."""


class GeminiAPIError(RuntimeError):
    """Error during a Gemini API call."""


class DrillCard(BaseModel):
    context_fr: str = Field(
        description="Concrete everyday micro-scenario (1-2 sentences) in the requested coaching language requiring a specific nuance."
    )
    target_form: str = Field(
        description="The exact form from the cluster expected for this scenario."
    )
    natural_jp: str = Field(
        description="Model sentence in natural spoken Japanese (casual/everyday conversation, never textbook/written style)."
    )
    explanation_fr: str = Field(
        description="Short, clear explanation in the requested coaching language justifying why this form fits better than the other cluster forms."
    )


class DrillResponse(BaseModel):
    cards: list[DrillCard] = Field(
        description="Exactly 6 micro-scenarios covering all forms of the cluster."
    )


class StructureError(BaseModel):
    original: str = Field(
        description="Problematic segment extracted from Take 1."
    )
    corrected: str = Field(
        description="Natural spoken Japanese reformulation."
    )
    reason: str = Field(
        description="Concise explanation in the requested coaching language (nuance, particle, literal translation, etc.)."
    )


class FeedbackResponse(BaseModel):
    structure_errors: list[StructureError] = Field(
        description="Targeted list of main structural errors or awkward phrasings (max 6, ordered by impact)."
    )
    native_version: str = Field(
        description="Complete reformulation of the monologue in natural, fluid, idiomatic spoken Japanese."
    )
    missed_opportunities: list[str] = Field(
        description="Specific places where a form from the week's cluster could have been used naturally (in the requested coaching language with a short Japanese example)."
    )
    take2_keywords: list[str] = Field(
        description="3 to 4 short Japanese keywords or expressions drawn from native_version to guide Take 2 without reading the correction."
    )
    error_categories: list[ErrorCategory] = Field(
        description="Normalized error categories from: particules, conjugaison, choix-nuance, calque-fr, registre, vocabulaire."
    )
    suggested_mission: str = Field(
        description="1 concrete Japanese phrasing (with brief context in the requested coaching language) to use in a real conversation within 24h."
    )


def get_model_chain() -> list[str]:
    """Returns the ordered list [primary model, ...fallback models] without duplicates."""
    primary = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
    raw_fallbacks = os.getenv("GEMINI_FALLBACK_MODELS")
    if raw_fallbacks is None:
        fallbacks = list(DEFAULT_GEMINI_FALLBACK_MODELS)
    else:
        fallbacks = [m.strip() for m in raw_fallbacks.split(",") if m.strip()]

    chain: list[str] = []
    for model_name in [primary, *fallbacks]:
        if model_name and model_name not in chain:
            chain.append(model_name)
    return chain


def get_gemini_config_status() -> dict[str, Any]:
    """Returns configuration status without exposing the API key or making any network call."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    chain = get_model_chain()
    missing_or_placeholder = (
        not api_key
        or api_key.lower() in {"your_gemini_api_key_here", "changeme", "xxx"}
        or "your_gemini" in api_key.lower()
    )
    return {
        "configured": not missing_or_placeholder,
        "model": chain[0],
        "fallback_models": chain[1:],
        "issue": (
            "GEMINI_API_KEY non configurée dans .env (ajoutez votre clé Google AI Studio)."
            if missing_or_placeholder
            else None
        ),
        "issue_en": (
            "GEMINI_API_KEY is not configured in .env (add your Google AI Studio key)."
            if missing_or_placeholder
            else None
        ),
    }


def _get_client_and_models(lang: LangCode) -> tuple[genai.Client, list[str]]:
    status = get_gemini_config_status()
    if not status["configured"]:
        if lang == "fr":
            raise GeminiConfigError(
                "Clé API Gemini manquante ou non configurée. "
                "Renseignez GEMINI_API_KEY dans votre fichier .env puis redémarrez le serveur "
                "(clé disponible sur Google AI Studio)."
            )
        raise GeminiConfigError(
            "Gemini API key is missing or not configured. "
            "Set GEMINI_API_KEY in your .env file and restart the server "
            "(available on Google AI Studio)."
        )
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    return genai.Client(api_key=api_key), get_model_chain()


def _is_auth_error(exc: Exception) -> bool:
    lower = str(exc).lower()
    return (
        "api_key_invalid" in lower
        or "api key not valid" in lower
        or "permission_denied" in lower
        or "401" in lower
        or "403" in lower
    )


def _is_fallbackable_error(exc: Exception) -> bool:
    """Determines whether an error warrants falling back to the next model."""
    if _is_auth_error(exc):
        return False
    lower = str(exc).lower()
    fallback_signals = (
        "503",
        "unavailable",
        "high demand",
        "overloaded",
        "429",
        "quota",
        "resource_exhausted",
        "404",
        "not_found",
        "not found",
        "500",
        "502",
        "504",
        "internal",
        "deadline_exceeded",
        "timeout",
    )
    return any(sig in lower for sig in fallback_signals)


def _format_gemini_error(exc: Exception, model: str, lang: LangCode) -> str:
    raw = str(exc)
    lower = raw.lower()
    if _is_auth_error(exc):
        return (
            "Clé API Gemini invalide ou refusée par Google AI Studio. Vérifiez GEMINI_API_KEY dans votre fichier .env."
            if lang == "fr"
            else "Invalid or rejected Gemini API key. Please check GEMINI_API_KEY in your .env file."
        )
    if "503" in lower or "unavailable" in lower or "high demand" in lower:
        return (
            f"Le modèle Gemini ({model}) est temporairement surchargé (503 UNAVAILABLE). Réessayez dans quelques instants."
            if lang == "fr"
            else f"Gemini model ({model}) is temporarily experiencing high demand (503 UNAVAILABLE). Please try again shortly."
        )
    if "429" in lower or "quota" in lower or "resource_exhausted" in lower:
        return (
            f"Quota API Gemini atteint sur {model} (erreur 429). Patientez quelques instants ou vérifiez vos quotas sur Google AI Studio."
            if lang == "fr"
            else f"Gemini API quota exceeded on {model} (429). Wait a moment or check your Google AI Studio quotas."
        )
    if "404" in lower or "not found" in lower or "not_found" in lower:
        return (
            f"Le modèle Gemini configuré (« {model} ») est introuvable ou indisponible. Vérifiez GEMINI_MODEL dans votre fichier .env."
            if lang == "fr"
            else f"Configured Gemini model ('{model}') was not found or is unavailable. Check GEMINI_MODEL in your .env file."
        )
    return (
        f"Erreur lors de l'appel à l'API Gemini ({model}) : {raw}"
        if lang == "fr"
        else f"Error calling Gemini API ({model}): {raw}"
    )


def _call_with_fallback(
    *,
    client: genai.Client,
    models: list[str],
    contents: str,
    config: types.GenerateContentConfig,
    schema: type[TModel],
    empty_error_msg: str,
    lang: LangCode,
) -> tuple[TModel, str]:
    """Runs generate_content across the model chain with automatic fallback on 503/429/404."""
    attempts: list[tuple[str, str]] = []

    for idx, model_name in enumerate(models):
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=contents,
                config=config,
            )
            parsed_obj: TModel | None = None
            if getattr(response, "parsed", None) is not None:
                parsed = response.parsed
                parsed_obj = parsed if isinstance(parsed, schema) else schema.model_validate(parsed)
            elif response.text:
                parsed_obj = schema.model_validate_json(response.text)

            if parsed_obj is None:
                raise GeminiAPIError(empty_error_msg)

            if idx > 0:
                logger.info(
                    "Gemini fallback succeeded on %s (after failures on: %s).",
                    model_name,
                    ", ".join(m for m, _ in attempts),
                )
            return parsed_obj, model_name
        except GeminiConfigError:
            raise
        except Exception as exc:
            if _is_auth_error(exc):
                raise GeminiAPIError(_format_gemini_error(exc, model_name, lang)) from exc

            short_reason = _format_gemini_error(exc, model_name, lang)
            attempts.append((model_name, short_reason))

            has_next = idx + 1 < len(models)
            if has_next and _is_fallbackable_error(exc):
                logger.warning(
                    "Gemini model %s unavailable (%s) -> falling back to %s.",
                    model_name,
                    exc,
                    models[idx + 1],
                )
                continue

            if len(attempts) == 1:
                raise GeminiAPIError(short_reason) from exc

            summary = " | ".join(f"{m}: {err}" for m, err in attempts)
            if lang == "fr":
                raise GeminiAPIError(
                    f"Tous les modèles Gemini tentés ont échoué ({', '.join(m for m, _ in attempts)}). Détails : {summary}"
                ) from exc
            raise GeminiAPIError(
                f"All attempted Gemini models failed ({', '.join(m for m, _ in attempts)}). Details: {summary}"
            ) from exc

    raise GeminiAPIError("No Gemini model configured." if lang == "en" else "Aucun modèle Gemini configuré.")


def generate_drill(cluster: dict[str, Any], lang: str = "en") -> tuple[DrillResponse, str]:
    """Generates 6 Decision Drill micro-scenarios and returns (DrillResponse, model_used)."""
    resolved_lang = normalize_lang(lang)
    client, models = _get_client_and_models(resolved_lang)

    forms_str = ", ".join(cluster.get("forms", []))

    if resolved_lang == "fr":
        system_instruction = (
            "Tu es un coach exigeant d'expression orale japonaise (niveau N4/N3) pour un apprenant francophone.\n"
            "Ta mission : créer un Decision Drill rapide pour entraîner le réflexe de choix entre plusieurs formes grammaticales proches.\n"
            "Règles strictes :\n"
            "- Génère EXACTEMENT 6 micro-scénarios concrets et vivants de la vie quotidienne (amis, travail, sorties, météo, resto, quotidien).\n"
            "- Répartis les 6 cartes pour couvrir TOUTES les formes du cluster de manière équilibrée.\n"
            "- Rédige `context_fr` et `explanation_fr` en FRANÇAIS clair.\n"
            "- Chaque `context_fr` doit donner un indice situationnel clair (ex: ce qu'on voit directement vs ce qu'on a entendu d'un ami) sans nommer la forme japonaise attendue.\n"
            "- `natural_jp` doit être du japonais oral naturel (会話), court et idiomatique, JAMAIS du style manuel scolaire ou écrit rigide.\n"
            "- `explanation_fr` doit expliquer en 1-2 phrases courtes pourquoi `target_form` est la meilleure nuance ici par rapport aux autres formes du cluster.\n"
            "- Réponds uniquement dans le schéma JSON demandé."
        )
        user_prompt = (
            f"Cluster : {cluster.get('title')} (ID: {cluster.get('id')}, niveau: {cluster.get('level')})\n"
            f"Formes à discriminer : {forms_str}\n"
            f"Règle de décision : {cluster.get('decision_rule')}\n\n"
            "Génère exactement 6 cartes de Decision Drill variées et réalistes en français."
        )
        empty_msg = "Réponse vide reçue de Gemini lors de la génération du drill."
    else:
        system_instruction = (
            "You are a sharp spoken-Japanese coach (JLPT N4/N3 level) for an English-speaking learner.\n"
            "Your task: create a fast Decision Drill to train instant nuance selection between closely related Japanese grammar forms.\n"
            "Strict rules:\n"
            "- Generate EXACTLY 6 concrete, vivid everyday-life micro-scenarios (friends, work, weather, restaurants, outings, daily life).\n"
            "- Balance the 6 cards so ALL forms in the cluster are practiced.\n"
            "- Write BOTH `context_fr` and `explanation_fr` strictly in natural, clear ENGLISH (note: keep the JSON field names `context_fr` and `explanation_fr` unchanged, only their text content must be in English).\n"
            "- Each `context_fr` must include a clear situational cue (e.g., direct visual observation vs. something heard from a friend) without naming the target Japanese form.\n"
            "- `natural_jp` must be natural spoken Japanese (会話), short and idiomatic — NEVER stiff textbook or written style.\n"
            "- `explanation_fr` must explain in 1-2 concise English sentences why `target_form` fits best here compared to the other forms in the cluster.\n"
            "- Respond strictly in the requested JSON schema."
        )
        user_prompt = (
            f"Cluster: {cluster.get('title')} (ID: {cluster.get('id')}, level: {cluster.get('level')})\n"
            f"Target forms to distinguish: {forms_str}\n"
            f"Decision rule reference: {cluster.get('decision_rule')}\n\n"
            "Generate exactly 6 varied, realistic Decision Drill cards with all prompts and explanations in English."
        )
        empty_msg = "Empty response received from Gemini while generating the drill."

    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        response_mime_type="application/json",
        response_schema=DrillResponse,
        temperature=0.7,
    )

    return _call_with_fallback(
        client=client,
        models=models,
        contents=user_prompt,
        config=config,
        schema=DrillResponse,
        empty_error_msg=empty_msg,
        lang=resolved_lang,
    )


def generate_feedback(
    *,
    cluster: dict[str, Any],
    topic: str,
    transcript_take1: str,
    self_audit: str = "",
    lang: str = "en",
) -> tuple[FeedbackResponse, str]:
    """Analyzes Take 1 + self-audit and returns (FeedbackResponse, model_used)."""
    resolved_lang = normalize_lang(lang)
    client, models = _get_client_and_models(resolved_lang)

    forms_str = ", ".join(cluster.get("forms", []))

    if resolved_lang == "fr":
        system_instruction = (
            "Tu es un coach d'expression orale japonaise (niveau N4/N3) pour un apprenant francophone.\n"
            "Tu analyses la transcription Whisper d'un monologue spontané (Prise 1) ainsi que l'auto-audit de l'apprenant.\n"
            "Principes non négociables :\n"
            "- Toutes les explications (`reason`, `missed_opportunities`, partie explicative de `suggested_mission`) doivent être rédigées en français clair et direct.\n"
            "- Tout le japonais (`corrected`, `native_version`, `take2_keywords`) doit être un japonais oral naturel (会話), vivant et crédible, JAMAIS un style écrit de manuel scolaire.\n"
            "- Tiens compte du fait qu'une transcription Whisper peut contenir de légères coquilles de reconnaissance vocale : concentre-toi sur les vraies structures, particules, conjugaisons, choix de nuance, registre et calques du français.\n"
            "- Réponds aux remarques/doutes de l'auto-audit si l'apprenant en a mentionné.\n"
            "- `take2_keywords` : choisis STRICTEMENT 3 à 4 mots-clés ou mini-expressions en japonais directement tirés de `native_version`, suffisants comme repères pour refaire le monologue en 60s sans lire la correction.\n"
            "- `error_categories` : utilise UNIQUEMENT des valeurs parmi [\"particules\", \"conjugaison\", \"choix-nuance\", \"calque-fr\", \"registre\", \"vocabulaire\"].\n"
            "- `suggested_mission` : propose 1 tournure japonaise concrète (ex: « 雨が降りそうだから傘を持っていく ») liée à la session ou au cluster, facile à placer dans une vraie conversation sous 24h.\n"
            "- Réponds uniquement dans le schéma JSON demandé."
        )
        audit_block = self_audit.strip() if self_audit.strip() else "(Aucun auto-audit saisi)"
        user_prompt = (
            f"Cluster de la semaine : {cluster.get('title')} ({cluster.get('id')})\n"
            f"Formes cibles : {forms_str}\n"
            f"Règle de décision : {cluster.get('decision_rule')}\n\n"
            f"Sujet réel du jour : {topic.strip() or '(Non précisé)'}\n\n"
            f"Transcription Prise 1 (Whisper) :\n{transcript_take1.strip()}\n\n"
            f"Auto-audit de l'apprenant :\n{audit_block}\n"
        )
        empty_msg = "Réponse vide reçue de Gemini lors de l'analyse."
    else:
        system_instruction = (
            "You are a spoken-Japanese coach (JLPT N4/N3 level) for an English-speaking learner.\n"
            "You analyze the Whisper transcript of a spontaneous monologue (Take 1) along with the learner's self-audit.\n"
            "Non-negotiable principles:\n"
            "- Write ALL explanations (`reason`, `missed_opportunities`, and any explanatory note in `suggested_mission`) in clear, direct ENGLISH.\n"
            "- Write ALL Japanese (`corrected`, `native_version`, `take2_keywords`) in natural, idiomatic spoken Japanese (会話) — NEVER stiff textbook or written style.\n"
            "- Keep in mind that Whisper transcripts may contain minor speech-recognition glitches: focus on genuine structural, particle, conjugation, nuance, register, and direct L1-to-Japanese literal translation issues.\n"
            "- Address any doubts or blocks mentioned in the learner's self-audit.\n"
            "- `take2_keywords`: pick STRICTLY 3 to 4 short Japanese keywords or mini-expressions directly from `native_version` so the learner can re-deliver the monologue in 60s without reading the correction.\n"
            "- `error_categories`: use ONLY enum values from [\"particules\", \"conjugaison\", \"choix-nuance\", \"calque-fr\", \"registre\", \"vocabulaire\"] (use \"calque-fr\" for literal L1/English calques into Japanese).\n"
            "- `suggested_mission`: suggest 1 concrete spoken Japanese phrasing (e.g., \"雨が降りそうだから傘を持っていく\") linked to this session or cluster that is easy to drop into a real conversation within 24h.\n"
            "- Respond strictly in the requested JSON schema."
        )
        audit_block = self_audit.strip() if self_audit.strip() else "(No self-audit entered)"
        user_prompt = (
            f"Weekly cluster: {cluster.get('title')} ({cluster.get('id')})\n"
            f"Target forms: {forms_str}\n"
            f"Decision rule reference: {cluster.get('decision_rule')}\n\n"
            f"Today's real topic: {topic.strip() or '(Not specified)'}\n\n"
            f"Take 1 Transcript (Whisper):\n{transcript_take1.strip()}\n\n"
            f"Learner's Self-Audit:\n{audit_block}\n"
        )
        empty_msg = "Empty response received from Gemini while generating feedback."

    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        response_mime_type="application/json",
        response_schema=FeedbackResponse,
        temperature=0.4,
    )

    result, model_used = _call_with_fallback(
        client=client,
        models=models,
        contents=user_prompt,
        config=config,
        schema=FeedbackResponse,
        empty_error_msg=empty_msg,
        lang=resolved_lang,
    )

    if len(result.take2_keywords) > 4:
        result.take2_keywords = result.take2_keywords[:4]
    return result, model_used
