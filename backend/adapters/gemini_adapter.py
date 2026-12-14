"""Gemini adapter using the official google-genai SDK with structured JSON outputs and automatic fallback."""

from __future__ import annotations

import logging
from typing import Any, TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel

from backend.config import AppSettings
from backend.domain.errors import ConfigurationError, UpstreamServiceError
from backend.domain.models import (
    Cluster,
    DrillResult,
    FeedbackResult,
    JapaneseRegister,
    LangCode,
    PracticeMode,
    WrittenFormat,
)

logger = logging.getLogger(__name__)
TModel = TypeVar("TModel", bound=BaseModel)

WRITTEN_FORMAT_DESC: dict[WrittenFormat, dict[LangCode, str]] = {
    "quick-message": {
        "en": "Quick message (LINE / chat with a friend or peer, 3-5 short natural sentences)",
        "fr": "Message rapide (LINE / chat avec un ami ou proche, 3-5 phrases courtes et naturelles)",
    },
    "mini-journal": {
        "en": "Mini daily journal entry (日記, 5-8 cohesive sentences with clear connectors and consistent register)",
        "fr": "Mini-journal quotidien (日記, 5-8 phrases structurées avec connecteurs et registre cohérent)",
    },
    "business-email": {
        "en": "Short workplace message / polite business email (ビジネスメール, polite & concise with appropriate light keigo)",
        "fr": "Message professionnel / email court (ビジネスメール, poli, concis avec keigo léger adapté)",
    },
}

REGISTER_DESC: dict[JapaneseRegister, dict[LangCode, str]] = {
    "casual": {
        "en": "Casual / plain form (タメ口 / だ・る)",
        "fr": "Familier / forme neutre (タメ口 / だ・る)",
    },
    "polite": {
        "en": "Polite form (丁寧語 / です・ます)",
        "fr": "Poli standard (丁寧語 / です・ます)",
    },
    "business": {
        "en": "Business polite / light keigo (ビジネス敬語)",
        "fr": "Professionnel / keigo léger (ビジネス敬語)",
    },
}


class GeminiCoachAdapter:
    def __init__(self, settings: AppSettings) -> None:
        self._settings = settings

    def get_config_status(self) -> dict[str, Any]:
        api_key = self._settings.gemini_api_key
        chain = self._settings.gemini_model_chain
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

    def _get_client_and_models(self, lang: LangCode) -> tuple[genai.Client, list[str]]:
        status = self.get_config_status()
        if not status["configured"]:
            if lang == "fr":
                raise ConfigurationError(
                    "Clé API Gemini manquante ou non configurée. "
                    "Renseignez GEMINI_API_KEY dans votre fichier .env puis redémarrez le serveur "
                    "(ou activez le Mode Démo)."
                )
            raise ConfigurationError(
                "Gemini API key is missing or not configured. "
                "Set GEMINI_API_KEY in your .env file and restart the server "
                "(or toggle Demo Mode in the top bar)."
            )
        return genai.Client(api_key=self._settings.gemini_api_key), self._settings.gemini_model_chain

    @staticmethod
    def _is_auth_error(exc: Exception) -> bool:
        lower = str(exc).lower()
        return any(
            token in lower
            for token in (
                "api_key_invalid",
                "api key not valid",
                "permission_denied",
                "401",
                "403",
            )
        )

    @classmethod
    def _is_fallbackable_error(cls, exc: Exception) -> bool:
        if cls._is_auth_error(exc):
            return False
        lower = str(exc).lower()
        return any(
            sig in lower
            for sig in (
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
        )

    @classmethod
    def _format_error(cls, exc: Exception, model: str, lang: LangCode) -> str:
        raw = str(exc)
        lower = raw.lower()
        if cls._is_auth_error(exc):
            return (
                "Clé API Gemini invalide ou refusée. Vérifiez GEMINI_API_KEY dans .env."
                if lang == "fr"
                else "Invalid or rejected Gemini API key. Check GEMINI_API_KEY in .env."
            )
        if "503" in lower or "unavailable" in lower or "high demand" in lower:
            return (
                f"Le modèle Gemini ({model}) est temporairement surchargé (503 UNAVAILABLE)."
                if lang == "fr"
                else f"Gemini model ({model}) is temporarily experiencing high demand (503 UNAVAILABLE)."
            )
        if "429" in lower or "quota" in lower or "resource_exhausted" in lower:
            return (
                f"Quota API Gemini atteint sur {model} (429)."
                if lang == "fr"
                else f"Gemini API quota exceeded on {model} (429)."
            )
        if "404" in lower or "not found" in lower or "not_found" in lower:
            return (
                f"Modèle Gemini introuvable : « {model} »."
                if lang == "fr"
                else f"Gemini model not found: '{model}'."
            )
        return (
            f"Erreur lors de l'appel à l'API Gemini ({model}) : {raw}"
            if lang == "fr"
            else f"Error calling Gemini API ({model}): {raw}"
        )

    def _call_with_fallback(
        self,
        *,
        client: genai.Client,
        models: list[str],
        contents: str,
        config: types.GenerateContentConfig,
        schema: type[TModel],
        empty_error_msg: str,
        lang: LangCode,
    ) -> tuple[TModel, str]:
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
                    parsed_obj = (
                        parsed if isinstance(parsed, schema) else schema.model_validate(parsed)
                    )
                elif response.text:
                    parsed_obj = schema.model_validate_json(response.text)

                if parsed_obj is None:
                    raise UpstreamServiceError(empty_error_msg)

                if idx > 0:
                    logger.info("Gemini fallback succeeded on %s", model_name)
                return parsed_obj, model_name
            except ConfigurationError:
                raise
            except Exception as exc:
                if self._is_auth_error(exc):
                    raise UpstreamServiceError(
                        self._format_error(exc, model_name, lang)
                    ) from exc

                short_reason = self._format_error(exc, model_name, lang)
                attempts.append((model_name, short_reason))

                if idx + 1 < len(models) and self._is_fallbackable_error(exc):
                    logger.warning(
                        "Gemini model %s unavailable (%s) -> falling back to %s",
                        model_name,
                        exc,
                        models[idx + 1],
                    )
                    continue

                if len(attempts) == 1:
                    raise UpstreamServiceError(short_reason) from exc

                summary = " | ".join(f"{m}: {err}" for m, err in attempts)
                if lang == "fr":
                    raise UpstreamServiceError(
                        f"Tous les modèles Gemini tentés ont échoué ({', '.join(m for m, _ in attempts)}). Détails : {summary}"
                    ) from exc
                raise UpstreamServiceError(
                    f"All attempted Gemini models failed ({', '.join(m for m, _ in attempts)}). Details: {summary}"
                ) from exc

        raise UpstreamServiceError(
            "No Gemini model configured." if lang == "en" else "Aucun modèle Gemini configuré."
        )

    def generate_drill(
        self,
        *,
        cluster: Cluster,
        lang: LangCode,
        mode: PracticeMode = "oral",
    ) -> tuple[DrillResult, str]:
        client, models = self._get_client_and_models(lang)
        forms_str = ", ".join(cluster.forms)
        style_en = (
            "natural spoken Japanese (会話)"
            if mode == "oral"
            else "natural written Japanese suitable for real messages/journals"
        )
        style_fr = (
            "japonais oral naturel (会話)"
            if mode == "oral"
            else "japonais écrit naturel (messages/journal)"
        )

        if lang == "fr":
            system_instruction = (
                "Tu es un coach exigeant de japonais (niveau N4/N3) pour un apprenant francophone.\n"
                "Crée un Decision Drill rapide pour entraîner le réflexe de choix entre les formes du cluster.\n"
                "Règles strictes :\n"
                "- Génère EXACTEMENT 6 micro-scénarios concrets du quotidien couvrant TOUTES les formes du cluster.\n"
                "- Rédige `context_fr` et `explanation_fr` en FRANÇAIS clair.\n"
                f"- `natural_jp` doit être en {style_fr}, court et idiomatique, JAMAIS du style manuel scolaire.\n"
                "- Réponds uniquement dans le schéma JSON demandé."
            )
            user_prompt = (
                f"Cluster : {cluster.title} (ID: {cluster.id}, niveau: {cluster.level})\n"
                f"Formes : {forms_str}\n"
                f"Règle de décision : {cluster.decision_rule}\n"
                f"Mode : {mode}\n\n"
                "Génère exactement 6 cartes de Decision Drill variées."
            )
            empty_msg = "Réponse vide reçue de Gemini lors de la génération du drill."
        else:
            system_instruction = (
                "You are a sharp Japanese coach (JLPT N4/N3 level) for an English-speaking learner.\n"
                "Create a fast Decision Drill to train instant nuance choice between closely related grammar forms.\n"
                "Strict rules:\n"
                "- Generate EXACTLY 6 concrete everyday micro-scenarios covering ALL forms in the cluster.\n"
                "- Write BOTH `context_fr` and `explanation_fr` strictly in clear, natural ENGLISH (keep JSON keys unchanged).\n"
                f"- `natural_jp` must be {style_en}, concise and idiomatic — NEVER stiff textbook style.\n"
                "- Respond strictly in the requested JSON schema."
            )
            user_prompt = (
                f"Cluster: {cluster.title} (ID: {cluster.id}, level: {cluster.level})\n"
                f"Target forms: {forms_str}\n"
                f"Decision rule: {cluster.decision_rule}\n"
                f"Mode: {mode}\n\n"
                "Generate exactly 6 varied, realistic Decision Drill cards in English."
            )
            empty_msg = "Empty response received from Gemini while generating the drill."

        return self._call_with_fallback(
            client=client,
            models=models,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                response_mime_type="application/json",
                response_schema=DrillResult,
                temperature=0.7,
            ),
            schema=DrillResult,
            empty_error_msg=empty_msg,
            lang=lang,
        )

    def generate_oral_feedback(
        self,
        *,
        cluster: Cluster,
        topic: str,
        transcript_take1: str,
        self_audit: str,
        lang: LangCode,
    ) -> tuple[FeedbackResult, str]:
        client, models = self._get_client_and_models(lang)
        forms_str = ", ".join(cluster.forms)

        if lang == "fr":
            system_instruction = (
                "Tu es un coach d'expression orale japonaise (niveau N4/N3) pour un apprenant francophone.\n"
                "Tu analyses la transcription Whisper d'un monologue spontané (Prise 1) et l'auto-audit.\n"
                "Règles strictes :\n"
                "- Explications (`reason`, `missed_opportunities`, partie explicative de `suggested_mission`) en FRANÇAIS clair.\n"
                "- Japonais (`corrected`, `native_version`, `take2_keywords`) en japonais oral naturel (会話), JAMAIS scolaire.\n"
                "- `take2_keywords` : STRICTEMENT 3 à 4 repères courts tirés de `native_version` pour la Prise 2 aveugle.\n"
                "- `error_categories` : uniquement parmi [\"particules\", \"conjugaison\", \"choix-nuance\", \"calque-fr\", \"registre\", \"vocabulaire\"].\n"
                "- `register_notes` : null (réservé au mode écrit).\n"
                "- Réponds uniquement dans le schéma JSON demandé."
            )
            audit_block = self_audit.strip() or "(Aucun auto-audit saisi)"
            user_prompt = (
                f"Cluster : {cluster.title} ({cluster.id})\n"
                f"Formes cibles : {forms_str}\n"
                f"Règle : {cluster.decision_rule}\n"
                f"Sujet : {topic.strip() or '(Non précisé)'}\n\n"
                f"Transcription Prise 1 :\n{transcript_take1.strip()}\n\n"
                f"Auto-audit :\n{audit_block}\n"
            )
            empty_msg = "Réponse vide reçue de Gemini lors de l'analyse orale."
        else:
            system_instruction = (
                "You are a spoken-Japanese coach (JLPT N4/N3 level) for an English-speaking learner.\n"
                "Analyze the Whisper transcript of a spontaneous monologue (Take 1) and the learner's self-audit.\n"
                "Strict rules:\n"
                "- All explanations (`reason`, `missed_opportunities`, explanatory notes) in clear, direct ENGLISH.\n"
                "- All Japanese (`corrected`, `native_version`, `take2_keywords`) in natural spoken Japanese (会話), NEVER stiff textbook style.\n"
                "- `take2_keywords`: STRICTLY 3 to 4 short Japanese cues from `native_version` for blind Take 2 recall.\n"
                "- `error_categories`: ONLY from [\"particules\", \"conjugaison\", \"choix-nuance\", \"calque-fr\", \"registre\", \"vocabulaire\"] (use \"calque-fr\" for literal L1 translations).\n"
                "- `register_notes`: null (reserved for written mode).\n"
                "- Respond strictly in the requested JSON schema."
            )
            audit_block = self_audit.strip() or "(No self-audit entered)"
            user_prompt = (
                f"Cluster: {cluster.title} ({cluster.id})\n"
                f"Target forms: {forms_str}\n"
                f"Decision rule: {cluster.decision_rule}\n"
                f"Topic: {topic.strip() or '(Not specified)'}\n\n"
                f"Take 1 Transcript:\n{transcript_take1.strip()}\n\n"
                f"Self-Audit:\n{audit_block}\n"
            )
            empty_msg = "Empty response received from Gemini while generating oral feedback."

        result, model_used = self._call_with_fallback(
            client=client,
            models=models,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                response_mime_type="application/json",
                response_schema=FeedbackResult,
                temperature=0.4,
            ),
            schema=FeedbackResult,
            empty_error_msg=empty_msg,
            lang=lang,
        )
        if len(result.take2_keywords) > 4:
            result.take2_keywords = result.take2_keywords[:4]
        return result, model_used

    def generate_written_feedback(
        self,
        *,
        cluster: Cluster,
        topic: str,
        draft_take1: str,
        self_audit: str,
        written_format: WrittenFormat,
        register_style: JapaneseRegister,
        lang: LangCode,
    ) -> tuple[FeedbackResult, str]:
        client, models = self._get_client_and_models(lang)
        forms_str = ", ".join(cluster.forms)
        format_label = WRITTEN_FORMAT_DESC[written_format][lang]
        register_label = REGISTER_DESC[register_style][lang]

        if lang == "fr":
            system_instruction = (
                "Tu es un coach exigeant d'expression ÉCRITE japonaise (niveau N4/N3) pour un apprenant francophone.\n"
                "Tu analyses un texte japonais (Brouillon 1) rédigé dans un format et un registre précis.\n"
                "Règles strictes :\n"
                "- Toutes les explications (`reason`, `missed_opportunities`, `register_notes`, note de mission) en FRANÇAIS clair.\n"
                "- Évalue spécifiquement : cohérence du registre demandé (pas de mélange involontaire だ/です), naturel idiomatique du format, connecteurs, usage approprié des kanji/kana, et usage du cluster de la semaine.\n"
                "- `native_version` : réécriture complète naturelle et idiomatique respectant strictement le format et le registre demandés.\n"
                "- `register_notes` : 2-3 phrases courtes en français sur la cohérence de registre, la ponctuation et les choix kanji/kana.\n"
                "- `take2_keywords` : STRICTEMENT 3 à 4 repères japonais courts tirés de `native_version` pour guider une Réécriture 2 aveugle.\n"
                "- `error_categories` : uniquement parmi [\"particules\", \"conjugaison\", \"choix-nuance\", \"calque-fr\", \"registre\", \"vocabulaire\"].\n"
                "- Réponds uniquement dans le schéma JSON demandé."
            )
            audit_block = self_audit.strip() or "(Aucun auto-audit saisi)"
            user_prompt = (
                f"Cluster : {cluster.title} ({cluster.id})\n"
                f"Formes cibles : {forms_str}\n"
                f"Règle : {cluster.decision_rule}\n"
                f"Format écrit : {format_label}\n"
                f"Registre imposé : {register_label}\n"
                f"Sujet : {topic.strip() or '(Non précisé)'}\n\n"
                f"Brouillon 1 :\n{draft_take1.strip()}\n\n"
                f"Auto-audit :\n{audit_block}\n"
            )
            empty_msg = "Réponse vide reçue de Gemini lors de l'analyse écrite."
        else:
            system_instruction = (
                "You are a sharp WRITTEN Japanese coach (JLPT N4/N3 level) for an English-speaking learner.\n"
                "You analyze a Japanese written draft (Draft 1) crafted for a specific real-life format and register.\n"
                "Strict rules:\n"
                "- Write ALL explanations (`reason`, `missed_opportunities`, `register_notes`) in clear, direct ENGLISH.\n"
                "- Evaluate specifically: consistency with the target register (no accidental mixing of だ/です), idiomatic tone for the format, discourse connectors, appropriate kanji/kana balance, and usage of the week's grammar cluster.\n"
                "- `native_version`: complete natural written rewrite strictly adhering to the requested format and register.\n"
                "- `register_notes`: 2-3 concise English sentences on register consistency, naturalness, and kanji/kana usage.\n"
                "- `take2_keywords`: STRICTLY 3 to 4 short Japanese cues from `native_version` for blind Rewrite 2.\n"
                "- `error_categories`: ONLY from [\"particules\", \"conjugaison\", \"choix-nuance\", \"calque-fr\", \"registre\", \"vocabulaire\"].\n"
                "- Respond strictly in the requested JSON schema."
            )
            audit_block = self_audit.strip() or "(No self-audit entered)"
            user_prompt = (
                f"Cluster: {cluster.title} ({cluster.id})\n"
                f"Target forms: {forms_str}\n"
                f"Decision rule: {cluster.decision_rule}\n"
                f"Written format: {format_label}\n"
                f"Target register: {register_label}\n"
                f"Topic: {topic.strip() or '(Not specified)'}\n\n"
                f"Draft 1:\n{draft_take1.strip()}\n\n"
                f"Self-Audit:\n{audit_block}\n"
            )
            empty_msg = "Empty response received from Gemini while generating written feedback."

        result, model_used = self._call_with_fallback(
            client=client,
            models=models,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                response_mime_type="application/json",
                response_schema=FeedbackResult,
                temperature=0.35,
            ),
            schema=FeedbackResult,
            empty_error_msg=empty_msg,
            lang=lang,
        )
        if len(result.take2_keywords) > 4:
            result.take2_keywords = result.take2_keywords[:4]
        return result, model_used
