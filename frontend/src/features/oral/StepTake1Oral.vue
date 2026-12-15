<script setup lang="ts">
import { computed, onMounted, onUnmounted, watch } from "vue";
import { useAppStore } from "../../stores/appStore";
import { useClusterStore } from "../../stores/clusterStore";
import { useSessionStore } from "../../stores/sessionStore";
import { useI18n } from "../../shared/i18n/useI18n";
import {
  decodeBlobTo16kMonoPcm,
  formatMMSS,
  useAudioRecorder,
} from "../../shared/audio/useAudioRecorder";

const appStore = useAppStore();
const clusterStore = useClusterStore();
const sessionStore = useSessionStore();
const { msg, clusterTitle, clusterRule } = useI18n();

const recorder = useAudioRecorder(90);

watch(
  () => recorder.error.value,
  (err) => {
    if (err) appStore.showError(err, "Microphone");
  }
);

const shouldHighlightAnalyze = computed(
  () =>
    sessionStore.take1Text.trim().length > 0 &&
    (sessionStore.selfAudit.trim().length > 0 || sessionStore.take1Listened)
);

async function toggleRecord() {
  if (recorder.isRecording.value) {
    recorder.stop();
    return;
  }
  await recorder.start(async (result) => {
    try {
      const pcm = await decodeBlobTo16kMonoPcm(result.blob);
      await sessionStore.transcribeSamples(1, pcm, result.objectUrl);
    } catch (err) {
      appStore.showError(err instanceof Error ? err.message : String(err), "Audio Decode");
    }
  });
}

async function simulateDemoRecording() {
  await sessionStore.transcribeSamples(1, new Array(1600).fill(0));
}

function onKeydown(ev: KeyboardEvent) {
  if (ev.repeat || ev.code !== "Space") return;
  const tag = (document.activeElement as HTMLElement | null)?.tagName;
  if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
  if (sessionStore.transcribingTake1) return;
  ev.preventDefault();
  toggleRecord();
}

onMounted(() => document.addEventListener("keydown", onKeydown));
onUnmounted(() => document.removeEventListener("keydown", onKeydown));
</script>

<template>
  <section class="card" aria-labelledby="step2-oral-title">
    <div class="card-header">
      <div>
        <h2 id="step2-oral-title">{{ msg.step2OralHeading }}</h2>
        <p class="subtitle">{{ msg.step2OralDesc }}</p>
      </div>
      <button type="button" class="btn btn-ghost" @click="sessionStore.goToStep(1)">
        {{ msg.backToDrillBtn }}
      </button>
    </div>

    <div v-if="clusterStore.selectedCluster" class="decision-rule-box">
      <div class="rule-head">
        <div class="decision-rule-label" style="margin: 0">
          {{ msg.activeClusterPrefix }} {{ clusterTitle(clusterStore.selectedCluster) }} ({{ clusterStore.selectedCluster.level }})
        </div>
        <div class="forms-list">
          <span v-for="form in clusterStore.selectedCluster.forms" :key="form" class="form-chip">{{ form }}</span>
        </div>
      </div>
      <div class="decision-rule-text">{{ clusterRule(clusterStore.selectedCluster) }}</div>
    </div>

    <div class="field">
      <label for="oral-topic-input">{{ msg.topicLabel }}</label>
      <input
        id="oral-topic-input"
        v-model="sessionStore.topic"
        type="text"
        :placeholder="msg.topicPlaceholder"
      />
      <div class="chip-row">
        <button
          v-for="chip in msg.topicChips"
          :key="chip.label"
          type="button"
          class="quick-chip"
          @click="sessionStore.topic = chip.value"
        >
          {{ chip.label }}
        </button>
      </div>
    </div>

    <!-- Recorder Box -->
    <div class="recorder-box" :class="{ recording: recorder.isRecording.value }">
      <div class="recorder-header">
        <div class="rec-status" aria-live="polite">
          <span class="rec-dot" :class="{ live: recorder.isRecording.value }" aria-hidden="true"></span>
          <span>
            {{
              recorder.isRecording.value
                ? `${msg.stopAndTranscribeBtn} (Take 1)`
                : msg.recReadyTake1
            }}
          </span>
        </div>
        <div class="rec-timer">{{ formatMMSS(recorder.remainingSeconds.value) }}</div>
      </div>

      <div class="meter-track" aria-hidden="true">
        <div class="meter-fill" :style="{ width: `${recorder.levelPercent.value}%` }"></div>
      </div>

      <div class="btn-row">
        <button
          type="button"
          class="btn btn-lg"
          :class="recorder.isRecording.value ? 'btn-danger' : 'btn-primary'"
          :disabled="sessionStore.transcribingTake1"
          @click="toggleRecord"
        >
          <span>
            {{
              recorder.isRecording.value
                ? msg.stopAndTranscribeBtn
                : sessionStore.take1Text
                ? msg.reRecordTake1Btn
                : msg.recordTake1Btn
            }}
          </span>
          <kbd>{{ msg.spaceKey }}</kbd>
        </button>

        <button
          v-if="appStore.demoMode"
          type="button"
          class="btn"
          :disabled="sessionStore.transcribingTake1"
          @click="simulateDemoRecording"
        >
          {{ msg.simulateDemoRecBtn }}
        </button>

        <span v-if="sessionStore.transcribingTake1" class="badge badge-cyan" role="status">
          <span class="spinner" style="margin-right: 6px" aria-hidden="true"></span>
          {{ msg.transcribingTake1 }}
        </span>
      </div>

      <div v-if="sessionStore.audioUrlTake1" class="audio-playback">
        <div class="rule-head">
          <span class="subtitle">{{ msg.listenTake1Label }}</span>
          <span v-if="sessionStore.take1Listened" class="badge badge-green">{{ msg.listenedBadge }}</span>
        </div>
        <audio
          :src="sessionStore.audioUrlTake1"
          controls
          @play="sessionStore.take1Listened = true"
        ></audio>
      </div>
    </div>

    <div class="field">
      <label for="take1-transcript-input">{{ msg.transcriptTake1Label }}</label>
      <textarea
        id="take1-transcript-input"
        v-model="sessionStore.take1Text"
        class="jp"
        :placeholder="msg.transcriptTake1Placeholder"
      ></textarea>
    </div>

    <div class="field">
      <label for="oral-self-audit-input">{{ msg.selfAuditLabel }}</label>
      <textarea
        id="oral-self-audit-input"
        v-model="sessionStore.selfAudit"
        :placeholder="msg.selfAuditPlaceholder"
      ></textarea>
      <p class="field-hint">
        {{ shouldHighlightAnalyze ? msg.auditNudgeReady : msg.auditNudgeBefore }}
      </p>
    </div>

    <div class="btn-row" style="justify-content: flex-end">
      <button
        type="button"
        class="btn btn-lg"
        :class="shouldHighlightAnalyze ? 'btn-primary-glow' : 'btn-primary'"
        :disabled="!sessionStore.take1Text.trim() || sessionStore.busy"
        @click="sessionStore.analyzeTake1()"
      >
        <span v-if="sessionStore.busy" class="spinner" aria-hidden="true"></span>
        <span>{{ sessionStore.busy ? msg.analyzingBtn : msg.analyzeBtn }}</span>
      </button>
    </div>
  </section>
</template>

<style scoped>
.rule-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 6px;
}

.chip-row {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
  margin-top: 8px;
}

.quick-chip {
  background: rgba(255, 255, 255, 0.06);
  border: 1px solid var(--border);
  color: var(--text-muted);
  border-radius: 999px;
  padding: 5px 12px;
  font-size: 0.8rem;
  cursor: pointer;
  font-family: inherit;
}

.quick-chip:hover {
  background: var(--bg-card-hover);
  color: var(--text);
}

.recorder-box {
  background: var(--bg-elevated);
  border: 1px solid var(--border-strong);
  border-radius: var(--radius);
  padding: 18px;
  margin-bottom: 18px;
}

.recorder-box.recording {
  border-color: rgba(239, 68, 68, 0.75);
  box-shadow: 0 0 0 3px rgba(239, 68, 68, 0.16);
}

.recorder-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
}

.rec-status {
  display: inline-flex;
  align-items: center;
  gap: 9px;
  font-weight: 600;
}

.rec-dot {
  width: 11px;
  height: 11px;
  border-radius: 50%;
  background: var(--text-dim);
}

.rec-dot.live {
  background: var(--red);
}

.rec-timer {
  font-family: var(--font-mono);
  font-size: 1.55rem;
  font-weight: 700;
}

.meter-track {
  height: 8px;
  background: rgba(255, 255, 255, 0.08);
  border-radius: 999px;
  overflow: hidden;
  margin-bottom: 14px;
}

.meter-fill {
  height: 100%;
  background: linear-gradient(90deg, var(--green), var(--amber), var(--red));
}

.audio-playback {
  margin-top: 14px;
  padding-top: 14px;
  border-top: 1px solid var(--border);
}

audio {
  width: 100%;
  height: 40px;
}
</style>
