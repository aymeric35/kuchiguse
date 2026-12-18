<script setup lang="ts">
import { computed } from "vue";
import { useAppStore } from "../stores/appStore";
import { useI18n } from "../shared/i18n/useI18n";

const appStore = useAppStore();
const { msg } = useI18n();

const configIssues = computed(() => {
  const cfg = appStore.configStatus;
  if (!cfg || appStore.demoMode || appStore.configBannerDismissed) return [];
  const list: string[] = [];
  if (!cfg.gemini.configured) {
    const issue = appStore.lang === "en" ? cfg.gemini.issue_en || cfg.gemini.issue : cfg.gemini.issue;
    if (issue) list.push(issue);
  }
  if (!cfg.obsidian.configured) {
    const issues = appStore.lang === "en" ? cfg.obsidian.issues_en : cfg.obsidian.issues;
    list.push(...issues);
  }
  return list;
});
</script>

<template>
  <div>
    <div
      v-if="appStore.availableUpdate && !appStore.updateBannerDismissed"
      class="banner banner-update"
      role="status"
      data-testid="update-available-banner"
    >
      <div class="update-banner-body">
        <div class="banner-title">
          {{ msg.updateAvailableTitle }} v{{ appStore.availableUpdate.version }}
        </div>
        <div
          v-if="appStore.updateStatus === 'downloading' && appStore.updateProgress"
          class="update-progress"
        >
          <div class="update-track" aria-hidden="true">
            <div
              class="update-fill"
              :style="{ width: `${appStore.updateProgress.percent}%` }"
            ></div>
          </div>
          <span class="update-pct">{{ appStore.updateProgress.percent }}%</span>
        </div>
      </div>
      <div class="update-banner-actions">
        <button
          type="button"
          class="btn btn-primary btn-sm"
          :disabled="appStore.updateStatus === 'downloading'"
          data-testid="banner-install-update-btn"
          @click="appStore.installAvailableUpdate()"
        >
          {{
            appStore.updateStatus === "downloading"
              ? msg.updatingProgressBtn
              : msg.updateInstallRestartBtn
          }}
        </button>
        <button
          type="button"
          class="banner-close"
          :aria-label="msg.updateDismissAria"
          :disabled="appStore.updateStatus === 'downloading'"
          @click="appStore.updateBannerDismissed = true"
        >
          &times;
        </button>
      </div>
    </div>

    <div v-if="appStore.demoMode" class="banner banner-info" role="status">
      <span>{{ msg.demoModeActiveHint }}</span>
    </div>

    <div v-if="configIssues.length > 0" class="banner banner-warn" role="status">
      <div>
        <div class="banner-title">{{ msg.configWarnTitle }}</div>
        <ul class="issue-list">
          <li v-for="issue in configIssues" :key="issue">{{ issue }}</li>
        </ul>
      </div>
      <button
        type="button"
        class="banner-close"
        aria-label="Dismiss configuration notice"
        @click="appStore.configBannerDismissed = true"
      >
        &times;
      </button>
    </div>

    <div v-if="appStore.errorMessage" class="banner banner-error" role="alert" aria-live="assertive">
      <div>
        <div class="banner-title">{{ appStore.errorTitle || "Error" }}</div>
        <div>{{ appStore.errorMessage }}</div>
      </div>
      <button
        type="button"
        class="banner-close"
        aria-label="Dismiss error"
        @click="appStore.clearError()"
      >
        &times;
      </button>
    </div>
  </div>
</template>

<style scoped>
.banner {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 16px;
  border-radius: var(--radius-sm);
  margin-bottom: 16px;
  font-size: 0.88rem;
  border: 1px solid transparent;
}

.banner-info {
  background: rgba(16, 185, 129, 0.14);
  border-color: rgba(16, 185, 129, 0.42);
  color: #d1fae5;
}

.banner-update {
  align-items: center;
  background: rgba(99, 102, 241, 0.18);
  border-color: rgba(129, 140, 248, 0.55);
  color: #e0e7ff;
}

.update-banner-body {
  flex: 1;
  min-width: 0;
}

.update-banner-actions {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.update-progress {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 6px;
}

.update-track {
  flex: 1;
  max-width: 240px;
  height: 7px;
  background: rgba(255, 255, 255, 0.14);
  border-radius: 999px;
  overflow: hidden;
}

.update-fill {
  height: 100%;
  background: linear-gradient(90deg, #818cf8, #38bdf8);
}

.update-pct {
  font-family: var(--font-mono);
  font-size: 0.78rem;
}

.banner-warn {
  background: var(--amber-soft);
  border-color: rgba(245, 158, 11, 0.45);
  color: #fef3c7;
}

.banner-error {
  background: var(--red-soft);
  border-color: rgba(239, 68, 68, 0.5);
  color: #fee2e2;
}

.banner-title {
  font-weight: 700;
  margin-bottom: 4px;
}

.issue-list {
  margin: 0;
  padding-left: 18px;
}

.banner-close {
  background: transparent;
  border: none;
  color: inherit;
  font-size: 1.25rem;
  line-height: 1;
  cursor: pointer;
  padding: 0 4px;
}
</style>
