<script setup lang="ts">
import { ref, watch } from "vue";
import { useAppStore } from "../stores/appStore";
import { useI18n } from "../shared/i18n/useI18n";
import { splitKanjiRuby } from "../shared/japanese/ruby";
import type { JapaneseToken } from "../shared/types/api";

const MAX_CACHE_ENTRIES = 500;
const tokenCache = new Map<string, JapaneseToken[]>();

const props = withDefaults(
  defineProps<{
    text: string;
    disableLookup?: boolean;
  }>(),
  {
    disableLookup: false,
  }
);

const appStore = useAppStore();
const { msg } = useI18n();

const tokens = ref<JapaneseToken[]>([]);
const activeIdx = ref<number | null>(null);
let requestSeq = 0;

async function resolveTokens(raw: string) {
  if (!raw || props.disableLookup) {
    tokens.value = [];
    return;
  }

  const cached = tokenCache.get(raw);
  if (cached) {
    tokens.value = cached;
    return;
  }

  const seq = ++requestSeq;
  try {
    const result = await appStore.api.tokenizeJapanese(raw);
    if (seq !== requestSeq) return;
    if (tokenCache.size >= MAX_CACHE_ENTRIES) {
      const oldestKey = tokenCache.keys().next().value;
      if (oldestKey !== undefined) tokenCache.delete(oldestKey);
    }
    tokenCache.set(raw, result);
    tokens.value = result;
  } catch {
    if (seq === requestSeq) {
      tokens.value = [];
    }
  }
}

watch(
  () => [props.text, props.disableLookup] as const,
  ([nextText]) => {
    activeIdx.value = null;
    resolveTokens(nextText);
  },
  { immediate: true }
);

function tokenAriaLabel(tok: JapaneseToken): string {
  if (!tok.reading) return tok.surface;
  if (tok.base_form) {
    const basePart = tok.base_reading ? `${tok.base_form} (${tok.base_reading})` : tok.base_form;
    return `${tok.surface}: ${tok.reading}, ${msg.value.kanjiBaseFormLabel} ${basePart}`;
  }
  return `${tok.surface}: ${tok.reading}`;
}
</script>

<template>
  <span class="jp-text-root" lang="ja">
    <template v-if="tokens.length === 0">{{ text }}</template>
    <template v-else>
      <template v-for="(tok, idx) in tokens" :key="`${idx}-${tok.surface}`">
        <span
          v-if="tok.has_kanji && tok.reading"
          class="jp-kanji-token"
          :class="{ active: activeIdx === idx }"
          tabindex="0"
          data-testid="kanji-token"
          :aria-label="tokenAriaLabel(tok)"
          @mouseenter="activeIdx = idx"
          @mouseleave="activeIdx = null"
          @focus="activeIdx = idx"
          @blur="activeIdx = null"
          @keydown.escape="activeIdx = null"
        >
          <template v-if="appStore.showFurigana">
            <template
              v-for="(seg, segIdx) in splitKanjiRuby(tok.surface, tok.reading)"
              :key="segIdx"
            >
              <ruby v-if="seg.reading" class="jp-ruby">
                {{ seg.text }}<rp>(</rp><rt>{{ seg.reading }}</rt><rp>)</rp>
              </ruby>
              <template v-else>{{ seg.text }}</template>
            </template>
          </template>
          <template v-else>{{ tok.surface }}</template>

          <span
            v-if="activeIdx === idx"
            class="jp-lookup-popover"
            role="tooltip"
            data-testid="kanji-tooltip"
          >
            <span class="jp-lookup-main">
              <span class="jp-lookup-reading">{{ tok.reading }}</span>
            </span>
            <span v-if="tok.base_form" class="jp-lookup-base">
              {{ msg.kanjiBaseFormLabel }} {{ tok.base_form
              }}<template v-if="tok.base_reading"> ({{ tok.base_reading }})</template>
            </span>
          </span>
        </span>
        <template v-else>{{ tok.surface }}</template>
      </template>
    </template>
  </span>
</template>

<style scoped>
.jp-text-root {
  font-family: var(--font-jp);
}

.jp-kanji-token {
  position: relative;
  display: inline-block;
  border-bottom: 1px dotted rgba(148, 163, 184, 0.55);
  border-radius: 3px;
  cursor: help;
  transition: background-color 0.12s ease, border-color 0.12s ease;
}

.jp-kanji-token:hover,
.jp-kanji-token:focus-visible,
.jp-kanji-token.active {
  background-color: rgba(56, 189, 248, 0.18);
  border-bottom-color: #38bdf8;
}

.jp-ruby {
  ruby-position: over;
}

.jp-ruby rt {
  font-size: 0.52em;
  font-weight: 500;
  color: #bae6fd;
  letter-spacing: 0.02em;
}

.jp-lookup-popover {
  position: absolute;
  bottom: calc(100% + 8px);
  left: 50%;
  transform: translateX(-50%);
  z-index: 60;
  pointer-events: none;
  display: inline-flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  white-space: nowrap;
  padding: 6px 11px;
  border-radius: 8px;
  background: #0b1220;
  border: 1px solid #38bdf8;
  box-shadow: 0 10px 26px rgba(0, 0, 0, 0.55);
  color: #f8fafc;
  font-family: var(--font-jp);
  font-size: 0.88rem;
  font-weight: 500;
  line-height: 1.35;
}

.jp-lookup-popover::after {
  content: "";
  position: absolute;
  top: 100%;
  left: 50%;
  transform: translateX(-50%);
  border: 6px solid transparent;
  border-top-color: #38bdf8;
}

.jp-lookup-reading {
  font-size: 0.96rem;
  font-weight: 700;
  color: #e0f2fe;
  letter-spacing: 0.04em;
}

.jp-lookup-base {
  font-size: 0.76rem;
  color: #cbd5e1;
}
</style>
