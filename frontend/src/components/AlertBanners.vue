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
