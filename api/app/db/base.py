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


def with_driver(url: str) -> str:
    """Name the psycopg2 driver explicitly in Postgres URLs.

    SQLAlchemy 2.1 changed the default driver for plain postgresql:// URLs to
    psycopg 3, which this project does not install. Hosts such as Render also
    hand out the older postgres:// spelling, which SQLAlchemy rejects.
    """
    for prefix in ("postgresql://", "postgres://"):
        if url.startswith(prefix):
            return "postgresql+psycopg2://" + url[len(prefix) :]
    return url


# Shared by the app engine below and by Alembic (api/alembic/env.py).
DATABASE_URL = with_driver(os.environ.get("DATABASE_URL", "sqlite:///./worldcup.db"))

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
