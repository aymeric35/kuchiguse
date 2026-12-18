import { getVersion } from "@tauri-apps/api/app";
import { invoke } from "@tauri-apps/api/core";
import { listen, type UnlistenFn } from "@tauri-apps/api/event";
import { open as openDialog } from "@tauri-apps/plugin-dialog";
import { relaunch } from "@tauri-apps/plugin-process";
import { check as checkUpdater, type Update } from "@tauri-apps/plugin-updater";
import type {
  AppUpdateInfo,
  Cluster,
  ClusterUpsertPayload,
  ConfigStatusResponse,
  DashboardMissionItem,
  DashboardSummary,
  DownloadProgressEvent,
  DrillGenerateResponse,
  FeedbackResponse,
  JapaneseRegister,
  JapaneseToken,
  LangCode,
  PracticeMode,
  SessionSaveResponse,
  TranscribeResponse,
  UpdateDownloadProgress,
  UserSettings,
  WhisperModelCatalogItem,
  WrittenFormat,
} from "../types/api";

export interface ApiClientContext {
  isDemo: () => boolean;
  onModelUsed: (modelName: string) => void;
}

export function isTauriRuntime(): boolean {
  return typeof window !== "undefined" && "__TAURI_INTERNALS__" in window;
}

export interface KuchiguseApi {
  readonly isNativeDesktop: boolean;
  getSettings(): Promise<UserSettings>;
  saveSettings(settings: UserSettings): Promise<UserSettings>;
  pickDirectory(title?: string): Promise<string | null>;
  listWhisperModels(): Promise<WhisperModelCatalogItem[]>;
  downloadWhisperModel(
    modelId: string,
    onProgress: (ev: DownloadProgressEvent) => void
  ): Promise<string>;
  deleteWhisperModel(modelId: string): Promise<void>;
  getConfigStatus(): Promise<ConfigStatusResponse>;
  listClusters(): Promise<Cluster[]>;
  createCluster(payload: ClusterUpsertPayload): Promise<Cluster>;
  updateCluster(clusterId: string, payload: ClusterUpsertPayload): Promise<Cluster>;
  deleteCluster(clusterId: string): Promise<void>;
  generateDrill(clusterId: string, mode: PracticeMode, lang: LangCode): Promise<DrillGenerateResponse>;
  transcribePcm(samples: number[], take: 1 | 2): Promise<TranscribeResponse>;
  generateOralFeedback(payload: {
    cluster_id: string;
    topic: string;
    transcript_take1: string;
    self_audit: string;
    lang: LangCode;
  }): Promise<FeedbackResponse>;
  generateWrittenFeedback(payload: {
    cluster_id: string;
    topic: string;
    draft_take1: string;
    self_audit: string;
    written_format: WrittenFormat;
    register_style: JapaneseRegister;
    lang: LangCode;
  }): Promise<FeedbackResponse>;
  saveSession(payload: {
    cluster_id: string;
    mode: PracticeMode;
    written_format: WrittenFormat | null;
    register_style: JapaneseRegister | null;
    topic: string;
    temp_audio_id_take1: string | null;
    transcript_take1: string;
    self_audit: string;
    feedback: FeedbackResponse;
    temp_audio_id_take2: string | null;
    transcript_take2: string | null;
    mission_24h: string;
    lang: LangCode;
  }): Promise<SessionSaveResponse>;
  getDashboardSummary(): Promise<DashboardSummary>;
  toggleMission(entryId: string, done: boolean): Promise<{ id: string; mission_done: boolean }>;
  tokenizeJapanese(text: string): Promise<JapaneseToken[]>;
  getAppVersion(): Promise<string>;
  checkForAppUpdate(): Promise<AppUpdateInfo | null>;
  installAppUpdate(onProgress: (ev: UpdateDownloadProgress) => void): Promise<void>;
}

/** Native Tauri v2 IPC client calling Rust commands directly. */
class TauriApiClient implements KuchiguseApi {
  readonly isNativeDesktop = true;
  private ctx: ApiClientContext;
  private pendingUpdate: Update | null = null;

  constructor(ctx: ApiClientContext) {
    this.ctx = ctx;
  }

  getSettings(): Promise<UserSettings> {
    return invoke<UserSettings>("get_settings");
  }

  saveSettings(settings: UserSettings): Promise<UserSettings> {
    return invoke<UserSettings>("save_settings", { settings });
  }

  async pickDirectory(title = "Select Folder"): Promise<string | null> {
    const selected = await openDialog({ directory: true, multiple: false, title });
    return typeof selected === "string" ? selected : null;
  }

  listWhisperModels(): Promise<WhisperModelCatalogItem[]> {
    return invoke<WhisperModelCatalogItem[]>("list_whisper_models");
  }

  async downloadWhisperModel(
    modelId: string,
    onProgress: (ev: DownloadProgressEvent) => void
  ): Promise<string> {
    let unlisten: UnlistenFn | null = null;
    try {
      unlisten = await listen<DownloadProgressEvent>("whisper-download-progress", (event) => {
        if (event.payload.model_id === modelId) {
          onProgress(event.payload);
        }
      });
      return await invoke<string>("download_whisper_model", { modelId });
    } finally {
      if (unlisten) unlisten();
    }
  }

  deleteWhisperModel(modelId: string): Promise<void> {
    return invoke<void>("delete_whisper_model", { modelId });
  }

  getConfigStatus(): Promise<ConfigStatusResponse> {
    return invoke<ConfigStatusResponse>("get_config_status", {
      demoMode: this.ctx.isDemo(),
    });
  }

  listClusters(): Promise<Cluster[]> {
    return invoke<Cluster[]>("list_clusters");
  }

  createCluster(payload: ClusterUpsertPayload): Promise<Cluster> {
    return invoke<Cluster>("create_cluster", { payload });
  }

  updateCluster(clusterId: string, payload: ClusterUpsertPayload): Promise<Cluster> {
    return invoke<Cluster>("update_cluster", { clusterId, payload });
  }

  deleteCluster(clusterId: string): Promise<void> {
    return invoke<void>("delete_cluster", { clusterId });
  }

  async generateDrill(
    clusterId: string,
    mode: PracticeMode,
    lang: LangCode
  ): Promise<DrillGenerateResponse> {
    const res = await invoke<DrillGenerateResponse>("generate_drill", {
      payload: {
        cluster_id: clusterId,
        mode,
        lang,
        demo_mode: this.ctx.isDemo(),
      },
    });
    if (res.model_used) this.ctx.onModelUsed(res.model_used);
    return res;
  }

  transcribePcm(samples: number[], take: 1 | 2): Promise<TranscribeResponse> {
    return invoke<TranscribeResponse>("transcribe_pcm", {
      payload: {
        samples,
        take,
        demo_mode: this.ctx.isDemo(),
      },
    });
  }

  async generateOralFeedback(payload: {
    cluster_id: string;
    topic: string;
    transcript_take1: string;
    self_audit: string;
    lang: LangCode;
  }): Promise<FeedbackResponse> {
    const res = await invoke<FeedbackResponse>("generate_oral_feedback", {
      payload: { ...payload, demo_mode: this.ctx.isDemo() },
    });
    if (res.model_used) this.ctx.onModelUsed(res.model_used);
    return res;
  }

  async generateWrittenFeedback(payload: {
    cluster_id: string;
    topic: string;
    draft_take1: string;
    self_audit: string;
    written_format: WrittenFormat;
    register_style: JapaneseRegister;
    lang: LangCode;
  }): Promise<FeedbackResponse> {
    const res = await invoke<FeedbackResponse>("generate_written_feedback", {
      payload: { ...payload, demo_mode: this.ctx.isDemo() },
    });
    if (res.model_used) this.ctx.onModelUsed(res.model_used);
    return res;
  }

  saveSession(payload: {
    cluster_id: string;
    mode: PracticeMode;
    written_format: WrittenFormat | null;
    register_style: JapaneseRegister | null;
    topic: string;
    temp_audio_id_take1: string | null;
    transcript_take1: string;
    self_audit: string;
    feedback: FeedbackResponse;
    temp_audio_id_take2: string | null;
    transcript_take2: string | null;
    mission_24h: string;
    lang: LangCode;
  }): Promise<SessionSaveResponse> {
    return invoke<SessionSaveResponse>("save_session", {
      payload: { ...payload, demo_mode: this.ctx.isDemo() },
    });
  }

  getDashboardSummary(): Promise<DashboardSummary> {
    return invoke<DashboardSummary>("get_dashboard_summary", {
      demoMode: this.ctx.isDemo(),
    });
  }

  toggleMission(entryId: string, done: boolean): Promise<{ id: string; mission_done: boolean }> {
    return invoke<{ id: string; mission_done: boolean }>("toggle_mission", {
      entryId,
      done,
      demoMode: this.ctx.isDemo(),
    });
  }

  tokenizeJapanese(text: string): Promise<JapaneseToken[]> {
    return invoke<JapaneseToken[]>("tokenize_japanese", { text });
  }

  getAppVersion(): Promise<string> {
    return getVersion();
  }

  async checkForAppUpdate(): Promise<AppUpdateInfo | null> {
    if (this.pendingUpdate) {
      await this.pendingUpdate.close().catch(() => {});
      this.pendingUpdate = null;
    }
    const update = await checkUpdater();
    if (!update) return null;
    this.pendingUpdate = update;
    return {
      currentVersion: update.currentVersion,
      version: update.version,
      date: update.date,
      body: update.body,
    };
  }

  async installAppUpdate(onProgress: (ev: UpdateDownloadProgress) => void): Promise<void> {
    const update = this.pendingUpdate ?? (await checkUpdater());
    if (!update) return;
    this.pendingUpdate = update;

    let downloadedBytes = 0;
    let totalBytes = 0;

    await update.downloadAndInstall((event) => {
      if (event.event === "Started") {
        totalBytes = event.data.contentLength ?? 0;
        onProgress({ downloadedBytes: 0, totalBytes, percent: 0 });
      } else if (event.event === "Progress") {
        downloadedBytes += event.data.chunkLength;
        const percent =
          totalBytes > 0 ? Math.min(99, Math.round((downloadedBytes / totalBytes) * 100)) : 0;
        onProgress({ downloadedBytes, totalBytes, percent });
      } else if (event.event === "Finished") {
        onProgress({ downloadedBytes: totalBytes || downloadedBytes, totalBytes, percent: 100 });
      }
    });

    this.pendingUpdate = null;
    await relaunch();
  }
}

/** Deterministic in-browser Demo Client for web preview, Vitest, and Playwright E2E + axe-core CI. */
class BrowserDemoApiClient implements KuchiguseApi {
  readonly isNativeDesktop = false;
  private ctx: ApiClientContext;

  private settings: UserSettings = {
    gemini_api_key: "",
    gemini_model: "gemini-4-hydrogen",
    gemini_fallback_models: ["gemini-3-flash-preview", "gemini-3.1-flash-lite", "gemini-3.5-flash-lite"],
    obsidian_vault_dir: "",
    obsidian_audio_dir: "",
    whisper_model_id: "kotoba-whisper-v2.0-q5",
    demo_mode: true,
  };

  private models: WhisperModelCatalogItem[] = [
    {
      id: "kotoba-whisper-v2.0-q5",
      label: "Kotoba Whisper v2.0 Q5_0 (Recommended — Fast & Compact, ~530 MB)",
      filename: "ggml-kotoba-whisper-v2.0-q5_0.bin",
      url: "https://huggingface.co/kotoba-tech/kotoba-whisper-v2.0-ggml/resolve/main/ggml-kotoba-whisper-v2.0-q5_0.bin",
      approx_size_mb: 530,
      downloaded: true,
      local_path: "[DEMO]/models/ggml-kotoba-whisper-v2.0-q5_0.bin",
    },
    {
      id: "kotoba-whisper-v2.0",
      label: "Kotoba Whisper v2.0 Full FP16 (Highest Accuracy, ~1.5 GB)",
      filename: "ggml-kotoba-whisper-v2.0.bin",
      url: "https://huggingface.co/kotoba-tech/kotoba-whisper-v2.0-ggml/resolve/main/ggml-kotoba-whisper-v2.0.bin",
      approx_size_mb: 1510,
      downloaded: false,
      local_path: null,
    },
  ];

  private clusters: Cluster[] = [
    {
      id: "supposition-ouidire",
      title: "Supposition & ouï-dire",
      level: "N4/N3",
      forms: ["〜そう", "〜みたい", "〜らしい", "〜ようだ"],
      decision_rule:
        "Apparence directe (そう) / constat familier (みたい) / ouï-dire (らしい) / déduction posée (ようだ)",
      sessions_count: 0,
      last_practiced: null,
    },
    {
      id: "but-changement",
      title: "But, effort & changement",
      level: "N4/N3",
      forms: ["〜ために", "〜ように", "〜ようになる", "〜ようにする"],
      decision_rule:
        "But volontaire contrôlable (ために) / but non-volontaire ou état visé (ように) / changement acquis (ようになる) / effort volontaire (ようにする)",
      sessions_count: 0,
      last_practiced: null,
    },
    {
      id: "cause-consequence",
      title: "Cause, raison & conséquence",
      level: "N4/N3",
      forms: ["〜から", "〜ので", "〜せいで", "〜おかげで"],
      decision_rule:
        "Raison directe (から) / raison objective (ので) / cause négative (せいで) / grâce à (おかげで)",
      sessions_count: 0,
      last_practiced: null,
    },
    {
      id: "donner-recevoir",
      title: "Donner, recevoir & services",
      level: "N4/N3",
      forms: ["〜てあげる", "〜てくれる", "〜てもらう", "〜ていただく"],
      decision_rule:
        "Pour qqn (てあげる) / pour moi (てくれる) / recevoir un service (てもらう) / poli-humble (ていただく)",
      sessions_count: 0,
      last_practiced: null,
    },
    {
      id: "condition-hypothese",
      title: "Condition & hypothèse",
      level: "N4/N3",
      forms: ["〜たら", "〜ば", "〜と", "〜なら"],
      decision_rule:
        "Polyvalent / après coup (たら) / condition générale (ば) / automatique (と) / rebondir sur un propos (なら)",
      sessions_count: 0,
      last_practiced: null,
    },
  ];

  private missions: DashboardMissionItem[] = [
    {
      id: "demo-001",
      date: "2026-12-13",
      mode: "oral",
      cluster_id: "supposition-ouidire",
      cluster_title: "Supposition & ouï-dire",
      mission_24h: "もうすぐ雨が降りそうだから傘を持っていく",
      mission_done: true,
    },
    {
      id: "demo-002",
      date: "2026-12-14",
      mode: "written",
      cluster_id: "but-changement",
      cluster_title: "But, effort & changement",
      mission_24h: "遅れないように早めに準備しておきます",
      mission_done: false,
    },
    {
      id: "demo-003",
      date: "2026-12-15",
      mode: "oral",
      cluster_id: "cause-consequence",
      cluster_title: "Cause, raison & conséquence",
      mission_24h: "電車の遅延のせいで少し遅れそうです",
      mission_done: false,
    },
  ];

  constructor(ctx: ApiClientContext) {
    this.ctx = ctx;
  }

  async getSettings(): Promise<UserSettings> {
    return { ...this.settings };
  }

  async saveSettings(settings: UserSettings): Promise<UserSettings> {
    this.settings = { ...settings };
    return { ...this.settings };
  }

  async pickDirectory(): Promise<string | null> {
    return "/demo/Obsidian/Output_Sessions";
  }

  async listWhisperModels(): Promise<WhisperModelCatalogItem[]> {
    return this.models.map((m) => ({ ...m }));
  }

  async downloadWhisperModel(
    modelId: string,
    onProgress: (ev: DownloadProgressEvent) => void
  ): Promise<string> {
    onProgress({ model_id: modelId, downloaded_bytes: 50, total_bytes: 100, percent: 50, done: false });
    onProgress({ model_id: modelId, downloaded_bytes: 100, total_bytes: 100, percent: 100, done: true });
    const found = this.models.find((m) => m.id === modelId);
    if (found) {
      found.downloaded = true;
      found.local_path = `[DEMO]/models/${found.filename}`;
    }
    return `[DEMO]/models/${modelId}.bin`;
  }

  async deleteWhisperModel(modelId: string): Promise<void> {
    const found = this.models.find((m) => m.id === modelId);
    if (found) {
      found.downloaded = false;
      found.local_path = null;
    }
  }

  async getConfigStatus(): Promise<ConfigStatusResponse> {
    return {
      demo_mode: true,
      demo_env_forced: true,
      gemini: {
        configured: true,
        model: "demo-offline-coach",
        fallback_models: [],
        issue: null,
        issue_en: null,
      },
      obsidian: {
        configured: true,
        issues: [],
        issues_en: [],
        ffmpeg_available: false,
      },
      whisper: {
        model: "kotoba-whisper-v2.0-q5",
        loaded: false,
        model_downloaded: true,
        model_path: "[DEMO]/models/ggml-kotoba-whisper-v2.0-q5_0.bin",
      },
    };
  }

  async listClusters(): Promise<Cluster[]> {
    return [...this.clusters].sort((a, b) => a.sessions_count - b.sessions_count);
  }

  async createCluster(payload: ClusterUpsertPayload): Promise<Cluster> {
    const created: Cluster = { ...payload, sessions_count: 0, last_practiced: null };
    this.clusters.push(created);
    return created;
  }

  async updateCluster(clusterId: string, payload: ClusterUpsertPayload): Promise<Cluster> {
    const idx = this.clusters.findIndex((c) => c.id === clusterId);
    if (idx < 0) throw new Error(`Cluster not found: ${clusterId}`);
    const updated: Cluster = { ...this.clusters[idx], ...payload };
    this.clusters[idx] = updated;
    return updated;
  }

  async deleteCluster(clusterId: string): Promise<void> {
    this.clusters = this.clusters.filter((c) => c.id !== clusterId);
  }

  async generateDrill(
    clusterId: string,
    _mode: PracticeMode,
    lang: LangCode
  ): Promise<DrillGenerateResponse> {
    this.ctx.onModelUsed("demo-offline-coach");
    const cluster = this.clusters.find((c) => c.id === clusterId) ?? this.clusters[0];
    const f0 = cluster.forms[0] ?? "〜そう";
    const cards = Array.from({ length: 6 }, (_, i) => ({
      context_fr:
        lang === "fr"
          ? `Scénario #${i + 1} : tu observes directement le ciel qui s'assombrit avant de sortir.`
          : `Scenario #${i + 1}: you look up at dark gray clouds right before stepping outside.`,
      target_form: cluster.forms[i % cluster.forms.length] ?? f0,
      natural_jp: "うわ、もうすぐ雨が降りそうだね。傘を持っていこう。",
      explanation_fr:
        lang === "fr"
          ? `Observation directe : ${f0} convient parfaitement ici.`
          : `Direct visual impression: ${f0} fits naturally here.`,
    }));
    return { cluster_id: cluster.id, model_used: "demo-offline-coach", cards };
  }

  async transcribePcm(_samples: number[], take: 1 | 2): Promise<TranscribeResponse> {
    return {
      transcript:
        take === 2
          ? "夕方になって空が急に暗くなって、もうすぐ雨が降りそうだったから、濡れないように急いで駅まで歩いたよ。"
          : "今日夕方、空が暗くなって雨が降るらしいと思います。だから早く家に帰るために走りました。",
      temp_audio_id: `demo_${take}`,
    };
  }

  async generateOralFeedback(payload: {
    cluster_id: string;
    topic: string;
    transcript_take1: string;
    self_audit: string;
    lang: LangCode;
  }): Promise<FeedbackResponse> {
    this.ctx.onModelUsed("demo-offline-coach");
    return {
      structure_errors: [
        {
          original: "雨が降るらしいと思います",
          corrected: "もうすぐ雨が降りそうだなと思う",
          reason:
            payload.lang === "fr"
              ? "Observation directe du ciel : utilise 〜そう."
              : "Direct visual cue: use 〜そう instead of hearsay.",
        },
      ],
      native_version:
        "夕方になったら空が急に暗くなって、もうすぐ雨が降りそうだったんだよね。濡れないように急いで駅まで歩いたよ。",
      missed_opportunities: [
        payload.lang === "fr"
          ? "Place 〜そう dès le début pour décrire ce que tu vois."
          : "Drop 〜そう right at the start to react to what you directly observed.",
      ],
      take2_keywords: ["空が急に暗くなって", "雨が降りそうだった", "濡れないように", "急いで駅まで"],
      error_categories: ["choix-nuance", "calque-fr", "particules"],
      suggested_mission: "もうすぐ雨が降りそうだから傘を持っていく",
      register_notes: null,
      model_used: "demo-offline-coach",
    };
  }

  async generateWrittenFeedback(payload: {
    cluster_id: string;
    topic: string;
    draft_take1: string;
    self_audit: string;
    written_format: WrittenFormat;
    register_style: JapaneseRegister;
    lang: LangCode;
  }): Promise<FeedbackResponse> {
    this.ctx.onModelUsed("demo-offline-coach");
    return {
      structure_errors: [
        {
          original: "会議について",
          corrected: "本日の打ち合わせの件ですが",
          reason:
            payload.lang === "fr"
              ? "Formule d'ouverture plus naturelle en contexte pro."
              : "More natural workplace opening phrase.",
        },
      ],
      native_version:
        "お疲れ様です。本日の打ち合わせの件ですが、想定より作業が増えそうなため、念のため15分ほど早めに開始できればと思います。",
      missed_opportunities: ["Use 〜そうなため to connect a direct forecast cleanly."],
      take2_keywords: ["本日の打ち合わせ", "作業が増えそうなため", "早めに開始できれば", "ご確認のほど"],
      error_categories: ["registre", "choix-nuance", "particules"],
      suggested_mission: "想定より時間がかかりそうなため、早めに共有いたします",
      register_notes:
        payload.lang === "fr"
          ? `Registre (${payload.register_style}) cohérent : évite de mélanger だ et です.`
          : `Target register (${payload.register_style}): keep polite verb endings consistent.`,
      model_used: "demo-offline-coach",
    };
  }

  async saveSession(payload: {
    cluster_id: string;
    mode: PracticeMode;
    written_format: WrittenFormat | null;
    register_style: JapaneseRegister | null;
    topic: string;
    temp_audio_id_take1: string | null;
    transcript_take1: string;
    self_audit: string;
    feedback: FeedbackResponse;
    temp_audio_id_take2: string | null;
    transcript_take2: string | null;
    mission_24h: string;
    lang: LangCode;
  }): Promise<SessionSaveResponse> {
    const cluster = this.clusters.find((c) => c.id === payload.cluster_id) ?? this.clusters[0];
    const updated: Cluster = {
      ...cluster,
      sessions_count: cluster.sessions_count + 1,
      last_practiced: "2026-12-15",
    };
    const filename = `2026-12-15_170000_${cluster.id}_${payload.mode}.md`;
    this.missions.unshift({
      id: `demo-${Date.now()}`,
      date: "2026-12-15",
      mode: payload.mode,
      cluster_id: cluster.id,
      cluster_title: cluster.title,
      mission_24h: payload.mission_24h || payload.feedback.suggested_mission,
      mission_done: false,
    });
    return {
      note_path: `[DEMO VAULT]/${filename}`,
      note_filename: filename,
      audio_files: payload.mode === "oral" ? [`2026-12-15_${cluster.id}_prise1.wav`] : [],
      ffmpeg_used: false,
      markdown_preview: `---\ndate: 2026-12-15\ntype: jp-output-session\nmode: ${payload.mode}\ncluster: ${cluster.id}\n---\n\n- [ ] Use « ${payload.mission_24h} » in a real conversation\n`,
      demo_mode: true,
      updated_cluster: updated,
    };
  }

  async getDashboardSummary(): Promise<DashboardSummary> {
    const completed = this.missions.filter((m) => m.mission_done).length;
    return {
      total_sessions: this.missions.length,
      oral_sessions: this.missions.filter((m) => m.mode === "oral").length,
      written_sessions: this.missions.filter((m) => m.mode === "written").length,
      take2_completion_rate: 67,
      unique_practice_days: 3,
      last_session_date: "2026-12-15",
      error_breakdown: [
        { category: "particules", count: 3 },
        { category: "choix-nuance", count: 2 },
        { category: "registre", count: 1 },
      ],
      missions: [...this.missions],
      missions_completed: completed,
      missions_total: this.missions.length,
      clusters_practiced: 3,
      clusters_total: this.clusters.length,
    };
  }

  async toggleMission(entryId: string, done: boolean): Promise<{ id: string; mission_done: boolean }> {
    const found = this.missions.find((m) => m.id === entryId);
    if (found) found.mission_done = done;
    return { id: entryId, mission_done: done };
  }

  async tokenizeJapanese(text: string): Promise<JapaneseToken[]> {
    return demoTokenizeJapanese(text);
  }

  async getAppVersion(): Promise<string> {
    return "3.2.0";
  }

  async checkForAppUpdate(): Promise<AppUpdateInfo | null> {
    return null;
  }

  async installAppUpdate(_onProgress: (ev: UpdateDownloadProgress) => void): Promise<void> {
    // No-op in browser demo runtime
  }
}

const DEMO_KANJI_LEXICON: Array<{
  surface: string;
  reading: string;
  base_form?: string;
  base_reading?: string;
}> = [
  { surface: "打ち合わせ", reading: "うちあわせ" },
  { surface: "お疲れ様", reading: "おつかれさま" },
  { surface: "電車", reading: "でんしゃ" },
  { surface: "遅延", reading: "ちえん" },
  { surface: "約束", reading: "やくそく" },
  { surface: "時間", reading: "じかん" },
  { surface: "遅れ", reading: "おくれ", base_form: "遅れる", base_reading: "おくれる" },
  { surface: "降り", reading: "ふり", base_form: "降る", base_reading: "ふる" },
  { surface: "降る", reading: "ふる" },
  { surface: "持って", reading: "もって", base_form: "持つ", base_reading: "もつ" },
  { surface: "夕方", reading: "ゆうがた" },
  { surface: "暗く", reading: "くらく", base_form: "暗い", base_reading: "くらい" },
  { surface: "濡れ", reading: "ぬれ", base_form: "濡れる", base_reading: "ぬれる" },
  { surface: "急いで", reading: "いそいで", base_form: "急ぐ", base_reading: "いそぐ" },
  { surface: "歩い", reading: "あるい", base_form: "歩く", base_reading: "あるく" },
  { surface: "今日", reading: "きょう" },
  { surface: "帰る", reading: "かえる" },
  { surface: "走り", reading: "はしり", base_form: "走る", base_reading: "はしる" },
  { surface: "思い", reading: "おもい", base_form: "思う", base_reading: "おもう" },
  { surface: "思う", reading: "おもう" },
  { surface: "本日", reading: "ほんじつ" },
  { surface: "想定", reading: "そうてい" },
  { surface: "作業", reading: "さぎょう" },
  { surface: "増え", reading: "ふえ", base_form: "増える", base_reading: "ふえる" },
  { surface: "早め", reading: "はやめ" },
  { surface: "開始", reading: "かいし" },
  { surface: "確認", reading: "かくにん" },
  { surface: "準備", reading: "じゅんび" },
  { surface: "共有", reading: "きょうゆう" },
  { surface: "会議", reading: "かいぎ" },
  { surface: "少し", reading: "すこし" },
  { surface: "早く", reading: "はやく", base_form: "早い", base_reading: "はやい" },
  { surface: "雨", reading: "あめ" },
  { surface: "傘", reading: "かさ" },
  { surface: "空", reading: "そら" },
  { surface: "急", reading: "きゅう" },
  { surface: "駅", reading: "えき" },
  { surface: "家", reading: "いえ" },
  { surface: "件", reading: "けん" },
  { surface: "念", reading: "ねん" },
  { surface: "分", reading: "ふん" },
];

const KANJI_RE = /[\u4e00-\u9fff\u3400-\u4dbf\uf900-\ufaff\u3005]/;

function demoTokenizeJapanese(text: string): JapaneseToken[] {
  if (!text) return [];
  const tokens: JapaneseToken[] = [];
  let plainBuf = "";
  let i = 0;

  const flushPlain = () => {
    if (plainBuf) {
      tokens.push({
        surface: plainBuf,
        reading: null,
        base_form: null,
        base_reading: null,
        has_kanji: false,
      });
      plainBuf = "";
    }
  };

  while (i < text.length) {
    let matched: (typeof DEMO_KANJI_LEXICON)[number] | null = null;
    for (const entry of DEMO_KANJI_LEXICON) {
      if (text.startsWith(entry.surface, i)) {
        matched = entry;
        break;
      }
    }
    if (matched) {
      flushPlain();
      tokens.push({
        surface: matched.surface,
        reading: matched.reading,
        base_form: matched.base_form ?? null,
        base_reading: matched.base_reading ?? null,
        has_kanji: KANJI_RE.test(matched.surface),
      });
      i += matched.surface.length;
    } else {
      plainBuf += text[i];
      i += 1;
    }
  }
  flushPlain();
  return tokens;
}

export function createApiClient(ctx: ApiClientContext): KuchiguseApi {
  return isTauriRuntime() ? new TauriApiClient(ctx) : new BrowserDemoApiClient(ctx);
}
