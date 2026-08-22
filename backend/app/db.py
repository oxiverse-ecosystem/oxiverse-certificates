"""Database session + schema bootstrap.

Uses SQLAlchemy. Defaults to SQLite so the engine is fully runnable/verifiable
without a Supabase project. Switching to Supabase Postgres is a single
DATABASE_URL change; the models and service layer are backend-agnostic.

NOTE: Row-Level Security (RLS) is enforced in the FastAPI service layer (the
"brain" decides authorization). The Postgres + RLS DDL lives in
sql/supabase_schema.sql for when Supabase is provisioned.
"""
from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from app.config import settings

Base = declarative_base()

_connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}

engine = create_engine(settings.resolved_database_url, connect_args=_connect_args, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)


def init_db() -> None:
    # Import models so they register on Base before create_all.
    from app import models  # noqa: F401

    Base.metadata.create_all(engine)
