from __future__ import annotations

from collections.abc import Generator
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import Settings, get_settings


class Base(DeclarativeBase):
    pass


def create_db_engine(database_url: str) -> Engine:
    is_sqlite = database_url.startswith("sqlite:")
    connect_args = {"check_same_thread": False} if is_sqlite else {}
    engine = create_engine(
        database_url,
        connect_args=connect_args,
        future=True,
        pool_pre_ping=True,
    )
    if is_sqlite:
        @event.listens_for(engine, "connect")
        def _set_sqlite_pragmas(dbapi_conn, _connection_record):
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA foreign_keys=ON;")
            cursor.execute("PRAGMA journal_mode=WAL;")
            cursor.close()
    return engine


_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def init_engine(settings: Settings | None = None) -> Engine:
    global _engine, _session_factory
    cfg = settings or get_settings()
    cfg.ensure_directories()
    _engine = create_db_engine(cfg.resolved_database_url)
    _session_factory = sessionmaker(
        bind=_engine, autoflush=False, autocommit=False, expire_on_commit=False
    )
    return _engine


def ensure_runtime_schema(engine: Engine) -> None:
    """Add columns introduced after a database was first created (no data loss)."""
    tables = set(inspect(engine).get_table_names())
    additions = {
        "clips": {
            "caption_cues_json": "JSON",
            "caption_ass_path": "TEXT",
            "reframe_track_path": "TEXT",
            "reframe_track_status": "VARCHAR(16) NOT NULL DEFAULT 'none'",
        },
        "analysis_jobs": {
            "source_has_captions": "BOOLEAN NOT NULL DEFAULT 0",
            "hook_source": "VARCHAR(16) NOT NULL DEFAULT 'signals'",
            "ollama_model": "VARCHAR(64)",
            "prompt": "TEXT",
            "match_source": "VARCHAR(16) NOT NULL DEFAULT 'none'",
        },
    }
    statements: list[str] = []
    for table, columns_to_add in additions.items():
        if table not in tables:
            continue
        existing = {column["name"] for column in inspect(engine).get_columns(table)}
        for column, ddl in columns_to_add.items():
            if column not in existing:
                statements.append(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")
    if not statements:
        return
    with engine.begin() as conn:
        for statement in statements:
            conn.execute(text(statement))


def get_engine() -> Engine:
    if _engine is None:
        return init_engine()
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    if _session_factory is None:
        init_engine()
    assert _session_factory is not None
    return _session_factory


def get_db() -> Generator[Session, None, None]:
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()
