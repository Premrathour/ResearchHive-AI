"use client";
import {
  BookOpen,
  ChartColumn,
  ChevronRight,
  FileText,
  History,
  LayoutDashboard,
  Menu,
  Moon,
  Network,
  PanelLeft,
  Settings2,
  SquarePen,
  Sun,
  X,
  HardDrive,
} from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { ThemeProvider, useTheme } from "next-themes";
import { useRef, useState, useEffect } from "react";
import useSWR, { SWRConfig } from "swr";
import { type Config, recent, request, type ResearchSession } from "@/lib/api";
import { retrievalConfig, type RetrievalConfig } from "@/lib/knowledge";
import { cn } from "@/lib/utils";
import { Button } from "./ui/button";
import { Brand } from "./brand";

const navigation = [
  { label: "Overview", href: "/overview", icon: LayoutDashboard },
  { label: "New Research", href: "/new", icon: SquarePen },
  { label: "Research History", href: "/history", icon: History },
  { label: "Knowledge Base", href: "/knowledge", icon: BookOpen },
  { label: "Agent Architecture", href: "/architecture", icon: Network },
  { label: "Evaluation", href: "/evaluation", icon: ChartColumn },
  { label: "Settings", href: "/settings", icon: Settings2 },
];
function Sidebar({ close }: { close?: () => void }) {
  const path = usePathname();
  const { data, error } = useSWR<ResearchSession[]>(recent);
  return (
    <div className="flex h-full flex-col bg-sidebar">
      <div
        className="flex h-16 shrink-0 items-center justify-between border-b px-5"
        onClick={close}
      >
        <Brand />
        {close && (
          <Button
            variant="ghost"
            size="icon"
            aria-label="Close navigation"
            onClick={close}
          >
            <X size={19} />
          </Button>
        )}
      </div>
      <nav className="grid gap-1 p-3 pt-6" aria-label="Workspace">
        {navigation.map(({ label, href, icon: Icon }) => (
          <Link
            key={href}
            className="nav-link"
            href={href}
            aria-current={path === href ? "page" : undefined}
            onClick={close}
          >
            <Icon size={17} />
            {label}
          </Link>
        ))}
      </nav>
      <section className="mx-3 mt-3 min-h-0 flex-1 overflow-y-auto border-t pt-5">
        <h2 className="eyebrow mb-2 px-3 text-muted-foreground">
          Recent sessions
        </h2>
        {data?.map((s) => (
          <Link
            href={"/sessions/" + s.id}
            onClick={close}
            key={s.id}
            className="nav-link text-[13px]"
            aria-current={path === "/sessions/" + s.id ? "page" : undefined}
          >
            <FileText size={15} />
            <span className="truncate">{s.question}</span>
          </Link>
        ))}
        {!data?.length && (
          <p className="px-3 py-2 text-xs text-muted-foreground">
            {error
              ? "History unavailable"
              : data
                ? "No sessions yet"
                : "Loading…"}
          </p>
        )}
      </section>
      <div className="flex items-center gap-3 border-t p-5">
        <div className="icon-tile size-9">
          <HardDrive size={17} />
        </div>
        <div>
          <p className="text-[13px] font-medium">Local workspace</p>
          <p className="text-xs text-muted-foreground">SQLite · Qdrant</p>
        </div>
      </div>
    </div>
  );
}
export function ThemeToggle() {
  const { resolvedTheme, setTheme } = useTheme();
  return (
    <Button
      variant="ghost"
      size="icon"
      title="Toggle color theme"
      aria-label="Toggle color theme"
      onClick={() => setTheme(resolvedTheme === "dark" ? "light" : "dark")}
    >
      <Sun className="hidden dark:block" size={18} />
      <Moon className="dark:hidden" size={18} />
    </Button>
  );
}
export function Connection({ detailed = false }: { detailed?: boolean }) {
  const { data, error, mutate } = useSWR<{ status: string }>("/health", {
    shouldRetryOnError: false,
  });
  const { data: config, error: configError } = useSWR<Config>("/config");
  const { data: retrieval, error: probeError } = useSWR<RetrievalConfig>(
    retrievalConfig,
    { refreshInterval: 30000 },
  );
  useEffect(() => {
    const id = window.setInterval(() => {
      if (!document.hidden) void mutate();
    }, 15000);
    return () => window.clearInterval(id);
  }, [mutate]);
  const ok = !error && data?.status === "ok";
  const status = probeError ? null : retrieval?.ollama_status;
  const model =
    error || configError
      ? "Model unavailable"
      : config?.provider === "mock"
        ? "Mock LLM"
        : config?.provider === "openai"
          ? "External adapter"
          : status === "available"
            ? "Ollama available"
            : status === "missing_model"
              ? "Model missing"
              : status === "unreachable"
                ? "Ollama offline"
                : "Model unchecked";
  return (
    <div
      className={cn(
        "flex gap-4 text-xs text-muted-foreground",
        detailed ? "flex-wrap" : "items-center",
      )}
    >
      <span role="status" className="flex items-center gap-2">
        <i
          className={cn(
            "dot",
            ok ? "text-positive" : error ? "text-danger" : "text-warn",
          )}
        />
        <span>Backend {ok ? "connected" : error ? "offline" : "checking"}</span>
      </span>
      <span
        className={cn(
          "items-center gap-2",
          detailed ? "flex" : "hidden lg:flex",
        )}
      >
        <i
          className={cn(
            "dot",
            !error && !configError && status === "available"
              ? "text-positive"
              : status === "unreachable"
                ? "text-danger"
                : "text-accent",
          )}
        />
        {model}
      </span>
    </div>
  );
}
function Frame({ children }: { children: React.ReactNode }) {
  const [collapsed, setCollapsed] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const path = usePathname();
  if (path === "/") return children;
  return (
    <div className="flex min-h-dvh">
      {!collapsed && (
        <aside className="sticky top-0 hidden h-dvh w-[232px] shrink-0 border-r md:block xl:w-[250px]">
          <Sidebar />
        </aside>
      )}
      <div className="min-w-0 flex-1">
        <header className="workspace-header sticky top-0 z-20 flex h-16 items-center gap-2 border-b bg-background px-3 md:px-5">
          <Button
            className="hidden md:inline-flex"
            size="icon"
            variant="ghost"
            aria-label="Toggle sidebar"
            aria-expanded={!collapsed}
            onClick={() => setCollapsed(!collapsed)}
          >
            <PanelLeft size={18} />
          </Button>
          <Button
            className="md:hidden"
            size="icon"
            variant="ghost"
            aria-label="Open navigation"
            onClick={() => dialog.current?.showModal()}
          >
            <Menu size={20} />
          </Button>
          <dialog
            ref={dialog}
            aria-label="Workspace navigation"
            className="m-0 h-dvh max-h-dvh w-72"
          >
            <Sidebar close={() => dialog.current?.close()} />
          </dialog>
          <span className="hidden items-center gap-3 text-[13px] text-muted-foreground sm:flex">
            Workspace <ChevronRight size={14} />
          </span>
          <span className="truncate text-[13px] font-medium">
            {navigation.find((n) => n.href === path)?.label ??
              "Research session"}
          </span>
          <div className="ml-auto shrink-0">
            <Connection />
          </div>
          <span className="mx-1 h-4 border-l" />
          <ThemeToggle />
        </header>
        <main>{children}</main>
      </div>
    </div>
  );
}
export function Shell({ children }: { children: React.ReactNode }) {
  return (
    <ThemeProvider
      attribute="class"
      defaultTheme="dark"
      enableSystem={false}
      disableTransitionOnChange
    >
      <SWRConfig value={{ fetcher: request, errorRetryCount: 2 }}>
        <Frame>{children}</Frame>
      </SWRConfig>
    </ThemeProvider>
  );
}
