<script setup lang="ts">
import { computed } from "vue";
import { useClusterStore } from "../stores/clusterStore";
import { useSessionStore } from "../stores/sessionStore";
import { useI18n } from "../shared/i18n/useI18n";

const clusterStore = useClusterStore();
const sessionStore = useSessionStore();
const { msg } = useI18n();

const steps = computed(() => [
  {
    num: 1 as const,
    title: msg.value.step1NavTitle,
    sub: msg.value.step1NavSub,
    disabled: false,
    completed: sessionStore.drillCompleted,
  },
  {
    num: 2 as const,
    title: sessionStore.mode === "oral" ? msg.value.step2NavTitleOral : msg.value.step2NavTitleWritten,
    sub: sessionStore.mode === "oral" ? msg.value.step2NavSubOral : msg.value.step2NavSubWritten,
    disabled: !clusterStore.selectedCluster,
    completed: Boolean(sessionStore.feedback),
  },
  {
    num: 3 as const,
    title: sessionStore.mode === "oral" ? msg.value.step3NavTitleOral : msg.value.step3NavTitleWritten,
    sub: sessionStore.mode === "oral" ? msg.value.step3NavSubOral : msg.value.step3NavSubWritten,
    disabled: !sessionStore.feedback,
    completed: sessionStore.hasTake2,
  },
  {
    num: 4 as const,
    title: msg.value.step4NavTitle,
    sub: msg.value.step4NavSub,
    disabled: !sessionStore.feedback,
    completed: sessionStore.sessionSaved,
  },
]);
</script>

<template>
  <nav class="stepper" aria-label="Practice protocol steps">
    <button
      v-for="s in steps"
      :key="s.num"
      type="button"
      class="step-pill"
      :class="{ active: sessionStore.currentStep === s.num, completed: s.completed }"
      :disabled="s.disabled"
      :aria-current="sessionStore.currentStep === s.num ? 'step' : undefined"
      @click="sessionStore.goToStep(s.num)"
    >
      <span class="step-num" aria-hidden="true">{{ s.num }}</span>
      <span class="step-meta">
        <span class="step-title">{{ s.title }}</span>
        <span class="step-sub">{{ s.sub }}</span>
      </span>
    </button>
  </nav>
</template>

<style scoped>
.stepper {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 10px;
  margin-bottom: 20px;
}

.step-pill {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 11px 13px;
  background: var(--bg-elevated);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  color: var(--text-muted);
  cursor: pointer;
  text-align: left;
  font: inherit;
}

.step-pill:hover:not(:disabled) {
  border-color: var(--border-strong);
  background: var(--bg-card);
  color: var(--text);
}

.step-pill:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.step-pill.active {
  background: var(--accent-soft);
  border-color: var(--accent);
  color: var(--text);
}

.step-num {
  width: 24px;
  height: 24px;
  border-radius: 50%;
  border: 1px solid var(--border-strong);
  display: grid;
  place-items: center;
  font-size: 0.78rem;
  font-weight: 700;
  flex-shrink: 0;
}

.step-pill.active .step-num {
  background: #4f46e5;
  border-color: #6366f1;
  color: #fff;
}

.step-pill.completed .step-num {
  background: #059669;
  border-color: #10b981;
  color: #fff;
}

.step-meta {
  min-width: 0;
}

.step-title {
  display: block;
  font-size: 0.84rem;
  font-weight: 600;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.step-sub {
  display: block;
  font-size: 0.74rem;
  color: var(--text-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

@media (max-width: 760px) {
  .stepper {
    grid-template-columns: repeat(2, 1fr);
  }
}
</style>
