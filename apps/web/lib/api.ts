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
export const recent = sessions + "?limit=5";

export async function request<T>(
  path: string,
  options?: RequestInit,
): Promise<T> {
  const response = await fetch("/api/v1" + path, {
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
