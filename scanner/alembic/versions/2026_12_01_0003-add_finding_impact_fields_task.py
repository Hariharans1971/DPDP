"""Add business_impact, related_data_fields, suggested_task, and rule_code to findings

Revision ID: 2026_12_01_0003
Revises: 2026_12_01_0002
Create Date: 2026-12-01 16:55:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "2026_12_01_0003"
down_revision: str | None = "2026_12_01_0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("findings", sa.Column("rule_code", sa.String(length=100), nullable=True))
    op.add_column("findings", sa.Column("business_impact", sa.Text(), nullable=True))
    op.add_column(
        "findings",
        sa.Column(
            "related_data_fields",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
    )
    op.add_column(
        "findings",
        sa.Column(
            "suggested_task",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
    )
    op.create_index("ix_findings_rule_code", "findings", ["rule_code"])
    op.create_index("ix_findings_company_rule", "findings", ["company_id", "rule_code"])


def downgrade() -> None:
    op.drop_index("ix_findings_company_rule", table_name="findings")
    op.drop_index("ix_findings_rule_code", table_name="findings")
    op.drop_column("findings", "suggested_task")
    op.drop_column("findings", "related_data_fields")
    op.drop_column("findings", "business_impact")
    op.drop_column("findings", "rule_code")
