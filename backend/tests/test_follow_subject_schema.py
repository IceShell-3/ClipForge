from app.db.models import Clip
from app.core.config import Settings
from alembic.config import Config
from alembic.script import ScriptDirectory
from pathlib import Path

def test_alembic_head_is_0005_follow_subject():
    cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    script = ScriptDirectory.from_config(cfg)
    heads = script.get_heads()
    assert heads == ["0005_follow_subject"]


def test_clip_model_exposes_reframe_track_fields():
    assert hasattr(Clip, "reframe_track_path")
    assert hasattr(Clip, "reframe_track_status")