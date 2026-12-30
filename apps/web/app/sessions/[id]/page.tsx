"use client";

import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import useSWR, { useSWRConfig } from "swr";
import { LoadError } from "@/components/load-error";
import { ResearchResults } from "@/components/research-results";
import { Button } from "@/components/ui/button";
import {
  displayDate,
  request,
  sessions,
  type ResearchSession,
} from "@/lib/api";
import { documents, type LibraryDocument } from "@/lib/knowledge";

interface Run extends ResearchSession {
  partial: boolean;
  execution: {
    offline?: boolean;
    runtime: string;
    error?: string;
    warnings?: string[];
    source_types?: string[];
  };
}

interface AgentEvent {
  id: string;
  event_type: string;
  created_at: string;
  message: string;
  agent: string;
}

function Activity({ path, refresh }: { path: string; refresh: () => void }) {
  const [events, setEvents] = useState<AgentEvent[]>([]);
  const [retrying, setRetrying] = useState(false);
  useEffect(() => {
    const source = new EventSource("/api/v1" + path + "/events/stream");
    source.onopen = () => setRetrying(false);
    source.onerror = () => setRetrying(true);
    source.onmessage = (message) => {
      const row: AgentEvent = JSON.parse(message.data);
      setEvents((prev) =>
        prev.some((e) => e.id === row.id) ? prev : [row, ...prev],
      );
      if (
        [
          "research_completed",
          "research_failed",
          "research_cancelled",
        ].includes(row.event_type)
      ) {
        source.close();
        refresh();
      }
    };
    return () => source.close();
  }, [path, refresh]);
  return (
    <section className="panel">
      <h2 className="font-semibold">Agent activity</h2>
      {retrying && (
        <p className="mt-2 text-sm">Reconnecting to the event stream…</p>
      )}
      <ol
        className="mt-3 max-h-56 divide-y overflow-y-auto text-sm"
        aria-live="polite"
      >
        {events.map((e) => (
          <li key={e.id} className="flex flex-wrap gap-x-3 py-2">
            <time className="text-muted-foreground tabular-nums">
              {new Date(e.created_at).toLocaleTimeString()}
            </time>
            <span className="font-medium capitalize">{e.agent}</span>
            {e.message}
          </li>
        ))}
      </ol>
    </section>
  );
}

function Session({ path }: { path: string }) {
  const { mutate: refreshLists } = useSWRConfig();
  const { data, error, mutate } = useSWR<Run, Error>(path + "/status", {
    refreshInterval: (run) => (run?.status === "running" ? 5000 : 0),
  });
  const library = useSWR<LibraryDocument[], Error>(
    data?.status === "pending" ? documents : null,
  );
  const [selected, setSelected] = useState<string[]>([]);
  const [online, setOnline] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState("");
  if (error) return <LoadError error={error} retry={() => mutate()} />;
  if (!data) return <p>Loading session…</p>;
  const { status, execution } = data;
  const kinds = [
    ...(execution.offline ? [] : online),
    ...(selected.length ? ["pdf"] : []),
  ];
  const ready = library.data?.filter((file) => file.status === "ready");

  async function change(action: "start" | "cancel") {
    setBusy(true);
    setFailure("");
    try {
      await request(path + "/" + action, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body:
          action === "start"
            ? JSON.stringify({ source_types: kinds, document_ids: selected })
            : undefined,
      });
    } catch (err) {
      setFailure(err instanceof Error ? err.message : "Request failed.");
    } finally {
      await mutate();
      void refreshLists(
        (key) => typeof key === "string" && key.startsWith(sessions + "?"),
      );
      setBusy(false);
    }
  }

  return (
    <>
      <h1 className="wrap-anywhere">{data.question}</h1>
      <p className="mt-4 text-sm text-muted-foreground">
        <span className="capitalize">{data.mode}</span> research · Saved{" "}
        {displayDate(data.created_at)}
      </p>
      <section className="panel">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="font-semibold capitalize" role="status">
            {status}
            {data.partial && " · Partial results"}
          </h2>
          <span className="text-xs text-muted-foreground">
            {execution.runtime}
          </span>
          {status === "running" && (
            <Button
              disabled={busy}
              variant="outline"
              onClick={() => change("cancel")}
            >
              Cancel research
            </Button>
          )}
        </div>
        {status === "pending" && (
          <fieldset disabled={busy} className="mt-5 space-y-4 text-sm">
            <legend className="font-medium">Choose sources</legend>
            {!execution.offline && (
              <div className="flex flex-wrap gap-5">
                {["web", "academic"].map((kind) => (
                  <label
                    key={kind}
                    className="flex items-center gap-2 capitalize"
                  >
                    <input
                      type="checkbox"
                      checked={online.includes(kind)}
                      onChange={(e) =>
                        setOnline(
                          e.target.checked
                            ? [...online, kind]
                            : online.filter((k) => k !== kind),
                        )
                      }
                    />
                    {kind}
                  </label>
                ))}
              </div>
            )}
            <p className="text-muted-foreground">
              {online.length && !execution.offline
                ? "Search queries go to internet providers. Selected PDFs stay local."
                : "Document-only research stays on this device."}
            </p>
            {library.error ? (
              <LoadError error={library.error} retry={() => library.mutate()} />
            ) : !ready ? (
              <p>Loading documents…</p>
            ) : (
              ready.map((doc) => (
                <label
                  key={doc.id}
                  className="flex items-center gap-2 wrap-anywhere"
                >
                  <input
                    type="checkbox"
                    checked={selected.includes(doc.id)}
                    onChange={(e) =>
                      setSelected(
                        e.target.checked
                          ? [...selected, doc.id]
                          : selected.filter((id) => id !== doc.id),
                      )
                    }
                  />
                  {doc.filename} · {doc.page_count} pages
                </label>
              ))
            )}
            <div className="flex flex-wrap items-center gap-4">
              <Button
                disabled={busy || !kinds.length}
                onClick={() => change("start")}
              >
                {busy ? "Starting…" : "Start research"}
              </Button>
              <Link href="/knowledge" className="underline">
                Add PDFs in Knowledge Base
              </Link>
            </div>
          </fieldset>
        )}
        {execution.source_types && (
          <p className="mt-3 text-sm">
            Sources · {execution.source_types.join(", ")}
          </p>
        )}
        {execution.warnings?.map((message) => (
          <p className="mt-2 text-sm" key={message}>
            {message}
          </p>
        ))}
        {(execution.error || failure) && (
          <p role="alert" className="mt-3 text-sm text-red-600">
            {failure || execution.error}
          </p>
        )}
      </section>
      {status !== "pending" && <Activity path={path} refresh={mutate} />}
      {status === "completed" && <ResearchResults path={path} />}
    </>
  );
}

export default function SessionPage() {
  const { id } = useParams<{ id: string }>();
  return (
    <div className="page">
      <Link
        className="mb-6 inline-flex items-center gap-2 text-sm text-muted-foreground hover:text-foreground"
        href="/history"
      >
        <ArrowLeft size={15} /> Research History
      </Link>
      <Session key={id} path={sessions + "/" + encodeURIComponent(id)} />
    </div>
  );
}
