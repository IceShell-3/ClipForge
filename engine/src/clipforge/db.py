from __future__ import annotations

import sqlite3
from importlib import resources
from pathlib import Path


def connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA busy_timeout = 5000")
    return conn


def _migration_sql(version: int) -> str:
    name = f"{version:03d}_phase1.sql" if version == 1 else f"{version:03d}.sql"
    # Phase 1 only ships 001_phase1.sql
    if version == 1:
        name = "001_phase1.sql"
    root = resources.files("clipforge").joinpath("migrations")
    return root.joinpath(name).read_text(encoding="utf-8")


def migrate(conn: sqlite3.Connection) -> int:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
          version INTEGER PRIMARY KEY,
          applied_at TEXT NOT NULL
        )
        """
    )
    row = conn.execute("SELECT COALESCE(MAX(version), 0) AS v FROM schema_migrations").fetchone()
    current = int(row["v"])
    target = 1
    applied = 0
    for version in range(current + 1, target + 1):
        sql = _migration_sql(version)
        conn.executescript(sql)
        conn.execute(
            "INSERT INTO schema_migrations(version, applied_at) VALUES (?, datetime('now'))",
            (version,),
        )
        applied += 1
    conn.commit()
    return applied
