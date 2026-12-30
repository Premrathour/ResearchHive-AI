"""Short transactions. Never hold a database connection while awaiting a provider."""

from uuid import UUID

from sqlalchemy import Engine, inspect, select, update
from sqlalchemy.orm import Session

from app.models import (
    AgentEvent,
    Claim,
    Evidence,
    Report,
    ResearchSession,
    ResearchTask,
    Source,
    Stance,
    Status,
    utc_now,
)
from app.rag.schemas import Passage
from app.research.report import render
from app.research.state import ResearchState, Task


def event(db: Session, sid: UUID, agent: str, kind: str, message: str) -> None:
    db.add(AgentEvent(session_id=sid, agent=agent, event_type=kind, message=message))


def stop(db: Session, item: ResearchSession, status: Status, message: str) -> None:
    item.status = status
    item.finished_at = utc_now()
    item.execution = {**item.execution, "error": message}
    db.execute(
        update(ResearchTask)
        .where(
            ResearchTask.session_id == item.id,
            ResearchTask.status.in_([Status.pending, Status.running]),
        )
        .values(status=status)
    )
    event(db, item.id, "supervisor", f"research_{status.value}", message)


def recover(engine: Engine) -> None:
    if not inspect(engine).has_table("research_sessions") or "finished_at" not in {
        c["name"] for c in inspect(engine).get_columns("research_sessions")
    }:
        return
    with Session(engine) as db, db.begin():
        for item in db.scalars(
            select(ResearchSession).where(ResearchSession.status == Status.running)
        ):
            stop(db, item, Status.failed, "Interrupted by an API restart. Start a new session.")


class Ledger:
    def __init__(self, engine: Engine, session_id: UUID):
        self.engine = engine
        self.id = session_id

    def emit(self, agent: str, kind: str, message: str) -> None:
        with Session(self.engine) as db, db.begin():
            event(db, self.id, agent, kind, message)

    def plan(self, tasks: list[Task], iteration: int) -> None:
        with Session(self.engine) as db, db.begin():
            item = db.get_one(ResearchSession, self.id)
            item.execution = {**item.execution, "iteration": iteration}
            db.add_all(
                ResearchTask(
                    id=t.id, session_id=self.id, description=f"{t.kind} · {t.objective} — {t.query}"
                )
                for t in tasks
            )
            event(
                db,
                self.id,
                "planner" if not iteration else "supervisor",
                "research_plan_created" if not iteration else "additional_research_requested",
                f"Round {iteration + 1} scheduled {len(tasks)} retrieval tasks.",
            )

    def tasks(self, tasks: list[Task], status: Status) -> None:
        with Session(self.engine) as db, db.begin():
            db.execute(
                update(ResearchTask)
                .where(
                    ResearchTask.session_id == self.id, ResearchTask.id.in_([t.id for t in tasks])
                )
                .values(status=status)
            )

    def abort(self, status: Status, message: str) -> None:
        with Session(self.engine) as db, db.begin():
            item = db.get(ResearchSession, self.id)
            if item and item.status == Status.running:
                stop(db, item, status, message)

    def complete(self, state: ResearchState, pool: dict[int, Passage]) -> str:
        with Session(self.engine) as db, db.begin():
            item = db.get_one(ResearchSession, self.id)
            if item.status != Status.running:
                raise RuntimeError("Session no longer active")
            allowed = set(
                db.scalars(
                    select(Source.id).where(
                        Source.session_id == self.id, Source.id.in_(state["sources"])
                    )
                )
            )
            report = render(state, pool, allowed, item.execution["runtime"])
            for f in [*state["verified"], *state["contradicted"], *state["insufficient"]]:
                claim = Claim(session_id=self.id, text=f.text, verdict=f.verdict)
                db.add(claim)
                for stance, refs in [
                    (Stance.supports, f.assessment.supports),
                    (Stance.contradicts, f.assessment.contradicts),
                ]:
                    for n in refs:
                        p = pool[n]
                        claim.evidence.append(
                            Evidence(
                                session_id=self.id,
                                source_id=p.source_id,
                                chunk_id=p.chunk_id,
                                quote=p.text,
                                page_number=p.page_number,
                                citation=f"E{n}",
                                locator=f"chunk {p.chunk_index}",
                                stance=stance,
                            )
                        )
            db.add(Report(session_id=self.id, markdown=report))
            item.finished_at = utc_now()
            item.status = Status.completed
            item.partial = bool(
                state["warnings"]
                or state["errors"]
                or not state["verified"]
                or state["insufficient"]
                or state["contradicted"]
                or state["gaps"]
            )
            item.execution = {**item.execution, "warnings": state["warnings"] + state["errors"]}
            db.execute(
                update(ResearchTask)
                .where(
                    ResearchTask.session_id == self.id,
                    ResearchTask.status.in_([Status.pending, Status.running]),
                )
                .values(status=Status.failed)
            )
            event(
                db, self.id, "report", "report_generated", "Report saved with validated citations."
            )
            event(db, self.id, "report", "agent_completed", "Report generation finished.")
            event(
                db,
                self.id,
                "supervisor",
                "research_completed",
                "Partial results available." if item.partial else "Research complete.",
            )
            return report
