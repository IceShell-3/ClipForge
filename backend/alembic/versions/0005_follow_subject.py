"""Clip subject-track columns for follow_subject reframe.

Revision ID: 0005_follow_subject
Revises: 0004_prompt_match
Create Date: 2026-12-15
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0005_follow_subject"
down_revision: Union[str, None] = "0004_prompt_match"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("clips", sa.Column("reframe_track_path", sa.Text(), nullable=True))
    op.add_column(
        "clips",
        sa.Column("reframe_track_status", sa.String(16), nullable=False, server_default="none"),
    )


def downgrade() -> None:
    op.drop_column("clips", "reframe_track_status")
    op.drop_column("clips", "reframe_track_path")