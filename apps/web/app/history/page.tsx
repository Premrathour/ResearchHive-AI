"use client";

import { ArrowUpRight, History, Plus } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import useSWR from "swr";
import { LoadError } from "@/components/load-error";
import { Button } from "@/components/ui/button";
import { displayDate, sessions, type ResearchSession } from "@/lib/api";

const pageSize = 20;

export default function HistoryPage() {
  const [offset, setOffset] = useState(0);
  const { data, error, mutate } = useSWR<ResearchSession[], Error>(
    sessions + "?limit=" + (pageSize + 1) + "&offset=" + offset,
  );
  return (
    <div className="page">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1>Research History</h1>
        <Button asChild>
          <Link href="/">
            <Plus size={16} />
            New Research
          </Link>
        </Button>
      </div>
      {error ? (
        <LoadError error={error} retry={() => mutate()} />
      ) : !data ? (
        <p className="mt-6">Loading sessions…</p>
      ) : data.length === 0 ? (
        <div className="panel text-center">
          <History className="mx-auto mb-3" size={24} />
          <p>
            {offset
              ? "No more sessions."
              : "Create a session to see your research history here."}
          </p>
        </div>
      ) : (
        <ul className="mt-7 divide-y overflow-hidden rounded-2xl border bg-card">
          {data.slice(0, pageSize).map((item) => (
            <li key={item.id}>
              <Link
                href={"/sessions/" + item.id}
                className="flex items-center justify-between gap-4 p-5 hover:bg-muted"
              >
                <div className="min-w-0">
                  <p className="line-clamp-2 font-medium wrap-anywhere">
                    {item.question}
                  </p>
                  <p className="mt-2 text-[13px] text-muted-foreground">
                    <span className="capitalize">
                      {item.mode} · {item.status}
                    </span>{" "}
                    · {displayDate(item.created_at)}
                  </p>
                </div>
                <ArrowUpRight className="shrink-0" size={17} />
              </Link>
            </li>
          ))}
        </ul>
      )}
      {(offset > 0 || (data && data.length > pageSize)) && (
        <div className="mt-5 flex justify-between">
          <Button
            variant="outline"
            disabled={!offset}
            onClick={() => setOffset(offset - pageSize)}
          >
            Newer
          </Button>
          <Button
            variant="outline"
            disabled={!data || data.length <= pageSize}
            onClick={() => setOffset(offset + pageSize)}
          >
            Older
          </Button>
        </div>
      )}
    </div>
  );
}
