<script setup lang="ts">
import { computed } from "vue";
import { useAppStore, type AppView } from "../stores/appStore";
import { useDashboardStore } from "../stores/dashboardStore";
import { useI18n } from "../shared/i18n/useI18n";

const appStore = useAppStore();
const dashboardStore = useDashboardStore();
const { msg } = useI18n();

const isFallbackModel = computed(
  () =>
    Boolean(appStore.primaryModel && appStore.lastModelUsed && appStore.primaryModel !== appStore.lastModelUsed)
);

async function switchView(view: AppView) {
  appStore.activeView = view;
  if (view === "dashboard") {
    await dashboardStore.fetchSummary();
  }
}

async function toggleDemo() {
  await appStore.setDemoMode(!appStore.demoMode);
  if (appStore.activeView === "dashboard") {
    await dashboardStore.fetchSummary();
  }
}
</script>

<template>
  <header class="topbar">
    <div class="brand">
      <div class="brand-mark" aria-hidden="true">口</div>
      <div>
        <h1>{{ msg.appTitle }}</h1>
        <p>{{ msg.appSubtitle }}</p>
      </div>
    </div>

    <nav class="view-tabs" :aria-label="msg.appTitle">
      <button
        type="button"
        class="tab-btn"
        :class="{ active: appStore.activeView === 'practice' }"
        :aria-current="appStore.activeView === 'practice' ? 'page' : undefined"
        @click="switchView('practice')"
      >
        {{ msg.navPractice }}
      </button>
      <button
        type="button"
        class="tab-btn"
        :class="{ active: appStore.activeView === 'dashboard' }"
        :aria-current="appStore.activeView === 'dashboard' ? 'page' : undefined"
        @click="switchView('dashboard')"
      >
        {{ msg.navDashboard }}
      </button>
      <button
        type="button"
        class="tab-btn"
        :class="{ active: appStore.activeView === 'clusters' }"
        :aria-current="appStore.activeView === 'clusters' ? 'page' : undefined"
        @click="switchView('clusters')"
      >
        {{ msg.navClusters }}
      </button>
      <button
        type="button"
        class="tab-btn"
        :class="{ active: appStore.activeView === 'settings' }"
        :aria-current="appStore.activeView === 'settings' ? 'page' : undefined"
        @click="switchView('settings')"
      >
        {{ msg.navSettings }}
      </button>
    </nav>

    <div class="topbar-right">
      <button
        type="button"
        class="furigana-pill"
        :class="{ active: appStore.showFurigana }"
        :aria-pressed="appStore.showFurigana"
        :title="appStore.showFurigana ? msg.furiganaHintOn : msg.furiganaHintOff"
        data-testid="furigana-toggle-btn"
        @click="appStore.setShowFurigana(!appStore.showFurigana)"
      >
        <span class="jp" aria-hidden="true">ふり</span>
        <span>{{ msg.furiganaLabel }}</span>
      </button>

      <button
        type="button"
        class="demo-pill"
        :class="{ active: appStore.demoMode }"
        :aria-pressed="appStore.demoMode"
        :disabled="appStore.demoEnvForced"
        :title="msg.demoModeActiveHint"
        @click="toggleDemo"
      >
        <span class="demo-dot" :class="{ on: appStore.demoMode }" aria-hidden="true"></span>
        <span>{{ msg.demoModeLabel }}</span>
      </button>

      <div
        v-if="appStore.lastModelUsed"
        class="status-pill"
        :class="{ fallback: isFallbackModel }"
      >
        <span>{{ msg.modelLabel }}</span>
        <strong>{{ isFallbackModel ? `${appStore.lastModelUsed} (fallback)` : appStore.lastModelUsed }}</strong>
      </div>

      <div class="lang-switch" role="group" aria-label="Interface language">
        <button
          type="button"
          class="lang-btn"
          :class="{ active: appStore.lang === 'en' }"
          :aria-pressed="appStore.lang === 'en'"
          @click="appStore.setLang('en')"
        >
          EN
        </button>
        <button
          type="button"
          class="lang-btn"
          :class="{ active: appStore.lang === 'fr' }"
          :aria-pressed="appStore.lang === 'fr'"
          @click="appStore.setLang('fr')"
        >
          FR
        </button>
      </div>
    </div>
  </header>
</template>

<style scoped>
.topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  flex-wrap: wrap;
  margin-bottom: 20px;
}

.brand {
  display: flex;
  align-items: center;
  gap: 12px;
}

.brand-mark {
  width: 40px;
  height: 40px;
  border-radius: 11px;
  background: linear-gradient(135deg, #4f46e5, #0284c7);
  display: grid;
  place-items: center;
  font-family: var(--font-jp);
  font-weight: 700;
  font-size: 1.15rem;
  color: #fff;
}

.brand h1 {
  margin: 0;
  font-size: 1.16rem;
  font-weight: 700;
}

.brand p {
  margin: 0;
  font-size: 0.82rem;
  color: var(--text-muted);
}

.view-tabs {
  display: inline-flex;
  background: var(--bg-elevated);
  border: 1px solid var(--border);
  border-radius: 999px;
  padding: 4px;
  gap: 4px;
}

.tab-btn {
  border: none;
  background: transparent;
  color: var(--text-muted);
  font: inherit;
  font-size: 0.84rem;
  font-weight: 600;
  padding: 6px 14px;
  border-radius: 999px;
  cursor: pointer;
}

.tab-btn:hover {
  color: var(--text);
}

.tab-btn.active {
  background: #4f46e5;
  color: #ffffff;
}

.topbar-right {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.demo-pill,
.furigana-pill,
.status-pill {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  background: var(--bg-card);
  border: 1px solid var(--border-strong);
  border-radius: 999px;
  padding: 6px 12px;
  font-size: 0.8rem;
  color: var(--text-muted);
  font-family: inherit;
}

.demo-pill,
.furigana-pill {
  cursor: pointer;
  font-weight: 600;
}

.furigana-pill.active {
  background: rgba(56, 189, 248, 0.16);
  border-color: rgba(56, 189, 248, 0.6);
  color: #e0f2fe;
}

.demo-pill.active {
  background: rgba(16, 185, 129, 0.16);
  border-color: rgba(16, 185, 129, 0.55);
  color: #d1fae5;
}

.demo-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--text-dim);
}

.demo-dot.on {
  background: #34d399;
}

.status-pill strong {
  color: var(--text);
}

.status-pill.fallback {
  border-color: rgba(245, 158, 11, 0.55);
}

.lang-switch {
  display: inline-flex;
  background: var(--bg-card);
  border: 1px solid var(--border-strong);
  border-radius: 999px;
  padding: 3px;
  gap: 2px;
}

.lang-btn {
  border: none;
  background: transparent;
  color: var(--text-muted);
  font: inherit;
  font-size: 0.76rem;
  font-weight: 700;
  padding: 4px 10px;
  border-radius: 999px;
  cursor: pointer;
}

.lang-btn.active {
  background: #4f46e5;
  color: #ffffff;
}
</style>
