import {
  ArrowUpRight,
  Cpu,
  HeartPulse,
  Leaf,
  Orbit,
  RefreshCw,
  Scale,
  Waves,
} from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";

const topics = [
  {
    label: "Technology",
    icon: Cpu,
    color: "bg-[#efecff] text-[#7055b2]",
    question: "How are small language models changing edge computing?",
  },
  {
    label: "Climate",
    icon: Leaf,
    color: "bg-[#e5f3e8] text-[#397652]",
    question: "What are the most promising methods for carbon capture?",
  },
  {
    label: "Health",
    icon: HeartPulse,
    color: "bg-[#ffebe5] text-[#bd5b42]",
    question: "How does sleep quality affect long-term memory?",
  },
  {
    label: "Oceans",
    icon: Waves,
    color: "bg-[#e5efff] text-[#366599]",
    question: "How do marine heatwaves affect coral reef recovery?",
  },
  {
    label: "Policy",
    icon: Scale,
    color: "bg-[#fff1d4] text-[#925c1a]",
    question: "Which policies make housing more affordable in cities?",
  },
  {
    label: "Space",
    icon: Orbit,
    color: "bg-[#f4eafa] text-[#8d4997]",
    question: "What can exoplanet atmospheres tell us about habitability?",
  },
];

export function Suggestions({
  onSelect,
}: {
  onSelect: (question: string) => void;
}) {
  const [start, setStart] = useState(0);
  return (
    <section className="mt-8 sm:mt-10">
      <div className="mb-3 flex items-center justify-between">
        <h2 className="text-sm font-semibold">Try an example</h2>
        <Button
          size="sm"
          variant="ghost"
          className="-mr-2 text-xs"
          onClick={() => setStart((start + 3) % topics.length)}
        >
          <RefreshCw size={13} /> Refresh
        </Button>
      </div>
      <div className="grid gap-3 lg:grid-cols-3">
        {topics
          .slice(start, start + 3)
          .map(({ label, icon: Icon, color, question }) => (
            <button
              key={label}
              onClick={() => onSelect(question)}
              className="group rounded-2xl border bg-card p-4 text-left transition hover:-translate-y-0.5 hover:border-foreground/25 hover:shadow-sm sm:p-[18px]"
            >
              <span className="mb-3 flex items-center gap-2.5 text-[13px] font-semibold">
                <span
                  className={
                    "grid size-8 place-items-center rounded-[9px] " + color
                  }
                >
                  <Icon size={17} />
                </span>
                {label}
                <ArrowUpRight
                  size={16}
                  className="ml-auto text-muted-foreground transition group-hover:text-foreground"
                />
              </span>
              <span className="block text-[14px] leading-[1.55] text-foreground/80">
                {question}
              </span>
            </button>
          ))}
      </div>
    </section>
  );
}
