"use client";
import { useSyncExternalStore } from "react";
import useSWR from "swr";
import { useTheme } from "next-themes";
import { Cpu, Database, Globe, SlidersHorizontal } from "lucide-react";
import { Connection } from "@/components/shell";
import { Heading, Loading } from "@/components/workspace";
import { LoadError } from "@/components/load-error";
import { type Config } from "@/lib/api";
import { retrievalConfig, type RetrievalConfig } from "@/lib/knowledge";

const subscribe = () => () => {};

export default function Settings() {
  const cfg = useSWR<Config, Error>("/config");
  const tools = useSWR<RetrievalConfig, Error>(retrievalConfig);
  const { theme, setTheme } = useTheme();
  // next-themes reads browser storage only on the client.
  const activeTheme = useSyncExternalStore(
    subscribe,
    () => theme,
    () => undefined,
  );
  const r = tools.data;
  const groups =
    r && cfg.data
      ? [
          {
            title: "Local inference",
            Icon: Cpu,
            fields: {
              "LLM provider": cfg.data.provider,
              Model: cfg.data.model,
              Embeddings: r.embedding_model ?? "Mock · keyword overlap",
            },
          },
          {
            title: "Source providers",
            Icon: Globe,
            fields: {
              "Network policy": r.offline_mode
                ? "Offline · PDFs only"
                : "Online search available",
              Web: r.web_provider,
              Academic:
                r.academic_provider === "free"
                  ? "arXiv + Crossref"
                  : r.academic_provider === "both"
                    ? "arXiv + OpenAlex"
                    : r.academic_provider,
            },
          },
          {
            title: "Storage",
            Icon: Database,
            fields: {
              "Session database": "SQLite",
              "Vector store": "Qdrant · local",
              "PDF upload limit": r.max_pdf_mb + " MB",
            },
          },
          {
            title: "Execution budgets",
            Icon: SlidersHorizontal,
            fields: {
              Quick:
                r.quick_budget.sources +
                " sources · " +
                r.quick_budget.seconds +
                " s",
              Deep:
                r.deep_budget.sources +
                " sources · " +
                r.deep_budget.seconds +
                " s",
              "Default mode": "Quick",
            },
          },
        ]
      : [];
  return (
    <div className="page">
      <Heading
        title="Settings"
        description="Workspace preferences and read-only backend configuration."
      />
      <section className="panel mb-5 flex flex-wrap items-center justify-between gap-4">
        <h2 className="section-title">Appearance</h2>
        <div className="flex rounded-xl bg-muted p-1">
          {["dark", "light"].map((name) => (
            <button
              key={name}
              aria-pressed={activeTheme === name}
              onClick={() => setTheme(name)}
              className="rounded-lg px-5 py-2 text-sm capitalize aria-pressed:bg-card aria-pressed:text-accent"
            >
              {name}
            </button>
          ))}
        </div>
      </section>
      <div className="panel mb-5 flex flex-wrap items-center justify-between gap-3">
        <h2 className="section-title">Connectivity</h2>
        <Connection detailed />
      </div>
      {cfg.error || tools.error ? (
        <LoadError
          error={cfg.error ?? tools.error!}
          retry={() => {
            void cfg.mutate();
            void tools.mutate();
          }}
        />
      ) : !r || !cfg.data ? (
        <Loading />
      ) : (
        <div className="grid gap-5 xl:grid-cols-2">
          {groups.map(({ title, Icon, fields }) => (
            <section className="panel" key={title}>
              <h2 className="section-title mb-3 flex items-center gap-3">
                <Icon size={18} className="text-accent" />
                {title}
              </h2>
              <dl className="divide-y">
                {Object.entries(fields).map(([label, value]) => (
                  <div
                    className="flex flex-wrap justify-between gap-2 py-3"
                    key={label}
                  >
                    <dt className="text-muted-foreground">{label}</dt>
                    <dd className="wrap-anywhere font-medium">{value}</dd>
                  </div>
                ))}
              </dl>
            </section>
          ))}
        </div>
      )}
      <p className="subtext mt-5">
        Change backend settings in the root .env file and restart FastAPI.
        Ollama availability checks the model list on loopback without running
        inference.
      </p>
    </div>
  );
}
