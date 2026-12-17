<script setup lang="ts">
import { computed, onMounted, onUnmounted, watch } from "vue";
import { useAppStore } from "../../stores/appStore";
import { useSessionStore } from "../../stores/sessionStore";
import { useI18n } from "../../shared/i18n/useI18n";
import JapaneseText from "../../components/JapaneseText.vue";
import {
  decodeBlobTo16kMonoPcm,
  formatMMSS,
  useAudioRecorder,
} from "../../shared/audio/useAudioRecorder";

const appStore = useAppStore();
const sessionStore = useSessionStore();
const { msg, categoryLabel } = useI18n();

const recorder = useAudioRecorder(60);

watch(
  () => recorder.error.value,
  (err) => {
    if (err) appStore.showError(err, "Microphone");
  }
);

const feedback = computed(() => sessionStore.feedback);
const isOral = computed(() => sessionStore.mode === "oral");
const keywords = computed(() => (feedback.value?.take2_keywords ?? []).slice(0, 4));

async function toggleTake2Record() {
  if (recorder.isRecording.value) {
    recorder.stop();
    return;
  }
  await recorder.start(async (result) => {
    try {
      const pcm = await decodeBlobTo16kMonoPcm(result.blob);
      await sessionStore.transcribeSamples(2, pcm, result.objectUrl);
    } catch (err) {
      appStore.showError(err instanceof Error ? err.message : String(err), "Audio Decode");
    }
  });
}

async function simulateDemoTake2() {
  await sessionStore.transcribeSamples(2, new Array(1600).fill(0));
}

function exitBlindMode() {
  if (recorder.isRecording.value) {
    appStore.showError("Stop recording before leaving Take 2 mode.");
    return;
  }
  sessionStore.blindRecallMode = false;
  sessionStore.showComparison = false;
}

function onKeydown(ev: KeyboardEvent) {
  if (ev.repeat || ev.code !== "Space") return;
  if (!isOral.value || !sessionStore.blindRecallMode || sessionStore.showComparison) return;
  const tag = (document.activeElement as HTMLElement | null)?.tagName;
  if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
  if (sessionStore.transcribingTake2) return;
  ev.preventDefault();
  toggleTake2Record();
}

onMounted(() => document.addEventListener("keydown", onKeydown));
onUnmounted(() => document.removeEventListener("keydown", onKeydown));
</script>

<template>
  <div v-if="feedback">
    <!-- MODE A: Feedback Consultation (completely unmounted during Blind Recall!) -->
    <section
      v-if="!sessionStore.blindRecallMode && !sessionStore.showComparison"
      class="card"
      aria-labelledby="step3-title"
      data-testid="feedback-consult-view"
    >
      <div class="card-header">
        <div>
          <h2 id="step3-title">
            {{ isOral ? msg.step3HeadingOral : msg.step3HeadingWritten }}
          </h2>
          <p class="subtitle">
            {{ isOral ? msg.step3DescOral : msg.step3DescWritten }}
          </p>
        </div>
        <button type="button" class="btn btn-ghost" @click="sessionStore.goToStep(2)">
          {{ msg.backToStep2Btn }}
        </button>
      </div>

      <div class="forms-list" style="margin-bottom: 16px">
        <span
          v-for="cat in feedback.error_categories"
          :key="cat"
          class="badge badge-amber"
        >
          {{ categoryLabel(cat) }}
        </span>
        <span v-if="feedback.error_categories.length === 0" class="badge badge-green">
          {{ msg.noMajorCategory }}
        </span>
      </div>

      <h3>{{ isOral ? msg.nativeVersionTitleOral : msg.nativeVersionTitleWritten }}</h3>
      <div class="native-box">
        <div class="native-text" data-testid="native-version-text">
          <JapaneseText :text="feedback.native_version" />
        </div>
      </div>

      <div v-if="feedback.register_notes" class="register-box">
        <h3>{{ msg.registerNotesTitle }}</h3>
        <p class="subtitle" style="color: var(--text)">{{ feedback.register_notes }}</p>
      </div>

      <h3>{{ msg.structureErrorsTitle }}</h3>
      <div v-if="feedback.structure_errors.length === 0" class="subtitle" style="margin-bottom: 16px">
        {{ msg.noStructureErrors }}
      </div>
      <div v-else style="margin-bottom: 16px">
        <div
          v-for="(err, idx) in feedback.structure_errors"
          :key="idx"
          class="error-item"
        >
          <div class="error-diff">
            <span class="diff-orig"><JapaneseText :text="err.original" /></span>
            <span aria-hidden="true">→</span>
            <span class="diff-corr"><JapaneseText :text="err.corrected" /></span>
          </div>
          <p class="error-reason">{{ err.reason }}</p>
        </div>
      </div>

      <h3>{{ msg.missedOppTitle }}</h3>
      <ul class="missed-list">
        <li v-for="(item, idx) in feedback.missed_opportunities" :key="idx">{{ item }}</li>
        <li v-if="feedback.missed_opportunities.length === 0" class="subtitle">
          {{ msg.noMissedOpp }}
        </li>
      </ul>

      <div class="divider"></div>

      <h3>{{ msg.take2CuesPreviewTitle }}</h3>
      <div class="forms-list" style="margin-bottom: 20px">
        <span v-for="kw in keywords" :key="kw" class="form-chip cue-preview">
          <JapaneseText :text="kw" />
        </span>
      </div>

      <div class="btn-row space-between">
        <button type="button" class="btn btn-ghost" @click="sessionStore.goToStep(4)">
          {{ msg.skipTake2Btn }}
        </button>
        <button
          type="button"
          class="btn btn-primary-glow btn-lg"
          data-testid="start-blind-recall-btn"
          @click="sessionStore.blindRecallMode = true"
        >
          {{ isOral ? msg.startTake2OralBtn : msg.startTake2WrittenBtn }}
        </button>
      </div>
    </section>

    <!-- MODE B: Strict Blind Take 2 / Rewrite 2 (ONLY cues + input/recorder) -->
    <section
      v-else-if="sessionStore.blindRecallMode && !sessionStore.showComparison"
      class="card focus-card"
      aria-labelledby="blind-recall-title"
      data-testid="blind-recall-view"
    >
      <div class="card-header">
        <div>
          <span class="badge badge-accent" style="margin-bottom: 8px">
            {{ isOral ? msg.take2FocusBadgeOral : msg.take2FocusBadgeWritten }}
          </span>
          <h2 id="blind-recall-title">
            {{ isOral ? msg.take2FocusHeadingOral : msg.take2FocusHeadingWritten }}
          </h2>
          <p v-if="sessionStore.topic" class="subtitle">{{ sessionStore.topic }}</p>
        </div>
        <button type="button" class="btn btn-ghost" @click="exitBlindMode">
          {{ msg.showFeedbackAgainBtn }}
        </button>
      </div>

      <div class="keywords-stage" aria-label="Blind recall keywords">
        <span v-for="kw in keywords" :key="kw" class="keyword-pill-lg">
          <JapaneseText :text="kw" />
        </span>
      </div>

      <!-- Oral Take 2 Recorder -->
      <div v-if="isOral">
        <div class="recorder-box" :class="{ recording: recorder.isRecording.value }">
          <div class="recorder-header">
            <div class="rec-status" aria-live="polite">
              <span class="rec-dot" :class="{ live: recorder.isRecording.value }" aria-hidden="true"></span>
              <span>{{ msg.recReadyTake2 }}</span>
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
              :disabled="sessionStore.transcribingTake2"
              @click="toggleTake2Record"
            >
              <span>
                {{
                  recorder.isRecording.value
                    ? msg.stopAndTranscribeBtn
                    : sessionStore.take2Text
                    ? msg.reRecordTake2Btn
                    : msg.recordTake2Btn
                }}
              </span>
              <kbd>{{ msg.spaceKey }}</kbd>
            </button>

            <button
              v-if="appStore.demoMode"
              type="button"
              class="btn"
              :disabled="sessionStore.transcribingTake2"
              @click="simulateDemoTake2"
            >
              {{ msg.simulateDemoRecBtn }}
            </button>

            <span v-if="sessionStore.transcribingTake2" class="badge badge-cyan" role="status">
              <span class="spinner" style="margin-right: 6px" aria-hidden="true"></span>
              {{ msg.transcribingTake2 }}
            </span>
          </div>

          <div v-if="sessionStore.audioUrlTake2" class="audio-playback">
            <span class="subtitle">{{ msg.take2AudioLabel }}</span>
            <audio :src="sessionStore.audioUrlTake2" controls></audio>
          </div>
        </div>

        <div v-if="sessionStore.take2Text" class="field">
          <label for="take2-transcript-input">{{ msg.transcriptTake2Label }}</label>
          <textarea id="take2-transcript-input" v-model="sessionStore.take2Text" class="jp"></textarea>
        </div>
      </div>

      <!-- Written Blind Rewrite 2 -->
      <div v-else class="field">
        <label for="written-rewrite2-input">{{ msg.rewrite2Label }}</label>
        <textarea
          id="written-rewrite2-input"
          v-model="sessionStore.take2Text"
          class="jp"
          style="min-height: 150px"
          :placeholder="msg.rewrite2Placeholder"
        ></textarea>
      </div>

      <div class="btn-row space-between" style="margin-top: 14px">
        <button
          type="button"
          class="btn"
          :disabled="!sessionStore.take2Text.trim()"
          data-testid="open-comparison-btn"
          @click="sessionStore.showComparison = true"
        >
          {{ msg.compareBtn }}
        </button>
        <button type="button" class="btn btn-success btn-lg" @click="sessionStore.goToStep(4)">
          {{ msg.goStep4Btn }}
        </button>
      </div>
    </section>

    <!-- MODE C: Side-by-side Progress Comparison (Take 1 -> Take 2 -> Natural) -->
    <section
      v-else
      class="card"
      aria-labelledby="comparison-title"
      data-testid="comparison-view"
    >
      <div class="card-header">
        <div>
          <h2 id="comparison-title">{{ msg.comparisonTitle }}</h2>
          <p v-if="sessionStore.topic" class="subtitle">{{ sessionStore.topic }}</p>
        </div>
        <button type="button" class="btn btn-ghost" @click="sessionStore.showComparison = false">
          ← {{ msg.backToStep2Btn.replace("← ", "") }}
        </button>
      </div>

      <div class="compare-grid">
        <div class="compare-col">
          <h3>{{ isOral ? msg.compareCol1Oral : msg.compareCol1Written }}</h3>
          <p class="jp compare-body"><JapaneseText :text="sessionStore.take1Text" /></p>
        </div>
        <div class="compare-col compare-highlight">
          <h3>{{ isOral ? msg.compareCol2Oral : msg.compareCol2Written }}</h3>
          <p class="jp compare-body"><JapaneseText :text="sessionStore.take2Text" /></p>
        </div>
        <div class="compare-col compare-native">
          <h3>{{ msg.compareCol3 }}</h3>
          <p class="jp compare-body"><JapaneseText :text="feedback.native_version" /></p>
        </div>
      </div>

      <div class="btn-row" style="justify-content: flex-end; margin-top: 18px">
        <button type="button" class="btn btn-success btn-lg" @click="sessionStore.goToStep(4)">
          {{ msg.goStep4Btn }}
        </button>
      </div>
    </section>
  </div>
</template>

<style scoped>
.native-box {
  background: linear-gradient(135deg, rgba(16, 185, 129, 0.12), rgba(56, 189, 248, 0.08));
  border: 1px solid rgba(16, 185, 129, 0.4);
  border-radius: var(--radius-sm);
  padding: 16px;
  margin-bottom: 18px;
}

.native-text {
  font-family: var(--font-jp);
  font-size: 1.18rem;
  line-height: 1.8;
  white-space: pre-wrap;
}

.register-box {
  background: rgba(56, 189, 248, 0.1);
  border: 1px solid rgba(56, 189, 248, 0.35);
  border-radius: var(--radius-sm);
  padding: 14px 16px;
  margin-bottom: 18px;
}

.error-item {
  background: var(--bg-elevated);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  padding: 14px;
  margin-bottom: 10px;
}

.error-diff {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 6px;
  font-family: var(--font-jp);
}

.diff-orig {
  color: #fecaca;
  text-decoration: line-through;
  background: rgba(239, 68, 68, 0.18);
  padding: 2px 8px;
  border-radius: 6px;
}

.diff-corr {
  color: #a7f3d0;
  font-weight: 600;
  background: rgba(16, 185, 129, 0.18);
  padding: 2px 8px;
  border-radius: 6px;
}

.error-reason {
  margin: 0;
  font-size: 0.9rem;
  color: var(--text-muted);
}

.missed-list {
  margin: 0 0 14px;
  padding-left: 20px;
}

.cue-preview {
  font-size: 0.96rem;
  padding: 5px 12px;
}

.focus-card {
  background: radial-gradient(circle at top, rgba(99, 102, 241, 0.2), var(--bg-card) 60%);
  border-color: rgba(129, 140, 248, 0.6);
}

.keywords-stage {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 14px;
  padding: 24px 14px;
  margin: 14px 0 20px;
  background: rgba(11, 15, 23, 0.58);
  border: 1px dashed rgba(129, 140, 248, 0.5);
  border-radius: var(--radius);
}

.keyword-pill-lg {
  font-family: var(--font-jp);
  font-size: 1.32rem;
  font-weight: 700;
  padding: 11px 18px;
  border-radius: 12px;
  background: rgba(99, 102, 241, 0.22);
  border: 1px solid rgba(129, 140, 248, 0.55);
}

.recorder-box {
  background: var(--bg-elevated);
  border: 1px solid var(--border-strong);
  border-radius: var(--radius);
  padding: 18px;
  margin-bottom: 16px;
}

.recorder-box.recording {
  border-color: rgba(239, 68, 68, 0.75);
}

.recorder-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.rec-status {
  display: inline-flex;
  align-items: center;
  gap: 8px;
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
  font-size: 1.5rem;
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
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid var(--border);
}

audio {
  width: 100%;
  height: 40px;
}

.compare-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
}

.compare-col {
  background: var(--bg-elevated);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  padding: 14px;
}

.compare-highlight {
  border-color: rgba(129, 140, 248, 0.55);
  background: rgba(99, 102, 241, 0.12);
}

.compare-native {
  border-color: rgba(16, 185, 129, 0.5);
  background: rgba(16, 185, 129, 0.1);
}

.compare-body {
  margin: 0;
  white-space: pre-wrap;
  line-height: 1.75;
}

.space-between {
  justify-content: space-between;
}

@media (max-width: 780px) {
  .compare-grid {
    grid-template-columns: 1fr;
  }
}
</style>
