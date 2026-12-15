import type {
  Cluster,
  ClusterUpsertPayload,
  ConfigStatusResponse,
  DashboardSummary,
  DrillGenerateResponse,
  FeedbackResponse,
  JapaneseRegister,
  LangCode,
  PracticeMode,
  SessionSaveResponse,
  TranscribeResponse,
  WrittenFormat,
} from "../types/api";

export interface ApiClientContext {
  isDemo: () => boolean;
  onModelUsed: (modelName: string) => void;
}

export class ApiClient {
  private ctx: ApiClientContext;

  constructor(ctx: ApiClientContext) {
    this.ctx = ctx;
  }

  private demoHeaders(): Record<string, string> {
    return this.ctx.isDemo() ? { "X-Demo-Mode": "true" } : {};
  }

  private async requestJson<T>(url: string, init: RequestInit = {}): Promise<T> {
    let resp: Response;
    try {
      resp = await fetch(url, {
        ...init,
        headers: {
          "Content-Type": "application/json",
          ...this.demoHeaders(),
          ...(init.headers as Record<string, string> | undefined),
        },
      });
    } catch {
      throw new Error(
        "Cannot reach the local server (make sure uvicorn is running on 127.0.0.1:8000)."
      );
    }

    if (resp.status === 204) {
      return undefined as T;
    }

    let data: unknown = null;
    try {
      data = await resp.json();
    } catch {
      // non-JSON response
    }

    if (!resp.ok) {
      const detail =
        data && typeof data === "object" && "detail" in data
          ? String((data as { detail: unknown }).detail)
          : `HTTP ${resp.status}`;
      throw new Error(detail);
    }

    const modelUsed = resp.headers.get("X-Gemini-Model-Used");
    if (modelUsed) {
      this.ctx.onModelUsed(modelUsed);
    }

    return data as T;
  }

  getConfigStatus(): Promise<ConfigStatusResponse> {
    return this.requestJson<ConfigStatusResponse>("/api/config/status");
  }

  listClusters(): Promise<Cluster[]> {
    return this.requestJson<Cluster[]>("/api/clusters");
  }

  createCluster(payload: ClusterUpsertPayload): Promise<Cluster> {
    return this.requestJson<Cluster>("/api/clusters", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  updateCluster(clusterId: string, payload: ClusterUpsertPayload): Promise<Cluster> {
    return this.requestJson<Cluster>(`/api/clusters/${encodeURIComponent(clusterId)}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  }

  deleteCluster(clusterId: string): Promise<void> {
    return this.requestJson<void>(`/api/clusters/${encodeURIComponent(clusterId)}`, {
      method: "DELETE",
    });
  }

  generateDrill(clusterId: string, mode: PracticeMode, lang: LangCode): Promise<DrillGenerateResponse> {
    return this.requestJson<DrillGenerateResponse>("/api/drill/generate", {
      method: "POST",
      body: JSON.stringify({ cluster_id: clusterId, mode, lang }),
    });
  }

  async transcribeAudio(blob: Blob, filename: string): Promise<TranscribeResponse> {
    const formData = new FormData();
    formData.append("audio", blob, filename);

    let resp: Response;
    try {
      resp = await fetch("/api/transcribe", {
        method: "POST",
        headers: this.demoHeaders(),
        body: formData,
      });
    } catch {
      throw new Error("Cannot reach the local server during audio transcription.");
    }

    let data: unknown = null;
    try {
      data = await resp.json();
    } catch {
      // ignore
    }

    if (!resp.ok) {
      const detail =
        data && typeof data === "object" && "detail" in data
          ? String((data as { detail: unknown }).detail)
          : `HTTP ${resp.status}`;
      throw new Error(detail);
    }
    return data as TranscribeResponse;
  }

  generateOralFeedback(payload: {
    cluster_id: string;
    topic: string;
    transcript_take1: string;
    self_audit: string;
    lang: LangCode;
  }): Promise<FeedbackResponse> {
    return this.requestJson<FeedbackResponse>("/api/feedback", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  generateWrittenFeedback(payload: {
    cluster_id: string;
    topic: string;
    draft_take1: string;
    self_audit: string;
    written_format: WrittenFormat;
    register_style: JapaneseRegister;
    lang: LangCode;
  }): Promise<FeedbackResponse> {
    return this.requestJson<FeedbackResponse>("/api/feedback/written", {
      method: "POST",
      body: JSON.stringify(payload),
    });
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
    return this.requestJson<SessionSaveResponse>("/api/session/save", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  getDashboardSummary(): Promise<DashboardSummary> {
    return this.requestJson<DashboardSummary>("/api/dashboard/summary");
  }

  toggleMission(entryId: string, done: boolean): Promise<{ id: string; mission_done: boolean }> {
    return this.requestJson<{ id: string; mission_done: boolean }>(
      `/api/dashboard/missions/${encodeURIComponent(entryId)}`,
      {
        method: "PATCH",
        body: JSON.stringify({ done }),
      }
    );
  }
}
