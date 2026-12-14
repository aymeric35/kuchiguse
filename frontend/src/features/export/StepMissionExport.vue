<script setup lang="ts">
import { computed, ref } from "vue";
import { useClusterStore } from "../../stores/clusterStore";
import { useSessionStore } from "../../stores/sessionStore";
import { useI18n } from "../../shared/i18n/useI18n";

const clusterStore = useClusterStore();
const sessionStore = useSessionStore();
const { msg, clusterTitle, categoryLabel, formatTaskLine } = useI18n();

const showMarkdownPreview = ref(false);
const isOral = computed(() => sessionStore.mode === "oral");
const categoriesText = computed(() => {
  const cats = sessionStore.feedback?.error_categories ?? [];
  return cats.length > 0 ? cats.map(categoryLabel).join(", ") : msg.value.noneLabel;
});
</script>

<template>
  <section class="card" aria-labelledby="step4-title">
    <div class="card-header">
      <div>
        <h2 id="step4-title">{{ msg.step4Heading }}</h2>
        <p class="subtitle">{{ msg.step4Desc }}</p>
      </div>
      <button type="button" class="btn btn-ghost" @click="sessionStore.goToStep(3)">
        {{ msg.backToStep3Btn }}
      </button>
    </div>

    <div class="summary-grid">
      <div class="summary-tile">
        <div class="tile-label">{{ msg.summaryCluster }}</div>
        <div class="tile-val">{{ clusterTitle(clusterStore.selectedCluster) }}</div>
      </div>
      <div class="summary-tile">
        <div class="tile-label">{{ msg.summaryMode }}</div>
        <div class="tile-val">{{ isOral ? msg.modeOralLabel : msg.modeWrittenLabel }}</div>
      </div>
      <div class="summary-tile">
        <div class="tile-label">{{ isOral ? msg.summaryTake2Oral : msg.summaryTake2Written }}</div>
        <div class="tile-val" :style="{ color: sessionStore.hasTake2 ? '#34d399' : 'var(--text-muted)' }">
          {{ sessionStore.hasTake2 ? msg.completedLabel : msg.notDoneLabel }}
        </div>
      </div>
      <div class="summary-tile">
        <div class="tile-label">{{ msg.summaryAxes }}</div>
        <div class="tile-val">{{ categoriesText }}</div>
      </div>
    </div>

    <div class="field">
      <label for="mission-24h-input">{{ msg.missionLabel }}</label>
      <input
        id="mission-24h-input"
        v-model="sessionStore.mission24h"
        type="text"
        class="jp"
        placeholder="雨が降りそうだから傘を持っていく"
      />
      <div class="task-preview">{{ formatTaskLine(sessionStore.mission24h) }}</div>
    </div>

    <div class="btn-row" style="justify-content: flex-end; margin-top: 16px">
      <button
        type="button"
        class="btn btn-success btn-lg"
        :disabled="sessionStore.busy"
        data-testid="save-obsidian-btn"
        @click="sessionStore.saveSession()"
      >
        <span v-if="sessionStore.busy" class="spinner" aria-hidden="true"></span>
        <span>{{ sessionStore.busy ? msg.savingObsidianBtn : msg.saveObsidianBtn }}</span>
      </button>
    </div>

    <!-- Export Success -->
    <div
      v-if="sessionStore.exportResult"
      class="success-panel"
      role="status"
      aria-live="polite"
      data-testid="export-success-panel"
    >
      <div class="success-title">{{ msg.exportSuccessTitle }}</div>
      <div>{{ msg.exportNoteCreatedLabel }}</div>
      <div class="export-path">{{ sessionStore.exportResult.note_path }}</div>
      <div class="btn-row" style="margin-top: 12px">
        <button type="button" class="btn btn-primary" @click="sessionStore.resetSession()">
          {{ msg.newSessionBtn }}
        </button>
        <button
          type="button"
          class="btn btn-ghost"
          @click="showMarkdownPreview = !showMarkdownPreview"
        >
          {{ msg.previewMarkdownBtn }}
        </button>
      </div>
      <pre v-if="showMarkdownPreview" class="md-preview">{{ sessionStore.exportResult.markdown_preview }}</pre>
    </div>
  </section>
</template>

<style scoped>
.summary-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
  gap: 10px;
  margin-bottom: 18px;
}

.summary-tile {
  background: var(--bg-elevated);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  padding: 12px;
}

.tile-label {
  font-size: 0.74rem;
  color: var(--text-muted);
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.tile-val {
  font-size: 0.94rem;
  font-weight: 600;
  margin-top: 4px;
}

.task-preview {
  font-family: var(--font-mono);
  font-size: 0.88rem;
  background: var(--bg-input);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  padding: 12px 14px;
  color: #d7e2f1;
  margin-top: 8px;
}

.success-panel {
  margin-top: 20px;
  padding: 16px;
  border-radius: var(--radius-sm);
  background: var(--green-soft);
  border: 1px solid rgba(16, 185, 129, 0.45);
  color: #d1fae5;
}

.success-title {
  font-weight: 700;
  margin-bottom: 4px;
}

.export-path {
  font-family: var(--font-mono);
  font-size: 0.86rem;
  background: rgba(0, 0, 0, 0.35);
  border: 1px solid rgba(16, 185, 129, 0.35);
  border-radius: 8px;
  padding: 10px 12px;
  margin: 8px 0;
  word-break: break-all;
}

.md-preview {
  margin-top: 12px;
  padding: 14px;
  background: var(--bg-input);
  border: 1px solid var(--border);
  border-radius: 8px;
  color: var(--text);
  font-family: var(--font-mono);
  font-size: 0.8rem;
  white-space: pre-wrap;
  max-height: 360px;
  overflow: auto;
}
</style>
