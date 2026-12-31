"use client";
import Link from "next/link";
import {
  ArrowRight,
  Activity,
  CircleCheck,
  FileText,
  Files,
  ListChecks,
  Network,
  Plus,
} from "lucide-react";
import useSWR from "swr";
import { Button } from "@/components/ui/button";
import { Heading, Empty, Loading, useSessions } from "@/components/workspace";
import { Connection } from "@/components/shell";
import { SessionList } from "@/components/session-list";
import { LoadError } from "@/components/load-error";
import { displayDate } from "@/lib/api";
import { documents, type LibraryDocument } from "@/lib/knowledge";

export default function Overview() {
  const sessions = useSessions();
  const docs = useSWR<LibraryDocument[], Error>(documents);
  const rows = sessions.error ? undefined : sessions.data;
  const ordered = rows
    ?.slice()
    .sort((a, b) => b.updated_at.localeCompare(a.updated_at));
  const reports = ordered?.filter((r) => r.status === "completed");
  const metrics = [
    {
      label: "Total sessions",
      value: rows?.length,
      Icon: ListChecks,
      color: "text-accent",
    },
    {
      label: "Completed",
      value: reports?.length,
      Icon: CircleCheck,
      color: "text-positive",
    },
    {
      label: "Active",
      value: rows?.filter((s) => s.status === "running").length,
      Icon: Activity,
      color: "text-blue-500 dark:text-blue-300",
    },
    {
      label: "Documents",
      value: docs.error ? undefined : docs.data?.length,
      Icon: Files,
      color: "text-warn",
    },
  ];
  return (
    <div className="page space-y-5">
      <Heading
        title="Overview"
        description="Your research workspace at a glance."
      >
        <Button asChild>
          <Link href="/new">
            <Plus size={16} /> New Research
          </Link>
        </Button>
      </Heading>
      {sessions.error && (
        <LoadError error={sessions.error} retry={() => sessions.mutate()} />
      )}
      {docs.error && (
        <LoadError error={docs.error} retry={() => docs.mutate()} />
      )}
      <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
        {metrics.map(({ label, value, Icon, color }) => (
          <div key={label} className="panel">
            <div className="flex items-center justify-between gap-1 text-[13px] text-muted-foreground">
              {label}
              <Icon size={18} className={color} />
            </div>
            <p className="mt-3 text-[28px] font-semibold tracking-tight">
              {value ?? (
                <span className="text-base text-muted-foreground">
                  {sessions.isLoading || docs.isLoading
                    ? "Loading…"
                    : "Unavailable"}
                </span>
              )}
            </p>
          </div>
        ))}
      </div>
      <div className="grid items-start gap-5 xl:grid-cols-[1.55fr_1fr]">
        <section className="panel">
          <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
            <h2 className="section-title">Recent activity</h2>
            <Link
              href="/history"
              className="flex items-center gap-2 text-xs font-medium text-accent"
            >
              View history <ArrowRight size={14} />
            </Link>
          </div>
          {sessions.isLoading ? (
            <Loading />
          ) : !ordered ? (
            <p className="subtext">Activity unavailable</p>
          ) : ordered.length ? (
            <SessionList rows={ordered.slice(0, 6)} />
          ) : (
            <Empty title="No sessions yet">
              Start with a question and choose your sources.
            </Empty>
          )}
        </section>
        <div className="grid min-w-0 gap-5">
          <section className="panel">
            <h2 className="section-title">Recent reports</h2>
            {sessions.isLoading ? (
              <Loading />
            ) : !reports ? (
              <p className="subtext">Reports unavailable</p>
            ) : reports.length ? (
              <ul className="mt-2 divide-y">
                {reports.slice(0, 3).map((s) => (
                  <li key={s.id}>
                    <Link
                      className="flex items-start gap-3 py-3 hover:text-accent"
                      href={"/sessions/" + s.id}
                    >
                      <FileText size={16} className="mt-1 text-accent" />
                      <div className="min-w-0">
                        <p className="line-clamp-2 wrap-anywhere">
                          {s.question}
                        </p>
                        <p className="mt-1 text-xs text-muted-foreground">
                          {displayDate(s.updated_at)}
                        </p>
                      </div>
                    </Link>
                  </li>
                ))}
              </ul>
            ) : (
              <Empty title="No reports yet">
                Completed research will appear here.
              </Empty>
            )}
          </section>
          <Link
            href="/architecture"
            className="panel group bg-linear-to-br from-accent/10 to-card hover:border-accent/60"
          >
            <Network size={22} className="mb-4 text-accent" />
            <h2 className="section-title flex items-center justify-between">
              Agent architecture <ArrowRight size={17} />
            </h2>
            <p className="subtext mt-2">
              Explore how eight agents plan, gather evidence and verify claims.
            </p>
          </Link>
        </div>
      </div>
      <section className="panel flex flex-wrap items-center justify-between gap-4">
        <h2 className="section-title">System status</h2>
        <Connection detailed />
      </section>
    </div>
  );
}
