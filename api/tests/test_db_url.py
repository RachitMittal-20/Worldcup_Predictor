"""Tests for the database URL handling in api/app/db/base.py."""

import pytest

from api.app.db.base import with_driver


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        ("postgresql://u:p@host:5432/db", "postgresql+psycopg2://u:p@host:5432/db"),
        ("postgres://u:p@host/db", "postgresql+psycopg2://u:p@host/db"),
        ("postgresql+psycopg2://u:p@host/db", "postgresql+psycopg2://u:p@host/db"),
        ("sqlite:///./worldcup.db", "sqlite:///./worldcup.db"),
    ],
)
def test_with_driver(given, expected):
    assert with_driver(given) == expected
