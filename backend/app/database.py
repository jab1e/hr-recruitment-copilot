"""Database engine, session factory and declarative base."""

from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


def _prepare_sqlite_directory(database_url: str) -> None:
    prefix = "sqlite:///"
    if not database_url.startswith(prefix):
        return
    path = Path(database_url.removeprefix(prefix))
    if path.parent != Path(""):
        path.parent.mkdir(parents=True, exist_ok=True)


_prepare_sqlite_directory(settings.DATABASE_URL)

_connect_args = (
    {"check_same_thread": False}
    if settings.DATABASE_URL.startswith("sqlite")
    else {}
)

engine = create_engine(settings.DATABASE_URL, connect_args=_connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _ensure_phase2_columns(db_engine: Engine) -> None:
    """Add Phase 2 columns missing from existing SQLite or PostgreSQL tables."""
    inspector = inspect(db_engine)
    existing_tables = set(inspector.get_table_names())
    dialect_name = db_engine.dialect.name

    if dialect_name == "postgresql":
        timestamp_type = "TIMESTAMP WITH TIME ZONE"
    else:
        timestamp_type = "DATETIME"

    column_definitions: dict[str, dict[str, str]] = {
        "interviews": {
            "interviewer_id": "INTEGER REFERENCES users(id)",
            "recording_consent": "BOOLEAN NOT NULL DEFAULT FALSE",
            "raw_notes": "TEXT",
            "audio_filename": "VARCHAR(255)",
            "audio_storage_path": "VARCHAR(1024)",
            "audio_expires_at": timestamp_type,
            "audio_purged_at": timestamp_type,
        },
        "scorecards": {
            "overall_score": "FLOAT",
            "recommendation": "VARCHAR(50)",
            "strengths_json": "JSON",
            "red_flags_json": "JSON",
            "feedback_email_draft": "TEXT",
            "status": "VARCHAR(50) NOT NULL DEFAULT 'draft'",
            "provider_used": "VARCHAR(100)",
            "finalized_by": "INTEGER REFERENCES users(id)",
            "finalized_at": timestamp_type,
        },
        "users": {
            "token_version": "INTEGER NOT NULL DEFAULT 1",
        },
    }

    with db_engine.begin() as connection:
        for table_name, definitions in column_definitions.items():
            if table_name not in existing_tables:
                continue

            existing_columns = {
                column["name"] for column in inspector.get_columns(table_name)
            }
            for column_name, definition in definitions.items():
                if column_name in existing_columns:
                    continue

                connection.execute(
                    text(
                        f"ALTER TABLE {table_name} "
                        f"ADD COLUMN {column_name} {definition}"
                    )
                )
                existing_columns.add(column_name)


def init_db() -> None:
    """Create missing tables and add missing Phase 2 columns."""
    from app import models  # noqa: F401  (register models on Base.metadata)

    Base.metadata.create_all(bind=engine)
    _ensure_phase2_columns(engine)
