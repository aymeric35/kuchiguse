<script setup lang="ts">
import { onMounted, ref } from "vue";
import { useAppStore } from "../../stores/appStore";
import { useI18n } from "../../shared/i18n/useI18n";
import type {
  DownloadProgressEvent,
  UserSettings,
  WhisperModelCatalogItem,
} from "../../shared/types/api";

const appStore = useAppStore();
const { msg } = useI18n();

const form = ref<UserSettings>({
  gemini_api_key: "",
  gemini_model: "gemini-4-hydrogen",
  gemini_fallback_models: ["gemini-3-flash-preview", "gemini-3.1-flash-lite", "gemini-3.5-flash-lite"],
  obsidian_vault_dir: "",
  obsidian_audio_dir: "",
  whisper_model_id: "kotoba-whisper-v2.0-q5",
  demo_mode: false,
});
const fallbackText = ref("gemini-3-flash-preview, gemini-3.1-flash-lite, gemini-3.5-flash-lite");
const showApiKey = ref(false);
const saving = ref(false);
const savedNotice = ref(false);

const models = ref<WhisperModelCatalogItem[]>([]);
const downloadingId = ref<string | null>(null);
const downloadProgress = ref<DownloadProgressEvent | null>(null);

async function loadAll() {
  try {
    const [loadedSettings, catalog] = await Promise.all([
      appStore.api.getSettings(),
      appStore.api.listWhisperModels(),
    ]);
    form.value = loadedSettings;
    fallbackText.value = loadedSettings.gemini_fallback_models.join(", ");
    models.value = catalog;
  } catch (err) {
    appStore.showError(err instanceof Error ? err.message : String(err), "Settings");
  }
}

async function onSaveSettings() {
  saving.value = true;
  savedNotice.value = false;
  appStore.clearError();
  try {
    const payload: UserSettings = {
      ...form.value,
      gemini_fallback_models: fallbackText.value
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean),
    };
    await appStore.api.saveSettings(payload);
    await appStore.loadConfigStatus();
    savedNotice.value = true;
  } catch (err) {
    appStore.showError(err instanceof Error ? err.message : String(err), "Settings");
  } finally {
    saving.value = false;
  }
}

async function browseVaultDir() {
  const picked = await appStore.api.pickDirectory(msg.value.settingsVaultDirLabel);
  if (picked) form.value.obsidian_vault_dir = picked;
}

async function browseAudioDir() {
  const picked = await appStore.api.pickDirectory(msg.value.settingsAudioDirLabel);
  if (picked) form.value.obsidian_audio_dir = picked;
}

async function startDownload(modelId: string) {
  downloadingId.value = modelId;
  downloadProgress.value = {
    model_id: modelId,
    downloaded_bytes: 0,
    total_bytes: 0,
    percent: 0,
    done: false,
  };
  appStore.clearError();
  try {
    await appStore.api.downloadWhisperModel(modelId, (ev) => {
      downloadProgress.value = ev;
    });
    form.value.whisper_model_id = modelId;
    await Promise.all([loadAll(), appStore.loadConfigStatus()]);
  } catch (err) {
    appStore.showError(err instanceof Error ? err.message : String(err), "Whisper Download");
  } finally {
    downloadingId.value = null;
  }
}

async function removeModel(modelId: string) {
  appStore.clearError();
  try {
    await appStore.api.deleteWhisperModel(modelId);
    await Promise.all([loadAll(), appStore.loadConfigStatus()]);
  } catch (err) {
    appStore.showError(err instanceof Error ? err.message : String(err), "Whisper Model");
  }
}

onMounted(() => {
  void loadAll();
  if (!appStore.appVersion) {
    void appStore.loadAppVersion();
  }
});
</script>

<template>
  <section class="card" aria-labelledby="settings-title">
    <div class="card-header">
      <div>
        <h2 id="settings-title">{{ msg.settingsHeading }}</h2>
        <p class="subtitle">{{ msg.settingsDesc }}</p>
      </div>
      <span class="badge" :class="appStore.api.isNativeDesktop ? 'badge-green' : 'badge-cyan'">
        {{ appStore.api.isNativeDesktop ? msg.runtimeNativeBadge : msg.runtimeWebDemoBadge }}
      </span>
    </div>

    <form class="settings-form" @submit.prevent="onSaveSettings">
      <!-- Section 1: Gemini AI -->
      <div class="settings-block">
        <h3>{{ msg.settingsGeminiTitle }}</h3>

        <div class="field">
          <label for="st-api-key">{{ msg.settingsApiKeyLabel }}</label>
          <div class="input-with-btn">
            <input
              id="st-api-key"
              v-model="form.gemini_api_key"
              :type="showApiKey ? 'text' : 'password'"
              placeholder="AIza..."
              autocomplete="off"
            />
            <button type="button" class="btn btn-sm" @click="showApiKey = !showApiKey">
              {{ showApiKey ? msg.hideBtn : msg.showBtn }}
            </button>
          </div>
          <p class="field-hint">{{ msg.settingsApiKeyHint }}</p>
        </div>

        <div class="row-2">
          <div class="field">
            <label for="st-model">{{ msg.settingsPrimaryModelLabel }}</label>
            <input id="st-model" v-model="form.gemini_model" type="text" />
          </div>
          <div class="field">
            <label for="st-fallbacks">{{ msg.settingsFallbacksLabel }}</label>
            <input id="st-fallbacks" v-model="fallbackText" type="text" />
          </div>
        </div>
      </div>

      <!-- Section 2: Local Japanese Whisper (whisper.cpp / GGML) -->
      <div class="settings-block">
        <h3>{{ msg.settingsWhisperTitle }}</h3>
        <p class="subtitle" style="margin-bottom: 12px">{{ msg.settingsWhisperDesc }}</p>

        <div class="model-list">
          <div
            v-for="item in models"
            :key="item.id"
            class="model-card"
            :class="{ selected: form.whisper_model_id === item.id }"
          >
            <div class="model-top">
              <label class="model-radio">
                <input
                  v-model="form.whisper_model_id"
                  type="radio"
                  name="whisper_model_id"
                  :value="item.id"
                />
                <span>
                  <strong>{{ item.label }}</strong>
                  <span class="model-file">{{ item.filename }}</span>
                </span>
              </label>
              <span class="badge" :class="item.downloaded ? 'badge-green' : 'badge-amber'">
                {{ item.downloaded ? msg.modelReadyBadge : msg.modelMissingBadge }}
              </span>
            </div>

            <div
              v-if="downloadingId === item.id && downloadProgress"
              class="dl-progress"
              role="progressbar"
              :aria-valuenow="downloadProgress.percent"
              aria-valuemin="0"
              aria-valuemax="100"
            >
              <div class="dl-track">
                <div class="dl-fill" :style="{ width: `${downloadProgress.percent}%` }"></div>
              </div>
              <span class="dl-label">{{ downloadProgress.percent }}%</span>
            </div>

            <div class="btn-row" style="margin-top: 10px">
              <button
                v-if="!item.downloaded"
                type="button"
                class="btn btn-sm btn-primary"
                :disabled="downloadingId !== null"
                data-testid="download-whisper-btn"
                @click="startDownload(item.id)"
              >
                <span v-if="downloadingId === item.id" class="spinner" aria-hidden="true"></span>
                <span>{{ downloadingId === item.id ? msg.downloadingBtn : msg.downloadModelBtn }}</span>
              </button>
              <button
                v-else
                type="button"
                class="btn btn-sm btn-ghost"
                :disabled="downloadingId !== null"
                @click="removeModel(item.id)"
              >
                {{ msg.deleteModelBtn }}
              </button>
            </div>
          </div>
        </div>
      </div>

      <!-- Section 3: Obsidian Folders -->
      <div class="settings-block">
        <h3>{{ msg.settingsObsidianTitle }}</h3>

        <div class="field">
          <label for="st-vault-dir">{{ msg.settingsVaultDirLabel }}</label>
          <div class="input-with-btn">
            <input
              id="st-vault-dir"
              v-model="form.obsidian_vault_dir"
              type="text"
              placeholder="/path/to/Obsidian/Output_Sessions"
            />
            <button type="button" class="btn btn-sm" @click="browseVaultDir">
              {{ msg.browseBtn }}
            </button>
          </div>
        </div>

        <div class="field">
          <label for="st-audio-dir">{{ msg.settingsAudioDirLabel }}</label>
          <div class="input-with-btn">
            <input
              id="st-audio-dir"
              v-model="form.obsidian_audio_dir"
              type="text"
              placeholder="/path/to/Obsidian/Attachments"
            />
            <button type="button" class="btn btn-sm" @click="browseAudioDir">
              {{ msg.browseBtn }}
            </button>
          </div>
        </div>
      </div>

      <div class="btn-row" style="justify-content: space-between; align-items: center">
        <span v-if="savedNotice" class="badge badge-green" role="status" data-testid="settings-saved-badge">
          {{ msg.settingsSavedMsg }}
        </span>
        <span v-else></span>
        <button type="submit" class="btn btn-success btn-lg" :disabled="saving" data-testid="save-settings-btn">
          {{ msg.saveSettingsBtn }}
        </button>
      </div>
    </form>

    <!-- Section 4: Desktop Auto-Updates -->
    <div class="settings-block" style="margin-top: 18px; margin-bottom: 0">
      <div class="update-head">
        <div>
          <h3>{{ msg.settingsUpdatesTitle }}</h3>
          <p class="subtitle">{{ msg.settingsUpdatesDesc }}</p>
        </div>
        <span class="badge" data-testid="app-version-badge">
          {{ msg.currentVersionLabel }}: v{{ appStore.appVersion || "3.2.0" }}
        </span>
      </div>

      <div class="btn-row" style="margin-top: 12px; align-items: center">
        <button
          type="button"
          class="btn btn-sm"
          :disabled="
            appStore.updateStatus === 'checking' || appStore.updateStatus === 'downloading'
          "
          data-testid="check-updates-btn"
          @click="appStore.checkForUpdates({ silent: false })"
        >
          {{
            appStore.updateStatus === "checking"
              ? msg.checkingUpdatesBtn
              : msg.checkUpdatesBtn
          }}
        </button>

        <button
          v-if="appStore.availableUpdate"
          type="button"
          class="btn btn-primary btn-sm"
          :disabled="appStore.updateStatus === 'downloading'"
          data-testid="settings-install-update-btn"
          @click="appStore.installAvailableUpdate()"
        >
          {{
            appStore.updateStatus === "downloading"
              ? msg.updatingProgressBtn
              : `${msg.updateInstallRestartBtn} (v${appStore.availableUpdate.version})`
          }}
        </button>

        <span
          v-if="appStore.updateStatus === 'up-to-date'"
          class="badge badge-green"
          role="status"
          data-testid="updates-up-to-date-badge"
        >
          {{ msg.upToDateBadge }}
        </span>

        <span
          v-else-if="appStore.availableUpdate"
          class="badge badge-accent"
          role="status"
          data-testid="updates-available-badge"
        >
          {{ msg.updateAvailableTitle }} v{{ appStore.availableUpdate.version }}
        </span>
      </div>

      <div
        v-if="appStore.updateStatus === 'downloading' && appStore.updateProgress"
        class="dl-progress"
      >
        <div class="dl-track" aria-hidden="true">
          <div class="dl-fill" :style="{ width: `${appStore.updateProgress.percent}%` }"></div>
        </div>
        <span class="dl-label">{{ appStore.updateProgress.percent }}%</span>
      </div>

      <p v-if="appStore.updateError" class="update-error" role="alert">
        {{ appStore.updateError }}
      </p>

      <p class="field-hint" style="margin-bottom: 0">{{ msg.updateDemoOnlyNote }}</p>
    </div>
  </section>
</template>

<style scoped>
.settings-block {
  background: var(--bg-elevated);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  padding: 16px;
  margin-bottom: 16px;
}

.row-2 {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.input-with-btn {
  display: flex;
  gap: 8px;
}

.input-with-btn input {
  flex: 1;
}

.model-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.model-card {
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  padding: 14px;
}

.model-card.selected {
  border-color: var(--accent);
}

.model-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 10px;
  flex-wrap: wrap;
}

.model-radio {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  cursor: pointer;
}

.model-radio input {
  margin-top: 4px;
}

.model-file {
  display: block;
  font-family: var(--font-mono);
  font-size: 0.78rem;
  color: var(--text-muted);
}

.dl-progress {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 10px;
}

.dl-track {
  flex: 1;
  height: 8px;
  background: rgba(255, 255, 255, 0.1);
  border-radius: 999px;
  overflow: hidden;
}

.dl-fill {
  height: 100%;
  background: linear-gradient(90deg, #6366f1, #38bdf8);
}

.dl-label {
  font-family: var(--font-mono);
  font-size: 0.82rem;
}

.update-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 10px;
  flex-wrap: wrap;
}

.update-error {
  margin: 10px 0 0;
  font-size: 0.84rem;
  color: #fecaca;
}

@media (max-width: 680px) {
  .row-2 {
    grid-template-columns: 1fr;
  }
}
</style>
