"use client";
import { Plus, Search } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { useSWRConfig } from "swr";
import { LoadError } from "@/components/load-error";
import { SessionList } from "@/components/session-list";
import { Button } from "@/components/ui/button";
import { Heading, Empty, Loading, useSessions } from "@/components/workspace";
import { recent, request, sessions, type ResearchSession } from "@/lib/api";

const pageSize = 10;
export default function HistoryPage() {
  const { data, error, mutate } = useSessions();
  const { mutate: refresh } = useSWRConfig();
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("");
  const [mode, setMode] = useState("");
  const [sort, setSort] = useState("newest");
  const [page, setPage] = useState(0);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState("");
  const filtered = (data ?? []).filter(
    (row) =>
      (!status || status === row.status) &&
      (!mode || mode === row.mode) &&
      row.question.toLowerCase().includes(query.trim().toLowerCase()),
  );
  if (sort === "oldest") filtered.reverse();
  const max = Math.max(0, Math.ceil(filtered.length / pageSize) - 1);
  const current = Math.min(max, page);
  async function remove(row: ResearchSession) {
    setBusy(true);
    setFailure("");
    try {
      await request(sessions + "/" + row.id, { method: "DELETE" });
      await Promise.all([mutate(), refresh(recent)]);
    } catch (err) {
      setFailure(
        err instanceof Error ? err.message : "Could not delete session.",
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="page">
      <Heading
        title="Research History"
        description="Revisit a question, review its activity or open a saved report."
      >
        <Button asChild>
          <Link href="/new">
            <Plus size={16} />
            New Research
          </Link>
        </Button>
      </Heading>
      <div
        className="mb-4 grid grid-cols-2 gap-3 xl:flex"
        onChange={() => setPage(0)}
      >
        <label className="field col-span-2 flex flex-1 items-center gap-2 bg-card">
          <Search size={16} className="text-muted-foreground" />
          <input
            type="search"
            aria-label="Search history"
            placeholder="Search questions…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            className="min-w-0 flex-1"
          />
        </label>
        <select
          className="field bg-card"
          aria-label="Status"
          value={status}
          onChange={(e) => setStatus(e.target.value)}
        >
          <option value="">All statuses</option>
          {["pending", "running", "completed", "cancelled", "failed"].map(
            (s) => (
              <option value={s} key={s}>
                {s[0].toUpperCase() + s.slice(1)}
              </option>
            ),
          )}
        </select>
        <select
          className="field bg-card"
          aria-label="Mode"
          value={mode}
          onChange={(e) => setMode(e.target.value)}
        >
          <option value="">All modes</option>
          <option value="quick">Quick</option>
          <option value="deep">Deep</option>
        </select>
        <select
          className="field bg-card"
          aria-label="Sort by date"
          value={sort}
          onChange={(e) => setSort(e.target.value)}
        >
          <option value="newest">Newest first</option>
          <option value="oldest">Oldest first</option>
        </select>
      </div>
      {failure && (
        <p role="alert" className="failure mb-3">
          {failure}
        </p>
      )}
      {error ? (
        <LoadError error={error} retry={() => mutate()} />
      ) : !data ? (
        <Loading />
      ) : (
        <section className="panel">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b pb-4">
            <h2 className="section-title">
              Sessions{" "}
              <span className="ml-1 text-muted-foreground">
                {filtered.length}
              </span>
            </h2>
            {data.some((r) => r.status === "running") && (
              <span className="text-xs text-muted-foreground">
                Cancel running sessions before deleting.
              </span>
            )}
          </div>
          {filtered.length ? (
            <SessionList
              rows={filtered.slice(
                current * pageSize,
                (current + 1) * pageSize,
              )}
              remove={remove}
              busy={busy}
            />
          ) : (
            <Empty
              title={
                data.length ? "No matching sessions" : "Your history is empty"
              }
            >
              {data.length
                ? "Try a different search or filter."
                : "Create a research session to get started."}
            </Empty>
          )}
          {max > 0 && (
            <div className="flex items-center justify-between border-t pt-4">
              <Button
                variant="outline"
                size="sm"
                onClick={() => setPage(current - 1)}
                disabled={!current}
              >
                Previous
              </Button>
              <span className="subtext">
                {current + 1} / {max + 1}
              </span>
              <Button
                variant="outline"
                size="sm"
                onClick={() => setPage(current + 1)}
                disabled={current === max}
              >
                Next
              </Button>
            </div>
          )}
        </section>
      )}
    </div>
  );
}
