"use client";
import { useEffect, useRef, useState } from "react";
import useSWR from "swr";
import { ArrowUpRight, Copy, Download, Printer, X } from "lucide-react";
import { displayDate, safeUrl, type Kind } from "@/lib/api";
import { LoadError } from "./load-error";
import { Button } from "./ui/button";
import { Badge, Loading } from "./workspace";

interface Source {
  id: string;
  title: string;
  url: string | null;
  provider: string;
  source_type: Kind;
  document_id: string | null;
  retrieved_at: string;
  score: number | null;
  details: {
    authors?: string[];
    doi?: string;
    year?: number;
    category?: string;
    citations?: number;
  };
}
interface Finding {
  id: string;
  text: string;
  verdict: string;
}
interface Mapping {
  id: string;
  source_id: string;
  claim_id: string;
  chunk_id: string | null;
  page_number: number | null;
  citation: string | null;
  quote: string;
  stance: string;
}
interface EvidenceData {
  sources: Source[];
  claims: Finding[];
  mappings: Mapping[];
}

function Citation({
  number,
  data,
  close,
}: {
  number: string;
  data: EvidenceData;
  close: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    dialog.current?.showModal();
  }, []);
  const links = data.mappings.filter((m) => m.citation === number);
  const first = links[0];
  const source = data.sources.find((s) => s.id === first?.source_id);
  const url = safeUrl(source?.url ?? null);
  const paper = source?.details;
  return (
    <dialog
      ref={dialog}
      aria-labelledby="citation-title"
      onClose={close}
      className="panel max-h-[88dvh] w-[min(640px,93vw)] overflow-auto wrap-anywhere"
    >
      <div className="flex items-center justify-between">
        <span className="eyebrow">Evidence · {number}</span>
        <Button
          variant="ghost"
          size="icon"
          aria-label="Close evidence"
          onClick={() => dialog.current?.close()}
        >
          <X size={18} />
        </Button>
      </div>
      <h2 id="citation-title" className="mb-2 text-xl font-semibold">
        {source?.title ?? "Source unavailable"}
      </h2>
      {source && (
        <p className="subtext capitalize">
          {source.source_type} · {source.provider}
          {first.page_number && " · Page " + first.page_number}
        </p>
      )}
      {paper && (
        <div className="mt-2 text-[13px] leading-6 text-muted-foreground">
          {Array.isArray(paper.authors) && <p>{paper.authors.join(", ")}</p>}
          <p>
            {[
              paper.year,
              paper.category,
              paper.doi && "DOI " + paper.doi,
              paper.citations != null && paper.citations + " citations",
            ]
              .filter(Boolean)
              .join(" · ")}
          </p>
        </div>
      )}
      {url && (
        <a
          href={url}
          target="_blank"
          rel="noopener noreferrer"
          className="mt-2 inline-flex items-center gap-1 text-accent underline"
        >
          {url}
          <ArrowUpRight size={14} />
        </a>
      )}
      {source?.score != null && (
        <p className="subtext mt-2">
          Provider relevance {source.score.toFixed(3)} · Search ranking only.
          This score does not measure factual confidence.
        </p>
      )}
      {first && (
        <blockquote className="my-5 max-h-64 overflow-y-auto border-l-2 border-accent bg-muted p-4 text-sm leading-relaxed whitespace-pre-wrap">
          {first.quote}
        </blockquote>
      )}
      <h3 className="section-title">Associated claims</h3>
      {links.map((link) => {
        const claim = data.claims.find((c) => c.id === link.claim_id);
        return claim ? (
          <section key={link.id} className="mt-3 space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <Badge status={claim.verdict} />
              <span className="text-xs text-muted-foreground">
                Passage {link.stance} claim
              </span>
            </div>
            <p>{claim.text}</p>
          </section>
        ) : null;
      })}
      <div className="mt-6 space-y-1 border-t pt-4 text-xs text-muted-foreground">
        {source && <p>Retrieved {displayDate(source.retrieved_at)}</p>}
        <p>Source ID · {first?.source_id}</p>
        {source?.document_id && <p>Document ID · {source.document_id}</p>}
        <p>Chunk ID · {first?.chunk_id ?? "Unavailable"}</p>
      </div>
    </dialog>
  );
}
function Toolbar({ markdown }: { markdown: string }) {
  const [message, setMessage] = useState("");
  async function copy() {
    try {
      await navigator.clipboard.writeText(markdown);
      setMessage("Report copied.");
    } catch {
      setMessage("Clipboard unavailable. Download the Markdown instead.");
    }
  }
  function download() {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(
      new Blob([markdown], { type: "text/markdown;charset=utf-8" }),
    );
    a.download = "researchhive-report.md";
    a.click();
    window.setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }
  return (
    <div className="report-controls mb-4 flex flex-wrap items-center gap-2">
      <Button variant="outline" size="sm" onClick={copy}>
        <Copy size={14} />
        Copy report
      </Button>
      <Button variant="outline" size="sm" onClick={download}>
        <Download size={14} />
        Markdown
      </Button>
      <Button
        variant="outline"
        size="sm"
        onClick={() => window.print()}
        title="Choose Save as PDF in your print dialog"
      >
        <Printer size={14} />
        Print / PDF
      </Button>
      <span role="status" className="text-xs text-muted-foreground">
        {message}
      </span>
    </div>
  );
}
// Day 3 emits a restricted Markdown dialect. Everything else stays inert React text.
function Report({ markdown, data }: { markdown: string; data: EvidenceData }) {
  const [active, setActive] = useState<string | null>(null);
  const [title, ...sections] = markdown.trim().split(/^## /m);
  const citationIds = new Set(data.mappings.map((m) => m.citation));
  function inline(line: string) {
    return line.split(/(\[E\d+\])/g).map((part, i) => {
      const number = part.slice(1, -1);
      return /^\[E\d+\]$/.test(part) && citationIds.has(number) ? (
        <button
          key={i}
          className="ref-link"
          onClick={() => setActive(number)}
          aria-label={"Inspect citation " + number}
        >
          {part}
        </button>
      ) : (
        part.replace(/\\([\\`*_#|~])/g, "$1")
      );
    });
  }
  const toc = sections.map((section, i) => (
    <a
      key={i}
      href={"#section-" + i}
      className="block rounded px-2 py-1.5 text-[13px] text-muted-foreground hover:bg-muted hover:text-foreground"
    >
      {section.split("\n")[0]}
    </a>
  ));
  return (
    <>
      <Toolbar markdown={markdown} />
      <div className="report-layout grid items-start gap-5 xl:grid-cols-[218px_1fr]">
        <nav
          aria-label="Table of contents"
          className="panel p-4 xl:sticky xl:top-20"
        >
          <details className="xl:hidden">
            <summary className="font-medium">Table of contents</summary>
            {toc}
          </details>
          <div className="hidden xl:block">
            <p className="eyebrow mb-3 px-2">Contents</p>
            {toc}
          </div>
        </nav>
        <article className="panel report prose-report wrap-anywhere">
          <h2 className="font-serif text-3xl">
            {title.replace(/^# /, "").trim()}
          </h2>
          {sections.map((section, i) => {
            const [heading, ...lines] = section.trim().split("\n");
            return (
              <section key={i} id={"section-" + i}>
                <h3>{heading}</h3>
                {lines.filter(Boolean).map((line, j) =>
                  line.startsWith("- ") ? (
                    <p className="bullet" key={j}>
                      {inline(line.slice(2))}
                    </p>
                  ) : (
                    <p key={j}>{inline(line)}</p>
                  ),
                )}
              </section>
            );
          })}
        </article>
      </div>
      <section className="panel mt-5 print:hidden">
        <h2 className="section-title">Claims and evidence</h2>
        {!data.claims.length && (
          <p className="subtext mt-3">No claims were extracted.</p>
        )}
        {data.claims.map((c) => (
          <div
            key={c.id}
            className="mt-4 flex flex-wrap items-start gap-3 border-t pt-4"
          >
            <Badge status={c.verdict} />
            <p className="min-w-40 flex-1 wrap-anywhere">{c.text}</p>
            {data.mappings
              .filter((m) => m.claim_id === c.id && m.citation)
              .map((m) => (
                <button
                  className="ref-link"
                  key={m.id}
                  onClick={() => setActive(m.citation)}
                >
                  [{m.citation}]
                </button>
              ))}
          </div>
        ))}
      </section>
      {active && (
        <Citation data={data} number={active} close={() => setActive(null)} />
      )}
    </>
  );
}
export function ResearchResults({ path }: { path: string }) {
  const report = useSWR<{ markdown: string }, Error>(path + "/report");
  const sources = useSWR<Source[], Error>(path + "/sources");
  const findings = useSWR<Finding[], Error>(path + "/claims");
  const mappings = useSWR<Mapping[], Error>(path + "/evidence");
  const failure = [report, sources, findings, mappings].find((r) => r.error);
  if (failure?.error)
    return (
      <LoadError error={failure.error} retry={() => void failure.mutate()} />
    );
  if (!report.data || !sources.data || !findings.data || !mappings.data)
    return <Loading label="Loading report and citations" />;
  return (
    <Report
      markdown={report.data.markdown}
      data={{
        sources: sources.data,
        claims: findings.data,
        mappings: mappings.data,
      }}
    />
  );
}
