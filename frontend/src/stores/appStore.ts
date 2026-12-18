import { defineStore } from "pinia";
import { ref } from "vue";
import { createApiClient, isTauriRuntime } from "../shared/api/client";
import type {
  AppUpdateInfo,
  ConfigStatusResponse,
  LangCode,
  UpdateDownloadProgress,
} from "../shared/types/api";

export type AppView = "practice" | "dashboard" | "clusters" | "settings";
export type UpdateStatus = "idle" | "checking" | "available" | "up-to-date" | "downloading" | "error";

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

  // Desktop auto-updater state
  const appVersion = ref<string>("");
  const updateStatus = ref<UpdateStatus>("idle");
  const availableUpdate = ref<AppUpdateInfo | null>(null);
  const updateProgress = ref<UpdateDownloadProgress | null>(null);
  const updateError = ref<string | null>(null);
  const updateBannerDismissed = ref<boolean>(false);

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

  async function loadAppVersion() {
    try {
      appVersion.value = await api.getAppVersion();
    } catch {
      // non-blocking
    }
  }

  async function checkForUpdates(options?: { silent?: boolean }) {
    const silent = options?.silent ?? false;
    if (updateStatus.value === "checking" || updateStatus.value === "downloading") return;
    updateStatus.value = "checking";
    updateError.value = null;
    try {
      const found = await api.checkForAppUpdate();
      if (found) {
        availableUpdate.value = found;
        updateStatus.value = "available";
        updateBannerDismissed.value = false;
      } else {
        availableUpdate.value = null;
        updateStatus.value = silent ? "idle" : "up-to-date";
      }
    } catch (err) {
      if (silent) {
        updateStatus.value = "idle";
      } else {
        updateStatus.value = "error";
        updateError.value = err instanceof Error ? err.message : String(err);
      }
    }
  }

  async function installAvailableUpdate() {
    if (!availableUpdate.value || updateStatus.value === "downloading") return;
    updateStatus.value = "downloading";
    updateError.value = null;
    updateProgress.value = { downloadedBytes: 0, totalBytes: 0, percent: 0 };
    try {
      await api.installAppUpdate((progress) => {
        updateProgress.value = progress;
      });
    } catch (err) {
      updateStatus.value = "error";
      updateError.value = err instanceof Error ? err.message : String(err);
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
    appVersion,
    updateStatus,
    availableUpdate,
    updateProgress,
    updateError,
    updateBannerDismissed,
    api,
    setLang,
    setShowFurigana,
    setDemoMode,
    showError,
    clearError,
    loadConfigStatus,
    loadAppVersion,
    checkForUpdates,
    installAvailableUpdate,
  };
});
