import {
  BookOpen,
  BrainCircuit,
  FileCheck2,
  FileSearch,
  Globe2,
  ListTree,
  ScanSearch,
  ShieldCheck,
  Waypoints,
} from "lucide-react";
import type { AgentEvent, Run, Kind } from "./api";

export const agents = {
  supervisor: {
    label: "Supervisor",
    icon: Waypoints,
    detail:
      "Enforces time and source limits, routes gaps back to retrieval and decides when to write the report.",
    x: 0,
    y: 132,
  },
  planner: {
    label: "Planning",
    icon: ListTree,
    detail:
      "Turns the question into focused objectives and searches within the selected source types.",
    x: 232,
    y: 132,
  },
  web: {
    label: "Web research",
    icon: Globe2,
    detail:
      "Searches the web with the configured provider and preserves URLs and excerpts.",
    x: 474,
    y: 0,
  },
  academic: {
    label: "Academic research",
    icon: BookOpen,
    detail:
      "Finds scholarly publications and preserves available abstracts, authors and publication identifiers.",
    x: 474,
    y: 132,
  },
  pdf: {
    label: "Document intelligence",
    icon: FileSearch,
    detail:
      "Retrieves relevant passages only from selected PDFs, preserving document and page numbers.",
    x: 474,
    y: 264,
  },
  aggregate: {
    label: "Evidence merge",
    icon: ScanSearch,
    detail:
      "A deterministic join ranks and deduplicates passages. If a repeat search adds nothing, control returns to the supervisor.",
    x: 715,
    y: 132,
  },
  analysis: {
    label: "Analysis",
    icon: BrainCircuit,
    detail:
      "Extracts atomic candidate claims and unresolved questions in small evidence batches.",
    x: 715,
    y: 397,
  },
  verification: {
    label: "Verification",
    icon: ShieldCheck,
    detail:
      "Checks passage IDs and assesses whether excerpts support or contradict a claim. These judgments can be wrong.",
    x: 0,
    y: 397,
  },
  report: {
    label: "Report generation",
    icon: FileCheck2,
    detail:
      "Assembles supported findings, separates conflicts and checks citations before saving the Markdown report.",
    x: 0,
    y: 0,
  },
};
export type Agent = keyof typeof agents;
export const agentIds = Object.keys(agents) as Agent[];
export const sources: Kind[] = ["web", "academic", "pdf"];
export type Stage =
  | "idle"
  | "pending"
  | "running"
  | "completed"
  | "failed"
  | "skipped"
  | "cancelled";
export function stages(run?: Run, events: AgentEvent[] = []) {
  const state = {} as Record<Agent, Stage>;
  for (const id of agentIds)
    state[id] = run && run.status !== "pending" ? "pending" : "idle";
  const enabled = run?.execution.source_types;
  for (const id of sources)
    if (enabled && !enabled.includes(id)) state[id] = "skipped";
  for (const e of events) {
    if (e.event_type === "additional_research_requested") {
      for (const id of [
        ...sources,
        "aggregate",
        "analysis",
        "verification",
      ] as const) {
        if (state[id] !== "skipped") state[id] = "pending";
      }
    }
    if (e.event_type === "evidence_retrieved") state.aggregate = "completed";
    if (!Object.hasOwn(agents, e.agent)) continue;
    const id = e.agent as Agent;
    if (e.event_type === "agent_started") state[id] = "running";
    if (e.event_type === "agent_failed") state[id] = "failed";
    if (e.event_type === "agent_completed") state[id] = "completed";
  }
  const terminal = events.at(-1)?.event_type;
  const status =
    terminal === "research_cancelled"
      ? "cancelled"
      : terminal === "research_failed"
        ? "failed"
        : terminal === "research_completed"
          ? "completed"
          : run?.status;
  if (status === "failed" || status === "cancelled" || status === "completed") {
    for (const id of agentIds) {
      if (state[id] === "running")
        state[id] = status === "completed" ? "skipped" : status;
      if (state[id] === "pending")
        state[id] = status === "cancelled" ? "cancelled" : "skipped";
    }
  }
  return state;
}
