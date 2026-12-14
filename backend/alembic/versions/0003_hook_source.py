"""Analysis job hook_source and ollama_model columns.

Revision ID: 0003_hook_source
Revises: 0002_analysis_captions
Create Date: 2026-12-14
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0003_hook_source"
down_revision: Union[str, None] = "0002_analysis_captions"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "analysis_jobs",
        sa.Column("hook_source", sa.String(16), nullable=False, server_default="signals"),
    )
    op.add_column("analysis_jobs", sa.Column("ollama_model", sa.String(64), nullable=True))


def downgrade() -> None:
    op.drop_column("analysis_jobs", "ollama_model")
    op.drop_column("analysis_jobs", "hook_source")