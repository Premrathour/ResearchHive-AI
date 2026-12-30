"""Reference shared documents from session-scoped citation sources."""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"


def upgrade() -> None:
    # Inline REFERENCES avoids rebuilding the sources table while evidence references it.
    op.add_column(
        "sources",
        sa.Column(
            "document_id",
            sa.Uuid(),
            sa.ForeignKey("documents.id"),
            nullable=True,
        ),
        inline_references=True,
    )
    op.create_index("ix_sources_document_id", "sources", ["document_id"])


def downgrade() -> None:
    op.drop_index("ix_sources_document_id", table_name="sources")
    op.drop_column("sources", "document_id")
