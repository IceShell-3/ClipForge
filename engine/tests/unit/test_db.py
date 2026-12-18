from __future__ import annotations

from pathlib import Path

from clipforge.db import connect, migrate
from clipforge.projects import create_job, create_project, get_job, get_project, mark_interrupted_jobs


def test_migrate_and_create_project(tmp_path: Path):
    db = tmp_path / "projects.db"
    conn = connect(db)
    applied = migrate(conn, db_path=db)
    assert applied == 2
    assert migrate(conn, db_path=db) == 0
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


def test_migrate_writes_backup_when_pending(tmp_path: Path):
    db = tmp_path / "projects.db"
    conn = connect(db)
    conn.execute(
        """
        CREATE TABLE schema_migrations (
          version INTEGER PRIMARY KEY,
          applied_at TEXT NOT NULL
        )
        """
    )
    conn.commit()
    applied = migrate(conn, db_path=db)
    assert applied == 2
    backup = tmp_path / "projects.db.pre-migrate.bak"
    assert backup.is_file()
    conn.close()


def test_mark_interrupted_jobs(tmp_path: Path):
    db = tmp_path / "projects.db"
    conn = connect(db)
    migrate(conn)
    project_id = create_project(conn, "Jobs")
    job_id = create_job(conn, project_id=project_id, job_type="render", input_obj={})
    conn.execute("UPDATE jobs SET status = 'running' WHERE id = ?", (job_id,))
    conn.commit()
    n = mark_interrupted_jobs(conn)
    assert n == 1
    assert get_job(conn, job_id)["status"] == "interrupted"
    assert mark_interrupted_jobs(conn) == 0
    conn.close()
