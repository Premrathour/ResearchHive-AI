import { request } from "./api";

export interface LibraryDocument {
  id: string;
  filename: string;
  title: string;
  status: "ready" | "empty" | "needs_ocr";
  ocr_pages: number[];
  page_count: number;
  size_bytes: number;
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
}

export const documents = "/documents";

export async function uploadPdf(file: File) {
  const body = new FormData();
  body.append("file", file);
  return request<LibraryDocument>(documents, {
    method: "POST",
    body,
    signal: AbortSignal.timeout(120000),
  });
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
