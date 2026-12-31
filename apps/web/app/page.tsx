import Link from "next/link";
import {
  ArrowRight,
  ArrowUpRight,
  BookOpenCheck,
  FileStack,
  GitFork,
  Network,
  ShieldCheck,
  Waypoints,
} from "lucide-react";
import {
  siGithub,
  siOllama,
  siNextdotjs,
  siFastapi,
  siQdrant,
  siLanggraph,
  siSqlite,
} from "simple-icons";
import { Brand } from "@/components/brand";
import { HiveIllustration } from "@/components/hive-illustration";
import { ThemeToggle } from "@/components/shell";
import { Button } from "@/components/ui/button";
import { repository } from "@/lib/api";

const features = [
  {
    Icon: Network,
    title: "Multi-agent research",
    text: "Eight specialized agents plan, search, analyze and verify each question in a LangGraph workflow.",
  },
  {
    Icon: FileStack,
    title: "Unified sources",
    text: "Combine web results, academic papers and the pages of your own PDFs in one research session.",
  },
  {
    Icon: BookOpenCheck,
    title: "Traceable evidence",
    text: "Follow each citation back to its original passage. Inspect conflicting evidence and unresolved claims.",
  },
  {
    Icon: ShieldCheck,
    title: "Private by design",
    text: "Run document research offline with local models. Keep PDFs, embeddings and reports on your device.",
  },
];
const stages = [
  [
    "Plan",
    "The supervisor sets limits. The planner turns your question into focused queries.",
  ],
  [
    "Retrieve",
    "Web, academic and document agents search your selected sources in parallel.",
  ],
  [
    "Verify",
    "Analysis extracts claims. Verification checks for support and conflicting evidence.",
  ],
  [
    "Report",
    "The report agent organizes findings and adds validated references to the Markdown.",
  ],
];
export default function Landing() {
  return (
    <div className="landing">
      <header className="border-b border-border/80">
        <div className="container-hive flex h-[74px] items-center justify-between gap-1 min-[360px]:gap-4">
          <Brand />
          <nav
            aria-label="Page sections"
            className="hidden items-center gap-9 text-sm text-muted-foreground lg:flex"
          >
            <a href="#features">Features</a>
            <a href="#workflow">How it works</a>
            <Link href="/architecture">Architecture</Link>
          </nav>
          <div className="flex items-center gap-2 sm:gap-4">
            <a
              href={repository}
              target="_blank"
              rel="noopener noreferrer"
              className="hidden items-center gap-2 text-sm text-muted-foreground sm:flex"
            >
              <svg
                aria-hidden="true"
                width="18"
                height="18"
                viewBox="0 0 24 24"
                fill="currentColor"
              >
                <path d={siGithub.path} />
              </svg>{" "}
              GitHub
            </a>
            <div className="hidden w-px h-5 bg-border sm:block" />
            <ThemeToggle />
            <Button
              asChild
              variant="outline"
              className="h-9 px-3 max-sm:text-xs"
            >
              <Link href="/overview">
                Dashboard{" "}
                <ArrowUpRight className="max-[360px]:hidden" size={15} />
              </Link>
            </Button>
          </div>
        </div>
      </header>
      <main>
        <section className="relative overflow-hidden">
          <div className="container-hive hero">
            <div className="relative z-10">
              <div className="inline-flex items-center gap-2 rounded-full border border-accent/30 bg-accent/8 px-3 py-1.5 text-xs font-medium text-accent">
                <Waypoints size={15} /> Multi-agent research platform
              </div>
              <h1 className="hero-title">
                From questions to
                <br />
                <span>evidence-backed</span>
                <br />
                intelligence.
              </h1>
              <p className="max-w-[485px] text-[16px] leading-[1.65] text-muted-foreground sm:text-[17px]">
                Eight AI agents work together to explore the web, academic
                papers and your documents, then deliver a report with citations
                you can verify.
              </p>
              <div className="mt-8 flex flex-wrap items-center gap-3">
                <Button asChild className="h-12 px-6 max-sm:px-4">
                  <Link href="/new">
                    Start Research <ArrowRight size={17} />
                  </Link>
                </Button>
                <Button
                  asChild
                  variant="outline"
                  className="h-12 px-5 max-sm:px-3"
                >
                  <Link href="/architecture">
                    <GitFork size={16} /> Explore agents
                  </Link>
                </Button>
              </div>
              <div className="mt-6 flex items-center gap-2 text-[13px] text-muted-foreground">
                <ShieldCheck size={16} /> Local-first{" "}
                <span className="mx-1">·</span> No API keys required
              </div>
            </div>
            <HiveIllustration />
          </div>
        </section>
        <section aria-label="Technology stack" className="border-y bg-card/45">
          <div className="container-hive flex flex-wrap items-center justify-between gap-6 py-8 max-sm:justify-center">
            <span className="eyebrow text-muted-foreground max-md:hidden">
              Built with
            </span>
            {[
              siLanggraph,
              siOllama,
              siNextdotjs,
              siFastapi,
              siQdrant,
              siSqlite,
            ].map((tech) => (
              <span
                key={tech.slug}
                className="inline-flex items-center gap-2 text-[18px] font-semibold tracking-[-.04em] text-foreground/65 max-sm:w-[38%] max-sm:text-base"
              >
                <svg
                  aria-hidden="true"
                  width="26"
                  height="26"
                  fill="currentColor"
                  viewBox="0 0 24 24"
                >
                  <path d={tech.path} />
                </svg>
                {tech.title}
              </span>
            ))}
          </div>
        </section>
        <section className="container-hive py-20" id="features">
          <p className="eyebrow">Platform features</p>
          <h2 className="mt-3 text-3xl font-semibold tracking-tight sm:text-4xl">
            Research you can trace.
          </h2>
          <div className="mt-9 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {features.map(({ Icon, title, text }) => (
              <article key={title} className="panel">
                <div className="icon-tile">
                  <Icon size={22} />
                </div>
                <h3 className="mt-6 mb-2 text-base font-semibold">{title}</h3>
                <p className="subtext">{text}</p>
              </article>
            ))}
          </div>
        </section>
        <section id="workflow" className="border-t bg-card/50">
          <div className="container-hive grid gap-12 py-20 md:grid-cols-2">
            <div>
              <div className="eyebrow">How it works</div>
              <h2 className="my-4 text-3xl font-semibold tracking-tight sm:text-4xl">
                Follow the research.
              </h2>
              <p className="subtext max-w-sm">
                Watch each agent work, see when it revisits a gap and inspect
                the evidence behind your report.
              </p>
              <Button asChild className="mt-6">
                <Link href="/new">
                  Start Research <ArrowRight size={16} />
                </Link>
              </Button>
            </div>
            <ol className="grid gap-7">
              {stages.map(([title, text], i) => (
                <li key={title} className="flex gap-5">
                  <span className="font-mono text-sm text-accent">
                    0{i + 1}
                  </span>
                  <div>
                    <h3 className="font-semibold">{title}</h3>
                    <p className="subtext mt-1">{text}</p>
                  </div>
                </li>
              ))}
            </ol>
          </div>
        </section>
      </main>
      <footer className="border-t">
        <div className="container-hive flex flex-wrap items-center justify-between gap-6 py-8">
          <Brand />
          <div className="flex flex-wrap gap-6 text-sm text-muted-foreground">
            <Link href="/overview">Dashboard</Link>
            <Link href="/architecture">Architecture</Link>
            <a href={repository} className="flex items-center gap-2">
              GitHub <ArrowUpRight size={14} />
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
}
