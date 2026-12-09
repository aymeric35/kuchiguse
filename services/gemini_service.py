"""Service Gemini via le SDK officiel google-genai avec sortie JSON structurée et fallback automatique."""

from __future__ import annotations

import logging
import os
from typing import Any, Callable, Literal, TypeVar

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

ErrorCategory = Literal[
    "particules",
    "conjugaison",
    "choix-nuance",
    "calque-fr",
    "registre",
    "vocabulaire",
]


class GeminiConfigError(RuntimeError):
    """Erreur de configuration Gemini (clé API absente ou invalide)."""


class GeminiAPIError(RuntimeError):
    """Erreur lors de l'appel à l'API Gemini."""


class DrillCard(BaseModel):
    context_fr: str = Field(
        description="Micro-scénario concret du quotidien en français (1 à 2 phrases) qui impose une nuance précise."
    )
    target_form: str = Field(
        description="La forme exacte du cluster attendue pour ce scénario."
    )
    natural_jp: str = Field(
        description="Phrase modèle en japonais oral naturel (conversation courante, pas de style manuel écrit)."
    )
    explanation_fr: str = Field(
        description="Explication courte et claire en français justifiant le choix de cette forme plutôt qu'une autre du cluster."
    )


class DrillResponse(BaseModel):
    cards: list[DrillCard] = Field(
        description="Exactement 6 micro-scénarios couvrant les différentes formes du cluster."
    )


class StructureError(BaseModel):
    original: str = Field(
        description="Segment problématique extrait de la Prise 1."
    )
    corrected: str = Field(
        description="Reformulation en japonais oral naturel."
    )
    reason: str = Field(
        description="Explication concise en français (nuance, particule, calque du français, etc.)."
    )


class FeedbackResponse(BaseModel):
    structure_errors: list[StructureError] = Field(
        description="Liste ciblée des principales erreurs ou maladresses structurelles (max 6, triées par impact)."
    )
    native_version: str = Field(
        description="Reformulation complète du monologue en japonais oral naturel, fluide et idiomatique."
    )
    missed_opportunities: list[str] = Field(
        description="Endroits précis où une forme du cluster de la semaine aurait pu être utilisée naturellement (en français avec exemple japonais court)."
    )
    take2_keywords: list[str] = Field(
        description="3 à 4 mots-clés ou expressions courtes en japonais tirés de native_version pour guider la Prise 2 sans lire la correction."
    )
    error_categories: list[ErrorCategory] = Field(
        description="Catégories d'erreurs normalisées parmi : particules, conjugaison, choix-nuance, calque-fr, registre, vocabulaire."
    )
    suggested_mission: str = Field(
        description="1 tournure japonaise concrète (avec contexte court en français) à placer dans une vraie conversation sous 24h."
    )


def get_model_chain() -> list[str]:
    """Retourne la liste ordonnée [modèle principal, ...modèles fallback] sans doublons."""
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
    """Retourne l'état de configuration sans exposer la clé API ni faire d'appel réseau."""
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
    }


def _get_client_and_models() -> tuple[genai.Client, list[str]]:
    status = get_gemini_config_status()
    if not status["configured"]:
        raise GeminiConfigError(
            "Clé API Gemini manquante ou non configurée. "
            "Renseignez GEMINI_API_KEY dans votre fichier .env puis redémarrez le serveur "
            "(clé disponible sur Google AI Studio)."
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
    """Détermine si une erreur justifie de basculer sur le modèle fallback suivant."""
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


def _format_gemini_error(exc: Exception, model: str) -> str:
    raw = str(exc)
    lower = raw.lower()
    if _is_auth_error(exc):
        return (
            "Clé API Gemini invalide ou refusée par Google AI Studio. "
            "Vérifiez GEMINI_API_KEY dans votre fichier .env."
        )
    if "503" in lower or "unavailable" in lower or "high demand" in lower:
        return (
            f"Le modèle Gemini ({model}) est temporairement surchargé (503 UNAVAILABLE). "
            f"Réessayez dans quelques instants."
        )
    if "429" in lower or "quota" in lower or "resource_exhausted" in lower:
        return (
            f"Quota API Gemini atteint sur {model} (erreur 429). "
            f"Patientez quelques instants ou vérifiez vos quotas sur Google AI Studio."
        )
    if "404" in lower or "not found" in lower or "not_found" in lower:
        return (
            f"Le modèle Gemini configuré (« {model} ») est introuvable ou indisponible. "
            f"Vérifiez GEMINI_MODEL dans votre fichier .env."
        )
    return f"Erreur lors de l'appel à l'API Gemini ({model}) : {raw}"


def _call_with_fallback(
    *,
    client: genai.Client,
    models: list[str],
    contents: str,
    config: types.GenerateContentConfig,
    schema: type[TModel],
    empty_error_msg: str,
) -> tuple[TModel, str]:
    """Exécute generate_content sur la chaîne de modèles avec bascule automatique en cas de 503/429/404."""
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
                    "Bascule Gemini réussie sur le modèle fallback %s (après échec de %s).",
                    model_name,
                    ", ".join(m for m, _ in attempts),
                )
            return parsed_obj, model_name
        except GeminiConfigError:
            raise
        except Exception as exc:
            if _is_auth_error(exc):
                raise GeminiAPIError(_format_gemini_error(exc, model_name)) from exc

            short_reason = _format_gemini_error(exc, model_name)
            attempts.append((model_name, short_reason))

            has_next = idx + 1 < len(models)
            if has_next and _is_fallbackable_error(exc):
                logger.warning(
                    "Modèle Gemini %s indisponible (%s) -> bascule automatique vers %s.",
                    model_name,
                    exc,
                    models[idx + 1],
                )
                continue

            if len(attempts) == 1:
                raise GeminiAPIError(short_reason) from exc

            summary = " | ".join(f"{m}: {err}" for m, err in attempts)
            raise GeminiAPIError(
                f"Tous les modèles Gemini tentés ont échoué ({', '.join(m for m, _ in attempts)}). "
                f"Détails : {summary}"
            ) from exc

    raise GeminiAPIError("Aucun modèle Gemini configuré.")


def generate_drill(cluster: dict[str, Any]) -> tuple[DrillResponse, str]:
    """Génère 6 micro-scénarios de Decision Drill et retourne (DrillResponse, model_used)."""
    client, models = _get_client_and_models()

    forms_str = ", ".join(cluster.get("forms", []))
    system_instruction = (
        "Tu es un coach exigeant d'expression orale japonaise (niveau N4/N3) pour un apprenant francophone.\n"
        "Ta mission : créer un Decision Drill rapide pour entraîner le réflexe de choix entre plusieurs formes grammaticales proches.\n"
        "Règles strictes :\n"
        "- Génère EXACTEMENT 6 micro-scénarios concrets et vivants de la vie quotidienne (amis, travail, sorties, météo, resto, quotidien).\n"
        "- Répartis les 6 cartes pour couvrir TOUTES les formes du cluster de manière équilibrée.\n"
        "- Chaque `context_fr` doit donner un indice situationnel clair (ex: ce qu'on voit directement vs ce qu'on a entendu d'un ami) sans nommer la forme japonaise attendue.\n"
        "- `natural_jp` doit être du japonais oral naturel (会話), court et idiomatique, JAMAIS du style manuel scolaire ou écrit rigide.\n"
        "- `explanation_fr` doit expliquer en 1-2 phrases courtes pourquoi `target_form` est la meilleure nuance ici par rapport aux autres formes du cluster.\n"
        "- Réponds uniquement dans le schéma JSON demandé."
    )

    user_prompt = (
        f"Cluster : {cluster.get('title')} (ID: {cluster.get('id')}, niveau: {cluster.get('level')})\n"
        f"Formes à discriminer : {forms_str}\n"
        f"Règle de décision : {cluster.get('decision_rule')}\n\n"
        "Génère exactement 6 cartes de Decision Drill variées et réalistes."
    )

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
        empty_error_msg="Réponse vide reçue de Gemini lors de la génération du drill.",
    )


def generate_feedback(
    *,
    cluster: dict[str, Any],
    topic: str,
    transcript_take1: str,
    self_audit: str = "",
) -> tuple[FeedbackResponse, str]:
    """Analyse la Prise 1 + l'auto-audit et retourne (FeedbackResponse, model_used)."""
    client, models = _get_client_and_models()

    forms_str = ", ".join(cluster.get("forms", []))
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
        empty_error_msg="Réponse vide reçue de Gemini lors de l'analyse.",
    )

    if len(result.take2_keywords) > 4:
        result.take2_keywords = result.take2_keywords[:4]
    return result, model_used
