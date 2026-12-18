from __future__ import annotations

from pathlib import Path

from clipforge.db import connect, migrate
from clipforge.projects import create_project, get_project


def test_migrate_and_create_project(tmp_path: Path):
    db = tmp_path / "projects.db"
    conn = connect(db)
    applied = migrate(conn)
    assert applied == 2
    assert migrate(conn) == 0
    project_id = create_project(conn, "Demo")
    row = get_project(conn, project_id)
    assert row["name"] == "Demo"
    tables = {
        r["name"]
        for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    }
    assert {"projects", "assets", "jobs", "edl_revisions", "exports"} <= tables
    fk = conn.execute("PRAGMA foreign_keys").fetchone()[0]
    assert fk == 1
    conn.close()
