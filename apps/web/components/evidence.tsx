import { safeUrl } from "@/lib/api";
import { ArrowUpRight } from "lucide-react";
import type { Retrieval } from "@/lib/knowledge";

export function Evidence({ result }: { result: Retrieval }) {
  return (
    <section aria-live="polite" className="mt-8">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-semibold">Retrieved passages</h2>
        <span className="text-xs text-muted-foreground">
          {result.embedding_provider === "mock"
            ? "Mock embeddings · keyword overlap"
            : "BGE · cosine similarity"}
        </span>
      </div>
      {result.insufficient_evidence && (
        <p className="panel text-sm">
          No passages met the similarity threshold. Try different terms or
          select more documents.
        </p>
      )}
      {result.evidence.map((item) => (
        <article
          key={item.chunk_id}
          className="mt-3 rounded-2xl border bg-card p-5 text-sm wrap-anywhere"
        >
          <div className="flex flex-wrap items-start justify-between gap-2">
            <h3 className="font-semibold">{item.title}</h3>
            <span className="rounded-md bg-muted px-2 py-1 text-xs tabular-nums">
              Similarity {item.similarity.toFixed(3)}
            </span>
          </div>
          <p className="mt-1 text-xs text-muted-foreground">
            {item.page_number ? "Page " + item.page_number : item.provider}
          </p>
          <blockquote className="mt-3 max-h-64 overflow-auto border-l-2 border-accent pl-4 leading-6 whitespace-pre-wrap">
            {item.text}
          </blockquote>
          {item.url && safeUrl(item.url) && (
            <a
              href={item.url}
              target="_blank"
              rel="noopener noreferrer"
              className="mt-3 inline-flex items-center gap-1 text-xs underline"
            >
              {item.url}
              <ArrowUpRight size={13} />
            </a>
          )}
        </article>
      ))}
    </section>
  );
}
