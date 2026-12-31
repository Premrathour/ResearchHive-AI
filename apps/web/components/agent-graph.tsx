"use client";
import { useState } from "react";
import {
  Background,
  BaseEdge,
  Controls,
  Handle,
  MarkerType,
  Position,
  ReactFlow,
  type Node,
  type Edge,
  type EdgeProps,
  type NodeProps,
} from "@xyflow/react";
import {
  agents,
  agentIds,
  sources,
  stages,
  type Agent,
  type Stage,
} from "@/lib/agents";
import type { AgentEvent, Run } from "@/lib/api";
import { Badge } from "./workspace";
import { cn } from "@/lib/utils";

type Cell = Node<
  { agent: Agent; state: Stage; selectedNode: boolean },
  "agent"
>;
const ports = {
  r: Position.Right,
  l: Position.Left,
  t: Position.Top,
  b: Position.Bottom,
};
type Port = keyof typeof ports;
function AgentCell({ data }: NodeProps<Cell>) {
  const { label, icon: Icon } = agents[data.agent];
  return (
    <div
      className={cn(
        "graph-node",
        data.selectedNode && "is-picked",
        data.agent === "aggregate" && "is-join",
      )}
      data-stage={data.state}
    >
      {(Object.keys(ports) as Port[]).flatMap((id) =>
        (["source", "target"] as const).map((type) => (
          <Handle
            key={type + id}
            position={ports[id]}
            id={type + id}
            type={type}
          />
        )),
      )}
      <div className="rounded-lg bg-accent/10 p-2 text-accent">
        <Icon size={18} />
      </div>
      <div>
        <p className="text-[13px] leading-4 font-semibold">{label}</p>
        <span className="stage mt-1.5 flex items-center gap-1.5 text-[11px] capitalize">
          <i className="dot" />
          {data.state}
        </span>
      </div>
    </div>
  );
}
function PathEdge({
  id,
  sourceX: x,
  sourceY: y,
  targetX: tx,
  targetY: ty,
  data,
  markerEnd,
  style,
}: EdgeProps) {
  let path = `M${x} ${y} L${tx} ${ty}`;
  if (data?.via === "join") path = `M${x} ${y} H689 V${ty} H${tx}`;
  if (data?.via === "fork") path = `M${x} ${y} H447 V${ty} H${tx}`;
  if (data?.via === "again") path = `M${x} ${y} H210 V97 H447 V${ty} H${tx}`;
  if (data?.via === "empty") path = `M${x} ${y} H690 V366 H212 V${ty} H${tx}`;
  return <BaseEdge id={id} path={path} markerEnd={markerEnd} style={style} />;
}
const nodeTypes = { agent: AgentCell };
const edgeTypes = { route: PathEdge };
export function AgentGraph({
  run,
  events = [],
}: {
  run?: Run;
  events?: AgentEvent[];
}) {
  const [picked, setPicked] = useState<Agent>("supervisor");
  const states = stages(run, events);
  const followup = events.some(
    (e) => e.event_type === "additional_research_requested",
  );
  const nodes: Cell[] = agentIds.map((id) => ({
    id,
    type: "agent",
    position: { x: agents[id].x, y: agents[id].y },
    data: { agent: id, state: states[id], selectedNode: picked === id },
    ariaLabel: agents[id].label + " · " + states[id],
    ariaRole: "button",
  }));
  function link(
    source: Agent,
    target: Agent,
    from: Port = "r",
    to: Port = "l",
    via = "",
  ): Edge {
    const loop = ["again", "empty"].includes(via);
    const running =
      states[target] === "running" &&
      states[source] === "completed" &&
      (via !== "fork" || !followup) &&
      (via !== "again" || followup) &&
      (via !== "empty" || (followup && states.analysis === "pending"));
    const color = running ? "var(--accent)" : loop ? "#8e73de" : "#666e88";
    return {
      id: source + target,
      type: "route",
      source,
      target,
      sourceHandle: "source" + from,
      targetHandle: "target" + to,
      data: { via },
      animated: running,
      style: {
        stroke: color,
        strokeWidth: running ? 2.6 : 1.55,
        strokeDasharray: loop ? "5 5" : undefined,
        opacity: states[target] === "skipped" ? 0.4 : 1,
      },
      markerEnd: { type: MarkerType.ArrowClosed, color, width: 14, height: 14 },
    };
  }
  const edges = [
    link("supervisor", "planner"),
    ...sources.flatMap((id) => [
      link("planner", id, "r", "l", "fork"),
      link("supervisor", id, "r", "l", "again"),
      link(id, "aggregate", "r", "l", "join"),
    ]),
    link("aggregate", "analysis", "b", "t"),
    link("analysis", "verification", "l", "r"),
    link("verification", "supervisor", "t", "b"),
    link("supervisor", "report", "t", "b"),
    link("aggregate", "supervisor", "l", "r", "empty"),
  ];
  return (
    <section className="panel overflow-hidden p-0">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b p-5">
        <h2 className="section-title">
          {run ? "Agent execution" : "Agent workflow"}
        </h2>
        <div className="flex items-center gap-2 text-xs text-muted-foreground">
          <span className="w-6 border-t-2 border-dashed border-accent" />{" "}
          Conditional route
        </div>
      </div>
      <div className="h-[320px] bg-background/50 sm:h-[410px] xl:h-[480px]">
        <ReactFlow<Cell>
          nodes={nodes}
          edges={edges}
          nodeTypes={nodeTypes}
          edgeTypes={edgeTypes}
          fitView
          fitViewOptions={{ padding: 0.12, maxZoom: 1.1 }}
          minZoom={0.2}
          maxZoom={2}
          nodesDraggable={false}
          nodesConnectable={false}
          edgesFocusable={false}
          zoomOnScroll={false}
          deleteKeyCode={null}
          onNodeClick={(_, node) => setPicked(node.data.agent)}
          onSelectionChange={({ nodes }) => {
            if (nodes[0]) setPicked(nodes[0].data.agent);
          }}
        >
          <Background gap={18} size={1} color="var(--border)" />
          <Controls showInteractive={false} />
        </ReactFlow>
      </div>
      {run && (
        <ul
          aria-label="Agent status"
          className="grid gap-2 border-t p-5 text-sm sm:grid-cols-2 lg:hidden"
        >
          {agentIds.map((id) => (
            <li
              key={id}
              className="flex flex-wrap items-center justify-between gap-1"
            >
              {agents[id].label}
              <Badge status={states[id]} />
            </li>
          ))}
        </ul>
      )}
      <div className="flex flex-wrap items-start gap-x-5 gap-y-2 border-t p-5 sm:flex-nowrap">
        <select
          className="field max-w-full text-xs"
          aria-label="Inspect agent"
          value={picked}
          onChange={(e) => setPicked(e.target.value as Agent)}
        >
          {agentIds.map((id) => (
            <option key={id} value={id}>
              {agents[id].label} · {states[id]}
            </option>
          ))}
        </select>
        <p className="subtext">{agents[picked].detail}</p>
      </div>
    </section>
  );
}
