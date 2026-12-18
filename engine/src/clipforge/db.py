from __future__ import annotations

import shutil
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


_MIGRATION_FILES = {
    1: "001_phase1.sql",
    2: "002_analysis.sql",
}


def _migration_sql(version: int) -> str:
    name = _MIGRATION_FILES[version]
    root = resources.files("clipforge").joinpath("migrations")
    return root.joinpath(name).read_text(encoding="utf-8")


def pending_migration_count(conn: sqlite3.Connection) -> int:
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
    target = max(_MIGRATION_FILES)
    return max(0, target - current)


def backup_database(db_path: Path) -> Path | None:
    """Copy DB (+ WAL/SHM if present) before applying migrations. Never deletes the original."""
    if not db_path.is_file():
        return None
    backup = db_path.with_name(db_path.name + ".pre-migrate.bak")
    shutil.copy2(db_path, backup)
    for suffix in ("-wal", "-shm"):
        side = Path(str(db_path) + suffix)
        if side.is_file():
            shutil.copy2(side, Path(str(backup) + suffix))
    return backup


def migrate(conn: sqlite3.Connection, *, db_path: Path | None = None) -> int:
    """Apply sequential migrations. On failure, leaves schema as-is (no destructive reset).

    When ``db_path`` is provided and migrations are pending, writes a ``.pre-migrate.bak`` copy first.
    """
    pending = pending_migration_count(conn)
    if pending and db_path is not None:
        backup_database(db_path)

    row = conn.execute("SELECT COALESCE(MAX(version), 0) AS v FROM schema_migrations").fetchone()
    current = int(row["v"])
    target = max(_MIGRATION_FILES)
    applied = 0
    try:
        for version in range(current + 1, target + 1):
            sql = _migration_sql(version)
            conn.executescript(sql)
            conn.execute(
                "INSERT INTO schema_migrations(version, applied_at) VALUES (?, datetime('now'))",
                (version,),
            )
            applied += 1
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    return applied
