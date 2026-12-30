"use client";

import Link from "next/link";
import { ArrowLeft, Clock3 } from "lucide-react";
import { useParams } from "next/navigation";
import useSWR from "swr";
import { LoadError } from "@/components/load-error";
import { displayDate, sessions, type ResearchSession } from "@/lib/api";

export default function SessionPage() {
  const { id } = useParams<{ id: string }>();
  const { data, error, mutate } = useSWR<ResearchSession, Error>(
    sessions + "/" + encodeURIComponent(id),
  );
  return (
    <div className="page">
      <Link
        className="mb-6 inline-flex items-center gap-2 text-sm text-muted-foreground hover:text-foreground"
        href="/history"
      >
        <ArrowLeft size={15} /> Research History
      </Link>
      {error ? (
        <LoadError error={error} retry={() => mutate()} />
      ) : !data ? (
        <p>Loading session…</p>
      ) : (
        <>
          <h1 className="wrap-anywhere">{data.question}</h1>
          <p className="mt-4 text-sm text-muted-foreground">
            <span className="capitalize">{data.mode}</span> research · Saved{" "}
            {displayDate(data.created_at)}
          </p>
          <section className="panel">
            <h2 className="flex items-center gap-2 font-semibold capitalize">
              <Clock3 size={18} className="text-amber-500" />
              {data.status}
            </h2>
            {data.status === "pending" && (
              <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
                Your question is saved. Agent execution is not available yet. No
                research has run.
              </p>
            )}
          </section>
        </>
      )}
    </div>
  );
}
