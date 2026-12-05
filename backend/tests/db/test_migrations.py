"""The migrations build the schema, match the models, and can be undone."""

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

EXPECTED_TABLES = {
    "substance",
    "substance_group",
    "group_member",
    "rsl_version",
    "rsl_limit",
    "lab",
    "lab_method",
    "product",
    "product_substance",
    "test_result",
    "proposal_batch",
    "proposal_item",
    "substance_card",
}


def test_upgrade_creates_every_table(migrated_url: str) -> None:
    engine = create_engine(migrated_url)
    tables = set(inspect(engine).get_table_names())
    engine.dispose()
    assert tables >= EXPECTED_TABLES, f"missing: {EXPECTED_TABLES - tables}"


def test_models_match_migrations(alembic_config: Config, migrated_url: str) -> None:
    """Fails when a model changed without a migration (AGENTS.md: every change is a migration)."""
    command.check(alembic_config)


def test_downgrade_and_upgrade_again(alembic_config: Config, migrated_url: str) -> None:
    """Every migration can be undone, and redone cleanly afterwards."""
    command.downgrade(alembic_config, "base")
    command.upgrade(alembic_config, "head")
