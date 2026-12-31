"use client";

import { BookOpen, FileText, Search, Upload } from "lucide-react";
import { useRef, useState } from "react";
import useSWR from "swr";
import { Evidence } from "@/components/evidence";
import { LoadError } from "@/components/load-error";
import { Button } from "@/components/ui/button";
import {
  Heading,
  Loading,
  Remove,
  useSessions,
  Badge,
} from "@/components/workspace";
import { request, displayDate } from "@/lib/api";
import {
  documents,
  retrieve,
  uploadPdf,
  type LibraryDocument,
  type Retrieval,
  type RetrievalConfig,
} from "@/lib/knowledge";

function describe(doc: LibraryDocument) {
  if (doc.status === "needs_ocr") return "Needs OCR · no searchable text";
  if (doc.status === "empty") return "Empty · no text";
  if (doc.ocr_pages.length)
    return (
      "Partially indexed · OCR needed on pages " + doc.ocr_pages.join(", ")
    );
  return "Ready";
}

export default function KnowledgePage() {
  const {
    data: files,
    error,
    mutate,
  } = useSWR<LibraryDocument[], Error>(documents);
  const { data: config } = useSWR<RetrievalConfig>("/retrieval/config");
  const { data: history } = useSessions();
  const [dragging, setDragging] = useState(false);
  const [progress, setProgress] = useState(0);
  const [busy, setBusy] = useState("");
  const [notice, setNotice] = useState("");
  const [failure, setFailure] = useState("");
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<string[]>([]);
  const [session, setSession] = useState("");
  const [result, setResult] = useState<Retrieval>();
  const input = useRef<HTMLInputElement>(null);

  async function perform(action: string, work: () => Promise<void>) {
    if (busy) return;
    setBusy(action);
    setFailure("");
    setNotice("");
    setResult(undefined);
    try {
      await work();
    } catch (err) {
      setFailure(err instanceof Error ? err.message : "Request failed.");
    } finally {
      setBusy("");
    }
  }

  function upload(file: File) {
    setProgress(0);
    void perform("Uploading", async () => {
      if (
        !/\.pdf$/i.test(file.name) ||
        !file.size ||
        (file.type && file.type !== "application/pdf")
      )
        throw new Error("Choose a nonempty PDF file.");
      if (!(await file.slice(0, 5).text()).startsWith("%PDF-"))
        throw new Error("The selected file has no PDF header.");
      if (config && file.size > config.max_pdf_mb * 1024 * 1024)
        throw new Error("PDF exceeds the upload limit.");
      const item = await uploadPdf(file, setProgress);
      setNotice(
        files?.some((doc) => doc.id === item.id)
          ? "This PDF is already in your library."
          : describe(item),
      );
      await mutate();
    });
  }

  function remove(doc: LibraryDocument) {
    void perform("Deleting document…", async () => {
      await request<void>(documents + "/" + doc.id, { method: "DELETE" });
      setSelected((ids) => ids.filter((id) => id !== doc.id));
      await mutate();
      setNotice("Document deleted.");
    });
  }

  return (
    <div className="page">
      <Heading
        title="Knowledge Base"
        description="Manage your private PDF library and search indexed passages locally."
      >
        <input
          type="file"
          accept="application/pdf,.pdf"
          className="hidden"
          aria-label="Choose PDF"
          ref={input}
          onChange={(e) => {
            const file = e.target.files?.[0];
            e.target.value = "";
            if (file) upload(file);
          }}
        />
        <Button onClick={() => input.current?.click()} disabled={!!busy}>
          <Upload size={16} />
          Upload PDF
        </Button>
      </Heading>
      <button
        type="button"
        disabled={!!busy}
        onClick={() => input.current?.click()}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          if (e.dataTransfer.files.length !== 1) {
            setFailure("Drop one PDF at a time.");
            return;
          }
          upload(e.dataTransfer.files[0]);
        }}
        className={
          "panel mb-5 grid w-full justify-items-center gap-2 border-dashed py-9 hover:border-accent " +
          (dragging ? "border-accent bg-accent/10" : "")
        }
      >
        <span className="icon-tile">
          <Upload size={19} />
        </span>
        <span className="font-medium">
          Drop a PDF here or <span className="text-accent">browse files</span>
        </span>
        <span className="text-xs text-muted-foreground">
          {config && "Up to " + config.max_pdf_mb + " MB · "}Text-based PDFs
          only
        </span>
      </button>
      {busy === "Uploading" && (
        <progress
          className="mb-2 w-full accent-primary"
          value={progress}
          max={100}
          aria-label="PDF upload progress"
        />
      )}
      <form
        className="panel"
        onSubmit={(e) => {
          e.preventDefault();
          if (query.trim())
            void perform("Searching…", async () =>
              setResult(await retrieve(query, selected, session)),
            );
        }}
      >
        <label htmlFor="query" className="text-sm font-semibold">
          Semantic search
        </label>
        <div className="mt-3 flex flex-wrap gap-2">
          <input
            id="query"
            placeholder="Find a passage or topic…"
            disabled={!!busy}
            value={query}
            maxLength={2000}
            className="field h-10 flex-1 basis-56"
            onChange={(e) => {
              setQuery(e.target.value);
              setResult(undefined);
            }}
          />
          <Button type="submit" disabled={!!busy || !query.trim()}>
            <Search size={16} />
            Search
          </Button>
        </div>
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 text-xs text-muted-foreground">
          <select
            aria-label="Search scope"
            className="min-w-0 max-w-full truncate rounded-lg border bg-card p-2 sm:max-w-[55%]"
            disabled={!!busy}
            value={session}
            onChange={(e) => {
              setSession(e.target.value);
              setResult(undefined);
            }}
          >
            <option value="">
              {selected.length
                ? selected.length +
                  (selected.length === 1 ? " selected PDF" : " selected PDFs")
                : "All searchable PDFs"}
            </option>
            {history?.map((row) => (
              <option key={row.id} value={row.id}>
                Session{selected.length ? " + selected PDFs" : ""} ·{" "}
                {row.question}
              </option>
            ))}
          </select>
          {config && (
            <span>
              {config.embedding_provider === "mock"
                ? "Mock mode · keyword overlap"
                : "BGE · local CPU"}
            </span>
          )}
        </div>
      </form>
      {(notice || busy) && (
        <p className="mt-4 text-sm" role="status">
          {busy === "Uploading"
            ? progress < 100
              ? "Uploading " + progress + "%"
              : "Extracting text and indexing…"
            : busy || notice}
        </p>
      )}
      {failure && (
        <p role="alert" className="mt-4 text-sm text-danger">
          {failure}
        </p>
      )}
      {result && <Evidence result={result} />}
      <section className="mt-8">
        <div className="flex items-center justify-between">
          <h2 className="font-semibold">
            Document library {files && "(" + files.length + ")"}
          </h2>
          {!!selected.length && (
            <Button
              size="sm"
              variant="ghost"
              disabled={!!busy}
              onClick={() => {
                setSelected([]);
                setResult(undefined);
              }}
            >
              Clear selection
            </Button>
          )}
        </div>
        {error ? (
          <LoadError error={error} retry={() => mutate()} />
        ) : !files ? (
          <Loading label="Loading documents" />
        ) : !files.length ? (
          <div className="mt-4 rounded-2xl border border-dashed p-10 text-center text-sm text-muted-foreground">
            <BookOpen className="mx-auto mb-3" size={26} />
            Upload a text-based PDF to search its pages.
          </div>
        ) : (
          <ul className="mt-4 divide-y rounded-2xl border bg-card">
            {files.map((doc) => (
              <li key={doc.id} className="flex items-center gap-3 p-4">
                <label className="flex min-w-0 flex-1 items-center gap-3">
                  <input
                    type="checkbox"
                    checked={selected.includes(doc.id)}
                    disabled={!!busy || doc.status !== "ready"}
                    onChange={(e) => {
                      setSelected(
                        e.target.checked
                          ? [...selected, doc.id]
                          : selected.filter((id) => id !== doc.id),
                      );
                      setResult(undefined);
                    }}
                  />
                  <FileText size={20} className="hidden shrink-0 sm:block" />
                  <span className="min-w-0 text-sm">
                    <span className="block truncate font-medium">
                      {doc.filename}
                    </span>
                    <span className="mt-1 block text-xs text-muted-foreground">
                      {doc.page_count} {doc.page_count === 1 ? "page" : "pages"}{" "}
                      · {Math.ceil(doc.size_bytes / 1024)} KB ·{" "}
                      {displayDate(doc.created_at)}
                      {doc.ocr_pages.length > 0 && " · " + describe(doc)}
                    </span>
                  </span>
                </label>
                <span className="hidden sm:block">
                  <Badge status={doc.status} />
                </span>
                <details className="relative">
                  <summary className="text-xs text-accent">Details</summary>
                  <div className="absolute right-0 z-10 mt-2 w-[min(65vw,300px)] rounded-xl border bg-card p-4 text-xs leading-6 wrap-anywhere shadow-xl">
                    <Badge status={doc.status} />
                    <p>{doc.title}</p>
                    {doc.details.author && <p>Author · {doc.details.author}</p>}
                    <p>SHA-256 · {doc.sha256}</p>
                  </div>
                </details>
                <Remove
                  title={doc.filename}
                  disabled={!!busy}
                  details="This removes the PDF, its indexed passages and unused session references."
                  confirm={() => remove(doc)}
                />
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
