"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useRef, useState, type FormEvent } from "react";
import {
  ArrowRight,
  BookOpen,
  FileText,
  Globe2,
  Layers3,
  LoaderCircle,
  LockKeyhole,
  Zap,
} from "lucide-react";
import useSWR, { useSWRConfig } from "swr";
import {
  createSession,
  execute,
  recent,
  sessionIndex,
  type Mode,
  type Run,
  type Kind,
} from "@/lib/api";
import {
  documents,
  retrievalConfig,
  type LibraryDocument,
  type RetrievalConfig,
} from "@/lib/knowledge";
import { Button } from "./ui/button";
import { Suggestions } from "./suggestions";
import { LoadError } from "./load-error";
import { Heading, Loading } from "./workspace";

const kinds = [
  { kind: "web", label: "Web research", Icon: Globe2 },
  { kind: "academic", label: "Academic research", Icon: BookOpen },
  { kind: "pdf", label: "Document research", Icon: FileText },
] as const;
const modes = [
  {
    value: "quick",
    label: "Quick Research",
    Icon: Zap,
    description: "A focused answer to a specific question.",
  },
  {
    value: "deep",
    label: "Deep Research",
    Icon: Layers3,
    description: "A broader search with more follow-up rounds.",
  },
] as const;
export function ResearchForm({
  pending,
  refresh,
}: {
  pending?: Run;
  refresh?: () => Promise<unknown>;
}) {
  const router = useRouter();
  const { mutate } = useSWRConfig();
  const input = useRef<HTMLTextAreaElement>(null);
  const lock = useRef(false);
  const existing = useRef(pending?.id);
  const [question, setQuestion] = useState(pending?.question ?? "");
  const [mode, setMode] = useState<Mode>(pending?.mode ?? "quick");
  const [enabled, setEnabled] = useState<Record<Kind, boolean>>({
    web: true,
    academic: true,
    pdf: false,
  });
  const [local, setLocal] = useState(false);
  const [selected, setSelected] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState("");
  const [savedId, setSavedId] = useState(pending?.id);
  const saved = !!savedId;
  const tools = useSWR<RetrievalConfig, Error>(retrievalConfig);
  const library = useSWR<LibraryDocument[], Error>(documents);
  const cfg = tools.data;
  const offline = !!cfg?.offline_mode || local;
  const scope = kinds
    .map((k) => k.kind)
    .filter((k) => (offline ? k === "pdf" : enabled[k]));
  const usePdfs = scope.includes("pdf");
  const docs = usePdfs ? selected : [];
  const limit = mode === "quick" ? cfg?.quick_budget : cfg?.deep_budget;
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (lock.current) return;
    if (!question.trim()) {
      setFailure("Enter a research question.");
      input.current?.focus();
      return;
    }
    if (!scope.length) {
      setFailure("Choose at least one research source.");
      return;
    }
    if (usePdfs && !docs.length) {
      setFailure("Select at least one searchable PDF.");
      return;
    }
    if (limit && docs.length > limit.sources) {
      setFailure("Select at most " + limit.sources + " PDFs for this mode.");
      return;
    }
    lock.current = true;
    setBusy(true);
    setFailure("");
    try {
      if (!existing.current) {
        const row = await createSession(question.trim(), mode);
        existing.current = row.id;
        setSavedId(row.id);
      }
      await execute(existing.current, scope, docs);
      if (pending) await refresh?.();
      else router.push("/sessions/" + existing.current);
    } catch (err) {
      setFailure(
        err instanceof Error ? err.message : "Could not start research.",
      );
      if (pending) await refresh?.();
      lock.current = false;
      setBusy(false);
    } finally {
      void mutate(recent);
      void mutate(sessionIndex);
    }
  }
  if (tools.error)
    return <LoadError error={tools.error} retry={() => tools.mutate()} />;
  if (!cfg) return <Loading label="Loading research options" />;
  return (
    <>
      {!pending && (
        <Heading
          title="New Research"
          description="Ask a question, choose your sources and set the depth of your research."
        />
      )}
      <form
        onSubmit={submit}
        className="grid items-start gap-5 xl:grid-cols-[1.5fr_1fr]"
      >
        <div className="grid min-w-0 gap-5">
          {!pending && (
            <section className="panel">
              <label htmlFor="question" className="section-title">
                Research question
              </label>
              <textarea
                className="field mt-4 w-full resize-y p-4 text-[15px] leading-relaxed"
                id="question"
                placeholder="What would you like to investigate?"
                ref={input}
                maxLength={2000}
                rows={5}
                disabled={busy || saved}
                value={question}
                onChange={(e) => {
                  setQuestion(e.target.value);
                  setFailure("");
                }}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
                    e.preventDefault();
                    e.currentTarget.form?.requestSubmit();
                  }
                }}
              />
              <div className="mt-2 flex justify-between text-xs text-muted-foreground">
                <span>Ctrl / ⌘ + Enter to start</span>
                <span>{question.length} / 2000</span>
              </div>
            </section>
          )}
          <section className="panel">
            <h2 className="section-title">Research mode</h2>
            <div className="mt-4 grid gap-3 sm:grid-cols-2">
              {modes.map(({ value, label, Icon, description }) => {
                const budget =
                  value === "quick" ? cfg.quick_budget : cfg.deep_budget;
                return (
                  <label
                    key={value}
                    className="rounded-xl border p-4 transition-colors has-checked:border-accent has-checked:bg-accent/7"
                  >
                    <span className="flex items-center justify-between gap-2">
                      <Icon size={20} className="text-accent" />
                      <input
                        type="radio"
                        name="mode"
                        value={value}
                        checked={value === mode}
                        onChange={() => setMode(value)}
                        disabled={busy || saved}
                      />
                    </span>
                    <span className="mt-4 block font-semibold">{label}</span>
                    <span className="subtext mt-1 block text-[13px]">
                      {description}
                    </span>
                    <span className="mt-3 block text-xs text-accent">
                      Up to {budget.sources} sources · {budget.seconds}s
                    </span>
                  </label>
                );
              })}
            </div>
          </section>
          {!saved && !busy && (
            <Suggestions
              onSelect={(q) => {
                setQuestion(q);
                setFailure("");
                input.current?.focus();
              }}
            />
          )}
        </div>
        <section className="panel">
          <h2 className="section-title">Research sources</h2>
          <fieldset disabled={busy} className="mt-3 min-w-0 divide-y">
            {kinds.map(({ kind, label, Icon }) => (
              <label
                className="flex items-center gap-3 py-4 has-disabled:opacity-60"
                key={kind}
              >
                <Icon size={18} className="text-muted-foreground" />
                <span className="min-w-0 flex-1">
                  <span className="font-medium">{label}</span>
                  <span className="mt-0.5 block text-xs text-muted-foreground">
                    {kind === "web"
                      ? cfg.web_provider
                      : kind === "academic"
                        ? cfg.academic_provider === "free"
                          ? "arXiv + Crossref"
                          : cfg.academic_provider
                        : "Selected local PDFs"}
                  </span>
                </span>
                <input
                  className="sr-only"
                  aria-label={label}
                  type="checkbox"
                  role="switch"
                  checked={scope.includes(kind)}
                  disabled={offline}
                  onChange={(e) =>
                    setEnabled({ ...enabled, [kind]: e.target.checked })
                  }
                />
                <span className="switch" />
              </label>
            ))}
          </fieldset>
          <label className="my-2 flex items-center gap-2 rounded-lg bg-muted px-3 py-3 text-[13px] font-medium">
            <LockKeyhole size={15} />
            Offline documents only
            <input
              type="checkbox"
              className="ml-auto"
              checked={offline}
              disabled={cfg.offline_mode || busy}
              onChange={(e) => setLocal(e.target.checked)}
            />
          </label>
          {usePdfs && (
            <div className="mt-4">
              <div className="mb-2 flex justify-between gap-2 text-xs">
                <b>Select PDFs</b>
                <Link href="/knowledge" className="text-accent underline">
                  Manage files
                </Link>
              </div>
              {library.error ? (
                <LoadError
                  error={library.error}
                  retry={() => library.mutate()}
                />
              ) : !library.data ? (
                <Loading />
              ) : !library.data.length ? (
                <p className="subtext">
                  Upload a PDF in Knowledge Base to start.
                </p>
              ) : (
                <div className="max-h-56 divide-y overflow-y-auto">
                  {library.data.map((doc) => (
                    <label
                      className="flex items-center gap-2 py-2 text-[13px] has-disabled:opacity-60"
                      key={doc.id}
                    >
                      <input
                        type="checkbox"
                        disabled={busy || doc.status !== "ready"}
                        checked={selected.includes(doc.id)}
                        onChange={(e) =>
                          setSelected(
                            e.target.checked
                              ? [...selected, doc.id]
                              : selected.filter((id) => id !== doc.id),
                          )
                        }
                      />
                      <span className="wrap-anywhere">
                        {doc.filename} ·{" "}
                        {doc.status === "ready"
                          ? doc.page_count + " pp."
                          : doc.status.replace("_", " ")}
                      </span>
                    </label>
                  ))}
                </div>
              )}
            </div>
          )}
          <p className="subtext my-5 text-[13px]">
            {scope.some((k) => k !== "pdf")
              ? "Search queries go to the selected providers. PDF content stays local."
              : "Only your selected documents will be searched on this device."}
          </p>
          {failure && (
            <div role="alert" className="failure mb-4">
              {failure}
              {saved && !pending && (
                <Link
                  className="mt-2 block underline"
                  href={"/sessions/" + savedId}
                >
                  Open saved session
                </Link>
              )}
            </div>
          )}
          <Button type="submit" className="w-full" disabled={busy}>
            {busy ? (
              <>
                <LoaderCircle size={16} className="animate-spin" />
                Starting…
              </>
            ) : (
              <>
                Start Research <ArrowRight size={16} />
              </>
            )}
          </Button>
          <p className="mt-3 text-center text-xs text-muted-foreground">
            {cfg.embedding_provider === "mock"
              ? "Mock embeddings · keyword overlap"
              : "BGE embeddings · local CPU"}
          </p>
        </section>
      </form>
    </>
  );
}
