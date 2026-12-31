"use client";
import { type ReactNode, useRef } from "react";
import { Inbox, Trash2, X } from "lucide-react";
import useSWR from "swr";
import { fetchSessions, sessionIndex } from "@/lib/api";
import { Button } from "./ui/button";
import { cn } from "@/lib/utils";

export function useSessions() {
  return useSWR(sessionIndex, fetchSessions, {
    refreshInterval: (rows) =>
      rows?.some((s) => s.status === "running") ? 6000 : 30000,
  });
}
export function Heading({
  title,
  description,
  children,
}: {
  title: string;
  description?: string;
  children?: ReactNode;
}) {
  return (
    <div className="mb-7 flex flex-wrap items-center justify-between gap-4">
      <div className="min-w-0">
        <h1>{title}</h1>
        {description && <p className="subtext mt-2">{description}</p>}
      </div>
      {children}
    </div>
  );
}
export function Loading({ label = "Loading workspace" }: { label?: string }) {
  return (
    <div role="status" className="panel space-y-4 animate-pulse">
      <span className="sr-only">{label}</span>
      {[36, 88, 72].map((w) => (
        <div
          key={w}
          className="h-4 rounded-md bg-muted"
          style={{ width: w + "%" }}
        />
      ))}
    </div>
  );
}
export function Empty({
  title,
  children,
}: {
  title: string;
  children?: ReactNode;
}) {
  return (
    <div className="grid justify-items-center gap-2 px-5 py-10 text-center">
      <Inbox size={26} className="mb-1 text-muted-foreground" />
      <h3 className="font-medium">{title}</h3>
      <div className="subtext max-w-sm">{children}</div>
    </div>
  );
}
export function Badge({ status }: { status: string }) {
  return (
    <span
      className={cn(
        "tag capitalize",
        ["running", "pending"].includes(status) && "bg-accent/10 text-accent",
        ["completed", "supported", "ready"].includes(status) &&
          "bg-positive/10 text-positive",
        ["failed", "contradicted"].includes(status) &&
          "bg-danger/10 text-danger",
        ["needs_ocr", "partial", "insufficient_evidence"].includes(status) &&
          "bg-warn/10 text-warn",
      )}
    >
      <span className={cn("dot", status === "running" && "animate-pulse")} />
      {status.replaceAll("_", " ")}
    </span>
  );
}
export function Remove({
  title,
  details,
  confirm,
  disabled,
}: {
  title: string;
  details: string;
  confirm: () => void;
  disabled?: boolean;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  return (
    <>
      <Button
        variant="ghost"
        size="icon"
        disabled={disabled}
        aria-label={"Delete " + title}
        onClick={() => dialog.current?.showModal()}
        className="text-muted-foreground hover:text-danger"
      >
        <Trash2 size={16} />
      </Button>
      <dialog
        ref={dialog}
        aria-label="Confirm deletion"
        className="panel w-[min(410px,90vw)]"
      >
        <div className="flex items-center justify-between">
          <h2 className="section-title">Confirm deletion</h2>
          <Button
            size="icon"
            variant="ghost"
            onClick={() => dialog.current?.close()}
            aria-label="Close"
          >
            <X size={18} />
          </Button>
        </div>
        <p className="my-4 line-clamp-3 wrap-anywhere font-medium">{title}</p>
        <p className="subtext">{details}</p>
        <div className="mt-6 flex justify-end gap-3">
          <Button variant="outline" onClick={() => dialog.current?.close()}>
            Cancel
          </Button>
          <Button
            variant="outline"
            className="border-danger/25 bg-danger/10 text-danger"
            onClick={() => {
              dialog.current?.close();
              confirm();
            }}
          >
            Delete
          </Button>
        </div>
      </dialog>
    </>
  );
}
