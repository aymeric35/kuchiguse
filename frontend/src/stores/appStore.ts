import { defineStore } from "pinia";
import { ref } from "vue";
import { createApiClient, isTauriRuntime } from "../shared/api/client";
import type { ConfigStatusResponse, LangCode } from "../shared/types/api";

export type AppView = "practice" | "dashboard" | "clusters" | "settings";

function loadInitialLang(): LangCode {
  try {
    const stored = localStorage.getItem("kuchiguse_lang");
    return stored === "fr" || stored === "en" ? stored : "en";
  } catch {
    return "en";
  }
}

function loadInitialDemo(): boolean {
  if (!isTauriRuntime()) return true;
  try {
    return localStorage.getItem("kuchiguse_demo") === "true";
  } catch {
    return false;
  }
}

function loadInitialFurigana(): boolean {
  try {
    return localStorage.getItem("kuchiguse_furigana") === "true";
  } catch {
    return false;
  }
}

export const useAppStore = defineStore("app", () => {
  const lang = ref<LangCode>(loadInitialLang());
  const demoMode = ref<boolean>(loadInitialDemo());
  const demoEnvForced = ref<boolean>(!isTauriRuntime());
  const showFurigana = ref<boolean>(loadInitialFurigana());
  const activeView = ref<AppView>("practice");
  const configStatus = ref<ConfigStatusResponse | null>(null);
  const primaryModel = ref<string | null>(null);
  const lastModelUsed = ref<string | null>(null);
  const errorTitle = ref<string>("");
  const errorMessage = ref<string | null>(null);
  const configBannerDismissed = ref<boolean>(false);

  const api = createApiClient({
    isDemo: () => demoMode.value || demoEnvForced.value,
    onModelUsed: (model) => {
      lastModelUsed.value = model;
    },
  });

  function setLang(next: LangCode) {
    lang.value = next;
    document.documentElement.lang = next;
    try {
      localStorage.setItem("kuchiguse_lang", next);
    } catch {
      // ignore storage failure
    }
  }

  function setShowFurigana(enabled: boolean) {
    showFurigana.value = enabled;
    try {
      localStorage.setItem("kuchiguse_furigana", String(enabled));
    } catch {
      // ignore storage failure
    }
  }

  async function setDemoMode(enabled: boolean) {
    if (demoEnvForced.value) return;
    demoMode.value = enabled;
    try {
      localStorage.setItem("kuchiguse_demo", String(enabled));
    } catch {
      // ignore
    }
    configBannerDismissed.value = false;
    await loadConfigStatus();
  }

  function showError(message: string, title = "Error") {
    errorTitle.value = title;
    errorMessage.value = message;
  }

  function clearError() {
    errorMessage.value = null;
    errorTitle.value = "";
  }

  async function loadConfigStatus() {
    try {
      const cfg = await api.getConfigStatus();
      configStatus.value = cfg;
      demoEnvForced.value = cfg.demo_env_forced;
      if (cfg.demo_env_forced) {
        demoMode.value = true;
      }
      primaryModel.value = cfg.gemini.model;
      lastModelUsed.value = cfg.gemini.model;
    } catch {
      // non-blocking
    }
  }

  return {
    lang,
    demoMode,
    demoEnvForced,
    showFurigana,
    activeView,
    configStatus,
    primaryModel,
    lastModelUsed,
    errorTitle,
    errorMessage,
    configBannerDismissed,
    api,
    setLang,
    setShowFurigana,
    setDemoMode,
    showError,
    clearError,
    loadConfigStatus,
  };
});
