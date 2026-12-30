"""Research lifecycle, verification outcomes and chunk citations."""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"


def change_enums(up: bool) -> None:
    for table, name, values, added in [
        ("research_sessions", "status", ["pending", "running", "completed", "failed"], "cancelled"),
        ("research_tasks", "status", ["pending", "running", "completed", "failed"], "cancelled"),
        (
            "claims",
            "verdict",
            ["unverified", "supported", "contradicted", "disputed"],
            "insufficient_evidence",
        ),
    ]:
        old = sa.Enum(*values, name=name, native_enum=False, create_constraint=True)
        new = sa.Enum(*values, added, name=name, native_enum=False, create_constraint=True)
        with op.batch_alter_table(table) as batch:
            batch.alter_column(name, existing_type=old if up else new, type_=new if up else old)


def upgrade() -> None:
    change_enums(True)
    op.add_column("research_sessions", sa.Column("started_at", sa.DateTime()))
    op.add_column("research_sessions", sa.Column("finished_at", sa.DateTime()))
    op.add_column(
        "research_sessions", sa.Column("partial", sa.Boolean(), nullable=False, server_default="0")
    )
    op.add_column(
        "research_sessions", sa.Column("execution", sa.JSON(), nullable=False, server_default="{}")
    )
    op.add_column("evidence", sa.Column("chunk_id", sa.Uuid()))
    op.add_column("evidence", sa.Column("page_number", sa.Integer()))
    op.add_column("evidence", sa.Column("citation", sa.String(16)))


def downgrade() -> None:
    for table in ("research_sessions", "research_tasks"):
        op.execute(f"UPDATE {table} SET status='failed' WHERE status='cancelled'")
    op.execute("UPDATE claims SET verdict='unverified' WHERE verdict='insufficient_evidence'")
    change_enums(False)
    for col in ["citation", "page_number", "chunk_id"]:
        op.drop_column("evidence", col)
    for col in ["execution", "partial", "finished_at", "started_at"]:
        op.drop_column("research_sessions", col)
