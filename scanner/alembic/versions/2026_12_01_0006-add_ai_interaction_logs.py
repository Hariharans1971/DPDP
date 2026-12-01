"""Add ai_interaction_logs table

Revision ID: 2026_12_01_0006
Revises: 2026_12_01_0005
Create Date: 2026-12-01 19:20:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "2026_12_01_0006"
down_revision: str | None = "2026_12_01_0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "ai_interaction_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("company_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("endpoint", sa.String(length=64), nullable=False),
        sa.Column("target_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("model_name", sa.String(length=128), nullable=False),
        sa.Column("system_prompt", sa.Text(), nullable=False),
        sa.Column("user_prompt", sa.Text(), nullable=False),
        sa.Column("response_text", sa.Text(), nullable=False),
        sa.Column("prompt_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("completion_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("estimated_cost_usd", sa.Float(), nullable=False, server_default="0"),
        sa.Column("latency_ms", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="SUCCESS"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_interaction_logs_company_id", "ai_interaction_logs", ["company_id"])
    op.create_index("ix_ai_interaction_logs_endpoint", "ai_interaction_logs", ["endpoint"])
    op.create_index(
        "ix_ai_logs_company_created",
        "ai_interaction_logs",
        ["company_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_ai_logs_company_created", table_name="ai_interaction_logs")
    op.drop_index("ix_ai_interaction_logs_endpoint", table_name="ai_interaction_logs")
    op.drop_index("ix_ai_interaction_logs_company_id", table_name="ai_interaction_logs")
    op.drop_table("ai_interaction_logs")
