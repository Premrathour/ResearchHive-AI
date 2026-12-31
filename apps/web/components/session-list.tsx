"use client";
import Link from "next/link";
import { ArrowUpRight, Layers3, Zap } from "lucide-react";
import { displayDate, type ResearchSession } from "@/lib/api";
import { Badge, Remove } from "./workspace";

export function SessionList({
  rows,
  remove,
  busy,
}: {
  rows: ResearchSession[];
  remove?: (row: ResearchSession) => void;
  busy?: boolean;
}) {
  return (
    <ul className="divide-y">
      {rows.map((row) => {
        const Icon = row.mode === "quick" ? Zap : Layers3;
        return (
          <li key={row.id} className="flex items-center gap-1">
            <Link
              href={"/sessions/" + row.id}
              className="group flex min-w-0 flex-1 items-center gap-3 py-4"
            >
              <span className="icon-tile hidden size-9 sm:grid">
                <Icon size={16} />
              </span>
              <div className="min-w-0 flex-1">
                <p className="line-clamp-2 wrap-anywhere font-medium group-hover:text-accent">
                  {row.question}
                </p>
                <p className="mt-1.5 flex flex-wrap items-center gap-x-2 text-xs text-muted-foreground">
                  <span className="capitalize">{row.mode}</span> ·{" "}
                  {displayDate(row.created_at)}
                </p>
              </div>
              <Badge status={row.status} />
              <ArrowUpRight
                size={15}
                className="hidden text-muted-foreground lg:block"
              />
            </Link>
            {remove && (
              <Remove
                disabled={busy || row.status === "running"}
                title={row.question}
                details="This permanently deletes the session, report, citations and events. Uploaded PDFs stay in your library."
                confirm={() => remove(row)}
              />
            )}
          </li>
        );
      })}
    </ul>
  );
}
