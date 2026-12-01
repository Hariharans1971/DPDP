"""Add confidence, review flag, category, and recommended controls to data_fields

Revision ID: 2026_12_01_0002
Revises: 2026_11_30_0001
Create Date: 2026-12-01 16:08:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "2026_12_01_0002"
down_revision: str | None = "2026_11_30_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("data_fields", sa.Column("category", sa.String(length=64), nullable=True))
    op.add_column(
        "data_fields",
        sa.Column(
            "confidence_score",
            sa.Float(),
            nullable=False,
            server_default=sa.text("1.0"),
        ),
    )
    op.add_column(
        "data_fields",
        sa.Column(
            "needs_review",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )
    op.add_column(
        "data_fields",
        sa.Column(
            "recommended_controls",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
    )
    op.create_index("ix_data_fields_category", "data_fields", ["category"])
    op.create_index("ix_data_fields_needs_review", "data_fields", ["needs_review"])


def downgrade() -> None:
    op.drop_index("ix_data_fields_needs_review", table_name="data_fields")
    op.drop_index("ix_data_fields_category", table_name="data_fields")
    op.drop_column("data_fields", "recommended_controls")
    op.drop_column("data_fields", "needs_review")
    op.drop_column("data_fields", "confidence_score")
    op.drop_column("data_fields", "category")
