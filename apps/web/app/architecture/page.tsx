import { AgentGraph } from "@/components/agent-graph";
import { Heading } from "@/components/workspace";
import { agentIds, agents } from "@/lib/agents";

export default function Architecture() {
  return (
    <div className="page space-y-6">
      <Heading
        title="Agent Architecture"
        description="Eight specialized agents, coordinated by a local LangGraph workflow."
      />
      <AgentGraph />
      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {agentIds.map((id, i) => {
          const { label, detail, icon: Icon } = agents[id];
          return (
            <article className="panel" key={id}>
              <div className="mb-4 flex items-center justify-between">
                <div className="icon-tile">
                  <Icon size={19} />
                </div>
                <span className="eyebrow text-muted-foreground">
                  {id === "aggregate" ? "Join" : "0" + (i + (i < 5 ? 1 : 0))}
                </span>
              </div>
              <h2 className="section-title">{label}</h2>
              <p className="subtext mt-2">{detail}</p>
            </article>
          );
        })}
      </section>
      <section className="panel space-y-4">
        <h2 className="section-title">How the graph works</h2>
        <p className="subtext">
          LangGraph runs the selected retrieval branches in parallel. For
          retrieval-augmented generation (RAG), the local index ranks passages
          by embedding similarity. Only small batches of text go to Ollama. The
          CPU BGE encoder and Qwen are the local model options. Explicit mock
          mode uses deterministic fixtures.
        </p>
        <p className="subtext">
          Evidence gaps can send the supervisor back to retrieval within the run
          budget. A follow-up without new evidence returns directly to the
          supervisor. Source and chunk IDs preserve provenance even when the
          model misjudges a claim. No internet provider is contacted in a
          PDF-only run.
        </p>
      </section>
    </div>
  );
}
