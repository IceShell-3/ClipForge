"""Analysis job prompt and match_source columns.

Revision ID: 0004_prompt_match
Revises: 0003_hook_source
Create Date: 2026-12-14
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0004_prompt_match"
down_revision: Union[str, None] = "0003_hook_source"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("analysis_jobs", sa.Column("prompt", sa.Text(), nullable=True))
    op.add_column(
        "analysis_jobs",
        sa.Column("match_source", sa.String(16), nullable=False, server_default="none"),
    )


def downgrade() -> None:
    op.drop_column("analysis_jobs", "match_source")
    op.drop_column("analysis_jobs", "prompt")