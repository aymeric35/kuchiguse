import { defineStore } from "pinia";
import { computed, ref } from "vue";
import { useAppStore } from "./appStore";
import { useClusterStore } from "./clusterStore";
import { useDashboardStore } from "./dashboardStore";
import type {
  DrillCard,
  FeedbackResponse,
  JapaneseRegister,
  PracticeMode,
  SessionSaveResponse,
  WrittenFormat,
} from "../shared/types/api";

export const useSessionStore = defineStore("session", () => {
  const appStore = useAppStore();
  const clusterStore = useClusterStore();
  const dashboardStore = useDashboardStore();

  // Navigation & Mode
  const currentStep = ref<1 | 2 | 3 | 4>(1);
  const mode = ref<PracticeMode>("oral");
  const writtenFormat = ref<WrittenFormat>("quick-message");
  const registerStyle = ref<JapaneseRegister>("casual");
  const busy = ref(false);

  // Step 1 — Drill
  const drillCards = ref<DrillCard[]>([]);
  const drillIndex = ref(0);
  const drillRevealed = ref(false);
  const drillSecondsPerCard = ref(4);
  const drillCompleted = ref(false);

  // Step 2 — Take 1 / Draft 1 + Audit
  const topic = ref("");
  const tempAudioIdTake1 = ref<string | null>(null);
  const audioUrlTake1 = ref<string | null>(null);
  const take1Text = ref("");
  const selfAudit = ref("");
  const take1Listened = ref(false);
  const transcribingTake1 = ref(false);

  // Step 3 — Feedback + Blind Take 2 / Rewrite 2 + Comparison
  const feedback = ref<FeedbackResponse | null>(null);
  const blindRecallMode = ref(false);
  const showComparison = ref(false);
  const tempAudioIdTake2 = ref<string | null>(null);
  const audioUrlTake2 = ref<string | null>(null);
  const take2Text = ref("");
  const transcribingTake2 = ref(false);

  // Step 4 — Mission 24h & Export
  const mission24h = ref("");
  const exportResult = ref<SessionSaveResponse | null>(null);

  const hasTake2 = computed(() => Boolean(take2Text.value.trim() || tempAudioIdTake2.value));
  const sessionSaved = computed(() => exportResult.value !== null);

  function setMode(nextMode: PracticeMode) {
    mode.value = nextMode;
  }

  function setWrittenFormat(format: WrittenFormat) {
    writtenFormat.value = format;
    if (format === "quick-message") registerStyle.value = "casual";
    else if (format === "mini-journal") registerStyle.value = "polite";
    else registerStyle.value = "business";
  }

  function goToStep(step: 1 | 2 | 3 | 4) {
    if (step > 1 && !clusterStore.selectedCluster) return;
    if ((step === 3 || step === 4) && !feedback.value) return;
    appStore.clearError();
    currentStep.value = step;
  }

  async function generateDrill() {
    const cluster = clusterStore.selectedCluster;
    if (!cluster || busy.value) return;
    appStore.clearError();
    busy.value = true;
    try {
      const res = await appStore.api.generateDrill(cluster.id, mode.value, appStore.lang);
      drillCards.value = res.cards;
      drillIndex.value = 0;
      drillRevealed.value = false;
      drillCompleted.value = false;
    } catch (err) {
      appStore.showError(err instanceof Error ? err.message : String(err), "Decision Drill");
    } finally {
      busy.value = false;
    }
  }

  async function uploadAndTranscribe(take: 1 | 2, blob: Blob, filename: string, objectUrl?: string) {
    appStore.clearError();
    if (take === 1) {
      if (audioUrlTake1.value) URL.revokeObjectURL(audioUrlTake1.value);
      audioUrlTake1.value = objectUrl ?? null;
      take1Listened.value = false;
      transcribingTake1.value = true;
    } else {
      if (audioUrlTake2.value) URL.revokeObjectURL(audioUrlTake2.value);
      audioUrlTake2.value = objectUrl ?? null;
      transcribingTake2.value = true;
    }

    try {
      const res = await appStore.api.transcribeAudio(blob, filename);
      if (take === 1) {
        tempAudioIdTake1.value = res.temp_audio_id;
        take1Text.value = res.transcript;
      } else {
        tempAudioIdTake2.value = res.temp_audio_id;
        take2Text.value = res.transcript;
      }
    } catch (err) {
      appStore.showError(
        err instanceof Error ? err.message : String(err),
        `Take ${take} Transcription`
      );
    } finally {
      if (take === 1) transcribingTake1.value = false;
      else transcribingTake2.value = false;
    }
  }

  async function analyzeTake1() {
    const cluster = clusterStore.selectedCluster;
    if (!cluster || !take1Text.value.trim() || busy.value) return;
    appStore.clearError();
    busy.value = true;
    try {
      const res =
        mode.value === "oral"
          ? await appStore.api.generateOralFeedback({
              cluster_id: cluster.id,
              topic: topic.value.trim(),
              transcript_take1: take1Text.value.trim(),
              self_audit: selfAudit.value.trim(),
              lang: appStore.lang,
            })
          : await appStore.api.generateWrittenFeedback({
              cluster_id: cluster.id,
              topic: topic.value.trim(),
              draft_take1: take1Text.value.trim(),
              self_audit: selfAudit.value.trim(),
              written_format: writtenFormat.value,
              register_style: registerStyle.value,
              lang: appStore.lang,
            });
      feedback.value = res;
      blindRecallMode.value = false;
      showComparison.value = false;
      mission24h.value = res.suggested_mission || "";
      currentStep.value = 3;
    } catch (err) {
      appStore.showError(err instanceof Error ? err.message : String(err), "AI Feedback");
    } finally {
      busy.value = false;
    }
  }

  async function saveSession() {
    const cluster = clusterStore.selectedCluster;
    if (!cluster || !feedback.value || busy.value) return;
    appStore.clearError();
    busy.value = true;
    try {
      const res = await appStore.api.saveSession({
        cluster_id: cluster.id,
        mode: mode.value,
        written_format: mode.value === "written" ? writtenFormat.value : null,
        register_style: mode.value === "written" ? registerStyle.value : null,
        topic: topic.value.trim(),
        temp_audio_id_take1: mode.value === "oral" ? tempAudioIdTake1.value : null,
        transcript_take1: take1Text.value.trim(),
        self_audit: selfAudit.value.trim(),
        feedback: feedback.value,
        temp_audio_id_take2: mode.value === "oral" ? tempAudioIdTake2.value : null,
        transcript_take2: take2Text.value.trim() || null,
        mission_24h: mission24h.value.trim(),
        lang: appStore.lang,
      });
      exportResult.value = res;
      await Promise.all([clusterStore.fetchClusters(), dashboardStore.fetchSummary()]);
    } catch (err) {
      appStore.showError(err instanceof Error ? err.message : String(err), "Obsidian Export");
    } finally {
      busy.value = false;
    }
  }

  function resetSession() {
    if (audioUrlTake1.value) URL.revokeObjectURL(audioUrlTake1.value);
    if (audioUrlTake2.value) URL.revokeObjectURL(audioUrlTake2.value);

    currentStep.value = 1;
    drillCards.value = [];
    drillIndex.value = 0;
    drillRevealed.value = false;
    drillCompleted.value = false;
    topic.value = "";
    tempAudioIdTake1.value = null;
    audioUrlTake1.value = null;
    take1Text.value = "";
    selfAudit.value = "";
    take1Listened.value = false;
    feedback.value = null;
    blindRecallMode.value = false;
    showComparison.value = false;
    tempAudioIdTake2.value = null;
    audioUrlTake2.value = null;
    take2Text.value = "";
    mission24h.value = "";
    exportResult.value = null;
    appStore.clearError();
  }

  return {
    currentStep,
    mode,
    writtenFormat,
    registerStyle,
    busy,
    drillCards,
    drillIndex,
    drillRevealed,
    drillSecondsPerCard,
    drillCompleted,
    topic,
    tempAudioIdTake1,
    audioUrlTake1,
    take1Text,
    selfAudit,
    take1Listened,
    transcribingTake1,
    feedback,
    blindRecallMode,
    showComparison,
    tempAudioIdTake2,
    audioUrlTake2,
    take2Text,
    transcribingTake2,
    mission24h,
    exportResult,
    hasTake2,
    sessionSaved,
    setMode,
    setWrittenFormat,
    goToStep,
    generateDrill,
    uploadAndTranscribe,
    analyzeTake1,
    saveSession,
    resetSession,
  };
});
