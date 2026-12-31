"""One local graph per run. Branches share only the tools, never a SQLAlchemy session."""

import asyncio
from collections.abc import Awaitable, Callable
from uuid import UUID

from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context
from sqlalchemy import Engine

from app.llm.base import ProviderError
from app.models import Status
from app.profiling import timed
from app.rag.index import VectorIndex
from app.rag.providers import SearchProviders
from app.rag.schemas import Kind
from app.research.agents import Agents, next_round, schedule
from app.research.inference import Inference
from app.research.retrieval import Retrieval
from app.research.state import ResearchState
from app.research.store import Ledger

Node = Callable[[ResearchState], Awaitable[dict]]
BRANCHES: tuple[Kind, ...] = ("web", "academic", "pdf")


class Workflow:
    def __init__(self, state: ResearchState, ledger: Ledger, retrieval: Retrieval, llm: Inference):
        self.ledger = ledger
        self.tools = retrieval
        self.agents = Agents(ledger, retrieval, llm)
        self.snapshot = state

    async def supervisor(self, state: ResearchState) -> dict:
        if not state["objectives"]:
            return {"route": "planner"}
        if followup := next_round(state):
            tasks = schedule(state, [followup])
            iteration = state["iteration"] + 1
            self.ledger.plan(tasks, iteration)
            return {
                "route": "retrieve",
                "iteration": iteration,
                "tasks": tasks,
                "queries": [*state["queries"], followup.query],
            }
        return {"route": "report"}

    def instrument(self, name: str, work: Node) -> Node:
        async def run(state: ResearchState) -> dict:
            self.ledger.emit(name, "agent_started", f"{name.capitalize()} started.")
            tasks = [t for t in state["tasks"] if t.kind == name]
            if tasks:
                self.ledger.tasks(tasks, Status.running)
            try:
                with timed(name):
                    result = await work(state)
            except Exception:
                self.ledger.emit(name, "agent_failed", f"{name.capitalize()} failed.")
                if name not in BRANCHES:
                    raise
                self.ledger.tasks(tasks, Status.failed)
                return {
                    "agent_statuses": {name: Status.failed},
                    "retrieved": {name: []},
                    "errors": [f"{name.capitalize()} retrieval failed."],
                }
            if tasks and result["warnings"] and not result["retrieved"][name]:
                self.ledger.tasks(tasks, Status.failed)
                self.ledger.emit(name, "agent_failed", f"{name.capitalize()} search unavailable.")
                return {**result, "agent_statuses": {name: Status.failed}}
            if tasks:
                self.ledger.tasks(tasks, Status.completed)
            if name != "report":
                self.ledger.emit(name, "agent_completed", f"{name.capitalize()} finished.")
            return {**result, "agent_statuses": {name: Status.completed}}

        return run

    def branch(self, kind: Kind) -> Node:
        async def search(state: ResearchState) -> dict:
            return await self.tools.branch(state, kind)

        return self.instrument(kind, search)

    async def report(self, state: ResearchState) -> dict:
        text = self.ledger.complete(state, self.tools.pool)
        return {"final_report": text, "status": Status.completed}

    def compile(self):
        builder = StateGraph(ResearchState)
        for name, fn in [
            ("supervisor", self.supervisor),
            ("planner", self.agents.planner),
            ("analysis", self.agents.analysis),
            ("verification", self.agents.verification),
            ("report", self.report),
        ]:
            builder.add_node(name, self.instrument(name, fn))
        builder.add_node("aggregate", self.tools.aggregate)
        builder.add_edge(START, "supervisor")

        def route(state: ResearchState) -> list[str]:
            return list(state["source_types"]) if state["route"] == "retrieve" else [state["route"]]

        builder.add_conditional_edges("supervisor", route, ["planner", "report", *BRANCHES])
        builder.add_conditional_edges("planner", lambda s: s["source_types"], list(BRANCHES))
        for kind in BRANCHES:
            builder.add_node(kind, self.branch(kind))
            builder.add_edge(kind, "aggregate")
        builder.add_conditional_edges(
            "aggregate",
            lambda s: "supervisor" if s["iteration"] and not s["new_evidence"] else "analysis",
            ["supervisor", "analysis"],
        )
        builder.add_edge("analysis", "verification")
        builder.add_edge("verification", "supervisor")
        builder.add_edge("report", END)
        return builder.compile()

    async def run(self) -> ResearchState:
        # Disable tracing even when a developer has global tracing credentials.
        with tracing_context(enabled=False):
            try:
                async with asyncio.timeout(self.snapshot["budget"].seconds):
                    graph = self.compile()
                    async for state in graph.astream(
                        self.snapshot, {"recursion_limit": 48}, stream_mode="values"
                    ):
                        self.snapshot = state
            except TimeoutError:
                if self.snapshot["status"] == Status.running:
                    self.snapshot["warnings"] = [
                        *self.snapshot["warnings"],
                        "Time budget exhausted.",
                    ]
                    # Only use fully assessed claims. A timed-out verifier must not
                    # promote an unfinished comparison to a supported finding.
                    checked = self.agents.finished_checks
                    if checked:
                        self.snapshot.update(
                            verified=[f for f in checked if f.verdict == "supported"],
                            contradicted=[f for f in checked if f.verdict == "contradicted"],
                            insufficient=[
                                f for f in checked if f.verdict == "insufficient_evidence"
                            ],
                        )
                    self.ledger.emit("report", "agent_started", "Saving partial results.")
                    with timed("report"):
                        self.snapshot.update(await self.report(self.snapshot))
        return self.snapshot


class Runner:
    """Own task references for the lifespan of one FastAPI process."""

    def __init__(self, engine: Engine, index: VectorIndex, providers: SearchProviders):
        self.engine = engine
        self.index = index
        self.providers = providers
        self.llm = Inference(index.settings, asyncio.Semaphore(index.settings.llm_concurrency))
        self.active: dict[UUID, asyncio.Task] = {}

    def launch(self, state: ResearchState) -> None:
        sid = state["session_id"]
        ledger = Ledger(self.engine, sid)

        async def execute():
            try:
                workflow = Workflow(
                    state, ledger, Retrieval(ledger, self.index, self.providers), self.llm
                )
                await workflow.run()
            except asyncio.CancelledError:
                ledger.abort(Status.failed, "API stopped during research.")
                raise
            except ProviderError as exc:
                ledger.abort(
                    Status.failed, f"Local model failed ({exc.code}). Check model settings."
                )
            except Exception:
                ledger.abort(Status.failed, "Execution failed. Review the last agent event.")

        task = asyncio.create_task(execute(), name=f"research-{sid}")
        self.active[sid] = task
        task.add_done_callback(lambda _: self.active.pop(sid, None))

    async def close(self) -> None:
        tasks = list(self.active.values())
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
