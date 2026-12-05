"""Fixtures for database tests: a throwaway Postgres database, migrated to head.

Never touches the development database: each test session creates its own database
with a random name and drops it at the end.
"""

import os
import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError

from rsl_compass.config import settings

BACKEND_DIR = Path(__file__).parents[2]


@pytest.fixture(scope="session")
def database_url() -> Iterator[str]:
    """URL of a fresh, empty database. Skips locally without Postgres; fails in CI."""
    server = make_url(settings.database_url)
    # Connect to the built-in "postgres" database to create and drop our test database.
    admin = create_engine(server.set(database="postgres"), isolation_level="AUTOCOMMIT")
    name = f"rsl_test_{uuid.uuid4().hex[:8]}"
    try:
        with admin.connect() as conn:
            conn.execute(text(f'CREATE DATABASE "{name}"'))
    except OperationalError:
        if os.environ.get("CI"):
            raise  # in CI a missing database is a real failure, not a reason to skip
        pytest.skip(f"no Postgres at {server.host}:{server.port}; run: docker compose up -d db")

    yield server.set(database=name).render_as_string(hide_password=False)

    with admin.connect() as conn:
        conn.execute(text(f'DROP DATABASE "{name}" WITH (FORCE)'))
    admin.dispose()


@pytest.fixture(scope="session")
def alembic_config(database_url: str) -> Config:
    config = Config(BACKEND_DIR / "alembic.ini")
    # configparser treats % as special, so a password containing % must be escaped.
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    return config


@pytest.fixture(scope="session")
def migrated_url(alembic_config: Config, database_url: str) -> str:
    command.upgrade(alembic_config, "head")
    return database_url


@pytest.fixture
def conn(migrated_url: str) -> Iterator[Connection]:
    """A connection inside a transaction that is rolled back, so tests can't affect each other."""
    engine = create_engine(migrated_url)
    with engine.connect() as connection:
        transaction = connection.begin()
        yield connection
        transaction.rollback()
    engine.dispose()
