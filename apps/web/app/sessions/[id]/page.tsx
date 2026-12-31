"use client";
import Link from "next/link";
import { ArrowLeft, FileText, Network, Square } from "lucide-react";
import { useParams } from "next/navigation";
import { useState } from "react";
import useSWR from "swr";
import { Timeline, useActivity } from "@/components/activity";
import { AgentGraph } from "@/components/agent-graph";
import { LoadError } from "@/components/load-error";
import { ResearchForm } from "@/components/research-form";
import { ResearchResults } from "@/components/research-results";
import { Button } from "@/components/ui/button";
import { Badge, Loading } from "@/components/workspace";
import { request, displayDate, sessions, type Run } from "@/lib/api";

function ActiveSession({
  run,
  path,
  refresh,
}: {
  run: Run;
  path: string;
  refresh: () => Promise<unknown>;
}) {
  const { events, connection } = useActivity(path, refresh);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState("");
  const [workflow, setWorkflow] = useState(false);
  const completed = run.status === "completed";
  const replaying = run.status !== "running" && connection !== "Saved history";
  async function cancel() {
    setBusy(true);
    setFailure("");
    try {
      await request(path + "/cancel", { method: "POST" });
    } catch (err) {
      setFailure(err instanceof Error ? err.message : "Could not cancel.");
    } finally {
      await refresh();
      setBusy(false);
    }
  }
  return (
    <>
      <div className="report-controls my-5 flex flex-wrap items-center gap-3">
        {completed && (
          <div className="inline-flex rounded-xl bg-muted p-1">
            <Button
              size="sm"
              variant={workflow ? "ghost" : "outline"}
              aria-pressed={!workflow}
              onClick={() => setWorkflow(false)}
            >
              <FileText size={15} />
              Report
            </Button>
            <Button
              size="sm"
              variant={workflow ? "outline" : "ghost"}
              aria-pressed={workflow}
              onClick={() => setWorkflow(true)}
            >
              <Network size={15} />
              Workflow & activity
            </Button>
          </div>
        )}
        {run.status === "running" && (
          <Button
            variant="outline"
            disabled={busy}
            className="text-danger"
            onClick={cancel}
          >
            <Square size={14} />
            Cancel research
          </Button>
        )}
        <p className="text-xs text-muted-foreground">
          {run.execution.source_types?.join(" · ")}{" "}
          {run.execution.iteration
            ? " · Round " + (run.execution.iteration + 1)
            : ""}
        </p>
        {completed && !workflow && (
          <span className="ml-auto text-xs text-muted-foreground">
            {replaying ? connection : events.length + " saved events"}
          </span>
        )}
      </div>
      {failure && (
        <p role="alert" className="failure mb-4">
          {failure}
        </p>
      )}
      {run.execution.error && (
        <p className="notice mb-4">{run.execution.error}</p>
      )}
      {run.execution.warnings?.map((message) => (
        <p className="notice mb-4" key={message}>
          {message}
        </p>
      ))}
      {run.partial && (
        <p className="mb-4 text-sm text-warn">
          Partial results. Review the limitations and unresolved claims before
          using these findings.
        </p>
      )}
      {completed && !workflow ? (
        <ResearchResults path={path} />
      ) : (
        <div className="grid gap-5">
          {replaying ? (
            <Loading label="Loading agent history" />
          ) : (
            <AgentGraph run={run} events={events} />
          )}
          <div className="grid items-start gap-5 lg:grid-cols-[1.5fr_1fr]">
            <Timeline events={events} connection={connection} />
            <section className="panel">
              <h2 className="section-title">Research plan</h2>
              {!run.tasks.length && (
                <p className="subtext mt-3">No tasks recorded yet.</p>
              )}
              <ol className="mt-2 divide-y">
                {run.tasks.map((task) => (
                  <li className="space-y-2 py-3" key={task.id}>
                    <Badge status={task.status} />
                    <p className="subtext wrap-anywhere">{task.description}</p>
                  </li>
                ))}
              </ol>
            </section>
          </div>
        </div>
      )}
    </>
  );
}
function Session({ path }: { path: string }) {
  const { data, error, mutate } = useSWR<Run, Error>(path + "/status", {
    refreshInterval: (run) => (run?.status === "running" ? 4000 : 0),
  });
  if (!data && error) return <LoadError error={error} retry={() => mutate()} />;
  if (!data) return <Loading label="Loading session" />;
  return (
    <>
      {error && (
        <div className="mb-4">
          <p className="notice" role="status">
            Showing the last saved session status.
          </p>
          <LoadError error={error} retry={() => mutate()} />
        </div>
      )}
      <div className="session-heading">
        <div className="mb-4 flex flex-wrap items-center gap-2">
          <Badge status={data.status} />
          {data.partial && <Badge status="partial" />}
          <span className="tag capitalize">{data.mode} research</span>
          <span className="text-xs text-muted-foreground">
            {displayDate(data.created_at)}
          </span>
        </div>
        <h1>{data.question}</h1>
        <p className="subtext mt-3 mb-6">{data.execution.runtime}</p>
      </div>
      {data.status === "pending" ? (
        <ResearchForm pending={data} refresh={mutate} />
      ) : (
        <ActiveSession run={data} path={path} refresh={mutate} />
      )}
    </>
  );
}
export default function SessionPage() {
  const { id } = useParams<{ id: string }>();
  return (
    <div className="page session-page">
      <Link
        className="mb-6 inline-flex items-center gap-2 text-[13px] text-muted-foreground hover:text-foreground"
        href="/history"
      >
        <ArrowLeft size={15} />
        Research History
      </Link>
      <Session key={id} path={sessions + "/" + encodeURIComponent(id)} />
    </div>
  );
}
