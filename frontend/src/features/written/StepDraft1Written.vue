<script setup lang="ts">
import { computed } from "vue";
import { useAppStore } from "../../stores/appStore";
import { useClusterStore } from "../../stores/clusterStore";
import { useSessionStore } from "../../stores/sessionStore";
import { useI18n } from "../../shared/i18n/useI18n";
import type { JapaneseRegister, WrittenFormat } from "../../shared/types/api";

const appStore = useAppStore();
const clusterStore = useClusterStore();
const sessionStore = useSessionStore();
const { msg, clusterTitle, clusterRule } = useI18n();

const formats: WrittenFormat[] = ["quick-message", "mini-journal", "business-email"];
const registers: JapaneseRegister[] = ["casual", "polite", "business"];

const charCount = computed(() => sessionStore.take1Text.trim().length);
const shouldHighlightAnalyze = computed(
  () => charCount.value > 0 && sessionStore.selfAudit.trim().length > 0
);

function loadDemoDraft() {
  if (sessionStore.registerStyle === "business") {
    sessionStore.topic = "Rescheduling today's team meeting";
    sessionStore.take1Text =
      "お疲れ様です。今日の会議について、仕事が増えるらしいので、15分早く始めたいと思います。よろしくお願いします。";
  } else if (sessionStore.registerStyle === "casual") {
    sessionStore.topic = "Quick LINE message about rain";
    sessionStore.take1Text = "おつかれ！今日雨は降ると思いますよ。だから駅で傘を買います。";
  } else {
    sessionStore.topic = "Mini journal about today's weather";
    sessionStore.take1Text =
      "今日は朝から寒かったです。午後から雨は降るらしいと思いました。濡れないために傘を持っていきました。";
  }
  sessionStore.selfAudit = "Not fully sure whether to use 〜そう or 〜らしい, and checking register consistency.";
}
</script>

<template>
  <section class="card" aria-labelledby="step2-written-title">
    <div class="card-header">
      <div>
        <h2 id="step2-written-title">{{ msg.step2WrittenHeading }}</h2>
        <p class="subtitle">{{ msg.step2WrittenDesc }}</p>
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

    <!-- Written Format Selector -->
    <div class="field">
      <span class="group-label">{{ msg.writtenFormatLabel }}</span>
      <div class="format-grid" role="radiogroup" :aria-label="msg.writtenFormatLabel">
        <button
          v-for="fmt in formats"
          :key="fmt"
          type="button"
          role="radio"
          class="format-card"
          :class="{ selected: sessionStore.writtenFormat === fmt }"
          :aria-checked="sessionStore.writtenFormat === fmt"
          @click="sessionStore.setWrittenFormat(fmt)"
        >
          <strong>{{ msg.writtenFormats[fmt].label }}</strong>
          <span class="format-desc">{{ msg.writtenFormats[fmt].desc }}</span>
        </button>
      </div>
    </div>

    <!-- Target Register Selector -->
    <div class="field">
      <span class="group-label">{{ msg.registerLabel }}</span>
      <div class="btn-row" role="radiogroup" :aria-label="msg.registerLabel">
        <button
          v-for="reg in registers"
          :key="reg"
          type="button"
          role="radio"
          class="btn btn-sm"
          :class="{ 'btn-primary': sessionStore.registerStyle === reg }"
          :aria-checked="sessionStore.registerStyle === reg"
          @click="sessionStore.registerStyle = reg"
        >
          {{ msg.registers[reg] }}
        </button>
      </div>
    </div>

    <div class="field">
      <label for="written-topic-input">{{ msg.topicLabel }}</label>
      <input
        id="written-topic-input"
        v-model="sessionStore.topic"
        type="text"
        :placeholder="msg.topicPlaceholder"
      />
    </div>

    <div class="field">
      <div class="rule-head">
        <label for="written-draft1-input" style="margin: 0">{{ msg.draft1Label }}</label>
        <div class="btn-row">
          <button
            v-if="appStore.demoMode"
            type="button"
            class="btn btn-sm btn-ghost"
            @click="loadDemoDraft"
          >
            {{ msg.loadDemoDraftBtn }}
          </button>
          <span class="badge">{{ charCount }} {{ msg.charCountSuffix }}</span>
        </div>
      </div>
      <textarea
        id="written-draft1-input"
        v-model="sessionStore.take1Text"
        class="jp draft-area"
        :placeholder="msg.draft1Placeholder"
      ></textarea>
    </div>

    <div class="field">
      <label for="written-self-audit-input">{{ msg.selfAuditLabel }}</label>
      <textarea
        id="written-self-audit-input"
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
        :disabled="charCount === 0 || sessionStore.busy"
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

.group-label {
  display: block;
  font-size: 0.88rem;
  font-weight: 600;
  margin-bottom: 8px;
}

.format-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 10px;
}

.format-card {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 12px 14px;
  background: var(--bg-elevated);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  color: var(--text);
  font: inherit;
  text-align: left;
  cursor: pointer;
}

.format-card.selected {
  background: var(--accent-soft);
  border-color: var(--accent);
}

.format-desc {
  font-size: 0.78rem;
  color: var(--text-muted);
}

.draft-area {
  min-height: 145px;
}

@media (max-width: 720px) {
  .format-grid {
    grid-template-columns: 1fr;
  }
}
</style>
