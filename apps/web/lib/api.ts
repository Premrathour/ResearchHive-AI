export type Mode = "quick" | "deep";

export interface ResearchSession {
  id: string;
  question: string;
  mode: Mode;
  status: "pending" | "running" | "completed" | "failed" | "cancelled";
  created_at: string;
  updated_at: string;
}

export interface Config {
  provider: "mock" | "ollama" | "openai";
  model: string;
  modes: Mode[];
}

export const sessions = "/research/sessions";
export const apiBase = "/api/v1";
export const recent = sessions + "?limit=5";

export async function request<T>(
  path: string,
  options?: RequestInit,
): Promise<T> {
  const response = await fetch(apiBase + path, {
    cache: "no-store",
    signal: AbortSignal.timeout(8000),
    ...options,
  }).catch(() => {
    throw new Error(
      "Cannot reach the API. Check your connection and try again.",
    );
  });
  if (response.status === 204) return undefined as T;
  const body = await response.json().catch(() => null);
  if (!response.ok || body === null) {
    throw new Error(
      body?.error?.message ?? "The API is unavailable. Please try again.",
    );
  }
  return body as T;
}

export function createSession(question: string, mode: Mode) {
  return request<ResearchSession>(sessions, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, mode }),
  });
}

export function displayDate(value: string) {
  return new Date(value).toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

export const repository = "https://github.com/Premrathour/ResearchHive-AI";
export const sessionIndex = "session-index";
export async function fetchSessions() {
  const records = new Map<string, ResearchSession>();
  for (let offset = 0; ; offset += 100) {
    const page = await request<ResearchSession[]>(
      sessions + "?limit=100&offset=" + offset,
    );
    const previous = records.size;
    page.forEach((row) => records.set(row.id, row));
    if (page.length < 100) return [...records.values()];
    if (records.size === previous)
      throw new Error("Session pagination stalled. Refresh history.");
  }
}
export type Kind = "web" | "academic" | "pdf";
export interface AgentEvent {
  id: string;
  agent: string;
  event_type: string;
  created_at: string;
  message: string;
}
export interface Run extends ResearchSession {
  partial: boolean;
  started_at: string | null;
  finished_at: string | null;
  execution: {
    runtime: string;
    offline?: boolean;
    source_types?: Kind[];
    document_ids?: string[];
    iteration?: number;
    warnings?: string[];
    error?: string;
  };
  tasks: {
    id: string;
    status: ResearchSession["status"];
    description: string;
  }[];
}
export function execute(
  id: string,
  source_types: Kind[],
  document_ids: string[],
) {
  return request<ResearchSession>(sessions + "/" + id + "/start", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ source_types, document_ids }),
  });
}
export function eventStream(path: string) {
  return new EventSource(apiBase + path + "/events/stream");
}
export function safeUrl(raw: string | null) {
  if (!raw) return null;
  try {
    const url = new URL(raw);
    if (
      ["http:", "https:"].includes(url.protocol) &&
      !url.username &&
      !url.password
    )
      return url.href;
  } catch {}
  return null;
}

// Browsers expose multipart upload progress through XHR, not fetch.
export function sendFile<T>(
  path: string,
  body: FormData,
  progress: (percent: number) => void,
) {
  return new Promise<T>((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", apiBase + path);
    xhr.timeout = 120000;
    xhr.responseType = "json";
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) progress(Math.floor((e.loaded * 100) / e.total));
    };
    xhr.upload.onload = () => progress(100);
    xhr.onerror = () => reject(new Error("Cannot reach the upload service."));
    xhr.ontimeout = () =>
      reject(new Error("Upload timed out. Check the library before retrying."));
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300 && xhr.response)
        resolve(xhr.response);
      else reject(new Error(xhr.response?.error?.message ?? "Upload failed."));
    };
    xhr.send(body);
  });
}
