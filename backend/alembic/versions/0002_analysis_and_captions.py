"""Analysis jobs, suggestions, and clip caption columns.

Revision ID: 0002_analysis_captions
Revises: 0001_initial_schema
Create Date: 2026-12-04
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002_analysis_captions"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("clips", sa.Column("caption_cues_json", sa.JSON(), nullable=True))
    op.add_column("clips", sa.Column("caption_ass_path", sa.Text(), nullable=True))
    op.create_table(
        "analysis_jobs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("asset_id", sa.String(36), sa.ForeignKey("media_assets.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("editing_profile", sa.String(64), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="queued", index=True),
        sa.Column("stage", sa.String(32), nullable=False, server_default="queued"),
        sa.Column("progress_pct", sa.Float(), nullable=False, server_default="0"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("whisper_model", sa.String(32), nullable=False, server_default="small"),
        sa.Column("device", sa.String(16), nullable=True),
        sa.Column("source_has_captions", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("duration_seconds", sa.Float(), nullable=True),
        sa.Column("words_json", sa.JSON(), nullable=False),
        sa.Column("scenes_json", sa.JSON(), nullable=False),
        sa.Column("energy_json", sa.JSON(), nullable=False),
        sa.Column("motion_json", sa.JSON(), nullable=False),
        sa.Column("streams_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_table(
        "analysis_suggestions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("job_id", sa.String(36), sa.ForeignKey("analysis_jobs.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("asset_id", sa.String(36), sa.ForeignKey("media_assets.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("rank", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("start_time", sa.Float(), nullable=False),
        sa.Column("end_time", sa.Float(), nullable=False),
        sa.Column("score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("reason", sa.Text(), nullable=False, server_default=""),
        sa.Column("excerpt", sa.Text(), nullable=False, server_default=""),
        sa.Column("components_json", sa.JSON(), nullable=False),
        sa.Column("accepted_clip_id", sa.String(36), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("analysis_suggestions")
    op.drop_table("analysis_jobs")
    op.drop_column("clips", "caption_ass_path")
    op.drop_column("clips", "caption_cues_json")
