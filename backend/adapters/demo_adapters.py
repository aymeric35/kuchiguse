"""Deterministic offline Demo Adapters for portfolio reviewers and Playwright E2E tests.

Zero external network calls, zero Whisper model downloads, zero Obsidian vault required.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from backend.domain.markdown_renderer import render_session_markdown
from backend.domain.models import (
    Cluster,
    DrillCard,
    DrillResult,
    FeedbackResult,
    JapaneseRegister,
    LangCode,
    PracticeMode,
    SessionExportData,
    StructureError,
    WrittenFormat,
)


class DemoCoachLLMAdapter:
    """Realistic offline mock coach supporting EN/FR and Oral/Written modes."""

    def get_config_status(self) -> dict[str, Any]:
        return {
            "configured": True,
            "model": "demo-offline-coach",
            "fallback_models": [],
            "issue": None,
            "issue_en": None,
        }

    def generate_drill(
        self,
        *,
        cluster: Cluster,
        lang: LangCode,
        mode: PracticeMode = "oral",
    ) -> tuple[DrillResult, str]:
        forms = cluster.forms
        f0 = forms[0]
        f1 = forms[1 % len(forms)]
        f2 = forms[2 % len(forms)]
        f3 = forms[3 % len(forms)]

        if lang == "fr":
            cards = [
                DrillCard(
                    context_fr="Tu regardes le ciel qui devient tout gris avant de sortir de chez toi.",
                    target_form=f0,
                    natural_jp="うわ、もうすぐ雨が降りそうだね。傘持ってこう。",
                    explanation_fr=f"Tu te bases sur une observation visuelle directe : {f0} exprime cette impression immédiate.",
                ),
                DrillCard(
                    context_fr="Un collègue a l'air épuisé en arrivant au bureau ; tu fais un constat familier.",
                    target_form=f1,
                    natural_jp="田中さん、昨日あまり寝られなかったみたいだよ。",
                    explanation_fr=f"Constat familier à l'oral à partir d'indices visibles : {f1} sonne très naturel.",
                ),
                DrillCard(
                    context_fr="Un ami t'a raconté que le nouveau ramen du quartier ferme tôt le dimanche.",
                    target_form=f2,
                    natural_jp="あの新しいラーメン屋、日曜は早く閉まるらしいよ。",
                    explanation_fr=f"Information rapportée par quelqu'un d'autre (ouï-dire) : {f2} s'impose ici.",
                ),
                DrillCard(
                    context_fr="En analysant calmement les chiffres du projet, tu déduis qu'il faudra un jour de plus.",
                    target_form=f3,
                    natural_jp="この進み方だと、もう一日かかりそうだね。少し余裕を見たようだ。",
                    explanation_fr=f"Déduction posée à partir d'éléments concrets : {f3} convient bien à ce ton réfléchi.",
                ),
                DrillCard(
                    context_fr="Le gâteau dans la vitrine a l'air délicieux ; tu réagis spontanément.",
                    target_form=f0,
                    natural_jp="あのチーズケーキ、めっちゃおいしそう！",
                    explanation_fr=f"Réaction directe face à l'apparence visuelle : {f0} est le réflexe naturel.",
                ),
                DrillCard(
                    context_fr="Tu as lu aux infos que la ligne de train sera perturbée demain matin.",
                    target_form=f2,
                    natural_jp="明日の朝、電車が遅れるらしいから早めに家を出よう。",
                    explanation_fr=f"Information provenant d'une source externe (les infos) : {f2} marque clairement le ouï-dire.",
                ),
            ]
        else:
            cards = [
                DrillCard(
                    context_fr="You look up at dark gray clouds right before stepping out the door.",
                    target_form=f0,
                    natural_jp="うわ、もうすぐ雨が降りそうだね。傘を持っていこう。",
                    explanation_fr=f"Direct visual impression right in front of you: {f0} captures immediate appearance.",
                ),
                DrillCard(
                    context_fr="A coworker looks exhausted at the morning standup; you make a casual observation.",
                    target_form=f1,
                    natural_jp="田中さん、昨日あまり寝られなかったみたいだよ。",
                    explanation_fr=f"Casual spoken observation based on clues: {f1} sounds natural in conversation.",
                ),
                DrillCard(
                    context_fr="A friend told you the new ramen shop down the street closes early on Sundays.",
                    target_form=f2,
                    natural_jp="あの新しいラーメン屋、日曜は早く閉まるらしいよ。",
                    explanation_fr=f"Second-hand information heard from someone else: {f2} clearly marks hearsay.",
                ),
                DrillCard(
                    context_fr="Looking at the project metrics calmly, you deduce you'll need one extra day.",
                    target_form=f3,
                    natural_jp="この状況を見ると、もう一日必要になるようです。",
                    explanation_fr=f"Reasoned deduction from objective evidence: {f3} fits a composed tone.",
                ),
                DrillCard(
                    context_fr="You spot a cheesecake in a bakery window and react spontaneously.",
                    target_form=f0,
                    natural_jp="あのチーズケーキ、すごくおいしそう！",
                    explanation_fr=f"Immediate visual reaction to how something looks: {f0} is the natural reflex.",
                ),
                DrillCard(
                    context_fr="You read in the news that trains might be delayed tomorrow morning.",
                    target_form=f2,
                    natural_jp="明日の朝、電車が遅れるらしいから早めに出よう。",
                    explanation_fr=f"External information from the news: {f2} conveys reported information cleanly.",
                ),
            ]

        return DrillResult(cards=cards), "demo-offline-coach"

    def generate_oral_feedback(
        self,
        *,
        cluster: Cluster,
        topic: str,
        transcript_take1: str,
        self_audit: str,
        lang: LangCode,
    ) -> tuple[FeedbackResult, str]:
        f0 = cluster.forms[0]
        if lang == "fr":
            result = FeedbackResult(
                structure_errors=[
                    StructureError(
                        original="雨が降るらしいと思います",
                        corrected="もうすぐ雨が降りそうだなと思う",
                        reason=f"Tu vois les nuages directement : privilégie {f0} plutôt qu'un ouï-dire.",
                    ),
                    StructureError(
                        original="早く家に帰るために走りました",
                        corrected="雨に濡れないように急いで帰った",
                        reason="À l'oral, enchaîner sur l'état visé avec 〜ように sonne beaucoup plus naturel.",
                    ),
                ],
                native_version="夕方になったら空が急に暗くなって、もうすぐ雨が降りそうだったんだよね。濡れないように急いで駅まで歩いたよ。",
                missed_opportunities=[
                    f"Tu pouvais placer {f0} dès l'ouverture pour décrire l'ambiance/météo directement observée."
                ],
                take2_keywords=["空が急に暗くなって", "雨が降りそうだった", "濡れないように", "急いで駅まで"],
                error_categories=["choix-nuance", "calque-fr", "particules"],
                suggested_mission="もうすぐ雨が降りそうだから傘を持っていく",
                register_notes=None,
            )
        else:
            result = FeedbackResult(
                structure_errors=[
                    StructureError(
                        original="雨が降るらしいと思います",
                        corrected="もうすぐ雨が降りそうだなと思う",
                        reason=f"You are looking directly at the clouds: use {f0} for immediate visual appearance instead of hearsay.",
                    ),
                    StructureError(
                        original="早く家に帰るために走りました",
                        corrected="雨に濡れないように急いで帰った",
                        reason="In casual speech, framing the goal around avoiding getting wet with 〜ように flows much more naturally.",
                    ),
                ],
                native_version="夕方になったら空が急に暗くなって、もうすぐ雨が降りそうだったんだよね。濡れないように急いで駅まで歩いたよ。",
                missed_opportunities=[
                    f"You could have used {f0} right at the start to react naturally to what you directly observed."
                ],
                take2_keywords=["空が急に暗くなって", "雨が降りそうだった", "濡れないように", "急いで駅まで"],
                error_categories=["choix-nuance", "calque-fr", "particules"],
                suggested_mission="もうすぐ雨が降りそうだから傘を持っていく",
                register_notes=None,
            )
        return result, "demo-offline-coach"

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
        f0 = cluster.forms[0]
        if register_style == "business":
            native_jp = (
                "お疲れ様です。本日の打ち合わせの件ですが、想定より作業が増えそうなため、"
                "念のため15分ほど早めに開始できればと思います。ご確認のほどよろしくお願いいたします。"
            )
            keywords = ["本日の打ち合わせ", "作業が増えそうなため", "早めに開始できれば", "ご確認のほど"]
            mission = "想定より時間がかかりそうなため、早めに共有いたします"
        elif register_style == "casual":
            native_jp = (
                "おつかれ！今日めっちゃ雨降りそうじゃない？"
                "帰りに濡れないように、今のうちに駅ナカで傘買っとくことにしたよ〜。"
            )
            keywords = ["雨降りそうじゃない", "濡れないように", "今のうちに", "傘買っとく"]
            mission = "今日めっちゃ混みそうだから早めに集合しよう"
        else:
            native_jp = (
                "今日は朝から少し肌寒く、午後には雨が降りそうでした。"
                "帰りに困らないように、出かける前に折りたたみ傘をカバンに入れておきました。"
            )
            keywords = ["朝から少し肌寒く", "雨が降りそうでした", "困らないように", "折りたたみ傘"]
            mission = "午後から雨が降りそうなので、折りたたみ傘を持ってきました"

        if lang == "fr":
            result = FeedbackResult(
                structure_errors=[
                    StructureError(
                        original="雨は降ると思います",
                        corrected="雨が降りそうです",
                        reason=f"La particule が + {f0} correspond mieux à un constat direct et évite le calque.",
                    ),
                ],
                native_version=native_jp,
                missed_opportunities=[
                    f"Intègre {f0} dès la première phrase pour poser la nuance du cluster dans ce format ({written_format})."
                ],
                take2_keywords=keywords,
                error_categories=["registre", "choix-nuance", "particules"],
                suggested_mission=mission,
                register_notes=(
                    f"Registre cible ({register_style}) : veille à ne pas mélanger formes neutres (だ/る) et polies (です/ます) "
                    "au sein du même message, et privilégie des connecteurs naturels plutôt que des phrases trop hachées."
                ),
            )
        else:
            result = FeedbackResult(
                structure_errors=[
                    StructureError(
                        original="雨は降ると思います",
                        corrected="雨が降りそうです",
                        reason=f"Using particle が with {f0} expresses direct appearance cleanly and avoids a literal translation.",
                    ),
                ],
                native_version=native_jp,
                missed_opportunities=[
                    f"Drop {f0} right into your opening sentence to anchor the weekly cluster in this {written_format} format."
                ],
                take2_keywords=keywords,
                error_categories=["registre", "choix-nuance", "particules"],
                suggested_mission=mission,
                register_notes=(
                    f"Target register ({register_style}): keep verb endings consistent throughout the message "
                    "(avoid mixing plain だ/る with polite です/ます) and use smooth clause connectors."
                ),
            )
        return result, "demo-offline-coach"


class DemoTranscriberAdapter:
    """Instant offline transcriber for Demo Mode (no Whisper model download)."""

    @property
    def is_loaded(self) -> bool:
        return False

    def get_configured_model_name(self) -> str:
        return "demo-whisper-mock"

    def get_temp_audio_path(self, temp_audio_id: str) -> Path | None:
        return None

    def transcribe_audio(
        self,
        audio_bytes: bytes,
        filename: str | None = None,
        content_type: str | None = None,
    ) -> dict[str, str]:
        is_take2 = bool(filename and "2" in filename)
        transcript = (
            "夕方になって空が急に暗くなって、もうすぐ雨が降りそうだったから、濡れないように急いで駅まで歩いたよ。"
            if is_take2
            else "今日夕方、空が暗くなって雨が降るらしいと思います。だから早く家に帰るために走りました。"
        )
        return {
            "transcript": transcript,
            "temp_audio_id": f"demo_{uuid.uuid4().hex[:12]}",
        }


class DemoVaultExporterAdapter:
    """Simulated Obsidian exporter for Demo Mode (returns rendered Markdown without touching disk)."""

    def get_config_status(self) -> dict[str, Any]:
        return {
            "configured": True,
            "issues": [],
            "issues_en": [],
            "ffmpeg_available": True,
        }

    def export_session(
        self,
        *,
        data: SessionExportData,
        take1_temp_audio_path: Path | None = None,
        take2_temp_audio_path: Path | None = None,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        current_time = now or datetime.now()
        timestamp_prefix = current_time.strftime("%Y-%m-%d_%H%M%S")
        mode_suffix = "written" if data.mode == "written" else "oral"
        note_filename = f"{timestamp_prefix}_{data.cluster.id}_{mode_suffix}.md"

        audio_files: list[str] = []
        t1_audio = None
        t2_audio = None
        if data.mode == "oral":
            t1_audio = f"{timestamp_prefix}_{data.cluster.id}_prise1.mp3"
            audio_files.append(t1_audio)
            if data.take2_text and data.take2_text.strip():
                t2_audio = f"{timestamp_prefix}_{data.cluster.id}_prise2.mp3"
                audio_files.append(t2_audio)

        final_data = data.model_copy(
            update={
                "take1_audio_filename": t1_audio,
                "take2_audio_filename": t2_audio,
            }
        )
        markdown_content = render_session_markdown(final_data)

        return {
            "note_path": f"[DEMO VAULT]/{note_filename}",
            "note_filename": note_filename,
            "audio_files": audio_files,
            "ffmpeg_used": True,
            "markdown_preview": markdown_content,
            "demo_mode": True,
        }
