import { request, sendFile } from "./api";

export interface LibraryDocument {
  id: string;
  filename: string;
  title: string;
  status: "ready" | "empty" | "needs_ocr";
  ocr_pages: number[];
  page_count: number;
  size_bytes: number;
  created_at: string;
  sha256: string;
  details: Record<string, string>;
}

export interface Passage {
  title: string;
  chunk_id: string;
  page_number: number | null;
  provider: string;
  similarity: number;
  text: string;
  url: string | null;
}

export interface Retrieval {
  embedding_provider: "mock" | "bge";
  evidence: Passage[];
  insufficient_evidence: boolean;
}

export interface RetrievalConfig {
  embedding_provider: Retrieval["embedding_provider"];
  max_pdf_mb: number;
  offline_mode: boolean;
  embedding_model: string | null;
  web_provider: string;
  academic_provider: string;
  quick_budget: Budget;
  deep_budget: Budget;
  ollama_status: "available" | "missing_model" | "unreachable" | null;
}

export interface Budget {
  objectives: number;
  sources: number;
  chunks: number;
  seconds: number;
  additional: number;
}
export const retrievalConfig = "/retrieval/config?check_ollama=true";
export const documents = "/documents";

export function uploadPdf(file: File, progress: (percent: number) => void) {
  const body = new FormData();
  body.append("file", file);
  return sendFile<LibraryDocument>(documents, body, progress);
}

export function retrieve(query: string, selected: string[], session: string) {
  return request<Retrieval>("/retrieval/search", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    signal: AbortSignal.timeout(120000),
    body: JSON.stringify({
      query,
      document_ids: selected.length ? selected : undefined,
      session_id: session || undefined,
    }),
  });
}
