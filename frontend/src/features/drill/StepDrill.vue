<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from "vue";
import { useClusterStore } from "../../stores/clusterStore";
import { useSessionStore } from "../../stores/sessionStore";
import { useI18n } from "../../shared/i18n/useI18n";
import JapaneseText from "../../components/JapaneseText.vue";

const clusterStore = useClusterStore();
const sessionStore = useSessionStore();
const { msg, clusterTitle, clusterRule, formatLastPracticed, formatSessionsCount } = useI18n();

const remainingMs = ref(4000);
const timedOut = ref(false);
let timerId: ReturnType<typeof setInterval> | null = null;

const currentCard = computed(() => sessionStore.drillCards[sessionStore.drillIndex] ?? null);
const isArenaActive = computed(
  () => sessionStore.drillCards.length > 0 && !sessionStore.drillCompleted
);

const progressPercent = computed(() => {
  const total = sessionStore.drillSecondsPerCard * 1000;
  return total > 0 ? Math.max(0, Math.min(100, (remainingMs.value / total) * 100)) : 0;
});

function stopTimer() {
  if (timerId !== null) {
    clearInterval(timerId);
    timerId = null;
  }
}

function startCardTimer() {
  stopTimer();
  timedOut.value = false;
  const clamped = Math.min(15, Math.max(2, Math.round(sessionStore.drillSecondsPerCard || 4)));
  sessionStore.drillSecondsPerCard = clamped;
  const totalMs = clamped * 1000;
  remainingMs.value = totalMs;
  const startTs = performance.now();

  timerId = setInterval(() => {
    remainingMs.value = Math.max(0, totalMs - (performance.now() - startTs));
    if (remainingMs.value <= 0) {
      revealCard(true);
    }
  }, 60);
}

function revealCard(fromTimeout = false) {
  if (sessionStore.drillRevealed) return;
  stopTimer();
  timedOut.value = fromTimeout;
  sessionStore.drillRevealed = true;
}

function handlePrimaryAction() {
  if (!isArenaActive.value) return;
  if (!sessionStore.drillRevealed) {
    revealCard(false);
    return;
  }
  if (sessionStore.drillIndex + 1 < sessionStore.drillCards.length) {
    sessionStore.drillIndex += 1;
    sessionStore.drillRevealed = false;
    startCardTimer();
  } else {
    stopTimer();
    sessionStore.drillCompleted = true;
  }
}

function replayDrill() {
  sessionStore.drillIndex = 0;
  sessionStore.drillRevealed = false;
  sessionStore.drillCompleted = false;
  startCardTimer();
}

async function onGenerateDrill() {
  stopTimer();
  await sessionStore.generateDrill();
  if (sessionStore.drillCards.length > 0) {
    startCardTimer();
  }
}

function onKeydown(ev: KeyboardEvent) {
  if (ev.repeat || !isArenaActive.value) return;
  const tag = (document.activeElement as HTMLElement | null)?.tagName;
  if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;

  if (ev.code === "Space") {
    ev.preventDefault();
    handlePrimaryAction();
  } else if (ev.key === "r" || ev.key === "R") {
    ev.preventDefault();
    sessionStore.drillRevealed = false;
    startCardTimer();
  }
}

watch(
  () => sessionStore.currentStep,
  (step) => {
    if (step !== 1) stopTimer();
  }
);

onMounted(() => document.addEventListener("keydown", onKeydown));
onUnmounted(() => {
  stopTimer();
  document.removeEventListener("keydown", onKeydown);
});
</script>

<template>
  <section class="card" aria-labelledby="step1-title">
    <div class="card-header">
      <div>
        <h2 id="step1-title">{{ msg.step1Heading }}</h2>
        <p class="subtitle">{{ msg.step1Desc }}</p>
      </div>
      <button type="button" class="btn btn-ghost" @click="clusterStore.fetchClusters()">
        {{ msg.refreshBtn }}
      </button>
    </div>

    <!-- Mode Switcher (Oral vs Written) -->
    <div class="mode-grid" role="radiogroup" aria-label="Practice mode">
      <button
        type="button"
        role="radio"
        class="mode-card"
        :class="{ selected: sessionStore.mode === 'oral' }"
        :aria-checked="sessionStore.mode === 'oral'"
        @click="sessionStore.setMode('oral')"
      >
        <span class="mode-title">{{ msg.modeOralLabel }}</span>
        <span class="mode-desc">{{ msg.modeOralDesc }}</span>
      </button>
      <button
        type="button"
        role="radio"
        class="mode-card"
        :class="{ selected: sessionStore.mode === 'written' }"
        :aria-checked="sessionStore.mode === 'written'"
        @click="sessionStore.setMode('written')"
      >
        <span class="mode-title">{{ msg.modeWrittenLabel }}</span>
        <span class="mode-desc">{{ msg.modeWrittenDesc }}</span>
      </button>
    </div>

    <!-- Cluster Grid -->
    <div class="cluster-grid" role="radiogroup" aria-label="Grammar cluster">
      <button
        v-for="cluster in clusterStore.clusters"
        :key="cluster.id"
        type="button"
        role="radio"
        class="cluster-card"
        :class="{ selected: clusterStore.selectedCluster?.id === cluster.id }"
        :aria-checked="clusterStore.selectedCluster?.id === cluster.id"
        @click="clusterStore.selectCluster(cluster.id)"
      >
        <div class="cluster-top">
          <span class="cluster-title">{{ clusterTitle(cluster) }}</span>
          <span class="badge">{{ cluster.level }}</span>
        </div>
        <div class="forms-list">
          <span v-for="form in cluster.forms" :key="form" class="form-chip">{{ form }}</span>
        </div>
        <div class="cluster-stats">
          <span>{{ formatSessionsCount(cluster.sessions_count) }}</span>
          <span>{{ formatLastPracticed(cluster.last_practiced) }}</span>
        </div>
      </button>
    </div>

    <!-- Decision Rule -->
    <div v-if="clusterStore.selectedCluster" class="decision-rule-box">
      <div class="decision-rule-label">{{ msg.decisionRuleLabel }}</div>
      <div class="decision-rule-text">{{ clusterRule(clusterStore.selectedCluster) }}</div>
    </div>

    <!-- Drill Controls -->
    <div class="drill-controls">
      <div class="duration-control">
        <label for="drill-seconds-input">{{ msg.timerPerCardLabel }}</label>
        <input
          id="drill-seconds-input"
          v-model.number="sessionStore.drillSecondsPerCard"
          type="number"
          min="2"
          max="15"
          class="seconds-input"
        />
        <span>{{ msg.secondsUnit }}</span>
      </div>
      <div class="btn-row">
        <button
          type="button"
          class="btn btn-primary"
          :disabled="!clusterStore.selectedCluster || sessionStore.busy"
          @click="onGenerateDrill"
        >
          <span v-if="sessionStore.busy" class="spinner" aria-hidden="true"></span>
          <span>{{ sessionStore.busy ? msg.generatingDrillBtn : msg.generateDrillBtn }}</span>
        </button>
        <button
          type="button"
          class="btn"
          :disabled="!clusterStore.selectedCluster"
          @click="sessionStore.goToStep(2)"
        >
          {{ sessionStore.mode === "oral" ? msg.skipToStep2Oral : msg.skipToStep2Written }}
        </button>
      </div>
    </div>

    <!-- Active Drill Flashcard -->
    <div v-if="isArenaActive && currentCard" class="drill-arena" aria-live="polite">
      <div class="drill-top">
        <div class="btn-row">
          <span class="badge badge-accent">
            {{ sessionStore.drillIndex + 1 }} / {{ sessionStore.drillCards.length }}
          </span>
          <span
            class="badge"
            :class="sessionStore.drillRevealed ? 'badge-green' : 'badge-amber'"
          >
            {{
              !sessionStore.drillRevealed
                ? msg.drillDecideFast
                : timedOut
                ? msg.drillTimeUp
                : msg.drillRevealed
            }}
          </span>
        </div>
        <div
          class="drill-timer-num"
          :class="{ urgent: remainingMs <= 1500 && remainingMs > 0, done: remainingMs <= 0 }"
        >
          {{ (remainingMs / 1000).toFixed(1) }}s
        </div>
      </div>

      <div class="progress-track" aria-hidden="true">
        <div
          class="progress-fill"
          :class="{ urgent: remainingMs <= 1500 }"
          :style="{ width: `${progressPercent}%` }"
        ></div>
      </div>

      <p class="drill-prompt">{{ currentCard.context_fr }}</p>

      <div v-if="sessionStore.drillRevealed" class="drill-answer">
        <div class="drill-answer-head">
          <span class="badge badge-green jp">
            <JapaneseText :text="currentCard.target_form" />
          </span>
          <span class="lookup-hint">{{ msg.kanjiLookupHint }}</span>
        </div>
        <div class="drill-natural-jp">
          <JapaneseText :text="currentCard.natural_jp" />
        </div>
        <p class="drill-explanation">{{ currentCard.explanation_fr }}</p>
      </div>

      <div class="btn-row space-between">
        <div class="btn-row">
          <button type="button" class="btn btn-primary" @click="handlePrimaryAction">
            <span>
              {{
                !sessionStore.drillRevealed
                  ? msg.revealAnswerBtn
                  : sessionStore.drillIndex + 1 < sessionStore.drillCards.length
                  ? msg.nextCardBtn
                  : msg.finishDrillBtn
              }}
            </span>
            <kbd>{{ msg.spaceKey }}</kbd>
          </button>
          <button
            type="button"
            class="btn btn-ghost"
            @click="
              sessionStore.drillRevealed = false;
              startCardTimer();
            "
          >
            <span>{{ msg.restartTimerBtn }}</span>
            <kbd>R</kbd>
          </button>
        </div>
        <button type="button" class="btn btn-ghost" @click="sessionStore.goToStep(2)">
          {{ msg.finishDrillEarlyBtn }}
        </button>
      </div>
    </div>

    <!-- Drill Complete -->
    <div v-if="sessionStore.drillCompleted" class="drill-arena center">
      <h3>{{ msg.drillDoneTitle }}</h3>
      <p class="subtitle" style="margin-bottom: 16px">{{ msg.drillDoneDesc }}</p>
      <div class="btn-row center-row">
        <button type="button" class="btn btn-primary btn-lg" @click="sessionStore.goToStep(2)">
          {{ sessionStore.mode === "oral" ? msg.goStep2Oral : msg.goStep2Written }}
        </button>
        <button type="button" class="btn" @click="replayDrill">{{ msg.replayDrillBtn }}</button>
        <button type="button" class="btn btn-ghost" @click="onGenerateDrill">
          {{ msg.regenDrillBtn }}
        </button>
      </div>
    </div>
  </section>
</template>

<style scoped>
.mode-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 12px;
  margin-bottom: 16px;
}

.mode-card {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 14px 16px;
  background: var(--bg-elevated);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  color: var(--text);
  font: inherit;
  text-align: left;
  cursor: pointer;
}

.mode-card.selected {
  background: var(--accent-soft);
  border-color: var(--accent);
  box-shadow: 0 0 0 1px var(--accent);
}

.mode-title {
  font-weight: 700;
  font-size: 0.96rem;
}

.mode-desc {
  font-size: 0.82rem;
  color: var(--text-muted);
}

.cluster-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  gap: 12px;
  margin-bottom: 16px;
}

.cluster-card {
  background: var(--bg-elevated);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  padding: 14px;
  cursor: pointer;
  text-align: left;
  color: var(--text);
  font: inherit;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.cluster-card.selected {
  border-color: var(--accent);
  background: var(--accent-soft);
}

.cluster-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.cluster-title {
  font-weight: 700;
  font-size: 0.95rem;
}

.cluster-stats {
  display: flex;
  justify-content: space-between;
  font-size: 0.78rem;
  color: var(--text-muted);
  margin-top: auto;
}

.drill-controls {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.duration-control {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 0.88rem;
  color: var(--text-muted);
}

.seconds-input {
  width: 68px;
  text-align: center;
  padding: 6px 8px;
}

.drill-arena {
  background: var(--bg-elevated);
  border: 1px solid var(--border-strong);
  border-radius: var(--radius);
  padding: 22px;
  margin-top: 18px;
}

.drill-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.drill-timer-num {
  font-family: var(--font-mono);
  font-size: 1.4rem;
  font-weight: 700;
  color: var(--cyan);
}

.drill-timer-num.urgent {
  color: var(--amber);
}

.drill-timer-num.done {
  color: var(--red);
}

.progress-track {
  height: 8px;
  background: rgba(255, 255, 255, 0.08);
  border-radius: 999px;
  overflow: hidden;
  margin-bottom: 18px;
}

.progress-fill {
  height: 100%;
  background: linear-gradient(90deg, var(--cyan), var(--accent));
}

.progress-fill.urgent {
  background: linear-gradient(90deg, var(--amber), var(--red));
}

.drill-prompt {
  font-size: 1.18rem;
  font-weight: 600;
  margin: 0 0 18px;
}

.drill-answer {
  background: rgba(16, 185, 129, 0.1);
  border: 1px solid rgba(16, 185, 129, 0.42);
  border-radius: var(--radius-sm);
  padding: 16px;
  margin-bottom: 16px;
}

.drill-answer-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.lookup-hint {
  font-size: 0.78rem;
  color: var(--text-muted);
}

.drill-natural-jp {
  font-family: var(--font-jp);
  font-size: 1.4rem;
  font-weight: 600;
  margin: 10px 0 6px;
}

.drill-explanation {
  margin: 0;
  font-size: 0.92rem;
  color: var(--text-muted);
}

.space-between {
  justify-content: space-between;
}

.center {
  text-align: center;
}

.center-row {
  justify-content: center;
}

@media (max-width: 640px) {
  .mode-grid {
    grid-template-columns: 1fr;
  }
}
</style>
