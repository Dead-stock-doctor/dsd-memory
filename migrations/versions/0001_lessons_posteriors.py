"""memory.lesson and memory.posterior

Revision ID: 0001
"""
import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects.postgresql import UUID

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("CREATE SCHEMA IF NOT EXISTS memory")
    op.create_table(
        "lesson",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("situation", sa.Text, nullable=False),
        sa.Column("advice", sa.Text, nullable=False),
        sa.Column("evidence", sa.Text, nullable=False, server_default=""),
        sa.Column("suggested_discount", sa.Float, nullable=True),
        sa.Column("category", sa.Text, nullable=True),
        sa.Column("embedding", Vector(1536)),
        sa.Column("alpha", sa.Float, nullable=False, server_default="1"),
        sa.Column("beta", sa.Float, nullable=False, server_default="1"),
        sa.Column("status", sa.Text, nullable=False, server_default="candidate"),
        sa.Column("retired_by", sa.Text, nullable=True),
        sa.Column("times_used", sa.Integer, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.CheckConstraint("status in ('candidate','active','pinned','retired')", name="lesson_status_ck"),
        sa.CheckConstraint("retired_by is null or retired_by in ('manager','auto')", name="lesson_retired_by_ck"),
        schema="memory",
    )
    op.create_index("lesson_status_idx", "lesson", ["status"], schema="memory")
    op.create_table(
        "posterior",
        sa.Column("key", sa.Text, primary_key=True),
        sa.Column("alpha", sa.Float, nullable=False),
        sa.Column("beta", sa.Float, nullable=False),
        schema="memory",
    )


def downgrade() -> None:
    op.drop_table("posterior", schema="memory")
    op.drop_table("lesson", schema="memory")
