"use client";

import {
  BookOpen,
  ChevronRight,
  FileText,
  HardDrive,
  History,
  Menu,
  Moon,
  PanelLeft,
  Settings2,
  SquarePen,
  Sun,
  X,
} from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { ThemeProvider, useTheme } from "next-themes";
import { useEffect, useRef, useState } from "react";
import useSWR, { SWRConfig } from "swr";
import { recent, request, type ResearchSession } from "@/lib/api";
import { cn } from "@/lib/utils";
import { Button } from "./ui/button";

const navigation = [
  { label: "New Research", href: "/", icon: SquarePen },
  { label: "Research History", href: "/history", icon: History },
  { label: "Knowledge Base", href: "/knowledge", icon: BookOpen },
  { label: "Settings", href: "/settings", icon: Settings2 },
];

function Sidebar({ close }: { close?: () => void }) {
  const path = usePathname();
  const { data, error } = useSWR<ResearchSession[]>(recent);
  const link = ({ label, href, icon: Icon }: (typeof navigation)[number]) => (
    <Link
      key={href}
      href={href}
      onClick={close}
      aria-current={href === path ? "page" : undefined}
      className="nav-link"
    >
      <Icon size={18} />
      {label}
    </Link>
  );

  return (
    <div className="flex h-full flex-col bg-sidebar">
      <div className="flex h-[78px] shrink-0 items-center justify-between px-6">
        <Link href="/" className="flex items-center gap-2.5" onClick={close}>
          <Image src="/icon.svg" width={34} height={34} alt="" unoptimized />
          <span className="text-[19px] font-[680] tracking-[-0.05em]">
            ResearchHive <span className="font-medium">AI</span>
          </span>
        </Link>
        {close && (
          <Button
            variant="ghost"
            size="icon"
            aria-label="Close navigation"
            onClick={close}
          >
            <X size={18} />
          </Button>
        )}
      </div>
      <nav className="space-y-1 px-3.5 pt-4" aria-label="Workspace">
        {navigation.slice(0, 3).map(link)}
      </nav>
      <div className="mx-6 mt-6 mb-5 border-t" />
      <section className="min-h-0 flex-1 overflow-y-auto px-3.5">
        <h2 className="px-3 pb-3 text-[11px] font-semibold tracking-[0.1em] text-muted-foreground uppercase">
          Recent sessions
        </h2>
        {data?.map((item) => (
          <Link
            href={"/sessions/" + item.id}
            key={item.id}
            onClick={close}
            className="nav-link text-[13px]!"
            aria-current={path === "/sessions/" + item.id ? "page" : undefined}
          >
            <FileText size={15} className="shrink-0" />
            <span className="truncate">{item.question}</span>
          </Link>
        ))}
        {!data?.length && (
          <p className="px-3 text-[13px] leading-5 text-muted-foreground">
            {error
              ? "History unavailable"
              : data
                ? "No sessions yet"
                : "Loading…"}
          </p>
        )}
      </section>
      <div className="p-3.5">{link(navigation[3])}</div>
      <div className="flex items-center gap-3 border-t px-6 py-5">
        <div className="grid size-9 place-items-center rounded-lg border bg-card">
          <HardDrive size={18} />
        </div>
        <div>
          <p className="text-[13px] font-semibold">Local workspace</p>
          <p className="mt-0.5 text-xs text-muted-foreground">
            SQLite database
          </p>
        </div>
      </div>
    </div>
  );
}

export function ThemeToggle() {
  const { resolvedTheme, setTheme } = useTheme();
  return (
    <Button
      size="icon"
      variant="ghost"
      aria-label="Toggle color theme"
      title="Toggle color theme"
      onClick={() => setTheme(resolvedTheme === "dark" ? "light" : "dark")}
    >
      <Moon size={18} className="dark:hidden" />
      <Sun size={18} className="hidden dark:block" />
    </Button>
  );
}

function Topbar({
  toggle,
  collapsed,
}: {
  toggle: () => void;
  collapsed: boolean;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const path = usePathname();
  const { data, error, mutate } = useSWR<{ status: string }>("/health", {
    shouldRetryOnError: false,
  });
  // Continue normal health polling even after a server outage.
  useEffect(() => {
    const timer = window.setInterval(() => {
      if (!document.hidden) void mutate();
    }, 15000);
    return () => window.clearInterval(timer);
  }, [mutate]);
  const connected = !error && data?.status === "ok";
  return (
    <header className="flex h-16 shrink-0 items-center gap-2 border-b px-3 text-[13px] sm:gap-4 sm:px-6">
      <Button
        size="icon"
        variant="ghost"
        className="hidden md:inline-flex"
        onClick={toggle}
        aria-label="Toggle sidebar"
        aria-expanded={!collapsed}
      >
        <PanelLeft size={18} />
      </Button>
      <Button
        size="icon"
        variant="ghost"
        className="md:hidden"
        onClick={() => dialog.current?.showModal()}
        aria-label="Open navigation"
      >
        <Menu size={20} />
      </Button>
      <dialog
        ref={dialog}
        className="m-0 h-dvh max-h-dvh w-72 text-foreground backdrop:bg-black/30"
      >
        <Sidebar close={() => dialog.current?.close()} />
      </dialog>
      <div className="hidden items-center gap-3 border-l pl-5 text-muted-foreground md:flex">
        Workspace <ChevronRight size={14} />
      </div>
      <span className="font-medium">
        {navigation.find((item) => item.href === path)?.label ??
          "Research Session"}
      </span>
      <span
        role="status"
        className="ml-auto flex items-center gap-2.5 text-xs text-muted-foreground"
      >
        <span
          className={cn(
            "size-[7px] rounded-full ring-4",
            connected
              ? "bg-emerald-500 ring-emerald-500/10"
              : error
                ? "bg-red-500 ring-red-500/10"
                : "bg-amber-500 ring-amber-500/10",
          )}
        />
        <span>
          <span className="hidden sm:inline">Backend </span>
          {connected ? "connected" : error ? "offline" : "checking"}
        </span>
      </span>
      <span className="mx-0.5 h-4 border-l" />
      <ThemeToggle />
    </header>
  );
}

export function Shell({ children }: { children: React.ReactNode }) {
  const [collapsed, setCollapsed] = useState(false);
  return (
    <ThemeProvider
      attribute="class"
      defaultTheme="light"
      enableSystem={false}
      disableTransitionOnChange
    >
      <SWRConfig value={{ fetcher: request, errorRetryCount: 2 }}>
        <div className="flex min-h-dvh">
          {!collapsed && (
            <aside className="sticky top-0 hidden h-dvh w-[244px] shrink-0 border-r md:block lg:w-[252px]">
              <Sidebar />
            </aside>
          )}
          <div className="flex min-w-0 flex-1 flex-col">
            <Topbar
              toggle={() => setCollapsed(!collapsed)}
              collapsed={collapsed}
            />
            <main className="flex flex-1 flex-col px-5 sm:px-8 lg:px-12">
              {children}
            </main>
          </div>
        </div>
      </SWRConfig>
    </ThemeProvider>
  );
}
