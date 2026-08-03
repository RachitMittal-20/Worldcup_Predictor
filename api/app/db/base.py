"""SQLAlchemy declarative base and engine/session setup.

Uses DATABASE_URL from the environment. Defaults to a local SQLite file for
development when unset, but the schema (api/app/db/models.py) is written to
be Postgres-compatible -- JSON columns use JSON().with_variant(JSONB(),
"postgresql") so they get proper indexed JSONB in production while still
working against SQLite in tests/local dev without a Postgres install.
"""

from __future__ import annotations

import os

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./worldcup.db")

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
