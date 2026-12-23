import type {
  AnalysisResponse,
  ChatMessage,
  CompareResponse,
  CostSummary,
  DocumentDetail,
  DocumentPayload,
  Entities,
  ExportReportResponse,
  HealthResponse,
  PageTextResponse,
  SessionDetail,
  UploadResponse,
  ModelSettings,
  Usage,
} from "./types";

const SETTINGS_KEY = "pdf_diff_copilot.model_settings";

// Empty by default: requests go to the same origin and Next.js rewrites
// `/api/*` to the backend (see next.config.ts). Set NEXT_PUBLIC_API_URL only
// when calling a backend on a different origin directly.
export const API_URL = (process.env.NEXT_PUBLIC_API_URL || "").trim().replace(/\/+$/, "");

/** Browser-only model settings; the key is never stored on the server or in git. */
export function getModelSettings(): ModelSettings | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(SETTINGS_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<ModelSettings>;
    if (!parsed.apiKey) return null;
    return {
      provider: parsed.provider === "google" || parsed.provider === "anthropic" ? parsed.provider : "openai",
      apiKey: parsed.apiKey,
      model: parsed.model || "",
      baseUrl: parsed.baseUrl || "",
    };
  } catch {
    return null;
  }
}

export function setModelSettings(settings: ModelSettings): void {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(SETTINGS_KEY, JSON.stringify(settings));
}

export function clearModelSettings(): void {
  if (typeof window === "undefined") return;
  window.localStorage.removeItem(SETTINGS_KEY);
}

export function modelHeaders(): Record<string, string> {
  const s = getModelSettings();
  if (!s?.apiKey) return {};
  const headers: Record<string, string> = {
    "X-API-Key": s.apiKey.trim(),
    "X-LLM-Provider": s.provider,
  };
  if (s.model.trim()) headers["X-LLM-Model"] = s.model.trim();
  if (s.baseUrl.trim()) headers["X-LLM-Base-URL"] = s.baseUrl.trim();
  return headers;
}

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: {
      ...(init?.body && !(init.body instanceof FormData)
        ? { "Content-Type": "application/json" }
        : {}),
      ...modelHeaders(),
      ...(init?.headers || {}),
    },
    cache: "no-store",
  });
  const text = await res.text();
  let data: unknown = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = text;
  }
  if (!res.ok) {
    const detail =
      data && typeof data === "object" && "detail" in data
        ? (data as { detail: unknown }).detail
        : null;
    const message =
      typeof detail === "string"
        ? detail
        : detail
          ? JSON.stringify(detail)
          : typeof data === "string" && data
            ? data
            : `خطأ من الخادم (${res.status})`;
    throw new ApiError(message, res.status);
  }
  return data as T;
}

export interface StreamCallbacks {
  onDelta: (text: string) => void;
  onDone: (payload: {
    content: string;
    citations: number[];
    usage: Usage;
    cost_usd: number;
    message_id: number;
  }) => void;
  onError: (message: string) => void;
}

export const api = {
  health: () => request<HealthResponse>("/api/health"),

  costSummary: () => request<CostSummary>("/api/cost/summary"),

  listDocuments: () => request<DocumentPayload[]>("/api/documents"),

  getDocument: (id: string) => request<DocumentDetail>(`/api/documents/${encodeURIComponent(id)}`),

  deleteDocument: (id: string) =>
    request<{ deleted: boolean }>(`/api/documents/${encodeURIComponent(id)}`, {
      method: "DELETE",
    }),

  /** Upload via XHR to report real progress. */
  uploadDocument: (
    file: File,
    onProgress?: (percent: number) => void,
  ): Promise<UploadResponse> =>
    new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", `${API_URL}/api/documents/upload`);
      for (const [k, v] of Object.entries(modelHeaders())) xhr.setRequestHeader(k, v);
      xhr.upload.onprogress = (e) => {
        if (e.lengthComputable && onProgress) {
          onProgress(Math.round((e.loaded / e.total) * 100));
        }
      };
      xhr.onload = () => {
        let data: Record<string, unknown> = {};
        try {
          data = JSON.parse(xhr.responseText);
        } catch {
          /* keep empty */
        }
        if (xhr.status >= 200 && xhr.status < 300) {
          resolve(data as unknown as UploadResponse);
        } else {
          const detail = data.detail;
          reject(
            new ApiError(
              typeof detail === "string" ? detail : `فشل الرفع (${xhr.status})`,
              xhr.status,
            ),
          );
        }
      };
      xhr.onerror = () => reject(new ApiError("تعذّر الاتصال بالخادم", 0));
      const fd = new FormData();
      fd.append("file", file);
      xhr.send(fd);
    }),

  getPageText: (id: string, page: number) =>
    request<PageTextResponse>(
      `/api/documents/${encodeURIComponent(id)}/page/${page}/text`,
    ),

  pageImageUrl: (id: string, page: number, dpi = 110) =>
    `${API_URL}/api/documents/${encodeURIComponent(id)}/page/${page}/image?dpi=${dpi}`,

  renderPage: (id: string, page: number) =>
    request<{ page_number: number; image_url: string }>(
      `/api/documents/${encodeURIComponent(id)}/page/${page}/render`,
      { method: "POST" },
    ),

  ocr: (id: string, pageRange?: number[]) =>
    request<{
      pages: Array<{ page_number: number; text: string }>;
      usage: Usage;
      cost_usd: number;
    }>(`/api/documents/${encodeURIComponent(id)}/ocr`, {
      method: "POST",
      body: JSON.stringify({ page_range: pageRange ?? null }),
    }),

  getAnalysis: (id: string) =>
    request<AnalysisResponse>(`/api/documents/${encodeURIComponent(id)}/analysis`),

  analyze: (id: string, options: { vision?: boolean; pageRange?: number[] } = {}) =>
    request<AnalysisResponse>(`/api/documents/${encodeURIComponent(id)}/analyze`, {
      method: "POST",
      body: JSON.stringify({
        vision: Boolean(options.vision),
        page_range: options.pageRange ?? null,
      }),
    }),

  entitiesExportUrl: (id: string, format: "json" | "csv") =>
    `${API_URL}/api/documents/${encodeURIComponent(id)}/entities/export?format=${format}`,

  listSessions: (documentId?: string) =>
    request<Array<{
      id: string;
      mode: string;
      title: string;
      document_id: string;
      document2_id: string | null;
      document_name: string | null;
      created_at: string;
    }>>(
      `/api/sessions${documentId ? `?document_id=${encodeURIComponent(documentId)}` : ""}`,
    ),

  createSession: (documentId: string, mode = "single", document2Id?: string) =>
    request<{ session_id: string }>("/api/sessions", {
      method: "POST",
      body: JSON.stringify({
        document_id: documentId,
        mode,
        document2_id: document2Id ?? null,
      }),
    }),

  getSession: (sessionId: string) =>
    request<SessionDetail>(`/api/sessions/${encodeURIComponent(sessionId)}`),

  /** Store a user turn, then stream the assistant reply over SSE. */
  async chatStream(
    sessionId: string,
    content: string,
    callbacks: StreamCallbacks,
    options: { vision?: boolean; signal?: AbortSignal } = {},
  ): Promise<void> {
    const res = await fetch(
      `${API_URL}/api/sessions/${encodeURIComponent(sessionId)}/messages?stream=true`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json", ...modelHeaders() },
        body: JSON.stringify({ content, vision: Boolean(options.vision) }),
        signal: options.signal,
      },
    );
    if (!res.ok || !res.body) {
      let msg = `خطأ في الطلب (${res.status})`;
      try {
        const d = await res.json();
        if (typeof d.detail === "string") msg = d.detail;
      } catch {
        /* ignore */
      }
      callbacks.onError(msg);
      return;
    }
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const parts = buffer.split("\n\n");
      buffer = parts.pop() ?? "";
      for (const part of parts) {
        const line = part.trim();
        if (!line.startsWith("data:")) continue;
        let ev: Record<string, unknown>;
        try {
          ev = JSON.parse(line.slice(5).trim());
        } catch {
          continue;
        }
        if (ev.type === "delta" && typeof ev.text === "string") {
          callbacks.onDelta(ev.text);
        } else if (ev.type === "done") {
          callbacks.onDone({
            content: String(ev.content ?? ""),
            citations: Array.isArray(ev.citations) ? (ev.citations as number[]) : [],
            usage: (ev.usage ?? {}) as Usage,
            cost_usd: Number(ev.cost_usd ?? 0),
            message_id: Number(ev.message_id ?? 0),
          });
        } else if (ev.type === "error") {
          callbacks.onError(String(ev.message ?? "حدث خطأ أثناء البث"));
        }
      }
    }
  },

  compare: (documentIdA: string, documentIdB: string) =>
    request<CompareResponse>("/api/compare", {
      method: "POST",
      body: JSON.stringify({
        document_id_a: documentIdA,
        document_id_b: documentIdB,
      }),
    }),

  exportReport: (payload: {
    kind: "single" | "compare";
    document_id: string;
    document_id_b?: string | null;
    session_id?: string | null;
    format: "markdown" | "html";
    comparison?: unknown;
  }) =>
    request<ExportReportResponse>("/api/reports/export", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};

export function entitiesToCsv(entities: Entities | null | undefined): string {
  const rows: string[][] = [["type", "value"]];
  const keys: Array<keyof Entities> = [
    "names",
    "organizations",
    "amounts",
    "dates",
    "clauses",
  ];
  for (const key of keys) {
    const raw = entities?.[key] ?? [];
    const values = Array.isArray(raw) ? raw : [String(raw)];
    for (const v of values) rows.push([key, String(v)]);
  }
  return "\ufeff" + rows.map((r) => r.map((c) => `"${c.replace(/"/g, '""')}"`).join(",")).join("\n");
}

export interface ChatDoneMessage {
  content: string;
  citations: number[];
  usage: Usage;
  cost_usd: number;
  message_id: number;
}

export type { ChatMessage };
