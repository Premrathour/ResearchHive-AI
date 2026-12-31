"use client";
import { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, CircleDot, Radio } from "lucide-react";
import { agents, type Agent } from "@/lib/agents";
import { eventStream, type AgentEvent } from "@/lib/api";
import { cn } from "@/lib/utils";

const endTypes = new Set([
  "research_completed",
  "research_failed",
  "research_cancelled",
]);
export function useActivity(path: string, refresh: () => void) {
  const [events, setEvents] = useState<AgentEvent[]>([]);
  const [connection, setConnection] = useState("Connecting");
  useEffect(() => {
    let closed = false;
    const seen = new Set<string>();
    let source: EventSource;
    let retry: number | undefined;
    function connect() {
      source = eventStream(path);
      source.onopen = () => {
        if (!closed) setConnection("Connected");
      };
      source.onerror = () => {
        if (closed) return;
        setConnection("Reconnecting");
        // Native retries include Last-Event-ID. Re-open fatal connections from history.
        if (source.readyState === EventSource.CLOSED)
          retry = window.setTimeout(connect, 4000);
      };
      source.onmessage = (message) => {
        if (closed) return;
        const row: AgentEvent = JSON.parse(message.data);
        if (seen.has(row.id)) return;
        seen.add(row.id);
        setEvents((previous) => [...previous, row]);
        if (endTypes.has(row.event_type)) {
          closed = true;
          source.close();
          setConnection("Saved history");
          refresh();
        }
      };
    }
    connect();
    return () => {
      closed = true;
      source.close();
      window.clearTimeout(retry);
    };
  }, [path, refresh]);
  return { events, connection };
}

export function Timeline({
  events,
  connection,
}: {
  events: AgentEvent[];
  connection: string;
}) {
  return (
    <section className="panel">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <h2 className="section-title">Agent activity</h2>
        <span className="tag">
          <Radio size={14} />
          {connection}
        </span>
      </div>
      {connection === "Reconnecting" && (
        <p role="status" className="mb-3 text-sm text-warn">
          Event stream interrupted. Retrying automatically…
        </p>
      )}
      <ol
        aria-label="Agent events"
        aria-live="polite"
        className="max-h-[440px] overflow-y-auto pr-2"
      >
        {!events.length && (
          <li className="subtext">Waiting for saved events…</li>
        )}
        {events
          .slice()
          .reverse()
          .map((e) => {
            const failed = e.event_type.endsWith("_failed");
            const done = e.event_type.endsWith("_completed");
            const Icon = failed
              ? AlertTriangle
              : done
                ? CheckCircle2
                : CircleDot;
            return (
              <li
                key={e.id}
                className="relative flex gap-3 pb-4 text-sm before:absolute before:top-5 before:bottom-0 before:left-[7px] before:border-l last:before:hidden"
              >
                <Icon
                  size={15}
                  className={cn(
                    "mt-1",
                    failed
                      ? "text-danger"
                      : done
                        ? "text-positive"
                        : "text-accent",
                  )}
                />
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap justify-between gap-x-3">
                    <span className="font-medium">
                      {agents[e.agent as Agent]?.label ?? e.agent}
                    </span>
                    <time
                      className="text-xs tabular-nums text-muted-foreground"
                      dateTime={e.created_at}
                      title={new Date(e.created_at).toLocaleString()}
                    >
                      {new Date(e.created_at).toLocaleTimeString()}
                    </time>
                  </div>
                  <p className="mt-1 text-[13px] leading-relaxed text-muted-foreground">
                    {e.message}
                  </p>
                </div>
              </li>
            );
          })}
      </ol>
    </section>
  );
}
